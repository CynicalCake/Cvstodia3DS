#include "movement.h"

#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

static bool near(double a, double b)
{
    return fabs(a - b) < 0.0001;
}

static CvcoResult read_bytes(const uint8_t *bytes, size_t size)
{
    FILE *file = tmpfile();
    assert(file);
    assert(fwrite(bytes, 1, size, file) == size);
    CvcoRoom room = {.spawn_x = 99};
    const CvcoResult result = cvco_read(file, &room);
    if (result == CVCO_OK)
        cvco_free(&room);
    else
        assert(room.spawn_x == 99 && room.shapes == NULL);
    assert(fclose(file) == 0);
    return result;
}

static void test_reader(FILE *fixture, const CvcoRoom *room)
{
    const CvcoShape expected[] = {
        {CVCO_SOLID, 0, 192, 448, 224},
        {CVCO_SOLID, 448, 80, 464, 224},
        {CVCO_PLATFORM, 96, 136, 176, 136},
        {CVCO_RAMP, 272, 192, 336, 160},
        {CVCO_SOLID, 336, 160, 400, 224}
    };
    assert(room->count == sizeof(expected) / sizeof(*expected));
    assert(room->spawn_x == 64 && room->spawn_y == 192);
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape a = room->shapes[i], b = expected[i];
        assert(a.type == b.type && a.x0 == b.x0 && a.x1 == b.x1 && a.y0 == b.y0 && a.y1 == b.y1);
    }

    uint8_t bytes[121] = {0};
    rewind(fixture);
    assert(fread(bytes, 1, sizeof(bytes), fixture) == 120);
    assert(read_bytes(bytes, 19) == CVCO_SIZE);
    assert(read_bytes(bytes, 119) == CVCO_SIZE);
    assert(read_bytes(bytes, sizeof(bytes)) == CVCO_SIZE);

    const struct { unsigned offset; uint8_t value; CvcoResult result; } mutations[] = {
        {0, 'X', CVCO_HEADER}, {4, 2, CVCO_HEADER}, {6, 1, CVCO_HEADER},
        {11, 255, CVCO_SIZE}, {15, 255, CVCO_HEADER},
        {20, 3, CVCO_SHAPE}, {22, 1, CVCO_SHAPE},
        {27, 0x44, CVCO_SHAPE}, {39, 0, CVCO_SHAPE}, {78, 0, CVCO_SHAPE}
    };
    for (size_t i = 0; i < sizeof(mutations) / sizeof(*mutations); ++i) {
        const unsigned offset = mutations[i].offset;
        const uint8_t original = bytes[offset];
        bytes[offset] = mutations[i].value;
        assert(read_bytes(bytes, 120) == mutations[i].result);
        bytes[offset] = original;
    }
    bytes[26] = 0x80;
    bytes[27] = 0x7f;
    assert(read_bytes(bytes, 120) == CVCO_SHAPE);
    bytes[26] = bytes[27] = 0;
    memcpy(bytes + 96, bytes + 88, 4);
    assert(read_bytes(bytes, 120) == CVCO_SHAPE);
    bytes[8] = 0;
    assert(read_bytes(bytes, 20) == CVCO_OK);
}

static void replay_step(const CvcoRoom *room, Player *player, FILE *trace,
                        const char *scenario, unsigned tick, MovementInput input)
{
    movement_step(room, player, input);
    fprintf(trace, "%s,%u,%.2f,%d,%d,%.6f,%.6f,%.6f,%.6f,%d,%u\n",
            scenario, tick, input.axis, input.jump, input.slide, player->x, player->y,
            player->vx, player->vy, player->grounded, player->slide_steps);
}

static void test_platform(const CvcoRoom *room, FILE *trace)
{
    Player player = movement_spawn(room);
    assert(player.grounded);
    for (unsigned tick = 0; tick < 24; ++tick) {
        replay_step(room, &player, trace, "plataforma", tick, (MovementInput){.axis = 1});
        assert(player.grounded && player.y == 192);
    }
    assert(near(player.x, 122.5) && near(player.vx, 180));
    replay_step(room, &player, trace, "plataforma", 24, (MovementInput){.jump = true});
    assert(!player.grounded && player.vy < 0 && player.y < 192);
    bool passed_up = false;
    bool landed = false;
    for (unsigned tick = 25; tick < 90; ++tick) {
        replay_step(room, &player, trace, "plataforma", tick, (MovementInput){0});
        if (player.vy < 0 && player.y < 136)
            passed_up = true;
        if (player.grounded) {
            assert(passed_up && player.y == 136 && player.x > 96 && player.x < 176);
            landed = true;
        }
    }
    assert(passed_up && landed);
    for (unsigned tick = 90; tick < 140; ++tick)
        replay_step(room, &player, trace, "plataforma", tick, (MovementInput){.axis = -1});
    assert(player.grounded && player.y == 192);
}

static void test_ramp(const CvcoRoom *room, FILE *trace, bool mirrored)
{
    Player player = movement_spawn(room);
    unsigned ramp_steps[2] = {0, 0};
    for (unsigned tick = 0; tick < 160; ++tick) {
        const unsigned returning = tick >= 105;
        const float axis = returning ? -1.0f : 1.0f;
        replay_step(room, &player, trace, mirrored ? "rampa_invertida" : "rampa", tick,
                    (MovementInput){.axis = mirrored ? -axis : axis});
        const double x = mirrored ? 464 - player.x : player.x;
        assert(player.grounded);
        if (x >= 272 && x <= 336) {
            ++ramp_steps[returning];
            assert(near(player.y, 192 - (x - 272) / 2));
        } else {
            assert(player.y == (x > 336 ? 160 : 192));
        }
    }
    assert(ramp_steps[0] >= 20 && ramp_steps[1] >= 20);
    assert((mirrored ? player.x > 464 - 272 : player.x < 272) && player.y == 192);
}

static void test_mirrored_ramp(const CvcoRoom *room, FILE *trace)
{
    CvcoShape shapes[5];
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape shape = room->shapes[i];
        shapes[i] = (CvcoShape){shape.type, 464 - shape.x1, shape.y0, 464 - shape.x0, shape.y1};
        if (shape.type == CVCO_RAMP) {
            shapes[i].y0 = shape.y1;
            shapes[i].y1 = shape.y0;
        }
    }
    const CvcoRoom mirrored = {464 - room->spawn_x, room->spawn_y, room->count, shapes};
    test_ramp(&mirrored, trace, true);
}

static void test_slide(const CvcoRoom *room, FILE *trace)
{
    Player player = movement_spawn(room);
    for (unsigned tick = 0; tick < 145; ++tick)
        replay_step(room, &player, trace, "pared", tick, (MovementInput){.axis = tick < 121 ? 1 : 0});
    assert(player.grounded && near(player.x, 434.4) && player.y == 192);
    replay_step(room, &player, trace, "pared", 145, (MovementInput){.slide = true});
    assert(player.grounded && player.slide_steps && near(player.x, 439.4) && near(player.vx, 300));
    for (unsigned tick = 146; tick < 152; ++tick)
        replay_step(room, &player, trace, "pared", tick, (MovementInput){.axis = 1});
    assert(player.grounded && player.x == 440 && player.vx == 0 && player.slide_steps == 0);

    player = movement_spawn(room);
    for (unsigned tick = 0; tick < 18; ++tick) {
        replay_step(room, &player, trace, "duracion", tick,
                    (MovementInput){.axis = tick ? -1 : 0, .slide = tick == 0});
        assert(player.facing == 1 && player.grounded && near(player.x, 64 + 5 * (tick + 1)));
        assert(player.slide_steps == 17 - tick);
    }
    assert(player.slide_steps == 0);
}

static void test_ceilings_and_sweeps(void)
{
    CvcoShape shapes[] = {{CVCO_SOLID, 0, 192, 100, 224}, {CVCO_SOLID, 5, 149, 80, 155}};
    const CvcoRoom room = {.spawn_x = 32, .spawn_y = 192, .count = 2, .shapes = shapes};
    Player player = movement_spawn(&room);
    movement_step(&room, &player, (MovementInput){.jump = true});
    assert(player.y == 187 && player.vy == 0 && !player.grounded);
    movement_step(&room, &player, (MovementInput){.jump = true, .slide = true});
    assert(player.y > 187 && player.vy > 0 && !player.slide_steps);

    shapes[1] = (CvcoShape){CVCO_SOLID, 38, 160, 39, 161};
    player = (Player){.x = 26, .y = 165, .vx = 300, .facing = 1};
    movement_step(&room, &player, (MovementInput){.axis = 1});
    assert(player.x == 30 && player.vx == 0);

    shapes[1] = (CvcoShape){CVCO_PLATFORM, 12, 136, 68, 136};
    player = (Player){.x = 32, .y = 130, .vy = 600, .facing = 1};
    movement_step(&room, &player, (MovementInput){0});
    assert(player.y == 136 && player.grounded);
}

static void test_camera(void)
{
    const CvlyRoom visual = {.reference = {576, 1024}, .min = {320, 308}, .max = {1472, 1184}};
    Player player = {.x = 640, .y = 1048};
    CvlyPoint camera = movement_camera(&visual, &player);
    assert(camera.x == 640 && camera.y == 1000);
    const CvlyLayer middle = {.parallax = {1, 1}};
    const CvlyProjection projection = cvly_projection(&visual, &middle, camera);
    CvlyPoint screen;
    assert(cvly_project(&projection, (CvlyPoint){640, 1048}, 1, 1, &screen));
    assert(near(screen.x, 200) && near(screen.y, 149.5));
    player = (Player){.x = 0, .y = 0};
    camera = movement_camera(&visual, &player);
    assert(camera.x == 320 && camera.y == 308);
    player = (Player){.x = 1600, .y = 1300};
    camera = movement_camera(&visual, &player);
    assert(camera.x == 1472 && camera.y == 1184);
}

int main(int argc, char **argv)
{
    if (argc != 3) {
        fprintf(stderr, "Usage: %s room.cvco trace.csv\n", argv[0]);
        return EXIT_FAILURE;
    }
    FILE *fixture = fopen(argv[1], "rb");
    assert(fixture);
    CvcoRoom room;
    assert(cvco_read(fixture, &room) == CVCO_OK);
    test_reader(fixture, &room);
    assert(fclose(fixture) == 0);
    FILE *trace = fopen(argv[2], "w");
    assert(trace);
    fputs("escenario,paso,eje,salto,deslizamiento,x,y,vx,vy,suelo,pasos_deslizamiento\n", trace);
    test_platform(&room, trace);
    test_ramp(&room, trace, false);
    test_mirrored_ramp(&room, trace);
    test_slide(&room, trace);
    assert(fclose(trace) == 0);
    test_ceilings_and_sweeps();
    test_camera();
    cvco_free(&room);
    assert(room.shapes == NULL && room.count == 0);
    puts("CVCO v1, movimiento y camara M3: OK");
    return EXIT_SUCCESS;
}
