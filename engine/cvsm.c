#include "cvsm.h"

#include <float.h>
#include <math.h>
#include <string.h>

_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 && FLT_MAX_EXP == 128,
               "CVSM requires IEEE 754 binary32 floats");

static uint16_t read_le16(const uint8_t *bytes)
{
    return (uint16_t)(bytes[0] | ((uint16_t)bytes[1] << 8));
}

static float read_le_float(const uint8_t *bytes)
{
    const uint32_t bits = (uint32_t)read_le16(bytes) | ((uint32_t)read_le16(bytes + 2) << 16);
    float value;
    memcpy(&value, &bits, sizeof(value));
    return value;
}

bool cvsm_decode(const uint8_t *bytes, size_t size, CvsmDescriptor *descriptor)
{
    if (size != CVSM_SIZE || memcmp(bytes, "CVSM", 4) != 0 ||
        read_le16(bytes + 4) != 1 || read_le16(bytes + 6) != 0)
        return false;

    const CvsmDescriptor value = {
        .frame_width = read_le16(bytes + 8),
        .frame_height = read_le16(bytes + 10),
        .crop_x = read_le16(bytes + 12),
        .crop_y = read_le16(bytes + 14),
        .crop_width = read_le16(bytes + 16),
        .crop_height = read_le16(bytes + 18),
        .pivot_x = read_le_float(bytes + 20),
        .pivot_y = read_le_float(bytes + 24),
        .pixels_per_unit = read_le_float(bytes + 28),
    };

    if (value.frame_width == 0 || value.frame_height == 0 ||
        value.crop_width == 0 || value.crop_height == 0 ||
        (uint32_t)value.crop_x + value.crop_width > value.frame_width ||
        (uint32_t)value.crop_y + value.crop_height > value.frame_height ||
        !isfinite(value.pivot_x) || !isfinite(value.pivot_y) ||
        !isfinite(value.pixels_per_unit) || value.pixels_per_unit <= 0.0f)
        return false;

    *descriptor = value;
    return true;
}

CvsmPoint cvsm_draw_origin(const CvsmDescriptor *descriptor, float anchor_x, float anchor_y)
{
    return (CvsmPoint) {
        anchor_x + (descriptor->crop_x - descriptor->pivot_x),
        anchor_y + (descriptor->crop_y - descriptor->pivot_y),
    };
}
