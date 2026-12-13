#include "cvco.h"

#include <float.h>
#include <math.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

enum { HEADER_SIZE = 20, SHAPE_SIZE = 20 };

_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 && FLT_MAX_EXP == 128,
               "CVCO requires IEEE 754 binary32 floats");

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

static bool valid_shape(CvcoShape shape)
{
    if (!isfinite(shape.x0) || !isfinite(shape.y0) || !isfinite(shape.x1) ||
        !isfinite(shape.y1) || shape.x0 >= shape.x1)
        return false;
    switch (shape.type) {
    case CVCO_SOLID: return shape.y0 < shape.y1;
    case CVCO_PLATFORM: return shape.y0 == shape.y1;
    case CVCO_RAMP: return shape.y0 != shape.y1;
    }
    return false;
}

static CvcoResult read_shapes(FILE *file, CvcoRoom *room)
{
    for (uint32_t i = 0; i < room->count; ++i) {
        uint8_t bytes[SHAPE_SIZE];
        if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
            return ferror(file) ? CVCO_IO : CVCO_SIZE;
        const uint16_t type = read_le16(bytes);
        if (type > CVCO_RAMP || read_le16(bytes + 2) != 0)
            return CVCO_SHAPE;
        const CvcoShape shape = {
            .type = (CvcoType)type,
            .x0 = read_le_float(bytes + 4),  .y0 = read_le_float(bytes + 8),
            .x1 = read_le_float(bytes + 12), .y1 = read_le_float(bytes + 16)
        };
        if (!valid_shape(shape))
            return CVCO_SHAPE;
        room->shapes[i] = shape;
    }
    return CVCO_OK;
}

CvcoResult cvco_read(FILE *file, CvcoRoom *room)
{
    uint8_t bytes[HEADER_SIZE];
    if (fseek(file, 0, SEEK_SET) != 0)
        return CVCO_IO;
    if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
        return ferror(file) ? CVCO_IO : CVCO_SIZE;
    if (memcmp(bytes, "CVCO", 4) != 0 || read_le16(bytes + 4) != 1 || read_le16(bytes + 6) != 0)
        return CVCO_HEADER;

    CvcoRoom value = {
        .count = read_le32(bytes + 8),
        .spawn_x = read_le_float(bytes + 12),
        .spawn_y = read_le_float(bytes + 16)
    };
    if (!isfinite(value.spawn_x) || !isfinite(value.spawn_y))
        return CVCO_HEADER;
    if (fseek(file, 0, SEEK_END) != 0)
        return CVCO_IO;
    const long size = ftell(file);
    if (size < 0)
        return CVCO_IO;
    if ((uint64_t)size != HEADER_SIZE + (uint64_t)SHAPE_SIZE * value.count)
        return CVCO_SIZE;
    if (fseek(file, HEADER_SIZE, SEEK_SET) != 0)
        return CVCO_IO;

    if (value.count) {
        if (sizeof(*value.shapes) > SIZE_MAX / value.count)
            return CVCO_MEMORY;
        value.shapes = malloc(value.count * sizeof(*value.shapes));
        if (!value.shapes)
            return CVCO_MEMORY;
    }
    const CvcoResult result = read_shapes(file, &value);
    if (result == CVCO_OK)
        *room = value;
    else
        cvco_free(&value);
    return result;
}

void cvco_free(CvcoRoom *room)
{
    free(room->shapes);
    *room = (CvcoRoom){0};
}
