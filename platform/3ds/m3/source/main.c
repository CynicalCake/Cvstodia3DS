#include <3ds.h>
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdlib.h>

#include "asset_path.h"
#include "cvan.h"
#include "cvsm.h"
#include "movement.h"
#include "room_view.h"

enum { PAD_DEAD_ZONE = 12, PAD_FULL = 156, PLAYER_DRAW_ITEMS = 4 };
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m3/";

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
    if (!file && errno == ENOENT) {
        scene->visual = (CvlyRoom){.reference = {200, 144}, .min = {200, 108}, .max = {320, 180}};
        printf("Vista de colisiones (sin CVLY)\n");
        return NULL;
    }
    printf("Arte\n%s\n", path);
    if (!file)
        return strerror(errno);
    const CvlyResult result = cvly_read(file, &scene->visual);
    fclose(file);
    return result == CVLY_OK ? NULL : room_view_error(result);
}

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

static const char *load_animation(Scene *scene, const char *launch_path, size_t *texture_bytes)
{
    char path[PATH_MAX + 1];
    if (!data_path(path, sizeof(path), launch_path, "player.cvan"))
        return "Ruta de player.cvan demasiado larga.";
    FILE *file = fopen(path, "rb");
    if (!file && errno == ENOENT)
        return NULL;
    if (!file)
        return strerror(errno);
    const bool loaded = cvan_read(file, &scene->animation);
    fclose(file);
    if (!loaded)
        return "player.cvan v1 invalido.";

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

static bool draw_player(const Scene *scene, const Player *player, CvlyPoint camera, const CvanFrame *frame)
{
    if (scene->sprite.sheet) {
        const C2D_Image image = frame ? C2D_SpriteSheetGetImage(scene->animation_page.sheet, frame->subtexture)
                                      : C2D_SpriteSheetGetImage(scene->sprite.sheet, 0);
        const CvsmPoint offset = frame ? (CvsmPoint){frame->offset_x, frame->offset_y}
                                       : cvsm_draw_origin(&scene->sprite_descriptor, 0, 0);
        const double left = player->facing > 0 ? offset.x : -offset.x - image.subtex->width;
        const double x = player->x + left, y = player->y + offset.y;
        if (x + image.subtex->width < camera.x - 320.0 || x > camera.x + 320.0 ||
            y + image.subtex->height < camera.y - 180.0 || y > camera.y + 180.0)
            return true;
        const CvlyPoint origin = world_to_screen(camera, x, y);
        return C2D_DrawImageAt(image, origin.x, origin.y, 0.5f, NULL,
                               CVLY_VIEW_SCALE * player->facing, CVLY_VIEW_SCALE);
    }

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

static bool draw_scene(const Scene *scene, const Player *player, CvlyPoint camera,
                       const CvanFrame *frame, bool overlay, u32 *drawn)
{
    const CvlyRoom *room = &scene->visual;
    /* The final layer of both M2 packages is in front of the player. */
    const unsigned actor_layer = room->layer_count > 1 ? room->layer_count - 1 : room->layer_count;
    for (unsigned i = 0; i <= room->layer_count; ++i) {
        if (i == actor_layer && !draw_player(scene, player, camera, frame))
            return false;
        if (i < room->layer_count && !room_view_draw_layer(room, &room->layers[i], scene->pages, camera, drawn))
            return false;
    }
    if (!overlay)
        return true;
    const u32 feet = C2D_Color32(255, 255, 255, 255);
    return draw_collision(&scene->collision, camera) &&
        draw_edge(camera, player->x - 5, player->y, player->x + 5, player->y, feet) &&
        draw_edge(camera, player->x, player->y - 5, player->x, player->y + 5, feet);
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
        printf("\x1b[K\n\x1b[K");
    }
}

static CvanPose player_pose(const Player *player)
{
    if (!player->grounded)
        return player->vy < 0.0 ? CVAN_JUMP : CVAN_FALL;
    if (player->slide_steps)
        return CVAN_DASH;
    return player->vx != 0.0 ? CVAN_RUN : CVAN_IDLE;
}

static const char *play_scene(C3D_RenderTarget *top, const Scene *scene)
{
    const MovementMode mode = scene->visual.layer_count ? MOVEMENT_PC : MOVEMENT_FIXTURE;
    Player player = movement_spawn(&scene->collision, mode);
    MovementInput input = {0};
    bool overlay = !scene->sprite.sheet;
    u64 last_time = svcGetSystemTick(), accumulator = 0, next_display = 0;
    FrameStats stats = {0};
    CvanPose pose = player_pose(&player);
    uint64_t pose_steps = 0;
    while (aptMainLoop()) {
        hidScanInput();
        const u32 pressed = hidKeysDown();
        if (pressed & KEY_START)
            break;
        if (pressed & KEY_X)
            overlay = !overlay;
        const u64 now = svcGetSystemTick();
        if (pressed & KEY_SELECT) {
            player = movement_spawn(&scene->collision, mode);
            stats = (FrameStats){0};
            input = (MovementInput){0};
            accumulator = 0;
            last_time = now;
            next_display = 0;
            pose = player_pose(&player);
            pose_steps = 0;
        }

        circlePosition pad;
        hidCircleRead(&pad);
        input.axis = pad_axis(pad.dx, mode);
        input.jump |= (pressed & KEY_A) != 0;
        input.slide |= (pressed & KEY_B) != 0;
        input.hold_jump = (hidKeysHeld() & KEY_A) != 0;
        const u64 elapsed = now - last_time;
        last_time = now;
        /* Keep the step independent of the display rate and cap catch-up at 100 ms. */
        const u64 cap = SYSCLOCK_ARM11 / 10;
        accumulator += (elapsed < cap ? elapsed : cap) * MOVEMENT_HZ;
        while (accumulator >= SYSCLOCK_ARM11) {
            movement_step(&scene->collision, &player, input);
            input.jump = input.slide = false;
            accumulator -= SYSCLOCK_ARM11;
            const CvanPose next_pose = player_pose(&player);
            pose_steps = next_pose == pose ? pose_steps + 1 : 0;
            pose = next_pose;
        }

        if (!room_view_begin(top))
            continue;
        const CvlyPoint camera = movement_camera(&scene->visual, &player);
        u32 drawn = 0;
        const CvanFrame *frame = cvan_frame(&scene->animation, pose, pose_steps * 1000000 / MOVEMENT_HZ);
        const bool complete = draw_scene(scene, &player, camera, frame, overlay, &drawn);
        C3D_FrameEnd(0);
        if (!complete)
            return "Demasiados elementos visibles por frame.";
        const u64 end = svcGetSystemTick();
        record_frame(&stats, end, drawn);
        if (end >= next_display) {
            show_stats(&player, camera, drawn, &stats);
            if (scene->animation.count)
                printf("\x1b[KPose %d | cuadro %u\n", pose,
                       frame ? (unsigned)(frame - scene->animation.frames) + 1 : 0);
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

    const uint64_t capacity = (uint64_t)scene->collision.count * 4 + scene->visual.piece_count + PLAYER_DRAW_ITEMS;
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
        if (!error)
            error = load_sprite(scene, launch_path, &texture_bytes);
        if (!error)
            error = load_animation(scene, launch_path, &texture_bytes);
    }
    if (!error) {
        printf("Formas %" PRIu32 " | carga %.2f ms\n", scene->collision.count,
               (svcGetSystemTick() - start) / CPU_TICKS_PER_MSEC);
        printf("Texturas %zu bytes\n", texture_bytes);
        if (scene->animation.count)
            printf("Animacion CVAN | %u cuadros\n", scene->animation.count);
        printf("Circle Pad mueve | A salto | B desliza\nX colisiones | SELECT reinicia\nSTART sale\n");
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
    printf("Cvstodia3DS M3\n\n");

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
