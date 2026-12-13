#ifndef CVSTODIA_ROOM_VIEW_H
#define CVSTODIA_ROOM_VIEW_H

#include <citro2d.h>

#include "cvly.h"

enum { ROOM_VIEW_MAX_IMAGES = (UINT16_MAX + 1) / 4 };

typedef struct {
    C2D_SpriteSheet sheet;
    size_t required_images;
} RoomPage;

const char *room_view_error(CvlyResult result);
const char *room_view_load_page(const char *path, RoomPage *page, size_t *texture_bytes);
const char *room_view_load_pages(const CvlyRoom *room, RoomPage *pages, const char *launch_path,
                                 const char *fallback_directory, size_t *texture_bytes,
                                 const char *subdirectory, unsigned *failed_page);
void room_view_free_pages(RoomPage *pages, uint16_t count);
const char *room_view_init(size_t max_images);
bool room_view_begin(C3D_RenderTarget *top);
bool room_view_draw_layer(const CvlyRoom *room, const CvlyLayer *layer,
                          const RoomPage *pages, CvlyPoint camera, u32 *drawn);

#endif
