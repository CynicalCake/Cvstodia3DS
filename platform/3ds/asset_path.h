#ifndef CVSTODIA_ASSET_PATH_H
#define CVSTODIA_ASSET_PATH_H

#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

/* fallback_directory includes its trailing slash. */
static inline bool asset_path(char *out, size_t capacity, const char *launch_path,
                              const char *fallback_directory, const char *filename)
{
    const char *directory = fallback_directory;
    size_t length = strlen(directory);
    const char *prefix = "";

    if (launch_path && (launch_path[0] == '/' || strncmp(launch_path, "sdmc:/", 6) == 0)) {
        directory = launch_path;
        length = (size_t)(strrchr(launch_path, '/') - launch_path) + 1;
        if (launch_path[0] == '/')
            prefix = "sdmc:";
    }

    if (length >= capacity || length > INT_MAX)
        return false;
    const int written = snprintf(out, capacity, "%s%.*s%s", prefix, (int)length,
                                 directory, filename);
    return written >= 0 && (size_t)written < capacity;
}

#endif
