#ifndef CVSTODIA_CVSM_H
#define CVSTODIA_CVSM_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { CVSM_SIZE = 32 };

typedef struct {
    uint16_t frame_width, frame_height;
    uint16_t crop_x, crop_y, crop_width, crop_height;
    float pivot_x, pivot_y, pixels_per_unit;
} CvsmDescriptor;

typedef struct {
    float x, y;
} CvsmPoint;

bool cvsm_decode(const uint8_t *bytes, size_t size, CvsmDescriptor *descriptor);
CvsmPoint cvsm_draw_origin(const CvsmDescriptor *descriptor, float anchor_x, float anchor_y);

#endif
