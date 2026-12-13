#ifndef CVSTODIA_ZONE_H
#define CVSTODIA_ZONE_H

#include "movement.h"

#define ZONE_NONE SIZE_MAX
enum { ZONE_DOOR_TOLERANCE = 2 };

typedef struct { const char *id; } ZoneRoom;
typedef struct { size_t room; const char *id; CvlyPoint feet; int facing; } ZoneEntry;
typedef struct { size_t room, destination; float left, right, floor; bool key; } ZoneDoor;
typedef struct { size_t room; const char *id; CvlyPoint feet; int facing; } ZoneEnemy;
typedef enum { ZONE_TONIC, ZONE_KEY, ZONE_ITEM_TYPES } ZoneItemType;
typedef struct { size_t room; const char *id; CvlyPoint feet; ZoneItemType type; bool after_clear; } ZoneItem;

typedef struct {
    char *source;
    size_t start, finish, room_count, entry_count, door_count, enemy_count, item_count;
    ZoneRoom *rooms;
    ZoneEntry *entries;
    ZoneDoor *doors;
    ZoneEnemy *enemies;
    ZoneItem *items;
} Zone;

/* On success the zone owns its records and identifiers. The error buffer includes the failing line when applicable. */
bool zone_read(FILE *file, Zone *zone, char *error, size_t capacity);
void zone_free(Zone *zone);
/* Validate collision-dependent anchors at destination load time, before replacing the current room. */
const char *zone_check_room(const Zone *zone, size_t room, const CvcoRoom *collision);

#endif
