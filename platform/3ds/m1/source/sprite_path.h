#ifndef CVSTODIA_SPRITE_PATH_H
#define CVSTODIA_SPRITE_PATH_H

#include "../../asset_path.h"

static inline bool sprite_path(char *out, size_t capacity, const char *launch_path,
                               const char *filename)
{
    return asset_path(out, capacity, launch_path, "sdmc:/3ds/cvstodia-m1/", filename);
}

#endif
