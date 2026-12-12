#include <assert.h>
#include <float.h>
#include <string.h>

#include "cvly.h"

enum { FIRST_LAYER = 40, FIRST_PIECE = 88, FIXTURE_SIZE = 124 };

static const uint8_t fixture[FIXTURE_SIZE] = {
    'C', 'V', 'L', 'Y', 1, 0, 3, 0, 2, 0, 0, 0, 3, 0, 0, 0,
    0, 0, 0xa0, 0x43, 0, 0, 0x34, 0x43,     /* Reference (320, 180). */
    0, 0, 0xa0, 0x43, 0, 0, 0x34, 0x43,     /* Min (320, 180). */
    0, 0, 0x70, 0x44, 0, 0, 0x34, 0x43,     /* Max (960, 180). */
    0, 0, 0x00, 0x3f, 0, 0, 0x80, 0x3f, 0, 0, 0, 0, 1, 0, 0, 0,
    0, 0, 0x80, 0x3f, 0, 0, 0x80, 0x3f, 1, 0, 0, 0, 1, 0, 0, 0,
    0, 0, 0xa0, 0x3f, 0, 0, 0x80, 0x3f, 2, 0, 0, 0, 1, 0, 0, 0,
    0, 0, 0xa0, 0x43, 0, 0, 0x34, 0x43, 0, 0, 0, 0,
    0, 0, 0xa0, 0x43, 0, 0, 0x34, 0x43, 0, 0, 1, 0,
    0, 0, 0xa0, 0x43, 0, 0, 0x34, 0x43, 1, 0, 0, 0,
};

static CvlyResult read_fixture(const uint8_t *bytes, size_t size, CvlyRoom *room)
{
    FILE *file = tmpfile();
    assert(file);
    assert(fwrite(bytes, 1, size, file) == size);
    const CvlyResult result = cvly_read(file, room);
    assert(fclose(file) == 0);
    return result;
}

static void check_synthetic(const CvlyRoom *room)
{
    assert(room->reference.x == 320 && room->reference.y == 180);
    assert(room->min.x == 320 && room->min.y == 180);
    assert(room->max.x == 960 && room->max.y == 180);
    assert(room->layer_count == 3 && room->page_count >= 2);

    CvlyPoint camera = cvly_clamp_camera(room, (CvlyPoint){80, -100});
    assert(camera.x == 320 && camera.y == 180);
    camera = cvly_clamp_camera(room, (CvlyPoint){1360, 600});
    assert(camera.x == 960 && camera.y == 180);
    camera = cvly_clamp_camera(room, (CvlyPoint){480, 180});
    assert(camera.x == 480 && camera.y == 180);

    const float factors[] = {0.5f, 1.0f, 1.25f};
    const float shifts[] = {-50.0f, -100.0f, -125.0f};
    for (unsigned i = 0; i < room->layer_count; ++i) {
        const CvlyLayer *layer = &room->layers[i];
        assert(layer->parallax.x == factors[i] && layer->parallax.y == 1.0f);
        const CvlyProjection start = cvly_projection(room, layer, room->reference);
        const CvlyProjection moved = cvly_projection(room, layer, camera);
        CvlyPoint from, to;
        assert(cvly_project(&start, room->reference, 16, 16, &from));
        assert(cvly_project(&moved, room->reference, 16, 16, &to));
        assert(from.x == 200.0f && from.y == 119.5f);
        assert(to.x - from.x == shifts[i] && from.y == to.y);
    }

    bool used_second_page = false;
    bool used_other_subtexture = false;
    for (uint32_t i = 0; i < room->piece_count; ++i) {
        used_second_page |= room->pieces[i].page > 0;
        used_other_subtexture |= room->pieces[i].subtexture > 0;
    }
    assert(used_second_page && used_other_subtexture);
}

static void check_viewport(const CvlyRoom *room)
{
    const CvlyProjection view = cvly_projection(room, &room->layers[1], room->reference);
    CvlyPoint screen;
    assert(cvly_project(&view, (CvlyPoint){0, 0}, 16, 16, &screen));
    assert(screen.x == 0 && screen.y == 7);
    assert(cvly_project(&view, (CvlyPoint){-15, -15}, 16, 16, &screen));
    assert(screen.x == -9.375f && screen.y == -2.375f);
    assert(!cvly_project(&view, (CvlyPoint){-16, 0}, 16, 16, &screen));
    assert(!cvly_project(&view, (CvlyPoint){640, 0}, 16, 16, &screen));
    assert(!cvly_project(&view, (CvlyPoint){0, -16}, 16, 16, &screen));
    assert(!cvly_project(&view, (CvlyPoint){0, 360}, 16, 16, &screen));
    assert(!cvly_project(&view, (CvlyPoint){FLT_MAX, -FLT_MAX}, 16, 16, &screen));

    CvlyRoom taller = *room;
    taller.max.y = 400;
    const CvlyProjection moved = cvly_projection(&taller, &room->layers[1], (CvlyPoint){320, 196});
    assert(cvly_project(&moved, room->reference, 16, 16, &screen));
    assert(screen.x == 200 && screen.y == 109.5f);
}

static void check_rejections(void)
{
    CvlyRoom room = {0};
    assert(read_fixture(fixture, 39, &room) == CVLY_SIZE);
    assert(read_fixture(fixture, FIXTURE_SIZE - 1, &room) == CVLY_SIZE);

    const struct {
        size_t offset;
        uint8_t value;
        CvlyResult result;
    } cases[] = {
        {0, 'X', CVLY_HEADER},
        {4, 2, CVLY_HEADER},
        {6, 0, CVLY_HEADER},
        {8, 0, CVLY_HEADER},
        {10, 1, CVLY_HEADER},
        {12, 0, CVLY_HEADER},
        {15, 128, CVLY_SIZE},
        {19, 0x7f, CVLY_CAMERA},            /* NaN reference. */
        {35, 0x43, CVLY_CAMERA},            /* Max X below reference. */
        {FIRST_LAYER + 19, 0x7f, CVLY_LAYER}, /* Infinite parallax. */
        {FIRST_LAYER + 12, 0, CVLY_LAYER},   /* Empty range. */
        {FIRST_LAYER + 24, 0, CVLY_LAYER},   /* Overlap. */
        {FIRST_LAYER + 24, 2, CVLY_LAYER},   /* Gap. */
        {FIRST_LAYER + 44, 2, CVLY_LAYER},   /* Range exceeds table. */
        {FIRST_PIECE + 3, 0x7f, CVLY_PIECE}, /* NaN position. */
        {FIRST_PIECE + 8, 2, CVLY_PIECE},    /* Page equals page count. */
    };
    uint8_t mutated[FIXTURE_SIZE + 1] = {0};
    memcpy(mutated, fixture, FIXTURE_SIZE);
    assert(read_fixture(mutated, sizeof(mutated), &room) == CVLY_SIZE);
    for (size_t i = 0; i < sizeof(cases) / sizeof(*cases); ++i) {
        const size_t offset = cases[i].offset;
        mutated[offset] = cases[i].value;
        assert(read_fixture(mutated, FIXTURE_SIZE, &room) == cases[i].result);
        assert(!room.layers && !room.pieces);
        mutated[offset] = fixture[offset];
    }
}

int main(int argc, char *argv[])
{
    assert(argc <= 2);
    CvlyRoom room;
    assert(read_fixture(fixture, sizeof(fixture), &room) == CVLY_OK);
    check_synthetic(&room);
    check_viewport(&room);
    cvly_free(&room);
    check_rejections();
    puts("OK: CVLY, camera limits, parallax -50/-100/-125 px, culling and invalid files");

    if (argc == 2) {
        FILE *file = fopen(argv[1], "rb");
        assert(file);
        assert(cvly_read(file, &room) == CVLY_OK);
        assert(fclose(file) == 0);
        check_synthetic(&room);
        printf("OK: %s (%u layers, %u pages, %u pieces)\n", argv[1],
               room.layer_count, room.page_count, (unsigned)room.piece_count);
        cvly_free(&room);
    }
    return 0;
}
