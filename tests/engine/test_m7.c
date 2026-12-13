#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "cvsm.h"
#include "encounter.h"
#include "player_animation.h"

static FILE *asset(const char *dir, const char *name)
{
    char path[1024];
    const int length = snprintf(path, sizeof(path), "%s/%s", dir, name);
    assert(length >= 0 && (size_t)length < sizeof(path));
    FILE *file = fopen(path, "rb");
    assert(file);
    return file;
}

static void test_route(const CvcoRoom *room, const CvlyRoom *visual, const CvanAtlas *atlas, CvsmDescriptor sprite)
{
    Player player = movement_spawn(room, MOVEMENT_PC);
    assert(player.grounded && player.x == 576 && player.y == 896);
    assert(visual->page_count == 5 && visual->piece_count == 861);
    const CvanClip run = atlas->clips[CVAN_RUN];
    assert(run.loop && run.count == 14 && run.duration_us == 560000);
    assert(!cvan_frame(atlas, CVAN_IDLE, 0) && sprite.pixels_per_unit == 32);

    for (unsigned i = 0; i < run.count; ++i) {
        const CvanFrame *frame = cvan_frame(atlas, CVAN_RUN, i * 40000);
        assert(frame == &atlas->frames[run.first + i]);
        player.facing = 1;
        const double right = player_sprite_left(&player, frame->offset_x, frame->width);
        player.facing = -1;
        const double left = player_sprite_left(&player, frame->offset_x, frame->width);
        assert(fabs(left + right + frame->width - 2 * player.x) < 1e-7);
    }
    assert(cvan_frame(atlas, CVAN_RUN, 560000) == &atlas->frames[run.first]);
    const CvsmPoint reserve = cvsm_draw_origin(&sprite, 0, 0);
    const double left = player_sprite_left(&player, reserve.x, sprite.crop_width);
    player.facing = 1;
    const double right = player_sprite_left(&player, reserve.x, sprite.crop_width);
    assert(fabs(left + right + sprite.crop_width - 2 * player.x) < 1e-7);
    assert(fabs(reserve.y + sprite.pivot_y - sprite.crop_y) < 1e-4);

    const MovementInput east = {.axis = 1};
    for (unsigned i = 0; i < 120 && player.x < 850; ++i)
        movement_step(room, &player, east);
    assert(player.x >= 850 && player.y > 896 && player.y < 1280 && player.grounded);
    movement_step(room, &player, (MovementInput){.axis = 1, .jump = true, .hold_jump = true});
    assert(!player.grounded && player_pose(&player) == CVAN_JUMP);
    for (unsigned i = 0; i < 360 && player.x < 1540; ++i)
        movement_step(room, &player, east);
    assert(player.x >= 1540 && player.y == 1280 && player.grounded);
    CvlyPoint camera = movement_camera(visual, &player);
    assert(camera.x == visual->max.x && camera.y == visual->max.y);
    player = movement_spawn(room, MOVEMENT_PC);
    for (unsigned i = 0; i < 260; ++i)
        movement_step(room, &player, (MovementInput){.axis = -1});
    assert(player.x == 72 && player.grounded && player.facing == -1);
    camera = movement_camera(visual, &player);
    assert(camera.x == visual->min.x);
}

static void test_attack(const CvanAtlas *atlas, CvlyPoint feet, int facing, bool has_attack_frames)
{
    Player player = {.x = feet.x - 32 * facing, .y = feet.y, .grounded = true, .facing = facing};
    Combat combat = combat_spawn_at(feet);
    combat_step(&combat, &player, true);
    assert(combat.attack.phase == COMBAT_WINDUP && combat.attack_facing == facing);
    assert((cvan_frame(atlas, CVAN_WINDUP, 0) != NULL) == has_attack_frames);
    player.facing = -facing;
    for (unsigned i = 0; i < 4; ++i)
        combat_step(&combat, &player, false);
    assert(combat.attack.phase == COMBAT_ACTIVE && combat.attack_facing == facing);
    assert((cvan_frame(atlas, CVAN_ACTIVE, 0) != NULL) == has_attack_frames);
    assert(combat.attack_result == COMBAT_HIT);
    assert(combat.target_hp == 2 && combat.counter_facing == -facing);
    const CombatBox target = combat_target_hurtbox(&combat);
    assert(target.left == feet.x - 12 && target.right == feet.x + 12 && target.bottom == feet.y);
    for (unsigned i = 0; i < 6; ++i)
        combat_step(&combat, &player, false);
    assert(combat.attack.phase == COMBAT_RECOVERY);
    assert((cvan_frame(atlas, CVAN_RECOVERY, 0) != NULL) == has_attack_frames);
    assert(combat.target_hp == 2);
    combat = combat_spawn_at(feet);
    assert(combat.target_hp == 3 && combat.player_hp == 5 && combat.attack.phase == COMBAT_IDLE);
}

static void test_invalid_encounters(const CvcoRoom *room)
{
    const char *const examples[] = {"1600", "1600 1280 extra", "nan 1280", "1600 1260"};
    for (size_t i = 0; i < sizeof(examples) / sizeof(*examples); ++i) {
        FILE *file = tmpfile();
        assert(file && fputs(examples[i], file) >= 0);
        rewind(file);
        CvlyPoint feet = {1, 2};
        assert(!encounter_read(file, room, &feet) && feet.x == 1 && feet.y == 2);
        assert(fclose(file) == 0);
    }
}

int main(int argc, char **argv)
{
    assert(argc == 2 || (argc == 3 &&
        (strcmp(argv[2], "--combat") == 0 || strcmp(argv[2], "--combat-fallback") == 0)));
    CvcoRoom room = {0};
    CvlyRoom visual = {0};
    CvanAtlas player = {0};
    CvsmDescriptor sprite;
    FILE *file = asset(argv[1], "room.cvco");
    assert(cvco_read(file, &room) == CVCO_OK && fclose(file) == 0);
    file = asset(argv[1], "room.cvly");
    assert(cvly_read(file, &visual) == CVLY_OK && fclose(file) == 0);
    file = asset(argv[1], "player.cvan");
    assert(cvan_read(file, &player) && fclose(file) == 0);
    file = asset(argv[1], "sprite.cvsm");
    uint8_t bytes[CVSM_SIZE + 1];
    const size_t size = fread(bytes, 1, sizeof(bytes), file);
    assert(fclose(file) == 0 && cvsm_decode(bytes, size, &sprite));
    test_route(&room, &visual, &player, sprite);
    test_invalid_encounters(&room);
    if (argc == 3) {
        CvanAtlas enemy = {0};
        CvlyPoint feet;
        file = asset(argv[1], "encounter.txt");
        assert(encounter_read(file, &room, &feet) && fclose(file) == 0);
        assert(feet.x == 1580 && feet.y == 1280);
        file = asset(argv[1], "enemy.cvan");
        assert(cvan_read(file, &enemy) && fclose(file) == 0);
        for (CvanPose pose = CVAN_TARGET_IDLE; pose < CVAN_CLIP_COUNT; ++pose) {
            assert(cvan_frame(&enemy, pose, 0));
            assert(!cvan_frame(&player, pose, 0));
        }
        assert(!cvan_frame(&enemy, CVAN_RUN, 0));
        const bool has_attack_frames = strcmp(argv[2], "--combat") == 0;
        test_attack(&player, feet, 1, has_attack_frames);
        test_attack(&player, feet, -1, has_attack_frames);
        cvan_free(&enemy);
    } else {
        assert(!cvan_frame(&player, CVAN_WINDUP, 0));
    }
    cvan_free(&player);
    cvly_free(&visual);
    cvco_free(&room);
    puts("M7 OK: local room, movement, pivots and atlas coverage");
    return EXIT_SUCCESS;
}
