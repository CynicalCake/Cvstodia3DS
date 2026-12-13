#include <assert.h>
#include <stdio.h>

#include "combat.h"
#include "cvan.h"

static void steps(Combat *combat, const Player *player, unsigned count)
{
    for (unsigned i = 0; i < count; ++i)
        combat_step(combat, player, false);
}

static Player near_target(const CvcoRoom *room, int facing, double distance)
{
    CvcoRoom spawn = *room;
    spawn.spawn_x = combat_target_position.x - facing * distance;
    spawn.spawn_y = combat_target_position.y;
    Player player = movement_spawn(&spawn, MOVEMENT_PC);
    assert(player.grounded && player.y == combat_target_position.y);
    player.facing = facing;
    return player;
}

static void test_attack(const CvcoRoom *room, int facing)
{
    Player player = near_target(room, facing, 36);
    Combat combat = combat_spawn();
    combat_step(&combat, &player, true);
    assert(combat.attack.phase == COMBAT_WINDUP && combat.attack.steps == 1);
    player.facing = -facing;
    steps(&combat, &player, 3);
    assert(combat.attack.phase == COMBAT_WINDUP && combat.target_hp == COMBAT_TARGET_HP);
    combat_step(&combat, &player, false);
    assert(combat.attack.phase == COMBAT_ACTIVE && combat.attack_facing == facing);
    assert(combat.attack_result == COMBAT_HIT && combat.target_hp == COMBAT_TARGET_HP - 1);
    assert(combat.counter.phase == COMBAT_REACT && combat.counter_facing == -facing);
    steps(&combat, &player, 5);
    assert(combat.attack.phase == COMBAT_ACTIVE && combat.target_hp == COMBAT_TARGET_HP - 1);
    combat_step(&combat, &player, true);
    assert(combat.attack.phase == COMBAT_RECOVERY && combat.attack.steps == 1);
    assert(combat.counter.phase == COMBAT_WINDUP);
    steps(&combat, &player, 10);
    assert(combat.attack.phase == COMBAT_IDLE && combat.attack_result == COMBAT_HIT);
    steps(&combat, &player, 13);
    assert(combat.player_hp == COMBAT_PLAYER_HP && combat.counter.phase == COMBAT_WINDUP);
    steps(&combat, &player, 1);
    assert(combat.counter.phase == COMBAT_ACTIVE && combat.counter_result == COMBAT_HIT);
    assert(combat.invulnerability == COMBAT_INVULNERABILITY_STEPS);
    steps(&combat, &player, 7);
    assert(combat.counter.phase == COMBAT_ACTIVE && combat.player_hp == COMBAT_PLAYER_HP - 1);
    steps(&combat, &player, 1);
    assert(combat.counter.phase == COMBAT_RECOVERY);
    steps(&combat, &player, 16);
    assert(combat.counter.phase == COMBAT_IDLE);
}

static void test_miss(const Player *player)
{
    Combat combat = combat_spawn();
    combat_step(&combat, player, true);
    steps(&combat, player, 9);
    assert(combat.attack_result == COMBAT_NONE);
    steps(&combat, player, 1);
    assert(combat.attack_result == COMBAT_MISS && combat.target_hp == COMBAT_TARGET_HP);
    assert(combat.player_hp == COMBAT_PLAYER_HP && combat.counter.phase == COMBAT_IDLE);
}

static void test_miss_and_cancel(const CvcoRoom *room)
{
    Player player = movement_spawn(room, MOVEMENT_PC);
    test_miss(&player);
    player = near_target(room, 1, 68);
    test_miss(&player);
    player = near_target(room, -1, 68);
    test_miss(&player);
    player = near_target(room, 1, 56); /* Edges touch without overlapping. */
    test_miss(&player);

    player = near_target(room, 1, 36);
    Combat combat = combat_spawn();
    movement_step(room, &player, (MovementInput){.jump = true});
    assert(!player.grounded);
    combat_step(&combat, &player, true);
    assert(combat.attack.phase == COMBAT_IDLE);
    steps(&combat, &player, 30);
    assert(combat.target_hp == COMBAT_TARGET_HP && combat.attack_result == COMBAT_NONE);

    player = near_target(room, 1, 36);
    combat_step(&combat, &player, true);
    movement_step(room, &player, (MovementInput){.slide = true});
    assert(player.slide_steps);
    combat_step(&combat, &player, true);
    assert(combat.attack.phase == COMBAT_IDLE && combat.target_hp == COMBAT_TARGET_HP);
}

static void test_counter_and_reset(const CvcoRoom *room)
{
    Player player = near_target(room, -1, 36);
    Combat combat = combat_spawn();
    combat_step(&combat, &player, true);
    steps(&combat, &player, 35);
    assert(combat.counter.phase == COMBAT_ACTIVE && combat.invulnerability > 0 && combat.counter_facing == 1);
    combat = combat_spawn();
    player = movement_spawn(room, MOVEMENT_PC);
    assert(player.x == 64 && player.y == 192 && player.facing == 1 && player.grounded);
    assert(combat.player_hp == COMBAT_PLAYER_HP && combat.target_hp == COMBAT_TARGET_HP);
    assert(!combat.attack.phase && !combat.counter.phase && !combat.attack_result && !combat.counter_result);
    assert(!combat.invulnerability && combat.counter_facing == -1);

    player = near_target(room, 1, 36);
    combat_step(&combat, &player, true);
    steps(&combat, &player, 24);
    assert(combat.counter.phase == COMBAT_WINDUP);
    player = near_target(room, 1, 68);
    steps(&combat, &player, 34);
    assert(combat.counter_result == COMBAT_MISS && combat.player_hp == COMBAT_PLAYER_HP);
    assert(combat.counter.phase == COMBAT_IDLE && combat.target_hp == COMBAT_TARGET_HP - 1);
}

static void test_defeat_target(const CvcoRoom *room)
{
    const Player player = near_target(room, 1, 36);
    Combat combat = combat_spawn();
    combat_step(&combat, &player, true);
    steps(&combat, &player, 59);
    assert(combat.target_hp == 2 && combat.player_hp == 4 && combat.counter.phase == COMBAT_IDLE);
    combat_step(&combat, &player, true);
    steps(&combat, &player, 19);
    assert(combat.target_hp == 1 && combat.counter.phase == COMBAT_WINDUP);
    combat_step(&combat, &player, true);
    steps(&combat, &player, 4);
    assert(!combat.target_hp && combat.attack_result == COMBAT_DEFEATED && combat.counter.phase == COMBAT_IDLE);
    steps(&combat, &player, 15);
    combat_step(&combat, &player, true);
    steps(&combat, &player, 24);
    assert(!combat.target_hp);
    assert(combat.player_hp == 4);
}

int main(int argc, char **argv)
{
    if (argc != 4) {
        fprintf(stderr, "Uso: %s room.cvco room.cvly player.cvan\n", argv[0]);
        return 2;
    }
    CvcoRoom room = {0};
    FILE *file = fopen(argv[1], "rb");
    assert(file && cvco_read(file, &room) == CVCO_OK);
    fclose(file);
    CvlyRoom visual = {0};
    file = fopen(argv[2], "rb");
    assert(file && cvly_read(file, &visual) == CVLY_OK);
    fclose(file);
    assert(visual.page_count == 1 && visual.piece_count == 4);
    CvanAtlas poses = {0};
    file = fopen(argv[3], "rb");
    assert(file && cvan_read(file, &poses));
    fclose(file);
    for (int i = 0; i < CVAN_CLIP_COUNT; ++i)
        assert(cvan_frame(&poses, (CvanPose)i, 0));

    test_attack(&room, 1);
    test_attack(&room, -1);
    test_miss_and_cancel(&room);
    test_counter_and_reset(&room);
    test_defeat_target(&room);
    cvan_free(&poses);
    cvly_free(&visual);
    cvco_free(&room);
    puts("M4 OK: fases, alcance, impacto unico, aviso, vida y reinicio");
}
