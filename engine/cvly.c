#include "cvly.h"

#include <float.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { HEADER_SIZE = 40, LAYER_SIZE = 16, PIECE_SIZE = 12 };

_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 && FLT_MAX_EXP == 128,
               "CVLY requires IEEE 754 binary32 floats");

static uint16_t read_le16(const uint8_t *bytes)
{
    return (uint16_t)(bytes[0] | ((uint16_t)bytes[1] << 8));
}

static uint32_t read_le32(const uint8_t *bytes)
{
    return (uint32_t)read_le16(bytes) | ((uint32_t)read_le16(bytes + 2) << 16);
}

static float read_le_float(const uint8_t *bytes)
{
    const uint32_t bits = read_le32(bytes);
    float value;
    memcpy(&value, &bits, sizeof(value));
    return value;
}

static CvlyPoint read_point(const uint8_t *bytes)
{
    return (CvlyPoint){read_le_float(bytes), read_le_float(bytes + 4)};
}

static bool finite_point(CvlyPoint point)
{
    return isfinite(point.x) && isfinite(point.y);
}

static CvlyResult read_tables(FILE *file, CvlyRoom *room)
{
    uint32_t next_piece = 0;
    for (uint16_t i = 0; i < room->layer_count; ++i) {
        uint8_t bytes[LAYER_SIZE];
        if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
            return ferror(file) ? CVLY_IO : CVLY_SIZE;
        const CvlyLayer layer = {
            .parallax = read_point(bytes),
            .first_piece = read_le32(bytes + 8),
            .piece_count = read_le32(bytes + 12)
        };
        if (!finite_point(layer.parallax) || layer.first_piece != next_piece ||
            layer.piece_count == 0 || layer.piece_count > room->piece_count - next_piece)
            return CVLY_LAYER;
        room->layers[i] = layer;
        next_piece += layer.piece_count;
    }
    if (next_piece != room->piece_count)
        return CVLY_LAYER;

    for (uint32_t i = 0; i < room->piece_count; ++i) {
        uint8_t bytes[PIECE_SIZE];
        if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
            return ferror(file) ? CVLY_IO : CVLY_SIZE;
        const CvlyPiece piece = {
            .position = read_point(bytes),
            .page = read_le16(bytes + 8),
            .subtexture = read_le16(bytes + 10)
        };
        if (!finite_point(piece.position) || piece.page >= room->page_count)
            return CVLY_PIECE;
        room->pieces[i] = piece;
    }
    return CVLY_OK;
}

CvlyResult cvly_read(FILE *file, CvlyRoom *room)
{
    uint8_t bytes[HEADER_SIZE];
    if (fseek(file, 0, SEEK_SET) != 0)
        return CVLY_IO;
    if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
        return ferror(file) ? CVLY_IO : CVLY_SIZE;
    if (memcmp(bytes, "CVLY", 4) != 0 || read_le16(bytes + 4) != 1 || read_le16(bytes + 10) != 0)
        return CVLY_HEADER;

    CvlyRoom value = {
        .layer_count = read_le16(bytes + 6),
        .page_count = read_le16(bytes + 8),
        .piece_count = read_le32(bytes + 12),
        .reference = read_point(bytes + 16),
        .min = read_point(bytes + 24),
        .max = read_point(bytes + 32)
    };
    if (!value.layer_count || !value.page_count || !value.piece_count)
        return CVLY_HEADER;
    if (!finite_point(value.reference) || !finite_point(value.min) || !finite_point(value.max) ||
        value.min.x > value.reference.x || value.reference.x > value.max.x ||
        value.min.y > value.reference.y || value.reference.y > value.max.y)
        return CVLY_CAMERA;

    const uint64_t expected_size = HEADER_SIZE + (uint64_t)LAYER_SIZE * value.layer_count +
                                   (uint64_t)PIECE_SIZE * value.piece_count;
    if (fseek(file, 0, SEEK_END) != 0)
        return CVLY_IO;
    const long size = ftell(file);
    if (size < 0)
        return CVLY_IO;
    if ((uint64_t)size != expected_size)
        return CVLY_SIZE;
    if (fseek(file, HEADER_SIZE, SEEK_SET) != 0)
        return CVLY_IO;

    if (sizeof(*value.pieces) > SIZE_MAX / value.piece_count ||
        sizeof(*value.layers) > SIZE_MAX / value.layer_count)
        return CVLY_MEMORY;
    value.layers = malloc(value.layer_count * sizeof(*value.layers));
    value.pieces = malloc(value.piece_count * sizeof(*value.pieces));
    CvlyResult result = CVLY_MEMORY;
    if (value.layers && value.pieces)
        result = read_tables(file, &value);
    if (result == CVLY_OK)
        *room = value;
    else
        cvly_free(&value);
    return result;
}

void cvly_free(CvlyRoom *room)
{
    free(room->layers);
    free(room->pieces);
    *room = (CvlyRoom){0};
}

CvlyPoint cvly_clamp_camera(const CvlyRoom *room, CvlyPoint camera)
{
    return (CvlyPoint){
        fminf(room->max.x, fmaxf(room->min.x, camera.x)),
        fminf(room->max.y, fmaxf(room->min.y, camera.y))
    };
}

CvlyProjection cvly_projection(const CvlyRoom *room, const CvlyLayer *layer, CvlyPoint camera)
{
    return (CvlyProjection){
        .reference = room->reference,
        .shift_x = layer->parallax.x * ((double)camera.x - room->reference.x),
        .shift_y = layer->parallax.y * ((double)camera.y - room->reference.y)
    };
}

bool cvly_project(const CvlyProjection *projection, CvlyPoint position,
                  uint16_t width, uint16_t height, CvlyPoint *screen)
{
    const double x = CVLY_VIEW_WIDTH / 2.0 +
                     ((double)position.x - projection->reference.x - projection->shift_x) * CVLY_VIEW_SCALE;
    const double y = CVLY_VIEW_TOP + CVLY_VIEW_HEIGHT / 2.0 +
                     ((double)position.y - projection->reference.y - projection->shift_y) * CVLY_VIEW_SCALE;
    if (x + width * CVLY_VIEW_SCALE <= 0 || x >= CVLY_VIEW_WIDTH ||
        y + height * CVLY_VIEW_SCALE <= CVLY_VIEW_TOP || y >= CVLY_VIEW_TOP + CVLY_VIEW_HEIGHT)
        return false;
    *screen = (CvlyPoint){(float)x, (float)y};
    return true;
}
