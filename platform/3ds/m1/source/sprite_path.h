#ifndef CVSTODIA_SPRITE_PATH_H
#define CVSTODIA_SPRITE_PATH_H

#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

static inline bool sprite_path(char *out, size_t capacity, const char *launch_path,
                               const char *filename)
{
    const char fallback[] = "sdmc:/3ds/cvstodia-m1/";
    const char *directory = fallback;
    size_t length = sizeof(fallback) - 1;
    const char *prefix = "";

    if (launch_path && (launch_path[0] == '/' || strncmp(launch_path, "sdmc:/", 6) == 0)) {
        directory = launch_path;
        length = (size_t)(strrchr(launch_path, '/') - launch_path) + 1;
        if (launch_path[0] == '/')
            prefix = "sdmc:";
    }

    if (length >= capacity)
        return false;
    const int written = snprintf(out, capacity, "%s%.*s%s", prefix, (int)length,
                                 directory, filename);
    return written >= 0 && (size_t)written < capacity;
}

#endif
