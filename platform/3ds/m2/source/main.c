#include <3ds.h>
#include <citro2d.h>
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdlib.h>

#include "asset_path.h"
#include "room_view.h"

enum {
    PAD_DEAD_ZONE = 12,
    PAD_FULL = 156,
    CAMERA_SPEED = 320
};
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m2/";

typedef struct {
    u64 total_ticks, worst_ticks;
    u32 intervals, peak_pieces;
} FrameStats;

static float pad_axis(int axis)
{
    const int magnitude = abs(axis);
    if (magnitude <= PAD_DEAD_ZONE)
        return 0.0f;
    const float value = (float)(magnitude - PAD_DEAD_ZONE) / (PAD_FULL - PAD_DEAD_ZONE);
    return copysignf(fminf(value, 1.0f), (float)axis);
}

static bool draw_room(const CvlyRoom *room, const RoomPage *pages, CvlyPoint camera, u32 *drawn)
{
    for (unsigned i = 0; i < room->layer_count; ++i) {
        if (!room_view_draw_layer(room, &room->layers[i], pages, camera, drawn))
            return false;
    }
    return true;
}

static void show_frame_stats(CvlyPoint camera, u32 pieces, const FrameStats *stats)
{
    printf("\x1b[20;1H\x1b[KCam X %.1f\n\x1b[KCam Y %.1f\n", camera.x, camera.y);
    printf("\x1b[22;1H\x1b[KPiezas %" PRIu32 " | pico %" PRIu32 "\n", pieces, stats->peak_pieces);
    printf("\x1b[23;1H\x1b[KIntervalos %" PRIu32 "\n", stats->intervals);
    if (stats->intervals) {
        const double avg_ms = (double)stats->total_ticks / CPU_TICKS_PER_MSEC / stats->intervals;
        printf("\x1b[24;1H\x1b[KMedia %.2f ms | %.1f FPS\n", avg_ms, 1000.0 / avg_ms);
        printf("\x1b[25;1H\x1b[KMax %.2f ms\n", stats->worst_ticks / CPU_TICKS_PER_MSEC);
    } else {
        printf("\x1b[24;1H\x1b[K\n\x1b[K");
    }
}

static const char *display_room(C3D_RenderTarget *top, const CvlyRoom *room, const RoomPage *pages)
{
    CvlyPoint camera = room->reference;
    FrameStats stats = {0};
    u64 last_input = svcGetSystemTick();
    u64 last_frame = 0;
    u64 next_display = 0;

    while (aptMainLoop()) {
        hidScanInput();
        const u32 pressed = hidKeysDown();
        if (pressed & KEY_START)
            break;
        if (pressed & KEY_A) {
            stats = (FrameStats){0};
            last_frame = 0;
            next_display = 0;
        }

        const u64 now = svcGetSystemTick();
        const float dt = fminf((float)(now - last_input) / SYSCLOCK_ARM11, 0.1f);
        last_input = now;
        circlePosition pad;
        hidCircleRead(&pad);
        camera.x += pad_axis(pad.dx) * CAMERA_SPEED * dt;
        camera.y -= pad_axis(pad.dy) * CAMERA_SPEED * dt;
        camera = cvly_clamp_camera(room, camera);

        if (!room_view_begin(top))
            continue;
        u32 drawn = 0;
        const bool complete = draw_room(room, pages, camera, &drawn);
        C3D_FrameEnd(0);
        if (!complete)
            return "Demasiadas piezas visibles por frame.";

        const u64 end = svcGetSystemTick();
        if (last_frame) {
            const u64 ticks = end - last_frame;
            stats.total_ticks += ticks;
            if (ticks > stats.worst_ticks)
                stats.worst_ticks = ticks;
            ++stats.intervals;
        }
        last_frame = end;
        if (drawn > stats.peak_pieces)
            stats.peak_pieces = drawn;
        if (end >= next_display) {
            show_frame_stats(camera, drawn, &stats);
            next_display = end + SYSCLOCK_ARM11 / 4;
        }
    }
    return NULL;
}

static const char *view_room(const CvlyRoom *room, const char *launch_path, double descriptor_ms)
{
    const size_t max_images = room->piece_count < ROOM_VIEW_MAX_IMAGES ? room->piece_count : ROOM_VIEW_MAX_IMAGES;
    const char *error = room_view_init(max_images);
    if (error)
        return error;

    error = "No se pudo preparar la pantalla.";
    C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
    RoomPage *pages = NULL;
    if (top) {
        const u64 start = svcGetSystemTick();
        pages = calloc(room->page_count, sizeof(*pages));
        error = "Memoria insuficiente para las paginas.";
        if (pages) {
            size_t texture_bytes = 0;
            error = room_view_load_pages(room, pages, launch_path, fallback_directory, &texture_bytes, NULL, NULL);
            if (!error) {
                const double pages_ms = (svcGetSystemTick() - start) / CPU_TICKS_PER_MSEC;
                printf("\nCarga %.2f ms\n", descriptor_ms + pages_ms);
                printf("CVLY %.2f ms | T3X %.2f ms\n", descriptor_ms, pages_ms);
                printf("Texturas %zu bytes\n", texture_bytes);
                printf("Capas %u | paginas %u\n", room->layer_count, room->page_count);
                printf("Total piezas %" PRIu32 "\n\n", room->piece_count);
                printf("Circle Pad mueve la camara.\nA reinicia la medicion. START sale.\n");
                error = display_room(top, room, pages);
                if (error)
                    printf("\x1b[26;1H\n");
            }
        }
        C3D_RenderTargetDelete(top);
    }
    room_view_free_pages(pages, room->page_count);
    C2D_Fini();
    C3D_Fini();
    return error;
}

static const char *run_room(const char *launch_path)
{
    char path[PATH_MAX + 1];
    if (!asset_path(path, sizeof(path), launch_path, fallback_directory, "room.cvly"))
        return "Ruta de room.cvly demasiado larga.";
    printf("Datos\n%s\n", path);

    const u64 start = svcGetSystemTick();
    FILE *file = fopen(path, "rb");
    if (!file)
        return strerror(errno);
    CvlyRoom room;
    const CvlyResult result = cvly_read(file, &room);
    fclose(file);
    if (result != CVLY_OK)
        return room_view_error(result);
    const double descriptor_ms = (svcGetSystemTick() - start) / CPU_TICKS_PER_MSEC;
    const char *error = view_room(&room, launch_path, descriptor_ms);
    cvly_free(&room);
    return error;
}

int main(int argc, char *argv[])
{
    gfxInitDefault();
    consoleInit(GFX_BOTTOM, NULL);
    printf("Cvstodia3DS M2\n\n");

    const char *error = run_room(argc > 0 ? argv[0] : NULL);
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
