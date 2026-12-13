#include "m6.h"

#include <math.h>

const M6Door m6_doors[2] = {
    [M6_CLOISTER] = {368, 392, 160},
    [M6_VESTIBULE] = {32, 56, 192}
};

M6Run m6_reset(const CvcoRoom *cloister)
{
    M6Run run = {.room = M6_CLOISTER, .player = movement_spawn(cloister, MOVEMENT_PC), .combat = combat_spawn_mobile()};
    run.animation.pose = player_pose(&run.player);
    return run;
}

void m6_step(M6Run *run, const CvcoRoom *collision, MovementInput input, bool attack_pressed)
{
    const bool start_attack = attack_pressed && run->player.grounded && !run->player.slide_steps &&
                              !input.jump && !input.slide;
    if (run->combat.player_hp)
        movement_step(collision, &run->player, input);
    combat_step(&run->combat, &run->player, start_attack);
    player_animation_step(&run->animation, &run->player);
}

M6DoorAccess m6_door_access(const M6Run *run)
{
    const M6Door door = m6_doors[run->room];
    const Player *player = &run->player;
    if (!run->combat.player_hp || !player->grounded || player->x < door.left || player->x > door.right ||
        fabs(player->y - door.floor) > 2.0)
        return M6_DOOR_OUT_OF_REACH;
    return run->room == M6_CLOISTER && run->combat.target_hp ? M6_DOOR_LOCKED : M6_DOOR_READY;
}

M6Room m6_other_room(M6Room room)
{
    return room == M6_CLOISTER ? M6_VESTIBULE : M6_CLOISTER;
}

void m6_enter(M6Run *run, const CvcoRoom *destination)
{
    run->room = m6_other_room(run->room);
    CvcoRoom entry = *destination;
    const unsigned hp = run->combat.player_hp;
    Combat combat = {
        .player_hp = hp, .target_feet = run->combat.target_feet, .counter_facing = run->combat.counter_facing,
        .attack_facing = run->room == M6_CLOISTER ? -1 : 1
    };
    if (run->room == M6_CLOISTER) {
        entry.spawn_x = 352;
        entry.spawn_y = 160;
    }
    run->player = movement_spawn(&entry, MOVEMENT_PC);
    run->player.facing = combat.attack_facing;
    run->animation = (PlayerAnimation){.pose = player_pose(&run->player)};
    run->combat = combat;
}
