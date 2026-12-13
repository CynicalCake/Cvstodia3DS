#include <assert.h>
#include <stdlib.h>
#include <string.h>

#include "m6.h"

static void steps(Combat *combat, const Player *player, unsigned count)
{
    for (unsigned i = 0; i < count; ++i)
        combat_step(combat, player, false);
}

static void test_patrol_and_chase(void)
{
    Combat combat = combat_spawn_mobile();
    Player player = {.x = 64, .y = 192, .grounded = true};
    steps(&combat, &player, 1);
    assert(combat.target_feet.x == 191.25 && combat.counter_facing == -1);
    steps(&combat, &player, 42);
    assert(combat.target_feet.x == 160 && combat.counter_facing == 1);
    steps(&combat, &player, 107);
    assert(combat.target_feet.x == 240 && combat.counter_facing == -1 && combat.target_feet.y == 192);
    assert(combat.target_motion == COMBAT_TARGET_PATROL && combat.counter.phase == COMBAT_IDLE);

    combat = combat_spawn_mobile();
    player.x = 104;
    player.y = 168;
    steps(&combat, &player, 1);
    assert(combat.target_feet.x == 190.75 && combat.target_motion == COMBAT_TARGET_CHASE);
    steps(&combat, &player, 26);
    assert(combat.target_feet.x == 160 && combat.counter.phase == COMBAT_IDLE);
    player.y = 216.01;
    steps(&combat, &player, 1);
    assert(combat.target_motion == COMBAT_TARGET_PATROL);
    player.x = 300;
    player.y = 192;
    combat.target_feet.x = 230;
    steps(&combat, &player, 12);
    assert(combat.target_feet.x == 240 && combat.counter_facing == 1 && combat.counter.phase == COMBAT_IDLE);

    combat = combat_spawn_mobile();
    player.x = 103.99;
    steps(&combat, &player, 1);
    assert(combat.target_motion == COMBAT_TARGET_PATROL);
    combat = combat_spawn_mobile();
    player.x = 159;
    steps(&combat, &player, 1);
    assert(combat.target_feet.x == 190.75 && combat.counter.phase == COMBAT_WINDUP);
}

static void test_attack(int facing)
{
    Combat combat = combat_spawn_mobile();
    Player player = {.x = 192 + facing * 32, .y = 192, .grounded = true, .facing = -facing};
    steps(&combat, &player, 1);
    assert(combat.counter.phase == COMBAT_WINDUP && combat.counter_facing == facing);
    assert(combat.target_feet.x == 192 && combat.counter.steps == 1);
    const CombatBox hitbox = combat_target_hitbox(&combat);
    assert(hitbox.left == 192 + (facing < 0 ? -48 : 0));
    assert(hitbox.right == 192 + (facing < 0 ? 0 : 48) && hitbox.bottom == 188);
    steps(&combat, &player, 23);
    assert(combat.counter.phase == COMBAT_WINDUP && combat.player_hp == COMBAT_PLAYER_HP);
    steps(&combat, &player, 1);
    assert(combat.counter.phase == COMBAT_ACTIVE && combat.player_hp == COMBAT_PLAYER_HP - 1);
    assert(combat.invulnerability == COMBAT_INVULNERABILITY_STEPS);
    steps(&combat, &player, 7);
    assert(combat.counter.phase == COMBAT_ACTIVE && combat.counter.steps == 8);
    assert(combat.player_hp == COMBAT_PLAYER_HP - 1);
    steps(&combat, &player, 16);
    assert(combat.counter.phase == COMBAT_RECOVERY && combat.counter.steps == 16);
    assert(combat.target_feet.x == 192 && combat.counter_facing == facing && !combat.invulnerability);
    steps(&combat, &player, 1);
    assert(combat.counter.phase == COMBAT_WINDUP && combat.counter.steps == 1);
}

static void test_dodge(double destination_x)
{
    Combat combat = combat_spawn_mobile();
    Player player = {.x = 224, .y = 192, .grounded = true};
    steps(&combat, &player, 1);
    player.x = destination_x;
    steps(&combat, &player, 24);
    assert(combat.counter.phase == COMBAT_ACTIVE && combat.counter_facing == 1 && combat.target_feet.x == 192);
    steps(&combat, &player, 8);
    assert(combat.counter_result == COMBAT_MISS && combat.player_hp == COMBAT_PLAYER_HP);
    steps(&combat, &player, 15);
    assert(combat.counter.phase == COMBAT_RECOVERY && combat.counter_facing == 1);
    steps(&combat, &player, 1);
    if (destination_x < 192)
        assert(combat.counter.phase == COMBAT_WINDUP && combat.counter_facing == -1);
    else
        assert(combat.counter.phase == COMBAT_IDLE && combat.target_motion == COMBAT_TARGET_PATROL);
}

static Combat test_defeat(void)
{
    Combat combat = combat_spawn_mobile();
    Player player = {.x = 145, .y = 192, .facing = 1, .grounded = true};
    combat_step(&combat, &player, true);
    steps(&combat, &player, 4);
    assert(combat.target_hp == 2 && combat.counter.phase == COMBAT_IDLE);
    assert(combat.target_feet.x == 185.75);

    player.x = 160;
    steps(&combat, &player, 15);
    assert(combat.counter.phase == COMBAT_WINDUP && combat.counter.steps == 15);
    combat_step(&combat, &player, true);
    steps(&combat, &player, 4);
    assert(combat.counter.phase == COMBAT_WINDUP && combat.counter.steps == 20 && combat.target_hp == 1);
    steps(&combat, &player, 15);
    assert(combat.player_hp == 4 && combat.counter.phase == COMBAT_RECOVERY);
    combat_step(&combat, &player, true);
    steps(&combat, &player, 4);
    assert(!combat.target_hp && combat.counter.phase == COMBAT_IDLE && combat.attack_result == COMBAT_DEFEATED);
    steps(&combat, &player, 60);
    assert(combat.target_feet.x == 185.75 && combat.target_feet.y == 192 && combat.player_hp == 4);
    const CombatBox hurtbox = combat_target_hurtbox(&combat);
    assert(hurtbox.left == 173.75 && hurtbox.right == 197.75 && hurtbox.bottom == 192);
    return combat;
}

static void test_player_defeat(void)
{
    Combat combat = combat_spawn_mobile();
    Player player = {.x = 192, .y = 192, .grounded = true};
    combat.counter_facing = 1;
    steps(&combat, &player, 1);
    assert(combat.counter.phase == COMBAT_WINDUP && combat.counter_facing == 1);
    steps(&combat, &player, 24 + (COMBAT_PLAYER_HP - 1) * (24 + 8 + 16));
    assert(!combat.player_hp && combat.counter_result == COMBAT_DEFEATED);
    assert(combat.attack.phase == COMBAT_IDLE && combat.counter.phase == COMBAT_IDLE);
}

static void walk_to_door(M6Run *run, const CvcoRoom *room, int direction)
{
    for (unsigned i = 0; i < 180 && m6_door_access(run) == M6_DOOR_OUT_OF_REACH; ++i)
        m6_step(run, room, (MovementInput){.axis = direction}, false);
    assert(run->player.grounded && run->player.y == m6_doors[run->room].floor);
    assert(m6_door_access(run) != M6_DOOR_OUT_OF_REACH);
}

static void assert_arrival(const M6Run *run, M6Room room, double x, double y, int facing)
{
    assert(run->room == room && run->player.x == x && run->player.y == y && run->player.facing == facing);
    assert(run->player.grounded && !run->player.vx && !run->player.vy);
    assert(!run->player.slide_steps && !run->player.cooldown_steps && !run->player.jump_steps);
    assert(!run->combat.invulnerability && run->combat.attack.phase == COMBAT_IDLE && run->animation.steps == 0);
    assert(m6_door_access(run) == M6_DOOR_OUT_OF_REACH);
}

static void test_rooms(const CvcoRoom *cloister, const CvcoRoom *vestibule, Combat defeat)
{
    M6Run run = m6_reset(cloister);
    assert_arrival(&run, M6_CLOISTER, 64, 192, 1);
    walk_to_door(&run, cloister, 1);
    assert(m6_door_access(&run) == M6_DOOR_LOCKED);
    run.player.grounded = false;
    assert(m6_door_access(&run) == M6_DOOR_OUT_OF_REACH);
    run.player.grounded = true;
    run.player.x = 368;
    run.player.y = 162;
    assert(m6_door_access(&run) == M6_DOOR_LOCKED);
    run.player.y += 0.01;
    assert(m6_door_access(&run) == M6_DOOR_OUT_OF_REACH);
    run.player.x = 392;
    run.player.y = 158;
    assert(m6_door_access(&run) == M6_DOOR_LOCKED);

    run.combat = defeat;
    for (unsigned i = 0; i < 4; ++i) {
        assert(m6_door_access(&run) == M6_DOOR_READY);
        run.combat.invulnerability = 12;
        run.combat.attack = (CombatAction){.phase = COMBAT_RECOVERY, .steps = 3};
        run.player.slide_steps = 2;
        m6_enter(&run, vestibule);
        assert_arrival(&run, M6_VESTIBULE, 72, 192, 1);
        assert(run.combat.player_hp == 4 && !run.combat.target_hp);
        walk_to_door(&run, vestibule, -1);
        if (i == 3)
            break;
        assert(m6_door_access(&run) == M6_DOOR_READY);
        m6_enter(&run, cloister);
        assert_arrival(&run, M6_CLOISTER, 352, 160, -1);
        assert(run.combat.player_hp == 4 && !run.combat.target_hp);
        assert(run.combat.target_feet.x == defeat.target_feet.x && run.combat.counter_facing == defeat.counter_facing);
        walk_to_door(&run, cloister, 1);
    }
    assert(run.room == M6_VESTIBULE);
    run = m6_reset(cloister);
    assert_arrival(&run, M6_CLOISTER, 64, 192, 1);
    assert(run.combat.player_hp == 5 && run.combat.target_hp == 3);
    assert(run.combat.target_feet.x == 192 && run.combat.counter_facing == -1);
    walk_to_door(&run, cloister, 1);
    assert(m6_door_access(&run) == M6_DOOR_LOCKED);
}

static CvcoRoom read_collision(const char *path)
{
    CvcoRoom room = {0};
    FILE *file = fopen(path, "rb");
    assert(file && cvco_read(file, &room) == CVCO_OK);
    assert(fclose(file) == 0);
    return room;
}

static const char *phase_name(CombatPhase phase)
{
    static const char *const names[] = {"idle", "react", "windup", "active", "recovery"};
    return names[phase];
}

/* Fixture events describe grounded teleports and per-step button edges. */
static void replay(const CvcoRoom rooms[2])
{
    M6Run run = m6_reset(&rooms[M6_CLOISTER]);
    Player *player = &run.player;
    Combat *combat = &run.combat;
    int room, grounded;
    assert(scanf("%d %lf %lf %d %d %u %f %f %d %u", &room, &player->x, &player->y, &player->facing,
                 &grounded, &combat->player_hp, &combat->target_feet.x, &combat->target_feet.y,
                 &combat->counter_facing, &combat->target_hp) == 10);
    assert(room == M6_CLOISTER || room == M6_VESTIBULE);
    run.room = room;
    player->grounded = grounded != 0;
    bool locked = false;
    int move, up, attack, reset;
    double x, y;
    while (scanf("%d %lf %lf %d %d %d", &move, &x, &y, &up, &attack, &reset) == 6) {
        if (move) {
            player->x = x;
            player->y = y;
            player->vx = player->vy = 0;
            player->grounded = true;
        }
        if (reset) {
            run = m6_reset(&rooms[M6_CLOISTER]);
            locked = false;
        } else {
            const M6DoorAccess door = up ? m6_door_access(&run) : M6_DOOR_OUT_OF_REACH;
            if (door == M6_DOOR_READY) {
                m6_enter(&run, &rooms[m6_other_room(run.room)]);
                locked = false;
            } else {
                locked |= door == M6_DOOR_LOCKED;
                m6_step(&run, &rooms[run.room], (MovementInput){0}, attack != 0);
            }
        }
        const char *state = phase_name(combat->counter.phase);
        if (!combat->target_hp)
            state = "defeated";
        else if (combat->counter.phase == COMBAT_IDLE)
            state = combat->target_motion == COMBAT_TARGET_CHASE ? "chase" : "patrol";
        printf("%d %.6f %.6f %d %u %s %u %.2f %.2f %d %u %s %d\n",
               run.room, player->x, player->y, player->facing, combat->player_hp,
               phase_name(combat->attack.phase), combat->invulnerability,
               combat->target_feet.x, combat->target_feet.y, combat->counter_facing, combat->target_hp, state, locked);
    }
    assert(feof(stdin));
}

int main(int argc, char **argv)
{
    if (argc != 3 && (argc != 4 || strcmp(argv[3], "--replay") != 0)) {
        fprintf(stderr, "Usage: %s room-a/room.cvco room-b/room.cvco [--replay]\n", argv[0]);
        return EXIT_FAILURE;
    }
    CvcoRoom rooms[] = {read_collision(argv[1]), read_collision(argv[2])};
    if (argc == 4) {
        replay(rooms);
    } else {
        test_patrol_and_chase();
        test_attack(-1);
        test_attack(1);
        test_dodge(160);
        test_dodge(285);
        test_player_defeat();
        test_rooms(&rooms[M6_CLOISTER], &rooms[M6_VESTIBULE], test_defeat());
        puts("M6: patrol, chase, timed combat, doors, repeat crossings and reset OK");
    }
    cvco_free(&rooms[M6_VESTIBULE]);
    cvco_free(&rooms[M6_CLOISTER]);
    return EXIT_SUCCESS;
}
