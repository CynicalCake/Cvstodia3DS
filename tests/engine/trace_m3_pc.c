#include "player_animation.h"

#include <limits.h>
#include <stdlib.h>

enum { NO_INPUT = INT_MAX, LAST_STEP = 59 };

typedef struct {
    const char *name;
    int first_step;
    float axis_before, axis_after;
    int jump_at, hold_steps, slide_at;
} TraceCase;

static void trace_case(FILE *csv, const CvcoRoom *room, TraceCase test)
{
    static const char *const poses[] = {"idle", "run", "jump", "fall", "dash"};
    Player player = movement_spawn(room, MOVEMENT_PC);
    for (int step = test.first_step; step <= LAST_STEP; ++step) {
        const MovementInput input = {
            .axis = step < 0 ? test.axis_before : test.axis_after,
            .jump = step == test.jump_at,
            .hold_jump = step >= test.jump_at && step - test.jump_at < test.hold_steps,
            .slide = step == test.slide_at,
        };
        movement_step(room, &player, input);
        fprintf(csv, "%s,%d,%.9f,%.9f,%.2f,%d,%d,%d,%.6f,%.6f,%.6f,%.6f,%d,%s,%d,%u\n",
                test.name, step, (double)step / MOVEMENT_HZ, (step + 1.0) / MOVEMENT_HZ,
                input.axis, input.jump, input.hold_jump, input.slide, player.x, player.y,
                player.vx, player.vy, player.grounded, poses[player_pose(&player)], player.facing, player.slide_steps);
    }
}

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s output.csv\n", argv[0]);
        return EXIT_FAILURE;
    }
    FILE *csv = fopen(argv[1], "w");
    if (!csv) {
        perror(argv[1]);
        return EXIT_FAILURE;
    }

    CvcoShape floor = {CVCO_SOLID, -4096, 0, 4096, 64};
    const CvcoRoom room = {.count = 1, .shapes = &floor};
    static const TraceCase cases[] = {
        {"release_axis", -60, 1, 0, NO_INPUT, 0, NO_INPUT},
        {"air_reverse", -61, 1, -1, -1, 60, NO_INPUT},
        {"short_jump_1_step", -1, 0, 0, 0, 1, NO_INPUT},
        {"short_jump_4_steps", -1, 0, 0, 0, 4, NO_INPUT},
        {"held_jump", -1, 0, 0, 0, 20, NO_INPUT},
        {"dash_from_rest", -1, 0, 0, NO_INPUT, 0, 0},
    };
    fputs("case,step,input_time_s,sample_time_s,axis,jump_pressed,jump_held,slide_pressed,"
          "feet_x_px,feet_y_px,vx_px_s,vy_px_s,grounded,pose,facing,slide_steps\n", csv);
    for (size_t i = 0; i < sizeof(cases) / sizeof(*cases); ++i)
        trace_case(csv, &room, cases[i]);
    const bool write_error = ferror(csv);
    if (fclose(csv) != 0 || write_error) {
        fprintf(stderr, "Could not write %s\n", argv[1]);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
