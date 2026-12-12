#ifndef CVSTODIA_CVLY_H
#define CVSTODIA_CVLY_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

enum { CVLY_VIEW_WIDTH = 400, CVLY_VIEW_HEIGHT = 225, CVLY_VIEW_TOP = 7 };
#define CVLY_VIEW_SCALE (5.0f / 8.0f)

typedef struct {
    float x, y;
} CvlyPoint;

typedef struct {
    CvlyPoint parallax;
    uint32_t first_piece, piece_count;
} CvlyLayer;

typedef struct {
    CvlyPoint position;
    uint16_t page, subtexture;
} CvlyPiece;

typedef struct {
    CvlyPoint reference, min, max;
    uint16_t layer_count, page_count;
    uint32_t piece_count;
    CvlyLayer *layers;
    CvlyPiece *pieces;
} CvlyRoom;

typedef enum {
    CVLY_OK,
    CVLY_IO,
    CVLY_SIZE,
    CVLY_HEADER,
    CVLY_CAMERA,
    CVLY_MEMORY,
    CVLY_LAYER,
    CVLY_PIECE
} CvlyResult;

typedef struct {
    CvlyPoint reference;
    double shift_x, shift_y;
} CvlyProjection;

/* Reads a seekable file from its start. Transfers ownership to room on success. */
CvlyResult cvly_read(FILE *file, CvlyRoom *room);
void cvly_free(CvlyRoom *room);
CvlyPoint cvly_clamp_camera(const CvlyRoom *room, CvlyPoint camera);
CvlyProjection cvly_projection(const CvlyRoom *room, const CvlyLayer *layer, CvlyPoint camera);
bool cvly_project(const CvlyProjection *projection, CvlyPoint position,
                  uint16_t width, uint16_t height, CvlyPoint *screen);

#endif
