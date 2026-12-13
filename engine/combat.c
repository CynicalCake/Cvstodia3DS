#include "combat.h"

#include <math.h>

/* M4 target_manifest.json (research d596b1c), in reference pixels and 60 Hz steps. */
const CvlyPoint combat_target_position = {192, 192};
static const unsigned player_timing[] = {[COMBAT_WINDUP] = 4, [COMBAT_ACTIVE] = 6, [COMBAT_RECOVERY] = 10};
static const unsigned target_timing[] = {
    [COMBAT_REACT] = 6, [COMBAT_WINDUP] = 24, [COMBAT_ACTIVE] = 8, [COMBAT_RECOVERY] = 16
};

Combat combat_spawn(void)
{
    return combat_spawn_at(combat_target_position);
}

Combat combat_spawn_at(CvlyPoint feet)
{
    return (Combat){
        .player_hp = COMBAT_PLAYER_HP, .target_hp = COMBAT_TARGET_HP, .attack_facing = 1, .counter_facing = -1,
        .target_feet = feet
    };
}

Combat combat_spawn_mobile(void)
{
    Combat combat = combat_spawn();
    combat.target_motion = COMBAT_TARGET_PATROL;
    combat.patrol_facing = -1;
    return combat;
}

CombatBox combat_player_hurtbox(const Player *player)
{
    const double height = player->reduced_body || player->slide_steps ? 15.0 : 32.0;
    return (CombatBox){player->x - 8, player->y - height, player->x + 8, player->y};
}

CombatBox combat_target_hurtbox(const Combat *combat)
{
    const double x = combat->target_feet.x, y = combat->target_feet.y;
    return (CombatBox){x - 12, y - 40, x + 12, y};
}

CombatBox combat_player_hitbox(const Player *player, int facing)
{
    const double x = player->x, y = player->y;
    return (CombatBox){x + (facing < 0 ? -44 : 8), y - 30, x + (facing < 0 ? -8 : 44), y - 6};
}

CombatBox combat_target_hitbox(const Combat *combat)
{
    const double x = combat->target_feet.x, y = combat->target_feet.y;
    const int facing = combat->counter_facing;
    return (CombatBox){x + (facing < 0 ? -48 : 0), y - 32, x + (facing < 0 ? 0 : 48), y - 4};
}

static bool overlaps(CombatBox a, CombatBox b)
{
    return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
}

static void advance(CombatAction *action, const unsigned *duration, CombatResult *result)
{
    if (action->phase == COMBAT_IDLE || action->steps < duration[action->phase])
        return;
    if (action->phase == COMBAT_ACTIVE && !action->hit)
        *result = COMBAT_MISS;
    action->phase = action->phase == COMBAT_RECOVERY ? COMBAT_IDLE : action->phase + 1;
    action->steps = 0;
}

static CombatResult deal_damage(CombatAction *action, unsigned *hp)
{
    action->hit = true;
    return --*hp ? COMBAT_HIT : COMBAT_DEFEATED;
}

static void move_target(Combat *combat, const Player *player)
{
    enum { TRACK_LEFT = 160, TRACK_RIGHT = 240, DETECTION_X = 88, ATTACK_X = 32, RANGE_Y = 24 };
    if (combat->counter.phase != COMBAT_IDLE)
        return;

    const double dx = player->x - combat->target_feet.x;
    const bool within_height = fabs(player->y - combat->target_feet.y) <= RANGE_Y;
    if (within_height && fabs(dx) <= DETECTION_X) {
        combat->target_motion = COMBAT_TARGET_CHASE;
        if (dx != 0.0)
            combat->counter_facing = dx < 0.0 ? -1 : 1;
        if (fabs(dx) > ATTACK_X) {
            const float next = combat->target_feet.x + combat->counter_facing * 1.25f;
            combat->target_feet.x = fminf(TRACK_RIGHT, fmaxf(TRACK_LEFT, next));
        }
        if (fabs(player->x - combat->target_feet.x) <= ATTACK_X)
            combat->counter = (CombatAction){.phase = COMBAT_WINDUP};
        return;
    }

    combat->target_motion = COMBAT_TARGET_PATROL;
    const float next = combat->target_feet.x + combat->patrol_facing * 0.75f;
    combat->target_feet.x = fminf(TRACK_RIGHT, fmaxf(TRACK_LEFT, next));
    if (next <= TRACK_LEFT || next >= TRACK_RIGHT)
        combat->patrol_facing = -combat->patrol_facing;
    combat->counter_facing = combat->patrol_facing;
}

void combat_step(Combat *combat, const Player *player, bool attack_pressed)
{
    if (combat->invulnerability)
        --combat->invulnerability;
    if (!combat->player_hp)
        return;

    CombatAction *attack = &combat->attack, *counter = &combat->counter;
    advance(attack, player_timing, &combat->attack_result);
    advance(counter, target_timing, &combat->counter_result);
    const bool mobile = combat->target_motion != COMBAT_TARGET_FIXED;
    if (mobile && combat->target_hp)
        move_target(combat, player);
    if (!player->grounded || player->slide_steps || player->reduced_body) {
        *attack = (CombatAction){0};
    } else if (attack_pressed && attack->phase == COMBAT_IDLE) {
        *attack = (CombatAction){.phase = COMBAT_WINDUP};
        combat->attack_facing = player->facing;
    }
    if (attack->phase == COMBAT_ACTIVE && !attack->hit && combat->target_hp &&
        overlaps(combat_player_hitbox(player, combat->attack_facing), combat_target_hurtbox(combat))) {
        combat->attack_result = deal_damage(attack, &combat->target_hp);
        if (!mobile && combat->target_hp && counter->phase == COMBAT_IDLE) {
            *counter = (CombatAction){.phase = COMBAT_REACT};
            if (player->x != combat->target_feet.x)
                combat->counter_facing = player->x < combat->target_feet.x ? -1 : 1;
        }
    }
    if (attack->phase != COMBAT_IDLE)
        ++attack->steps;

    if (!combat->target_hp) {
        *counter = (CombatAction){0};
        return;
    }
    if (counter->phase == COMBAT_ACTIVE && !counter->hit && !combat->invulnerability &&
        overlaps(combat_target_hitbox(combat), combat_player_hurtbox(player))) {
        combat->counter_result = deal_damage(counter, &combat->player_hp);
        combat->invulnerability = COMBAT_INVULNERABILITY_STEPS;
        if (!combat->player_hp) {
            *attack = (CombatAction){0};
            *counter = (CombatAction){0};
        }
    }
    if (counter->phase != COMBAT_IDLE)
        ++counter->steps;
}
