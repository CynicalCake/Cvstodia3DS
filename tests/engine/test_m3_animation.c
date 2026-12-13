#include "player_animation.h"

#include <assert.h>
#include <math.h>
#include <stdlib.h>

static void test_frames(const CvanAtlas *atlas)
{
    static const uint64_t ends[CVAN_CLIP_COUNT][3] = {
        {140000, 360000, 540000}, {55000, 100000, 180000}, {65000, 145000, 245000},
        {60000, 145000, 260000}, {40000, 95000, 170000},
    };
    assert(atlas->count == 15);
    for (int pose = 0; pose < CVAN_CLIP_COUNT; ++pose) {
        const CvanClip clip = atlas->clips[pose];
        const bool loop = pose == CVAN_IDLE || pose == CVAN_RUN || pose == CVAN_FALL;
        assert(clip.count == 3 && clip.duration_us == ends[pose][2] && clip.loop == loop);
        const CvanFrame *first = &atlas->frames[clip.first];
        assert(cvan_frame(atlas, pose, 0) == first);
        for (unsigned i = 0; i < clip.count; ++i) {
            assert(cvan_frame(atlas, pose, ends[pose][i] - 1) == first + i);
            if (i + 1 < clip.count)
                assert(cvan_frame(atlas, pose, ends[pose][i]) == first + i + 1);
        }
        assert(cvan_frame(atlas, pose, clip.duration_us) == (loop ? first : first + 2));
        assert(cvan_frame(atlas, pose, clip.duration_us * 9) == (loop ? first : first + 2));
    }
}

static void step(const CvcoRoom *room, Player *player, PlayerAnimation *animation, MovementInput input)
{
    movement_step(room, player, input);
    player_animation_step(animation, player);
}

static void test_pose_changes(const CvanAtlas *atlas)
{
    CvcoShape floor = {CVCO_SOLID, -1024, 0, 1024, 32};
    const CvcoRoom room = {.count = 1, .shapes = &floor};
    Player player = movement_spawn(&room, MOVEMENT_FIXTURE);
    PlayerAnimation animation = {.pose = player_pose(&player)};
    for (unsigned i = 0; i < 9; ++i)
        step(&room, &player, &animation, (MovementInput){0});
    assert(animation.pose == CVAN_IDLE && animation.steps == 9);
    assert(player_animation_frame(atlas, animation) == &atlas->frames[atlas->clips[CVAN_IDLE].first + 1]);

    step(&room, &player, &animation, (MovementInput){.axis = 1});
    assert(animation.pose == CVAN_RUN && animation.steps == 0);
    step(&room, &player, &animation, (MovementInput){.axis = 1});
    step(&room, &player, &animation, (MovementInput){.axis = -1});
    assert(animation.pose == CVAN_RUN && animation.steps == 2 && player.facing == -1);
    step(&room, &player, &animation, (MovementInput){.axis = -1});
    assert(animation.pose == CVAN_IDLE && animation.steps == 0 && player.facing == -1);
    step(&room, &player, &animation, (MovementInput){.axis = -1});
    assert(animation.pose == CVAN_RUN && animation.steps == 0);

    step(&room, &player, &animation, (MovementInput){.jump = true});
    assert(animation.pose == CVAN_JUMP && animation.steps == 0);
    for (unsigned i = 0; i < 16; ++i)
        step(&room, &player, &animation, (MovementInput){0});
    assert(animation.pose == CVAN_JUMP);
    assert(player_animation_frame(atlas, animation) == &atlas->frames[atlas->clips[CVAN_JUMP].first + 2]);
    for (unsigned i = 0; i < 30 && animation.pose == CVAN_JUMP; ++i)
        step(&room, &player, &animation, (MovementInput){0});
    assert(animation.pose == CVAN_FALL && animation.steps == 0);
    for (unsigned i = 0; i < 30 && animation.pose == CVAN_FALL; ++i)
        step(&room, &player, &animation, (MovementInput){0});
    assert(animation.pose == CVAN_IDLE && animation.steps == 0);

    step(&room, &player, &animation, (MovementInput){.slide = true});
    assert(animation.pose == CVAN_DASH && animation.steps == 0);
    for (unsigned i = 0; i < 12; ++i)
        step(&room, &player, &animation, (MovementInput){0});
    assert(player_animation_frame(atlas, animation) == &atlas->frames[atlas->clips[CVAN_DASH].first + 2]);
}

static void test_reflection(const CvanAtlas *atlas)
{
    Player player = {.x = 57.5, .y = 192, .facing = 1};
    const CvanFrame *pose = cvan_frame(atlas, CVAN_IDLE, 0);
    assert(pose->offset_x == -7 && pose->offset_y == -27 && pose->width == 20);
    const double right = player_sprite_left(&player, pose->offset_x, pose->width);
    player.facing = -1;
    const double left = player_sprite_left(&player, pose->offset_x, pose->width);
    assert(fabs(right - 50.5) < 0.0001 && fabs(left - 44.5) < 0.0001);
    assert(fabs(left + right + pose->width - 2 * player.x) < 0.0001);
}

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s synthetic-player.cvan\n", argv[0]);
        return EXIT_FAILURE;
    }
    FILE *file = fopen(argv[1], "rb");
    assert(file);
    CvanAtlas atlas;
    assert(cvan_read(file, &atlas));
    assert(fclose(file) == 0);
    test_frames(&atlas);
    test_pose_changes(&atlas);
    test_reflection(&atlas);
    cvan_free(&atlas);
    puts("CVAN v1: five poses, transitions, loop, end hold and reflected origin OK");
    return EXIT_SUCCESS;
}
