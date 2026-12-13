#include "zone.h"

#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { MAX_FIELDS = 8 };
typedef enum { HEADER, START, ROOM, ENTRY, DOOR, ENEMY, ITEM, FINISH, RECORD_TYPES } RecordType;
typedef struct { RecordType type; size_t line; char *field[MAX_FIELDS]; } Record;
static const struct { const char *name; size_t fields; } records[] = {
    {"CVZONE", 2}, {"start", 2}, {"room", 2}, {"entry", 6}, {"door", 8},
    {"enemy", 6}, {"item", 7}, {"finish", 2}
};

static bool identifier(const char *name)
{
    for (const char *p = name; *p; ++p)
        if (!(*p >= 'a' && *p <= 'z') && !(*p >= '0' && *p <= '9') && *p != '_')
            return false;
    return *name != '\0';
}

static bool coordinate(const char *str, float *out)
{
    char *end;
    errno = 0;
    const float number = strtof(str, &end);
    if (end == str || *end || errno == ERANGE || !isfinite(number))
        return false;
    *out = number;
    return true;
}

static bool point(char *const *field, CvlyPoint *out)
{
    return coordinate(field[0], &out->x) && coordinate(field[1], &out->y);
}

static bool facing(const char *str, int *out)
{
    if (strcmp(str, "1") == 0)
        *out = 1;
    else if (strcmp(str, "-1") == 0)
        *out = -1;
    else
        return false;
    return true;
}

static size_t room_index(const Zone *zone, const char *id)
{
    for (size_t i = 0; i < zone->room_count; ++i)
        if (strcmp(zone->rooms[i].id, id) == 0)
            return i;
    return ZONE_NONE;
}

static size_t entry_index(const Zone *zone, size_t room, const char *id)
{
    for (size_t i = 0; i < zone->entry_count; ++i)
        if (zone->entries[i].room == room && strcmp(zone->entries[i].id, id) == 0)
            return i;
    return ZONE_NONE;
}

static size_t tokenize(char *line, char **fields)
{
    size_t count = 0;
    while (*line) {
        while (isspace((unsigned char)*line))
            ++line;
        if (!*line)
            break;
        if (count == MAX_FIELDS)
            return MAX_FIELDS + 1;
        fields[count++] = line;
        while (*line && !isspace((unsigned char)*line))
            ++line;
        if (*line)
            *line++ = '\0';
    }
    return count;
}

static const char *add_record(Zone *zone, const Record *record)
{
    char *const *f = record->field;
    if (record->type == HEADER)
        return strcmp(f[1], "1") ? "Version CVZONE invalida" : NULL;
    if (record->type == ROOM) {
        if (!identifier(f[1]) || room_index(zone, f[1]) != ZONE_NONE)
            return "ID de sala invalido o duplicado";
        zone->rooms[zone->room_count++] = (ZoneRoom){f[1]};
        return NULL;
    }
    const size_t room = room_index(zone, f[1]);
    if (room == ZONE_NONE)
        return "Referencia a sala desconocida";
    switch (record->type) {
    case START:
        zone->start = room;
        break;
    case FINISH:
        zone->finish = room;
        break;
    case ENTRY: {
        ZoneEntry entry = {.room = room, .id = f[2]};
        if (!identifier(entry.id) || entry_index(zone, room, entry.id) != ZONE_NONE ||
            !point(f + 3, &entry.feet) || !facing(f[5], &entry.facing))
            return "Entrada invalida o duplicada";
        zone->entries[zone->entry_count++] = entry;
        break;
    }
    case DOOR: {
        const size_t target = room_index(zone, f[5]);
        ZoneDoor door = {.room = room, .destination = entry_index(zone, target, f[6]), .key = strcmp(f[7], "key") == 0};
        if (door.destination == ZONE_NONE || (!door.key && strcmp(f[7], "free")) ||
            !coordinate(f[2], &door.left) || !coordinate(f[3], &door.right) || !coordinate(f[4], &door.floor) ||
            door.left >= door.right)
            return "Umbral, destino o condicion de puerta invalido";
        for (size_t i = 0; i < zone->door_count; ++i) {
            const ZoneDoor old = zone->doors[i];
            if (old.room == room && old.left <= door.right && door.left <= old.right &&
                fabs((double)old.floor - door.floor) <= 2 * ZONE_DOOR_TOLERANCE)
                return "Umbrales de puertas solapados";
        }
        zone->doors[zone->door_count++] = door;
        break;
    }
    case ENEMY: {
        ZoneEnemy enemy = {.room = room, .id = f[2]};
        if (!identifier(enemy.id) || !point(f + 3, &enemy.feet) || !facing(f[5], &enemy.facing))
            return "Encuentro invalido";
        for (size_t i = 0; i < zone->enemy_count; ++i)
            if (zone->enemies[i].room == room || strcmp(zone->enemies[i].id, enemy.id) == 0)
                return "Encuentro duplicado";
        zone->enemies[zone->enemy_count++] = enemy;
        break;
    }
    case ITEM: {
        ZoneItem item = {.room = room, .id = f[2], .type = ZONE_TONIC, .after_clear = strcmp(f[6], "after_clear") == 0};
        if (strcmp(f[3], "key") == 0)
            item.type = ZONE_KEY;
        else if (strcmp(f[3], "tonic"))
            return "Tipo de item desconocido";
        if (!identifier(item.id) || !point(f + 4, &item.feet) || (!item.after_clear && strcmp(f[6], "always")))
            return "Item invalido";
        for (size_t i = 0; i < zone->item_count; ++i)
            if (strcmp(zone->items[i].id, item.id) == 0)
                return "ID de item duplicado";
        zone->items[zone->item_count++] = item;
        break;
    }
    default:
        return "Registro desconocido";
    }
    return NULL;
}

static void visit(const Zone *zone, bool *seen, bool key, bool reverse)
{
    bool changed;
    do {
        changed = false;
        for (size_t i = 0; i < zone->door_count; ++i) {
            const ZoneDoor door = zone->doors[i];
            const size_t dest = zone->entries[door.destination].room;
            const size_t from = reverse ? dest : door.room, to = reverse ? door.room : dest;
            if (seen[from] && !seen[to] && (key || !door.key)) {
                seen[to] = true;
                changed = true;
            }
        }
    } while (changed);
}

static const char *check_route(const Zone *zone)
{
    bool *seen = calloc(zone->room_count, sizeof(*seen));
    if (!seen)
        return "Memoria insuficiente para validar ruta";
    const char *error = NULL;
    seen[zone->start] = true;
    visit(zone, seen, false, false);
    bool has_key = false;
    for (size_t i = 0; i < zone->item_count; ++i) {
        const ZoneItem item = zone->items[i];
        bool has_enemy = false;
        for (size_t j = 0; j < zone->enemy_count; ++j)
            has_enemy |= zone->enemies[j].room == item.room;
        if (item.after_clear && !has_enemy) {
            error = "Item after_clear sin encuentro";
            break;
        }
        has_key |= item.type == ZONE_KEY && seen[item.room];
    }
    for (size_t i = 0; !error && i < zone->door_count; ++i)
        if (zone->doors[i].key && !has_key)
            error = "La llave debe poder recogerse antes de la puerta";
    if (!error) {
        visit(zone, seen, has_key, false);
        for (size_t i = 0; i < zone->room_count; ++i)
            if (!seen[i])
                error = "Sala sin ruta de ida";
        memset(seen, 0, zone->room_count * sizeof(*seen));
        seen[zone->start] = true;
        visit(zone, seen, has_key, true);
        for (size_t i = 0; i < zone->room_count; ++i)
            if (!seen[i])
                error = "Sala sin ruta de vuelta";
    }
    free(seen);
    return error;
}

static const char *parse(FILE *file, Zone *zone, Record **list, size_t *line)
{
    if (fseek(file, 0, SEEK_END) != 0)
        return "No se pudo leer zone.txt";
    const long length = ftell(file);
    if (length <= 0 || (uintmax_t)length >= SIZE_MAX || fseek(file, 0, SEEK_SET) != 0)
        return "Tamano de zone.txt invalido";
    const size_t bytes = (size_t)length;
    zone->source = malloc(bytes + 1);
    if (!zone->source)
        return "Memoria insuficiente para zone.txt";
    if (fread(zone->source, 1, bytes, file) != bytes || memchr(zone->source, '\0', bytes))
        return "Contenido de zone.txt invalido";
    zone->source[bytes] = '\0';

    size_t capacity = 0, count = 0, totals[RECORD_TYPES] = {0};
    char *next = zone->source;
    do {
        char *start = next;
        next = strchr(start, '\n');
        if (next)
            *next++ = '\0';
        Record row = {.line = ++*line};
        const size_t fields = tokenize(start, row.field);
        if (!fields)
            continue;
        while (row.type < RECORD_TYPES && strcmp(row.field[0], records[row.type].name))
            ++row.type;
        if (row.type == RECORD_TYPES || fields != records[row.type].fields || (row.type == HEADER) != (count == 0))
            return "Registro o cabecera CVZONE invalido";
        if (count == capacity) {
            if (capacity > SIZE_MAX / sizeof(row) / 2)
                return "Demasiados registros";
            capacity = capacity ? capacity * 2 : 32;
            Record *larger = realloc(*list, capacity * sizeof(row));
            if (!larger)
                return "Memoria insuficiente para registros";
            *list = larger;
        }
        (*list)[count++] = row;
        ++totals[row.type];
    } while (next);

    *line = 0;
    if (totals[START] != 1 || totals[FINISH] != 1 || !totals[ROOM])
        return "Se requiere un start, un finish y al menos una sala";
    zone->rooms = calloc(totals[ROOM], sizeof(*zone->rooms));
    zone->entries = calloc(totals[ENTRY], sizeof(*zone->entries));
    zone->doors = calloc(totals[DOOR], sizeof(*zone->doors));
    zone->enemies = calloc(totals[ENEMY], sizeof(*zone->enemies));
    zone->items = calloc(totals[ITEM], sizeof(*zone->items));
    if (!zone->rooms || (totals[ENTRY] && !zone->entries) || (totals[DOOR] && !zone->doors) ||
        (totals[ENEMY] && !zone->enemies) || (totals[ITEM] && !zone->items))
        return "Memoria insuficiente para la zona";
    static const RecordType order[] = {HEADER, ROOM, ENTRY, START, FINISH, DOOR, ENEMY, ITEM};
    for (size_t type = 0; type < sizeof(order) / sizeof(*order); ++type)
        for (size_t i = 0; i < count; ++i)
            if ((*list)[i].type == order[type]) {
                const char *error = add_record(zone, &(*list)[i]);
                if (error) {
                    *line = (*list)[i].line;
                    return error;
                }
            }
    return check_route(zone);
}

bool zone_read(FILE *file, Zone *zone, char *error, size_t capacity)
{
    Zone parsed = {0};
    Record *list = NULL;
    size_t line = 0;
    const char *message = parse(file, &parsed, &list, &line);
    free(list);
    if (message) {
        if (line)
            snprintf(error, capacity, "Linea %zu: %s", line, message);
        else
            snprintf(error, capacity, "%s", message);
        zone_free(&parsed);
        return false;
    }
    *zone = parsed;
    return true;
}

void zone_free(Zone *zone)
{
    free(zone->source);
    free(zone->rooms);
    free(zone->entries);
    free(zone->doors);
    free(zone->enemies);
    free(zone->items);
    *zone = (Zone){0};
}

const char *zone_check_room(const Zone *zone, size_t room, const CvcoRoom *collision)
{
    if (!movement_supported(collision, collision->spawn_x, collision->spawn_y, 0))
        return "Aparicion CVCO sin apoyo o espacio";
    for (size_t i = 0; i < zone->entry_count; ++i) {
        const ZoneEntry e = zone->entries[i];
        if (e.room == room && !movement_supported(collision, e.feet.x, e.feet.y, 0))
            return "Entrada sin apoyo o espacio";
    }
    for (size_t i = 0; i < zone->enemy_count; ++i) {
        const ZoneEnemy e = zone->enemies[i];
        if (e.room == room && !movement_supported(collision, e.feet.x, e.feet.y, 0))
            return "Encuentro sin apoyo o espacio";
    }
    for (size_t i = 0; i < zone->door_count; ++i) {
        const ZoneDoor d = zone->doors[i];
        if (d.room != room)
            continue;
        const double center = ((double)d.left + d.right) / 2;
        if (!movement_supported(collision, center, d.floor, ZONE_DOOR_TOLERANCE) &&
            !movement_supported(collision, d.left, d.floor, ZONE_DOOR_TOLERANCE) &&
            !movement_supported(collision, d.right, d.floor, ZONE_DOOR_TOLERANCE))
            return "Umbral de puerta sin apoyo o espacio";
    }
    return NULL;
}
