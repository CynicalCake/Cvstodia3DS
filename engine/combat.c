#include "combat.h"

/* M4 target_manifest.json (research d596b1c), in reference pixels and 60 Hz steps. */
const CvlyPoint combat_target_position = {192, 192};
static const unsigned player_timing[] = {[COMBAT_WINDUP] = 4, [COMBAT_ACTIVE] = 6, [COMBAT_RECOVERY] = 10};
static const unsigned target_timing[] = {
    [COMBAT_REACT] = 6, [COMBAT_WINDUP] = 24, [COMBAT_ACTIVE] = 8, [COMBAT_RECOVERY] = 16
};

Combat combat_spawn(void)
{
    return (Combat){
        .player_hp = COMBAT_PLAYER_HP, .target_hp = COMBAT_TARGET_HP, .attack_facing = 1, .counter_facing = -1
    };
}

CombatBox combat_player_hurtbox(const Player *player)
{
    const double height = player->reduced_body || player->slide_steps ? 15.0 : 32.0;
    return (CombatBox){player->x - 8, player->y - height, player->x + 8, player->y};
}

CombatBox combat_target_hurtbox(void)
{
    const double x = combat_target_position.x, y = combat_target_position.y;
    return (CombatBox){x - 12, y - 40, x + 12, y};
}

CombatBox combat_player_hitbox(const Player *player, int facing)
{
    const double x = player->x, y = player->y;
    return (CombatBox){x + (facing < 0 ? -44 : 8), y - 30, x + (facing < 0 ? -8 : 44), y - 6};
}

CombatBox combat_target_hitbox(int facing)
{
    const double x = combat_target_position.x, y = combat_target_position.y;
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

void combat_step(Combat *combat, const Player *player, bool attack_pressed)
{
    if (combat->invulnerability)
        --combat->invulnerability;
    if (!combat->player_hp)
        return;

    CombatAction *attack = &combat->attack, *counter = &combat->counter;
    advance(attack, player_timing, &combat->attack_result);
    advance(counter, target_timing, &combat->counter_result);
    if (!player->grounded || player->slide_steps || player->reduced_body) {
        *attack = (CombatAction){0};
    } else if (attack_pressed && attack->phase == COMBAT_IDLE) {
        *attack = (CombatAction){.phase = COMBAT_WINDUP};
        combat->attack_facing = player->facing;
    }
    if (attack->phase == COMBAT_ACTIVE && !attack->hit && combat->target_hp &&
        overlaps(combat_player_hitbox(player, combat->attack_facing), combat_target_hurtbox())) {
        combat->attack_result = deal_damage(attack, &combat->target_hp);
        if (combat->target_hp && counter->phase == COMBAT_IDLE) {
            *counter = (CombatAction){.phase = COMBAT_REACT};
            if (player->x != combat_target_position.x)
                combat->counter_facing = player->x < combat_target_position.x ? -1 : 1;
        }
    }
    if (attack->phase != COMBAT_IDLE)
        ++attack->steps;

    if (!combat->target_hp) {
        *counter = (CombatAction){0};
        return;
    }
    if (counter->phase == COMBAT_ACTIVE && !counter->hit && !combat->invulnerability &&
        overlaps(combat_target_hitbox(combat->counter_facing), combat_player_hurtbox(player))) {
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
