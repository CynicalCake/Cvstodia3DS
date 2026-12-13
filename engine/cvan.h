#ifndef CVSTODIA_CVAN_H
#define CVSTODIA_CVAN_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

typedef enum {
    CVAN_IDLE, CVAN_RUN, CVAN_JUMP, CVAN_FALL, CVAN_DASH,
    CVAN_WINDUP, CVAN_ACTIVE, CVAN_RECOVERY, CVAN_DOWN,
    CVAN_TARGET_IDLE, CVAN_TARGET_WINDUP, CVAN_TARGET_ACTIVE, CVAN_TARGET_RECOVERY,
    CVAN_TARGET_HIT, CVAN_TARGET_DOWN, CVAN_CLIP_COUNT
} CvanPose;

typedef struct {
    uint64_t end_us;
    float offset_x, offset_y;
    uint16_t subtexture, width, height;
} CvanFrame;

typedef struct {
    uint64_t duration_us;
    uint16_t first, count;
    bool loop;
} CvanClip;

typedef struct {
    CvanClip clips[CVAN_CLIP_COUNT];
    CvanFrame *frames;
    uint16_t count;
} CvanAtlas;

/* Reads a single-page atlas descriptor and transfers ownership on success. */
bool cvan_read(FILE *file, CvanAtlas *atlas);
void cvan_free(CvanAtlas *atlas);
const CvanFrame *cvan_frame(const CvanAtlas *atlas, CvanPose pose, uint64_t elapsed_us);

#endif
