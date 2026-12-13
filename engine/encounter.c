#include "encounter.h"

#include <ctype.h>
#include <math.h>
#include <stdlib.h>

bool encounter_read(FILE *file, const CvcoRoom *room, CvlyPoint *feet)
{
    char text[96];
    const size_t length = fread(text, 1, sizeof(text) - 1, file);
    if (!length || !feof(file) || ferror(file))
        return false;
    text[length] = '\0';

    char *after_x, *after_y;
    const float x = strtof(text, &after_x);
    if (after_x == text || !isfinite(x) || !isspace((unsigned char)*after_x))
        return false;
    const float y = strtof(after_x, &after_y);
    if (after_y == after_x || !isfinite(y))
        return false;
    while (isspace((unsigned char)*after_y))
        ++after_y;
    if (after_y != text + length)
        return false;

    const CvcoRoom spawn = {.spawn_x = x, .spawn_y = y, .count = room->count, .shapes = room->shapes};
    const Player anchor = movement_spawn(&spawn, MOVEMENT_PC);
    if (!anchor.grounded)
        return false;
    *feet = (CvlyPoint){(float)anchor.x, (float)anchor.y};
    return true;
}
