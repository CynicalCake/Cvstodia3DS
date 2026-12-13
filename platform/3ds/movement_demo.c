#include <3ds.h>
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdlib.h>

#include "asset_path.h"
#include "cvan.h"
#include "cvsm.h"
#include "movement.h"
#include "player_animation.h"
#include "room_view.h"

enum { PAD_DEAD_ZONE = 12, PAD_FULL = 156, PLAYER_DRAW_ITEMS = 4 };
#ifdef CVSTODIA_COMBAT_DEMO
#include "combat.h"
#ifdef CVSTODIA_M6_DEMO
#include "m6.h"
enum { DEMO_DRAW_ITEMS = PLAYER_DRAW_ITEMS + 1 + 4 * 4 + 3 };
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m6/";
static const char demo_title[] = "Cvstodia3DS M6";
static const char demo_controls[] =
    "Cruceta arriba: puerta | Y ataque\nX cajas | SELECT reinicia | START sale\nCircle Pad mueve | A salto | B desliza";
static const char *const room_directories[] = {"room-a", "room-b"};
#elif defined(CVSTODIA_M7_DEMO)
#include "encounter.h"
enum { DEMO_DRAW_ITEMS = PLAYER_DRAW_ITEMS + 1 + 4 * 4 + 3 };
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m7/";
static const char demo_title[] = "Cvstodia3DS M7";
static const char demo_controls[] =
    "Circle Pad mueve | A salto | B desliza\nY ataque | X cajas\nSELECT reinicia | START sale";
#else
enum { DEMO_DRAW_ITEMS = PLAYER_DRAW_ITEMS + 1 + 4 * 4 };
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m4/";
static const char demo_title[] = "Cvstodia3DS M4";
static const char demo_controls[] =
    "Y ataque | X cajas\nSELECT reinicia | START sale\nCircle Pad mueve | A salto | B desliza";
#endif
#else
enum { DEMO_DRAW_ITEMS = PLAYER_DRAW_ITEMS };
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m3/";
static const char demo_title[] = "Cvstodia3DS M3";
static const char demo_controls[] = "Circle Pad mueve | A salto | B desliza\nX colisiones | SELECT reinicia\nSTART sale";
#endif

typedef struct {
    CvcoRoom collision;
    CvlyRoom visual;
    RoomPage *pages;
    size_t texture_bytes;
} SceneRoom;

typedef struct {
    CvanAtlas animation;
    RoomPage page;
} ActorAtlas;

typedef struct {
    SceneRoom room;
    RoomPage sprite;
    CvsmDescriptor sprite_descriptor;
    ActorAtlas player;
#ifdef CVSTODIA_M7_DEMO
    ActorAtlas enemy;
    CvlyPoint enemy_feet;
#endif
} Scene;

#ifdef CVSTODIA_M6_DEMO
typedef M6Run Demo;
typedef struct {
    char file[32];
    const char *error;
    size_t shared_bytes, peak_bytes;
    u64 elapsed;
    bool locked;
} RoomStatus;
#else
typedef struct {
    Player player;
    PlayerAnimation animation;
#ifdef CVSTODIA_COMBAT_DEMO
    Combat combat;
#endif
} Demo;
#endif

typedef struct {
    u64 last_frame, total_ticks, worst_ticks, last_ticks;
    u32 intervals, peak_pieces;
} FrameStats;

static bool data_path(char *path, size_t capacity, const char *launch_path, const char *name)
{
    return asset_path(path, capacity, launch_path, fallback_directory, name);
}

static const char *load_collision(SceneRoom *room, const char *launch_path, const char *filename)
{
    static const char *const errors[] = {
        [CVCO_IO] = "Error de lectura CVCO.",
        [CVCO_SIZE] = "Tamano CVCO incorrecto.",
        [CVCO_HEADER] = "Cabecera o spawn CVCO invalido.",
        [CVCO_MEMORY] = "Memoria insuficiente para CVCO.",
        [CVCO_SHAPE] = "Geometria CVCO invalida."
    };
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, filename))
        return "Ruta de room.cvco demasiado larga.";
#ifndef CVSTODIA_M6_DEMO
    printf("Colision\n%s\n", path);
#endif
    FILE *file = fopen(path, "rb");
    if (!file)
        return strerror(errno);
    const CvcoResult result = cvco_read(file, &room->collision);
    fclose(file);
    return result == CVCO_OK ? NULL : errors[result];
}

static const char *load_visual(SceneRoom *room, const char *launch_path, const char *filename)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, filename))
        return "Ruta de room.cvly demasiado larga.";
    FILE *file = fopen(path, "rb");
#ifndef CVSTODIA_COMBAT_DEMO
    if (!file && errno == ENOENT) {
        room->visual = (CvlyRoom){.reference = {200, 144}, .min = {200, 108}, .max = {320, 180}};
        printf("Vista de colisiones (sin CVLY)\n");
        return NULL;
    }
#endif
#ifndef CVSTODIA_M6_DEMO
    printf("Arte\n%s\n", path);
#endif
    if (!file)
        return strerror(errno);
    const CvlyResult result = cvly_read(file, &room->visual);
    fclose(file);
    return result == CVLY_OK ? NULL : room_view_error(result);
}

static void free_room(SceneRoom *room)
{
    room_view_free_pages(room->pages, room->visual.page_count);
    cvly_free(&room->visual);
    cvco_free(&room->collision);
    *room = (SceneRoom){0};
}

#ifdef CVSTODIA_M6_DEMO
static const char *load_room(SceneRoom *room, const char *launch_path, M6Room id, RoomStatus *status)
{
    const char *dir = room_directories[id];
    snprintf(status->file, sizeof(status->file), "%s/room.cvco", dir);
    const char *error = load_collision(room, launch_path, status->file);
    if (error)
        return error;

    snprintf(status->file, sizeof(status->file), "%s/room.cvly", dir);
    error = load_visual(room, launch_path, status->file);
    if (error)
        return error;
    const uint64_t capacity = (uint64_t)room->collision.count * 4 + room->visual.piece_count + DEMO_DRAW_ITEMS;
    if (capacity > ROOM_VIEW_MAX_IMAGES)
        return "Demasiados elementos en la sala.";

    room->pages = calloc(room->visual.page_count, sizeof(*room->pages));
    if (!room->pages)
        return "Memoria insuficiente para las paginas.";
    unsigned failed_page = 0;
    error = room_view_load_pages(&room->visual, room->pages, launch_path, fallback_directory,
                                 &room->texture_bytes, dir, &failed_page);
    if (error)
        snprintf(status->file, sizeof(status->file), "%s/page-%u.t3x", dir, failed_page);
    else
        status->file[0] = '\0';
    return error;
}

static bool change_room(SceneRoom *room, Demo *demo, const char *launch_path, bool reset, RoomStatus *status)
{
    status->locked = false;
    status->file[0] = '\0';
    status->error = NULL;
    if (reset && demo->room == M6_CLOISTER) {
        *demo = m6_reset(&room->collision);
        return true;
    }

    const u64 start = svcGetSystemTick();
    SceneRoom destination = {0};
    C3D_FrameSync();
    status->error = load_room(&destination, launch_path, m6_other_room(demo->room), status);
    const size_t peak = room->texture_bytes + destination.texture_bytes + status->shared_bytes;
    if (peak > status->peak_bytes)
        status->peak_bytes = peak;
    if (status->error) {
        free_room(&destination);
        return false;
    }

    free_room(room);
    *room = destination;
    if (reset)
        *demo = m6_reset(&room->collision);
    else
        m6_enter(demo, &room->collision);
    status->elapsed = svcGetSystemTick() - start;
    return true;
}
#endif

#if !defined(CVSTODIA_COMBAT_DEMO) || defined(CVSTODIA_M7_DEMO)
static const char *load_sprite(Scene *scene, const char *launch_path, size_t *texture_bytes)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, "sprite.cvsm"))
        return "Ruta de sprite.cvsm demasiado larga.";
    FILE *file = fopen(path, "rb");
    if (!file) {
        const int error = errno;
        printf("%s\n", path);
        return strerror(error);
    }
    uint8_t bytes[CVSM_SIZE + 1];
    const size_t size = fread(bytes, 1, sizeof(bytes), file);
    const bool failed = ferror(file);
    fclose(file);
    if (failed || !cvsm_decode(bytes, size, &scene->sprite_descriptor)) {
        printf("%s\n", path);
        return "Error al leer sprite.cvsm v1.";
    }

    if (!data_path(path, sizeof(path), launch_path, "sprite.t3x"))
        return "Ruta de sprite.t3x demasiado larga.";
    scene->sprite.required_images = 1;
    const char *error = room_view_load_page(path, &scene->sprite, texture_bytes);
    if (error) {
        printf("%s\n", path);
        return error;
    }
    const C2D_Image image = C2D_SpriteSheetGetImage(scene->sprite.sheet, 0);
    if (C2D_SpriteSheetCount(scene->sprite.sheet) != 1 ||
        image.subtex->width != scene->sprite_descriptor.crop_width ||
        image.subtex->height != scene->sprite_descriptor.crop_height)
        return "La hoja sprite.t3x no coincide con CVSM.";
    if (scene->sprite_descriptor.pixels_per_unit != 32.0f)
        return "Se requiere el sprite M1 a 32 PPU.";
    return NULL;
}
#endif

static const char *load_atlas(ActorAtlas *atlas, const char *launch_path, const char *descriptor, const char *texture,
                              unsigned required_poses, bool optional, size_t *texture_bytes)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, descriptor))
        return "Ruta de CVAN demasiado larga.";
    FILE *file = fopen(path, "rb");
    if (!file && optional && errno == ENOENT)
        return NULL;
    if (!file) {
        const int error = errno;
        puts(descriptor);
        return strerror(error);
    }
    const bool loaded = cvan_read(file, &atlas->animation);
    fclose(file);
    if (!loaded) {
        puts(descriptor);
        return "Descriptor CVAN v1 invalido.";
    }
    for (unsigned i = 0; i < CVAN_CLIP_COUNT; ++i) {
        if ((required_poses & (1u << i)) && !atlas->animation.clips[i].count) {
            puts(descriptor);
            return "Faltan poses requeridas en CVAN.";
        }
    }

    if (!data_path(path, sizeof(path), launch_path, texture))
        return "Ruta de atlas T3X demasiado larga.";
    for (uint16_t i = 0; i < atlas->animation.count; ++i) {
        const size_t required = (size_t)atlas->animation.frames[i].subtexture + 1;
        if (required > atlas->page.required_images)
            atlas->page.required_images = required;
    }
    const char *error = room_view_load_page(path, &atlas->page, texture_bytes);
    if (error) {
        printf("%s\n", path);
        return error;
    }
    for (uint16_t i = 0; i < atlas->animation.count; ++i) {
        const CvanFrame *frame = &atlas->animation.frames[i];
        const C2D_Image image = C2D_SpriteSheetGetImage(atlas->page.sheet, frame->subtexture);
        if (image.subtex->width != frame->width || image.subtex->height != frame->height) {
            printf("%s\n", texture);
            return "Las dimensiones T3X no coinciden con CVAN.";
        }
    }
    return NULL;
}

#ifdef CVSTODIA_M7_DEMO
static const char *load_encounter(Scene *scene, const char *launch_path, size_t *texture_bytes)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, "encounter.txt"))
        return "Ruta de encounter.txt demasiado larga.";
    FILE *file = fopen(path, "rb");
    if (!file)
        return errno == ENOENT ? NULL : strerror(errno);
    const bool loaded = encounter_read(file, &scene->room.collision, &scene->enemy_feet);
    fclose(file);
    if (!loaded)
        return "Punto de encuentro invalido en encounter.txt.";

    const unsigned enemy_poses = ((1u << CVAN_CLIP_COUNT) - 1) ^ ((1u << CVAN_TARGET_IDLE) - 1);
    return load_atlas(&scene->enemy, launch_path, "enemy.cvan", "enemy.t3x", enemy_poses, false, texture_bytes);
}
#endif

static float pad_axis(int axis, MovementMode mode)
{
    const int magnitude = abs(axis);
    const int dead_zone = mode == MOVEMENT_PC ? 0 : PAD_DEAD_ZONE;
    if (magnitude <= dead_zone)
        return 0.0f;
    const float value = (float)(magnitude - dead_zone) / (PAD_FULL - dead_zone);
    return copysignf(fminf(value, 1.0f), (float)axis);
}

static CvlyPoint world_to_screen(CvlyPoint camera, double x, double y)
{
    return (CvlyPoint){
        (float)(CVLY_VIEW_WIDTH / 2.0 + (x - camera.x) * CVLY_VIEW_SCALE),
        (float)(CVLY_VIEW_TOP + CVLY_VIEW_HEIGHT / 2.0 + (y - camera.y) * CVLY_VIEW_SCALE)
    };
}

static bool clip_axis(double start, double delta, double center, double half_span, double *first, double *last)
{
    if (delta == 0.0)
        return fabs(start - center) <= half_span;
    const double a = (center - half_span - start) / delta;
    const double b = (center + half_span - start) / delta;
    *first = fmax(*first, fmin(a, b));
    *last = fmin(*last, fmax(a, b));
    return *first < *last;
}

static bool draw_edge(CvlyPoint camera, double x0, double y0, double x1, double y1, u32 color)
{
    const double dx = x1 - x0, dy = y1 - y0;
    double first = 0.0, last = 1.0;
    if (!clip_axis(x0, dx, camera.x, CVLY_VIEW_WIDTH / (2.0 * CVLY_VIEW_SCALE), &first, &last) ||
        !clip_axis(y0, dy, camera.y, CVLY_VIEW_HEIGHT / (2.0 * CVLY_VIEW_SCALE), &first, &last))
        return true;
    const CvlyPoint a = world_to_screen(camera, x0 + first * dx, y0 + first * dy);
    const CvlyPoint b = world_to_screen(camera, x0 + last * dx, y0 + last * dy);
    if (a.x == b.x && a.y == b.y)
        return true;
    return C2D_DrawLine(a.x, a.y, color, b.x, b.y, color, 1.0f, 0.5f);
}

static bool draw_collision(const CvcoRoom *room, CvlyPoint camera)
{
    const u32 solid = C2D_Color32(82, 206, 169, 255);
    const u32 platform = C2D_Color32(255, 204, 94, 255);
    const u32 ramp = C2D_Color32(233, 145, 251, 255);
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape shape = room->shapes[i];
        const double x0 = shape.x0, x1 = shape.x1, y0 = shape.y0, y1 = shape.y1;
        if (shape.type == CVCO_SOLID) {
            if (!draw_edge(camera, x0, y0, x1, y0, solid) || !draw_edge(camera, x1, y0, x1, y1, solid) ||
                !draw_edge(camera, x1, y1, x0, y1, solid) || !draw_edge(camera, x0, y1, x0, y0, solid))
                return false;
        } else if (!draw_edge(camera, x0, y0, x1, y1, shape.type == CVCO_PLATFORM ? platform : ramp)) {
            return false;
        }
    }
    return true;
}

static bool draw_actor_image(CvlyPoint camera, const Player *actor, C2D_Image image, CvsmPoint offset)
{
    const double x = player_sprite_left(actor, offset.x, image.subtex->width), y = actor->y + offset.y;
    if (x + image.subtex->width < camera.x - 320.0 || x > camera.x + 320.0 ||
        y + image.subtex->height < camera.y - 180.0 || y > camera.y + 180.0)
        return true;
    const CvlyPoint origin = world_to_screen(camera, x, y);
    return C2D_DrawImageAt(image, origin.x, origin.y, 0.5f, NULL,
                           CVLY_VIEW_SCALE * actor->facing, CVLY_VIEW_SCALE);
}

static bool draw_actor_frame(const ActorAtlas *atlas, const Player *actor, CvlyPoint camera, const CvanFrame *frame)
{
    const C2D_Image image = C2D_SpriteSheetGetImage(atlas->page.sheet, frame->subtexture);
    return draw_actor_image(camera, actor, image, (CvsmPoint){frame->offset_x, frame->offset_y});
}

static bool draw_player(const Scene *scene, const Player *player, CvlyPoint camera, const CvanFrame *frame)
{
    if (frame)
        return draw_actor_frame(&scene->player, player, camera, frame);
    if (scene->sprite.sheet)
        return draw_actor_image(camera, player, C2D_SpriteSheetGetImage(scene->sprite.sheet, 0),
                                cvsm_draw_origin(&scene->sprite_descriptor, 0, 0));

    CvlyPoint body;
    const CvlyLayer middle = {.parallax = {1, 1}};
    const CvlyProjection projection = cvly_projection(&scene->room.visual, &middle, camera);
    const CvlyPoint top_left = {(float)(player->x - PLAYER_WIDTH / 2.0), (float)(player->y - PLAYER_HEIGHT)};
    if (!cvly_project(&projection, top_left, PLAYER_WIDTH, PLAYER_HEIGHT, &body))
        return true;
    const u32 color = player->slide_steps ? C2D_Color32(255, 173, 94, 255) : C2D_Color32(94, 164, 255, 255);
    const float width = PLAYER_WIDTH * CVLY_VIEW_SCALE, height = PLAYER_HEIGHT * CVLY_VIEW_SCALE;
    return C2D_DrawRectSolid(body.x, body.y, 0.5f, width, height, color);
}

#ifdef CVSTODIA_COMBAT_DEMO
static const CvanPose attack_poses[] = {
    [COMBAT_WINDUP] = CVAN_WINDUP, [COMBAT_ACTIVE] = CVAN_ACTIVE, [COMBAT_RECOVERY] = CVAN_RECOVERY
};
static const CvanPose counter_poses[] = {
    CVAN_TARGET_IDLE, CVAN_TARGET_HIT, CVAN_TARGET_WINDUP, CVAN_TARGET_ACTIVE, CVAN_TARGET_RECOVERY
};

static const CvanFrame *combat_frame(const ActorAtlas *atlas, CvanPose pose, CombatAction action)
{
    const uint64_t elapsed = action.steps ? (action.steps - 1) * UINT64_C(1000000) / MOVEMENT_HZ : 0;
    return cvan_frame(&atlas->animation, pose, elapsed);
}

static bool draw_target(const ActorAtlas *atlas, const Combat *combat, CvlyPoint camera)
{
    const Player target = {.x = combat->target_feet.x, .y = combat->target_feet.y, .facing = combat->counter_facing};
    const CvanPose pose = combat->target_hp ? counter_poses[combat->counter.phase] : CVAN_TARGET_DOWN;
    return draw_actor_frame(atlas, &target, camera, combat_frame(atlas, pose, combat->counter));
}

static bool draw_box(CvlyPoint camera, CombatBox box, u32 color)
{
    return draw_edge(camera, box.left, box.top, box.right, box.top, color) &&
           draw_edge(camera, box.right, box.top, box.right, box.bottom, color) &&
           draw_edge(camera, box.right, box.bottom, box.left, box.bottom, color) &&
           draw_edge(camera, box.left, box.bottom, box.left, box.top, color);
}

static bool draw_combat_boxes(const Demo *demo, CvlyPoint camera)
{
    const Player *player = &demo->player;
    const Combat *combat = &demo->combat;
    const u32 player_hurt = C2D_Color32(103, 204, 255, 255), target_hurt = C2D_Color32(244, 136, 236, 255);
    const u32 attack = C2D_Color32(255, 237, 140, 255), counter = C2D_Color32(255, 102, 96, 255);
    return (!combat->player_hp || draw_box(camera, combat_player_hurtbox(player), player_hurt)) &&
           (!combat->target_hp || draw_box(camera, combat_target_hurtbox(combat), target_hurt)) &&
           (combat->attack.phase != COMBAT_ACTIVE ||
            draw_box(camera, combat_player_hitbox(player, combat->attack_facing), attack)) &&
           (combat->counter.phase != COMBAT_ACTIVE || draw_box(camera, combat_target_hitbox(combat), counter));
}
#endif

#ifdef CVSTODIA_M6_DEMO
static bool draw_door(const Demo *demo, CvlyPoint camera)
{
    const M6Door door = m6_doors[demo->room];
    const bool open = demo->room == M6_VESTIBULE || !demo->combat.target_hp;
    const u32 color = open ? C2D_Color32(116, 232, 206, 255) : C2D_Color32(240, 175, 101, 255);
    const double top = door.floor - 48;
    return draw_edge(camera, door.left, door.floor, door.left, top, color) &&
           draw_edge(camera, door.left, top, door.right, top, color) &&
           draw_edge(camera, door.right, top, door.right, door.floor, color);
}
#endif

#ifdef CVSTODIA_M7_DEMO
static bool draw_fallback_slash(CvlyPoint camera, const Player *actor, unsigned steps)
{
    const double x = actor->x, y = actor->y;
    const int facing = actor->facing;
    const double sweep = steps * 1.5;
    const u32 edge = C2D_Color32(255, 239, 192, 255);
    const u32 trail = C2D_Color32(238, 166, 91, 220);
    return draw_edge(camera, x + 14 * facing, y - 28 + sweep, x + 38 * facing, y - 23 + sweep, edge) &&
           draw_edge(camera, x + 38 * facing, y - 23 + sweep, x + 28 * facing, y - 10 + sweep, edge) &&
           draw_edge(camera, x + 16 * facing, y - 25 + sweep, x + 32 * facing, y - 21 + sweep, trail);
}
#endif

static const CvanFrame *select_player_frame(const Scene *scene, const Demo *demo, Player *actor, CvanPose *pose)
{
    *actor = demo->player;
    *pose = demo->animation.pose;
#ifdef CVSTODIA_COMBAT_DEMO
    const Combat *combat = &demo->combat;
    if (!combat->player_hp) {
        *pose = CVAN_DOWN;
        return combat_frame(&scene->player, *pose, combat->attack);
    }
    if (combat->attack.phase != COMBAT_IDLE) {
        actor->facing = combat->attack_facing;
        *pose = attack_poses[combat->attack.phase];
        return combat_frame(&scene->player, *pose, combat->attack);
    }
#endif
    return player_animation_frame(&scene->player.animation, demo->animation);
}

static bool draw_scene(const Scene *scene, const Demo *demo, CvlyPoint camera, const Player *actor,
                       const CvanFrame *frame, bool overlay, u32 *drawn)
{
#ifndef CVSTODIA_COMBAT_DEMO
    (void)demo;
#endif
    const CvlyRoom *room = &scene->room.visual;
    /* The final layer of both M2 packages is in front of the player. */
    const unsigned actor_layer = room->layer_count > 1 ? room->layer_count - 1 : room->layer_count;
    for (unsigned i = 0; i <= room->layer_count; ++i) {
        if (i == actor_layer) {
#ifdef CVSTODIA_COMBAT_DEMO
#ifdef CVSTODIA_M6_DEMO
            if (!draw_door(demo, camera))
                return false;
            if (demo->room == M6_CLOISTER && !draw_target(&scene->player, &demo->combat, camera))
#elif defined(CVSTODIA_M7_DEMO)
            if (scene->enemy.page.sheet && !draw_target(&scene->enemy, &demo->combat, camera))
#else
            if (!draw_target(&scene->player, &demo->combat, camera))
#endif
                return false;
#endif
            if (!draw_player(scene, actor, camera, frame))
                return false;
#ifdef CVSTODIA_M7_DEMO
            if (!frame && demo->combat.attack.phase == COMBAT_ACTIVE &&
                !draw_fallback_slash(camera, actor, demo->combat.attack.steps))
                return false;
#endif
        }
        if (i < room->layer_count && !room_view_draw_layer(room, &room->layers[i], scene->room.pages, camera, drawn))
            return false;
    }
    if (!overlay)
        return true;
#ifdef CVSTODIA_COMBAT_DEMO
#ifdef CVSTODIA_M7_DEMO
    if (scene->enemy.page.sheet && !draw_combat_boxes(demo, camera))
#else
    if (!draw_combat_boxes(demo, camera))
#endif
        return false;
#endif
    const u32 feet = C2D_Color32(255, 255, 255, 255);
    return draw_collision(&scene->room.collision, camera) &&
        draw_edge(camera, actor->x - 5, actor->y, actor->x + 5, actor->y, feet) &&
        draw_edge(camera, actor->x, actor->y - 5, actor->x, actor->y + 5, feet);
}

static void record_frame(FrameStats *stats, u64 end, u32 pieces)
{
    if (stats->last_frame) {
        stats->last_ticks = end - stats->last_frame;
        stats->total_ticks += stats->last_ticks;
        if (stats->last_ticks > stats->worst_ticks)
            stats->worst_ticks = stats->last_ticks;
        ++stats->intervals;
    }
    stats->last_frame = end;
    if (pieces > stats->peak_pieces)
        stats->peak_pieces = pieces;
}

static void show_stats(const Player *player, CvlyPoint camera, u32 pieces, const FrameStats *stats)
{
    printf("\x1b[19;1H\x1b[KPies %.1f, %.1f\n", player->x, player->y);
    const char *state = player->grounded ? (player->slide_steps ? "desliza" : "suelo") : "aire";
    printf("\x1b[K%s | V %.0f, %.0f\n", state, player->vx, player->vy);
    printf("\x1b[KCam %.1f, %.1f\n", camera.x, camera.y);
    printf("\x1b[KPiezas %" PRIu32 " | pico %" PRIu32 "\n", pieces, stats->peak_pieces);
    printf("\x1b[KIntervalos %" PRIu32 "\n", stats->intervals);
    if (stats->intervals) {
        const double avg_ms = (double)stats->total_ticks / CPU_TICKS_PER_MSEC / stats->intervals;
        printf("\x1b[KMedia %.2f ms | %.1f FPS\n", avg_ms, 1000.0 / avg_ms);
        printf("\x1b[KFrame %.2f ms | max %.2f ms\n",
               stats->last_ticks / CPU_TICKS_PER_MSEC, stats->worst_ticks / CPU_TICKS_PER_MSEC);
    } else {
#ifdef CVSTODIA_COMBAT_DEMO
        printf("\x1b[KMedia -- | -- FPS\n\x1b[KFrame -- | max --\n");
#else
        printf("\x1b[K\n\x1b[K");
#endif
    }
}

#ifndef CVSTODIA_M6_DEMO
static Demo spawn_demo(const Scene *scene, MovementMode mode)
{
    Demo demo = {.player = movement_spawn(&scene->room.collision, mode)};
    demo.animation.pose = player_pose(&demo.player);
#ifdef CVSTODIA_M7_DEMO
    demo.combat = combat_spawn_at(scene->enemy_feet);
#elif defined(CVSTODIA_COMBAT_DEMO)
    demo.combat = combat_spawn();
#endif
    return demo;
}
#endif

#ifdef CVSTODIA_M6_DEMO
static void show_room(const Scene *scene, const Demo *demo, const RoomStatus *status)
{
    const Combat *combat = &demo->combat;
    const bool cloister = demo->room == M6_CLOISTER;
    const bool open = !cloister || !combat->target_hp;
    static const char *const phases[] = {"Espera", "Reacciona", "Aviso", "Activo", "Recupera"};
    static const char *const results[] = {"--", "Impacto", "Fallo", "Derrota"};
    const char *target = combat->counter.phase == COMBAT_IDLE
        ? (combat->target_motion == COMBAT_TARGET_CHASE ? "Persigue" : "Patrulla")
        : phases[combat->counter.phase];
    if (!combat->target_hp)
        target = "Derrotado";

    printf("\x1b[7;1H\x1b[K%s | Puerta %s\n",
           cloister ? "A Claustro" : "B Vestibulo", open ? "abierta" : "cerrada");
    printf("\x1b[KVida %u/%u", combat->player_hp, COMBAT_PLAYER_HP);
    if (cloister)
        printf(" | Relicario %u/%u", combat->target_hp, COMBAT_TARGET_HP);
    putchar('\n');
    printf("\x1b[KAtaque %s | %s\n", phases[combat->attack.phase], results[combat->attack_result]);
    printf("\x1b[K");
    if (cloister)
        printf("Centinela %s | %s", target, results[combat->counter_result]);
    putchar('\n');
    printf("\x1b[KFormas %" PRIu32 " | CVAN %u cuadros\n", scene->room.collision.count,
           scene->player.animation.count);
    printf("\x1b[KTexturas sala %zu B\n", scene->room.texture_bytes);
    printf("\x1b[KAtlas %zu B | pico %zu B\n", status->shared_bytes, status->peak_bytes);
    printf("\x1b[KUltima carga %.2f ms\n", status->elapsed / CPU_TICKS_PER_MSEC);
    if (status->error) {
        printf("\x1b[KError: %s\n\x1b[K%.38s\n\x1b[KReintenta con arriba o SELECT\n", status->file, status->error);
    } else {
        const char *message = combat->player_hp ? "" : "Pulsa SELECT para reiniciar";
        if (status->locked && !open)
            message = "Puerta cerrada";
        printf("\x1b[K%s\n\x1b[K\n\x1b[K\n", message);
    }
}
#elif defined(CVSTODIA_COMBAT_DEMO)
static void show_combat(const Combat *combat, Combat *shown)
{
    if (combat->player_hp == shown->player_hp && combat->target_hp == shown->target_hp &&
        combat->attack.phase == shown->attack.phase && combat->counter.phase == shown->counter.phase &&
        combat->attack_result == shown->attack_result && combat->counter_result == shown->counter_result)
        return;
    *shown = *combat;
    static const char *const phases[] = {"Espera", "Reacciona", "Prepara", "Activo", "Recupera"};
    static const char *const results[] = {"--", "Impacto", "Fallo", "Derrota"};
    printf("\x1b[13;1H\x1b[KVida %u/%u | Blanco %u/%u\n", combat->player_hp, COMBAT_PLAYER_HP,
           combat->target_hp, COMBAT_TARGET_HP);
    printf("\x1b[KAtaque %s | %s\n", phases[combat->attack.phase], results[combat->attack_result]);
    printf("\x1b[KBlanco %s | %s\n", phases[combat->counter.phase], results[combat->counter_result]);
#ifdef CVSTODIA_M7_DEMO
    if (!combat->target_hp) {
        printf("\x1b[KEncuentro superado | SELECT reinicia\n");
        return;
    }
#endif
    printf("\x1b[K%s\n", combat->player_hp ? "" : "Pulsa SELECT para volver a probar");
}
#endif

#ifdef CVSTODIA_M7_DEMO
static void show_local_pose(const Scene *scene, CvanPose pose, const CvanFrame *frame)
{
    static const char *const names[] = {
        [CVAN_IDLE] = "Reposo", [CVAN_RUN] = "Carrera", [CVAN_JUMP] = "Salto",
        [CVAN_FALL] = "Caida", [CVAN_DASH] = "Desliza", [CVAN_WINDUP] = "Prepara",
        [CVAN_ACTIVE] = "Golpe", [CVAN_RECOVERY] = "Recupera", [CVAN_DOWN] = "Derrota"
    };
    if (frame) {
        const CvanClip clip = scene->player.animation.clips[pose];
        const unsigned index = (unsigned)(frame - scene->player.animation.frames) - clip.first + 1;
        printf("\x1b[11;1H\x1b[K%s | CVAN %u/%u\n", names[pose], index, clip.count);
    } else {
        printf("\x1b[11;1H\x1b[K%s | reserva sprite.t3x\n", names[pose]);
    }
}
#endif

#ifdef CVSTODIA_M6_DEMO
static const char *play_scene(C3D_RenderTarget *top, Scene *scene, const char *launch_path, RoomStatus *status)
#else
static const char *play_scene(C3D_RenderTarget *top, const Scene *scene)
#endif
{
#ifdef CVSTODIA_M6_DEMO
    const MovementMode mode = MOVEMENT_PC;
    Demo demo = m6_reset(&scene->room.collision);
#else
    const MovementMode mode = scene->room.visual.layer_count ? MOVEMENT_PC : MOVEMENT_FIXTURE;
    Demo demo = spawn_demo(scene, mode);
#endif
#ifdef CVSTODIA_M7_DEMO
    const bool combat_enabled = scene->enemy.page.sheet != NULL;
    CvanPose shown_pose = CVAN_CLIP_COUNT;
#endif
    MovementInput input = {0};
#ifdef CVSTODIA_COMBAT_DEMO
    bool overlay = false, attack_pressed = false;
#ifndef CVSTODIA_M6_DEMO
    Combat shown = {0};
#endif
#else
    bool overlay = !scene->sprite.sheet;
#endif
    u64 last_time = svcGetSystemTick(), accumulator = 0, next_display = 0;
    FrameStats stats = {0};
    while (aptMainLoop()) {
        hidScanInput();
        u32 pressed = hidKeysDown();
        if (pressed & KEY_START)
            break;
        if (pressed & KEY_X)
            overlay = !overlay;
        u64 now = svcGetSystemTick();
#ifdef CVSTODIA_M6_DEMO
        const bool reset = (pressed & KEY_SELECT) != 0;
        const M6DoorAccess door = (pressed & KEY_DUP) ? m6_door_access(&demo) : M6_DOOR_OUT_OF_REACH;
        if (reset || door == M6_DOOR_READY) {
            const bool changed = change_room(&scene->room, &demo, launch_path, reset, status);
            if (reset && changed)
                stats = (FrameStats){0};
            stats.last_frame = 0;
            input = (MovementInput){0};
            attack_pressed = false;
            pressed &= ~(KEY_A | KEY_B | KEY_Y);
            accumulator = 0;
            last_time = now = svcGetSystemTick();
            next_display = 0;
        } else if (door == M6_DOOR_LOCKED) {
            status->locked = true;
            next_display = 0;
        }
#else
        if (pressed & KEY_SELECT) {
            demo = spawn_demo(scene, mode);
            stats = (FrameStats){0};
            input = (MovementInput){0};
            accumulator = 0;
            last_time = now;
            next_display = 0;
#ifdef CVSTODIA_COMBAT_DEMO
            attack_pressed = false;
            pressed &= ~(KEY_A | KEY_B | KEY_Y);
#endif
        }
#endif

        circlePosition pad;
        hidCircleRead(&pad);
        input.axis = pad_axis(pad.dx, mode);
        input.jump |= (pressed & KEY_A) != 0;
        input.slide |= (pressed & KEY_B) != 0;
        input.hold_jump = (hidKeysHeld() & KEY_A) != 0;
#ifdef CVSTODIA_COMBAT_DEMO
        attack_pressed |= (pressed & KEY_Y) != 0;
#endif
        const u64 elapsed = now - last_time;
        last_time = now;
        /* Keep the step independent of the display rate and cap catch-up at 100 ms. */
        const u64 cap = SYSCLOCK_ARM11 / 10;
        accumulator += (elapsed < cap ? elapsed : cap) * MOVEMENT_HZ;
        while (accumulator >= SYSCLOCK_ARM11) {
#ifdef CVSTODIA_M6_DEMO
            m6_step(&demo, &scene->room.collision, input, attack_pressed);
            attack_pressed = false;
#else
#ifdef CVSTODIA_COMBAT_DEMO
            const bool start_attack = attack_pressed && demo.player.grounded && !demo.player.slide_steps &&
                                      !input.jump && !input.slide;
            if (demo.combat.player_hp)
#endif
                movement_step(&scene->room.collision, &demo.player, input);
#ifdef CVSTODIA_COMBAT_DEMO
#ifdef CVSTODIA_M7_DEMO
            if (combat_enabled)
#endif
            combat_step(&demo.combat, &demo.player, start_attack);
            attack_pressed = false;
#endif
            player_animation_step(&demo.animation, &demo.player);
#endif
            input.jump = input.slide = false;
            accumulator -= SYSCLOCK_ARM11;
        }

        if (!room_view_begin(top))
            continue;
        const CvlyPoint camera = movement_camera(&scene->room.visual, &demo.player);
        u32 drawn = 0;
        Player actor;
        CvanPose pose;
        const CvanFrame *frame = select_player_frame(scene, &demo, &actor, &pose);
        const bool complete = draw_scene(scene, &demo, camera, &actor, frame, overlay, &drawn);
        C3D_FrameEnd(0);
        if (!complete)
            return "Demasiados elementos visibles por frame.";
        const u64 end = svcGetSystemTick();
        record_frame(&stats, end, drawn);
#if defined(CVSTODIA_COMBAT_DEMO) && !defined(CVSTODIA_M6_DEMO)
#ifdef CVSTODIA_M7_DEMO
        if (combat_enabled)
#endif
        show_combat(&demo.combat, &shown);
#endif
#ifdef CVSTODIA_M7_DEMO
        if (end >= next_display || pose != shown_pose) {
            shown_pose = pose;
            show_local_pose(scene, pose, frame);
#else
        if (end >= next_display) {
#endif
#ifdef CVSTODIA_M6_DEMO
            show_room(scene, &demo, status);
#endif
            show_stats(&demo.player, camera, drawn, &stats);
#ifndef CVSTODIA_COMBAT_DEMO
            if (scene->player.animation.count)
                printf("\x1b[KPose %d | cuadro %u\n", pose,
                       frame ? (unsigned)(frame - scene->player.animation.frames) + 1 : 0);
#endif
            next_display = end + SYSCLOCK_ARM11 / 4;
        }
    }
    return NULL;
}

static void free_atlas(ActorAtlas *atlas)
{
    if (atlas->page.sheet)
        C2D_SpriteSheetFree(atlas->page.sheet);
    cvan_free(&atlas->animation);
}

static const char *run_scene(Scene *scene, const char *launch_path)
{
    const u64 start = svcGetSystemTick();
#ifdef CVSTODIA_M6_DEMO
    RoomStatus status = {0};
    const char *error = room_view_init(ROOM_VIEW_MAX_IMAGES);
#else
    const char *error = load_collision(&scene->room, launch_path, "room.cvco");
    if (error)
        return error;
    error = load_visual(&scene->room, launch_path, "room.cvly");
    if (error)
        return error;

    const uint64_t capacity = (uint64_t)scene->room.collision.count * 4 + scene->room.visual.piece_count + DEMO_DRAW_ITEMS;
    error = room_view_init(capacity < ROOM_VIEW_MAX_IMAGES ? capacity : ROOM_VIEW_MAX_IMAGES);
#endif
    if (error)
        return error;
    C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
    size_t texture_bytes = 0;
    if (!top) {
        error = "No se pudo preparar la pantalla.";
#ifdef CVSTODIA_M6_DEMO
    } else {
        error = load_room(&scene->room, launch_path, M6_CLOISTER, &status);
        if (error)
            printf("%s\n", status.file);
#else
    } else if (scene->room.visual.page_count) {
        scene->room.pages = calloc(scene->room.visual.page_count, sizeof(*scene->room.pages));
        error = scene->room.pages ? room_view_load_pages(&scene->room.visual, scene->room.pages, launch_path,
                                                         fallback_directory, &texture_bytes, NULL, NULL)
                                  : "Memoria insuficiente para las paginas.";
#if !defined(CVSTODIA_COMBAT_DEMO) || defined(CVSTODIA_M7_DEMO)
        if (!error)
            error = load_sprite(scene, launch_path, &texture_bytes);
#endif
#endif
    }
    if (!error) {
#if defined(CVSTODIA_COMBAT_DEMO) && !defined(CVSTODIA_M7_DEMO)
        const unsigned required = (1u << CVAN_CLIP_COUNT) - 1;
#else
        const unsigned required = 0;
#endif
#ifdef CVSTODIA_COMBAT_DEMO
        const bool optional = false;
#else
        const bool optional = true;
#endif
        error = load_atlas(&scene->player, launch_path, "player.cvan", "player.t3x", required, optional,
                           &texture_bytes);
    }
#ifdef CVSTODIA_M7_DEMO
    if (!error)
        error = load_encounter(scene, launch_path, &texture_bytes);
#endif
    if (!error) {
#ifdef CVSTODIA_COMBAT_DEMO
        /* Asset paths can wrap and scroll the loading console. Start the HUD at row one. */
        consoleClear();
        printf("%s\n\n", demo_title);
        puts(demo_controls);
        putchar('\n');
#endif
#ifdef CVSTODIA_M6_DEMO
        status.elapsed = svcGetSystemTick() - start;
        status.shared_bytes = texture_bytes;
        status.peak_bytes = status.shared_bytes + scene->room.texture_bytes;
        error = play_scene(top, scene, launch_path, &status);
#else
#ifdef CVSTODIA_M7_DEMO
        printf("\x1b[6;1H");
#endif
        printf("Formas %" PRIu32 " | carga %.2f ms\n", scene->room.collision.count,
               (svcGetSystemTick() - start) / CPU_TICKS_PER_MSEC);
        printf("Texturas %zu bytes\n", texture_bytes);
#ifdef CVSTODIA_M7_DEMO
        printf("\x1b[8;1HSala room.cvly | %u paginas\n", scene->room.visual.page_count);
        printf("player.cvan/t3x | %u cuadros\n", scene->player.animation.count);
        if (scene->enemy.page.sheet)
            printf("enemy.cvan/t3x | %.1f, %.1f\n", scene->enemy_feet.x, scene->enemy_feet.y);
        else
            printf("Modo recorrido\n");
#else
        if (scene->player.animation.count)
            printf("Animacion CVAN | %u cuadros\n", scene->player.animation.count);
#endif
#ifndef CVSTODIA_COMBAT_DEMO
        puts(demo_controls);
#endif
        error = play_scene(top, scene);
#endif
        if (error)
            printf("\x1b[26;1H\n");
    }
    if (top) {
        C3D_FrameSync();
        C3D_RenderTargetDelete(top);
    }
    if (scene->sprite.sheet)
        C2D_SpriteSheetFree(scene->sprite.sheet);
    free_atlas(&scene->player);
#ifdef CVSTODIA_M7_DEMO
    free_atlas(&scene->enemy);
#endif
    free_room(&scene->room);
    C2D_Fini();
    C3D_Fini();
    return error;
}

int main(int argc, char *argv[])
{
    gfxInitDefault();
    consoleInit(GFX_BOTTOM, NULL);
    printf("%s\n\n", demo_title);

    Scene scene = {0};
    const char *error = run_scene(&scene, argc > 0 ? argv[0] : NULL);
    free_room(&scene.room);
    if (error) {
        printf("\n%s\nPulsa START para salir.\n", error);
        while (aptMainLoop()) {
            hidScanInput();
            if (hidKeysDown() & KEY_START)
                break;
            gspWaitForVBlank();
        }
    }
    gfxExit();
    return error ? EXIT_FAILURE : EXIT_SUCCESS;
}
