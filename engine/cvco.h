#ifndef CVSTODIA_CVCO_H
#define CVSTODIA_CVCO_H

#include <stdint.h>
#include <stdio.h>

typedef enum {
    CVCO_SOLID,
    CVCO_PLATFORM,
    CVCO_RAMP
} CvcoType;

typedef struct {
    CvcoType type;
    float x0, y0, x1, y1;
} CvcoShape;

typedef struct {
    float spawn_x, spawn_y;
    uint32_t count;
    CvcoShape *shapes;
} CvcoRoom;

typedef enum {
    CVCO_OK,
    CVCO_IO,
    CVCO_SIZE,
    CVCO_HEADER,
    CVCO_MEMORY,
    CVCO_SHAPE
} CvcoResult;

/* Reads a seekable file from its start. Transfers ownership on success. */
CvcoResult cvco_read(FILE *file, CvcoRoom *room);
void cvco_free(CvcoRoom *room);

#endif
