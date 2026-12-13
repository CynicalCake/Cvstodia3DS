#include "m8.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

static void notice(M8Run *run, M8Notice message)
{
    run->notice = message;
    run->notice_steps = 2 * MOVEMENT_HZ;
}

bool m8_init(M8Run *run, const Zone *zone)
{
    *run = (M8Run){.zone = zone};
    run->enemy_hp = calloc(zone->enemy_count, sizeof(*run->enemy_hp));
    run->collected = calloc(zone->item_count, sizeof(*run->collected));
    if ((zone->enemy_count && !run->enemy_hp) || (zone->item_count && !run->collected)) {
        m8_free(run);
        return false;
    }
    return true;
}

void m8_free(M8Run *run)
{
    free(run->enemy_hp);
    free(run->collected);
    *run = (M8Run){0};
}

static void enter(M8Run *run, size_t room, Player player)
{
    Combat combat = {.player_hp = run->combat.player_hp, .invulnerability = run->combat.invulnerability,
                     .attack_facing = player.facing};
    run->room = room;
    run->enemy = ZONE_NONE;
    for (size_t i = 0; i < run->zone->enemy_count; ++i) {
        const ZoneEnemy enemy = run->zone->enemies[i];
        if (enemy.room == room) {
            run->enemy = i;
            combat.target_hp = run->enemy_hp[i];
            combat.target_feet = enemy.feet;
            combat.counter_facing = enemy.facing;
            break;
        }
    }
    run->combat = combat;
    run->player = player;
    run->animation = (PlayerAnimation){.pose = player_pose(&player)};
    run->player_down_steps = run->enemy_pose_steps = 0;
    run->enemy_pose = combat.target_hp ? CVAN_TARGET_IDLE : CVAN_TARGET_DOWN;
    run->victory |= room == run->zone->finish;
    run->notice = M8_NO_NOTICE;
    run->notice_steps = 0;
}

void m8_reset(M8Run *run, const CvcoRoom *collision)
{
    if (run->zone->item_count)
        memset(run->collected, 0, run->zone->item_count * sizeof(*run->collected));
    for (size_t i = 0; i < run->zone->enemy_count; ++i)
        run->enemy_hp[i] = COMBAT_TARGET_HP;
    memset(run->inventory, 0, sizeof(run->inventory));
    run->victory = false;
    run->screen = M8_PLAY;
    run->option = M8_CONTINUE;
    run->item = ZONE_TONIC;
    run->combat = (Combat){.player_hp = COMBAT_PLAYER_HP};
    enter(run, run->zone->start, movement_spawn(collision, MOVEMENT_PC));
}

const ZoneDoor *m8_near_door(const M8Run *run)
{
    const Player *player = &run->player;
    if (!run->combat.player_hp || !player->grounded)
        return NULL;
    for (size_t i = 0; i < run->zone->door_count; ++i) {
        const ZoneDoor *door = &run->zone->doors[i];
        if (door->room == run->room && player->x >= door->left && player->x <= door->right &&
            fabs(player->y - door->floor) <= ZONE_DOOR_TOLERANCE)
            return door;
    }
    return NULL;
}

bool m8_door_locked(const M8Run *run, const ZoneDoor *door)
{
    return door->key && !run->inventory[ZONE_KEY];
}

bool m8_cross(M8Run *run, M8LoadRoom load, void *context)
{
    if (run->screen != M8_PLAY)
        return false;
    const ZoneDoor *door = m8_near_door(run);
    if (!door)
        return false;
    if (m8_door_locked(run, door)) {
        notice(run, M8_KEY_REQUIRED);
        return false;
    }
    const ZoneEntry entry = run->zone->entries[door->destination];
    if (!load(context, entry.room))
        return false;
    const Player player = {.x = entry.feet.x, .y = entry.feet.y, .grounded = true,
                           .facing = entry.facing, .mode = MOVEMENT_PC};
    enter(run, entry.room, player);
    return true;
}

bool m8_item_visible(const M8Run *run, size_t index)
{
    const ZoneItem item = run->zone->items[index];
    return item.room == run->room && !run->collected[index] && (!item.after_clear || !run->combat.target_hp);
}

static void use_tonic(M8Run *run)
{
    const unsigned hp = run->combat.player_hp;
    if (!hp) {
        notice(run, M8_DOWN);
    } else if (!run->inventory[ZONE_TONIC]) {
        notice(run, M8_NO_TONIC);
    } else if (hp == COMBAT_PLAYER_HP) {
        notice(run, M8_FULL_HP);
    } else {
        run->combat.player_hp = hp + 2 > COMBAT_PLAYER_HP ? COMBAT_PLAYER_HP : hp + 2;
        --run->inventory[ZONE_TONIC];
        notice(run, M8_TONIC_USED);
    }
}

M8Command m8_menu(M8Run *run, M8Buttons pressed)
{
    if (pressed.start) {
        run->screen = run->screen == M8_PLAY ? M8_PAUSE : M8_PLAY;
        run->option = M8_CONTINUE;
        return M8_NO_COMMAND;
    }
    if (run->screen == M8_PLAY) {
        if (pressed.diagnostic)
            run->diagnostic = !run->diagnostic;
        return M8_NO_COMMAND;
    }
    if (pressed.back) {
        run->screen = run->screen == M8_INVENTORY ? M8_PAUSE : M8_PLAY;
        return M8_NO_COMMAND;
    }
    if (run->screen == M8_INVENTORY) {
        if (pressed.up || pressed.down)
            run->item = run->item == ZONE_TONIC ? ZONE_KEY : ZONE_TONIC;
        else if (pressed.choose && run->item == ZONE_TONIC)
            use_tonic(run);
        return M8_NO_COMMAND;
    }
    if (pressed.up || pressed.down) {
        run->option = (run->option + (pressed.up ? M8_PAUSE_OPTIONS - 1 : 1)) % M8_PAUSE_OPTIONS;
        return M8_NO_COMMAND;
    }
    if (!pressed.choose)
        return M8_NO_COMMAND;
    switch (run->option) {
    case M8_CONTINUE:
        run->screen = M8_PLAY;
        break;
    case M8_OPEN_INVENTORY:
        run->screen = M8_INVENTORY;
        run->item = ZONE_TONIC;
        run->notice = M8_NO_NOTICE;
        break;
    case M8_RESTART:
        return M8_RESET_SESSION;
    case M8_EXIT:
        return M8_LEAVE_GAME;
    default:
        break;
    }
    return M8_NO_COMMAND;
}

void m8_step(M8Run *run, const CvcoRoom *collision, MovementInput input, bool attack_pressed)
{
    if (run->screen != M8_PLAY)
        return;
    if (run->notice_steps && !--run->notice_steps)
        run->notice = M8_NO_NOTICE;
    if (!run->combat.player_hp) {
        ++run->player_down_steps;
        return;
    }
    const bool start_attack = attack_pressed && run->player.grounded && !run->player.slide_steps &&
                              !input.jump && !input.slide;
    movement_step(collision, &run->player, input);
    combat_step(&run->combat, &run->player, start_attack);
    player_animation_step(&run->animation, &run->player);
    if (run->enemy != ZONE_NONE) {
        run->enemy_hp[run->enemy] = run->combat.target_hp;
        static const CvanPose poses[] = {CVAN_TARGET_IDLE, CVAN_TARGET_HIT, CVAN_TARGET_WINDUP,
                                        CVAN_TARGET_ACTIVE, CVAN_TARGET_RECOVERY};
        const CvanPose pose = run->combat.target_hp ? poses[run->combat.counter.phase] : CVAN_TARGET_DOWN;
        run->enemy_pose_steps = pose == run->enemy_pose ? run->enemy_pose_steps + 1 : 0;
        run->enemy_pose = pose;
    }
    if (!run->combat.player_hp) {
        notice(run, M8_DOWN);
        return;
    }
    const CombatBox body = combat_player_hurtbox(&run->player);
    for (size_t i = 0; i < run->zone->item_count; ++i) {
        const CvlyPoint feet = run->zone->items[i].feet;
        if (m8_item_visible(run, i) && body.left < feet.x + 6 && body.right > feet.x - 6 &&
            body.top < feet.y && body.bottom > feet.y - 16) {
            const ZoneItemType type = run->zone->items[i].type;
            run->collected[i] = true;
            ++run->inventory[type];
            notice(run, type == ZONE_TONIC ? M8_GOT_TONIC : M8_GOT_KEY);
        }
    }
}

PlayerAnimation m8_player_animation(const M8Run *run)
{
    static const CvanPose poses[] = {[COMBAT_WINDUP] = CVAN_WINDUP, [COMBAT_ACTIVE] = CVAN_ACTIVE,
                                    [COMBAT_RECOVERY] = CVAN_RECOVERY};
    if (!run->combat.player_hp)
        return (PlayerAnimation){CVAN_DOWN, run->player_down_steps};
    if (run->combat.attack.phase != COMBAT_IDLE)
        return (PlayerAnimation){poses[run->combat.attack.phase], run->combat.attack.steps - 1};
    return run->animation;
}

PlayerAnimation m8_enemy_animation(const M8Run *run)
{
    return (PlayerAnimation){run->enemy_pose, run->enemy_pose_steps};
}
