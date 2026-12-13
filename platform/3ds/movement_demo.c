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
enum { DEMO_DRAW_ITEMS = PLAYER_DRAW_ITEMS + 1 + 4 * 4 };
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m4/";
static const char demo_title[] = "Cvstodia3DS M4";
static const char demo_controls[] =
    "Y ataque | X cajas\nSELECT reinicia | START sale\nCircle Pad mueve | A salto | B desliza";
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
    RoomPage sprite;
    CvsmDescriptor sprite_descriptor;
    CvanAtlas animation;
    RoomPage animation_page;
} Scene;

typedef struct {
    Player player;
    PlayerAnimation animation;
#ifdef CVSTODIA_COMBAT_DEMO
    Combat combat;
#endif
} Demo;

typedef struct {
    u64 last_frame, total_ticks, worst_ticks, last_ticks;
    u32 intervals, peak_pieces;
} FrameStats;

static bool data_path(char *path, size_t capacity, const char *launch_path, const char *name)
{
    return asset_path(path, capacity, launch_path, fallback_directory, name);
}

static const char *load_collision(Scene *scene, const char *launch_path)
{
    static const char *const errors[] = {
        [CVCO_IO] = "Error de lectura CVCO.",
        [CVCO_SIZE] = "Tamano CVCO incorrecto.",
        [CVCO_HEADER] = "Cabecera o spawn CVCO invalido.",
        [CVCO_MEMORY] = "Memoria insuficiente para CVCO.",
        [CVCO_SHAPE] = "Geometria CVCO invalida."
    };
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, "room.cvco"))
        return "Ruta de room.cvco demasiado larga.";
    printf("Colision\n%s\n", path);
    FILE *file = fopen(path, "rb");
    if (!file)
        return strerror(errno);
    const CvcoResult result = cvco_read(file, &scene->collision);
    fclose(file);
    return result == CVCO_OK ? NULL : errors[result];
}

static const char *load_visual(Scene *scene, const char *launch_path)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, "room.cvly"))
        return "Ruta de room.cvly demasiado larga.";
    FILE *file = fopen(path, "rb");
#ifndef CVSTODIA_COMBAT_DEMO
    if (!file && errno == ENOENT) {
        scene->visual = (CvlyRoom){.reference = {200, 144}, .min = {200, 108}, .max = {320, 180}};
        printf("Vista de colisiones (sin CVLY)\n");
        return NULL;
    }
#endif
    printf("Arte\n%s\n", path);
    if (!file)
        return strerror(errno);
    const CvlyResult result = cvly_read(file, &scene->visual);
    fclose(file);
    return result == CVLY_OK ? NULL : room_view_error(result);
}

#ifndef CVSTODIA_COMBAT_DEMO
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

static const char *load_animation(Scene *scene, const char *launch_path, size_t *texture_bytes)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, "player.cvan"))
        return "Ruta de player.cvan demasiado larga.";
    FILE *file = fopen(path, "rb");
#ifndef CVSTODIA_COMBAT_DEMO
    if (!file && errno == ENOENT)
        return NULL;
#endif
    if (!file)
        return strerror(errno);
    const bool loaded = cvan_read(file, &scene->animation);
    fclose(file);
    if (!loaded)
        return "player.cvan v1 invalido.";
#ifdef CVSTODIA_COMBAT_DEMO
    for (unsigned i = 0; i < CVAN_CLIP_COUNT; ++i) {
        if (!scene->animation.clips[i].count)
            return "Faltan poses M4 en player.cvan.";
    }
#endif

    if (!data_path(path, sizeof(path), launch_path, "player.t3x"))
        return "Ruta de player.t3x demasiado larga.";
    for (uint16_t i = 0; i < scene->animation.count; ++i) {
        const size_t required = (size_t)scene->animation.frames[i].subtexture + 1;
        if (required > scene->animation_page.required_images)
            scene->animation_page.required_images = required;
    }
    const char *error = room_view_load_page(path, &scene->animation_page, texture_bytes);
    if (error) {
        printf("%s\n", path);
        return error;
    }
    for (uint16_t i = 0; i < scene->animation.count; ++i) {
        const CvanFrame *frame = &scene->animation.frames[i];
        const C2D_Image image = C2D_SpriteSheetGetImage(scene->animation_page.sheet, frame->subtexture);
        if (image.subtex->width != frame->width || image.subtex->height != frame->height)
            return "La hoja player.t3x no coincide con CVAN.";
    }
    return NULL;
}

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

static bool draw_actor_frame(const Scene *scene, const Player *actor, CvlyPoint camera, const CvanFrame *frame)
{
    const C2D_Image image = C2D_SpriteSheetGetImage(scene->animation_page.sheet, frame->subtexture);
    return draw_actor_image(camera, actor, image, (CvsmPoint){frame->offset_x, frame->offset_y});
}

static bool draw_player(const Scene *scene, const Player *player, CvlyPoint camera, const CvanFrame *frame)
{
    if (frame)
        return draw_actor_frame(scene, player, camera, frame);
    if (scene->sprite.sheet)
        return draw_actor_image(camera, player, C2D_SpriteSheetGetImage(scene->sprite.sheet, 0),
                                cvsm_draw_origin(&scene->sprite_descriptor, 0, 0));

    CvlyPoint body;
    const CvlyLayer middle = {.parallax = {1, 1}};
    const CvlyProjection projection = cvly_projection(&scene->visual, &middle, camera);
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

static const CvanFrame *combat_frame(const Scene *scene, CvanPose pose, CombatAction action)
{
    const uint64_t elapsed = action.steps ? (action.steps - 1) * UINT64_C(1000000) / MOVEMENT_HZ : 0;
    return cvan_frame(&scene->animation, pose, elapsed);
}

static bool draw_target(const Scene *scene, const Combat *combat, CvlyPoint camera)
{
    const Player target = {.x = combat_target_position.x, .y = combat_target_position.y, .facing = combat->counter_facing};
    const CvanPose pose = combat->target_hp ? counter_poses[combat->counter.phase] : CVAN_TARGET_DOWN;
    return draw_actor_frame(scene, &target, camera, combat_frame(scene, pose, combat->counter));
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
           (!combat->target_hp || draw_box(camera, combat_target_hurtbox(), target_hurt)) &&
           (combat->attack.phase != COMBAT_ACTIVE ||
            draw_box(camera, combat_player_hitbox(player, combat->attack_facing), attack)) &&
           (combat->counter.phase != COMBAT_ACTIVE || draw_box(camera, combat_target_hitbox(combat->counter_facing), counter));
}
#endif

static bool draw_scene(const Scene *scene, const Demo *demo, CvlyPoint camera,
                       const CvanFrame *frame, bool overlay, u32 *drawn)
{
    Player player = demo->player;
#ifdef CVSTODIA_COMBAT_DEMO
    const Combat *combat = &demo->combat;
    if (!combat->player_hp) {
        frame = combat_frame(scene, CVAN_DOWN, combat->attack);
    } else if (combat->attack.phase != COMBAT_IDLE) {
        player.facing = combat->attack_facing;
        frame = combat_frame(scene, attack_poses[combat->attack.phase], combat->attack);
    }
#endif
    const CvlyRoom *room = &scene->visual;
    /* The final layer of both M2 packages is in front of the player. */
    const unsigned actor_layer = room->layer_count > 1 ? room->layer_count - 1 : room->layer_count;
    for (unsigned i = 0; i <= room->layer_count; ++i) {
        if (i == actor_layer) {
#ifdef CVSTODIA_COMBAT_DEMO
            if (!draw_target(scene, combat, camera))
                return false;
#endif
            if (!draw_player(scene, &player, camera, frame))
                return false;
        }
        if (i < room->layer_count && !room_view_draw_layer(room, &room->layers[i], scene->pages, camera, drawn))
            return false;
    }
    if (!overlay)
        return true;
#ifdef CVSTODIA_COMBAT_DEMO
    if (!draw_combat_boxes(demo, camera))
        return false;
#endif
    const u32 feet = C2D_Color32(255, 255, 255, 255);
    return draw_collision(&scene->collision, camera) &&
        draw_edge(camera, player.x - 5, player.y, player.x + 5, player.y, feet) &&
        draw_edge(camera, player.x, player.y - 5, player.x, player.y + 5, feet);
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

static Demo spawn_demo(const CvcoRoom *room, MovementMode mode)
{
    Demo demo = {.player = movement_spawn(room, mode)};
    demo.animation.pose = player_pose(&demo.player);
#ifdef CVSTODIA_COMBAT_DEMO
    demo.combat = combat_spawn();
#endif
    return demo;
}

#ifdef CVSTODIA_COMBAT_DEMO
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
    printf("\x1b[K%s\n", combat->player_hp ? "" : "Pulsa SELECT para volver a probar");
}
#endif

static const char *play_scene(C3D_RenderTarget *top, const Scene *scene)
{
    const MovementMode mode = scene->visual.layer_count ? MOVEMENT_PC : MOVEMENT_FIXTURE;
    Demo demo = spawn_demo(&scene->collision, mode);
    MovementInput input = {0};
#ifdef CVSTODIA_COMBAT_DEMO
    bool overlay = false, attack_pressed = false;
    Combat shown = {0};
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
        const u64 now = svcGetSystemTick();
        if (pressed & KEY_SELECT) {
            demo = spawn_demo(&scene->collision, mode);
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
#ifdef CVSTODIA_COMBAT_DEMO
            const bool start_attack = attack_pressed && demo.player.grounded && !demo.player.slide_steps &&
                                      !input.jump && !input.slide;
            if (demo.combat.player_hp)
#endif
                movement_step(&scene->collision, &demo.player, input);
#ifdef CVSTODIA_COMBAT_DEMO
            combat_step(&demo.combat, &demo.player, start_attack);
            attack_pressed = false;
#endif
            input.jump = input.slide = false;
            accumulator -= SYSCLOCK_ARM11;
            player_animation_step(&demo.animation, &demo.player);
        }

        if (!room_view_begin(top))
            continue;
        const CvlyPoint camera = movement_camera(&scene->visual, &demo.player);
        u32 drawn = 0;
        const CvanFrame *frame = player_animation_frame(&scene->animation, demo.animation);
        const bool complete = draw_scene(scene, &demo, camera, frame, overlay, &drawn);
        C3D_FrameEnd(0);
        if (!complete)
            return "Demasiados elementos visibles por frame.";
        const u64 end = svcGetSystemTick();
        record_frame(&stats, end, drawn);
#ifdef CVSTODIA_COMBAT_DEMO
        show_combat(&demo.combat, &shown);
#endif
        if (end >= next_display) {
            show_stats(&demo.player, camera, drawn, &stats);
#ifndef CVSTODIA_COMBAT_DEMO
            if (scene->animation.count)
                printf("\x1b[KPose %d | cuadro %u\n", demo.animation.pose,
                       frame ? (unsigned)(frame - scene->animation.frames) + 1 : 0);
#endif
            next_display = end + SYSCLOCK_ARM11 / 4;
        }
    }
    return NULL;
}

static const char *run_scene(Scene *scene, const char *launch_path)
{
    const u64 start = svcGetSystemTick();
    const char *error = load_collision(scene, launch_path);
    if (error)
        return error;
    error = load_visual(scene, launch_path);
    if (error)
        return error;

    const uint64_t capacity = (uint64_t)scene->collision.count * 4 + scene->visual.piece_count + DEMO_DRAW_ITEMS;
    error = room_view_init(capacity < ROOM_VIEW_MAX_IMAGES ? capacity : ROOM_VIEW_MAX_IMAGES);
    if (error)
        return error;
    C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
    size_t texture_bytes = 0;
    if (!top) {
        error = "No se pudo preparar la pantalla.";
    } else if (scene->visual.page_count) {
        scene->pages = calloc(scene->visual.page_count, sizeof(*scene->pages));
        error = scene->pages ? room_view_load_pages(&scene->visual, scene->pages, launch_path,
                                                      fallback_directory, &texture_bytes)
                             : "Memoria insuficiente para las paginas.";
#ifndef CVSTODIA_COMBAT_DEMO
        if (!error)
            error = load_sprite(scene, launch_path, &texture_bytes);
#endif
    }
    if (!error)
        error = load_animation(scene, launch_path, &texture_bytes);
    if (!error) {
#ifdef CVSTODIA_COMBAT_DEMO
        /* Asset paths can wrap and scroll the loading console. Start the HUD at row one. */
        consoleClear();
        printf("%s\n\n", demo_title);
        puts(demo_controls);
        putchar('\n');
#endif
        printf("Formas %" PRIu32 " | carga %.2f ms\n", scene->collision.count,
               (svcGetSystemTick() - start) / CPU_TICKS_PER_MSEC);
        printf("Texturas %zu bytes\n", texture_bytes);
        if (scene->animation.count)
            printf("Animacion CVAN | %u cuadros\n", scene->animation.count);
#ifndef CVSTODIA_COMBAT_DEMO
        puts(demo_controls);
#endif
        error = play_scene(top, scene);
        if (error)
            printf("\x1b[26;1H\n");
    }
    if (top)
        C3D_RenderTargetDelete(top);
    if (scene->sprite.sheet)
        C2D_SpriteSheetFree(scene->sprite.sheet);
    if (scene->animation_page.sheet)
        C2D_SpriteSheetFree(scene->animation_page.sheet);
    room_view_free_pages(scene->pages, scene->visual.page_count);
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
    cvan_free(&scene.animation);
    cvly_free(&scene.visual);
    cvco_free(&scene.collision);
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
