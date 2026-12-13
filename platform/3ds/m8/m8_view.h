#ifndef CVSTODIA_M8_VIEW_H
#define CVSTODIA_M8_VIEW_H

#include <3ds.h>
#include <limits.h>

#include "actor_atlas.h"
#include "m8.h"

typedef struct {
    CvcoRoom collision;
    CvlyRoom visual;
    RoomPage *pages;
    size_t texture_bytes;
} M8Scene;

typedef struct {
    char file[PATH_MAX + 1];
    const char *error;
    size_t shared_bytes, peak_bytes, last_peak_bytes;
    double load_ms, fps, max_ms;
} M8Status;

enum { M8_VIEW_UI_ITEMS = 768 };

bool m8_view_draw(C3D_RenderTarget *top, C3D_RenderTarget *bottom, C2D_TextBuf text, const M8Run *run,
                  const M8Scene *scene, const ActorAtlas *player, const ActorAtlas *enemy, const M8Status *status);

#endif
