#include "cvan.h"

#include <float.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { HEADER_SIZE = 16, CLIP_SIZE = 8, FRAME_SIZE = 28 };

_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 && FLT_MAX_EXP == 128,
               "CVAN requires IEEE 754 binary32 floats");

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

static bool read_tables(FILE *file, uint16_t clip_count, CvanAtlas *atlas)
{
    CvanClip *order[CVAN_CLIP_COUNT];
    uint16_t next = 0;
    for (uint16_t i = 0; i < clip_count; ++i) {
        uint8_t bytes[CLIP_SIZE];
        if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
            return false;
        const uint16_t id = read_le16(bytes), flags = read_le16(bytes + 2);
        const uint16_t first = read_le16(bytes + 4), count = read_le16(bytes + 6);
        if (id >= CVAN_CLIP_COUNT || atlas->clips[id].count || flags > 1 || first != next ||
            !count || count > atlas->count - next)
            return false;
        atlas->clips[id] = (CvanClip){.first = first, .count = count, .loop = flags != 0};
        order[i] = &atlas->clips[id];
        next += count;
    }
    if (next != atlas->count)
        return false;

    for (uint16_t i = 0; i < clip_count; ++i) {
        CvanClip *clip = order[i];
        for (uint16_t j = 0; j < clip->count; ++j) {
            uint8_t bytes[FRAME_SIZE];
            if (fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes))
                return false;
            CvanFrame frame = {
                .subtexture = read_le16(bytes + 2),
                .width = read_le16(bytes + 4), .height = read_le16(bytes + 6),
                .offset_x = read_le_float(bytes + 8), .offset_y = read_le_float(bytes + 12)
            };
            const uint32_t duration = read_le32(bytes + 16);
            if (read_le16(bytes) || !frame.width || !frame.height || !duration ||
                !isfinite(frame.offset_x) || !isfinite(frame.offset_y) ||
                read_le_float(bytes + 20) != 32.0f || read_le32(bytes + 24))
                return false;
            clip->duration_us += duration;
            frame.end_us = clip->duration_us;
            atlas->frames[clip->first + j] = frame;
        }
    }
    return true;
}

bool cvan_read(FILE *file, CvanAtlas *atlas)
{
    uint8_t bytes[HEADER_SIZE];
    if (fseek(file, 0, SEEK_SET) != 0 || fread(bytes, 1, sizeof(bytes), file) != sizeof(bytes) ||
        memcmp(bytes, "CVAN", 4) != 0 || read_le16(bytes + 4) != 1 || read_le16(bytes + 6) ||
        read_le16(bytes + 12) != 1 || read_le16(bytes + 14))
        return false;
    const uint16_t clip_count = read_le16(bytes + 8);
    CvanAtlas value = {.count = read_le16(bytes + 10)};
    const long expected = HEADER_SIZE + CLIP_SIZE * clip_count + (long)FRAME_SIZE * value.count;
    if (!clip_count || clip_count > CVAN_CLIP_COUNT || !value.count ||
        sizeof(*value.frames) > SIZE_MAX / value.count || fseek(file, 0, SEEK_END) != 0 ||
        ftell(file) != expected || fseek(file, HEADER_SIZE, SEEK_SET) != 0)
        return false;
    value.frames = malloc(sizeof(*value.frames) * value.count);
    if (!value.frames)
        return false;
    if (!read_tables(file, clip_count, &value)) {
        cvan_free(&value);
        return false;
    }
    *atlas = value;
    return true;
}

void cvan_free(CvanAtlas *atlas)
{
    free(atlas->frames);
    *atlas = (CvanAtlas){0};
}

const CvanFrame *cvan_frame(const CvanAtlas *atlas, CvanPose pose, uint64_t elapsed_us)
{
    if ((unsigned)pose >= CVAN_CLIP_COUNT)
        return NULL;
    const CvanClip *clip = &atlas->clips[pose];
    if (!clip->count)
        return NULL;
    const uint64_t time = clip->loop ? elapsed_us % clip->duration_us : elapsed_us;
    for (uint16_t i = 0; i < clip->count; ++i) {
        if (time < atlas->frames[clip->first + i].end_us)
            return &atlas->frames[clip->first + i];
    }
    return &atlas->frames[clip->first + clip->count - 1];
}
