#include <3ds.h>
#include <citro2d.h>
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdlib.h>

#include "asset_path.h"
#include "cvly.h"

enum {
    SCREEN_HEIGHT = 240,
    MAX_FRAME_IMAGES = (UINT16_MAX + 1) / 4,
    PAD_DEAD_ZONE = 12,
    PAD_FULL = 156,
    CAMERA_SPEED = 320
};
static const char fallback_directory[] = "sdmc:/3ds/cvstodia-m2/";

typedef struct {
    C2D_SpriteSheet sheet;
    size_t required_images;
} RoomPage;

typedef struct {
    u64 total_ticks, worst_ticks;
    u32 intervals, peak_pieces;
} FrameStats;

static const char *room_error(CvlyResult result)
{
    static const char *const messages[] = {
        [CVLY_IO] = "Error de lectura.",
        [CVLY_SIZE] = "Tamano incorrecto.",
        [CVLY_HEADER] = "Cabecera CVLY v1 invalida.",
        [CVLY_CAMERA] = "Camara o limites invalidos.",
        [CVLY_MEMORY] = "Memoria insuficiente para CVLY.",
        [CVLY_LAYER] = "Capa o rango de piezas invalido.",
        [CVLY_PIECE] = "Posicion o indice de pagina invalido."
    };
    return messages[result];
}

static const char *load_page(const char *path, RoomPage *page, size_t *texture_bytes)
{
    FILE *file = fopen(path, "rb");
    if (!file)
        return strerror(errno);
    setvbuf(file, NULL, _IOFBF, 64 * 1024);

    /* Check the T3X header before handing it to the SDK decompressor. */
    u8 header[5];
    const char *error = "Cabecera T3X incompleta.";
    if (fread(header, 1, sizeof(header), file) == sizeof(header)) {
        const u8 width_log2 = header[2] & 7;
        const u8 height_log2 = (header[2] >> 3) & 7;
        const bool has_images = header[0] || header[1];
        if (header[3] != GPU_RGBA8 || (header[2] & 0xc0) || !has_images ||
            header[4] > width_log2 || header[4] > height_log2) {
            error = "Se requiere una hoja T3X 2D RGBA8 valida.";
        } else if (fseek(file, 0, SEEK_SET) != 0) {
            error = "Error de lectura.";
        } else {
            page->sheet = C2D_SpriteSheetLoadFromHandle(file);
            error = page->sheet ? NULL : "Hoja T3X ilegible o sin memoria.";
        }
    }
    fclose(file);
    if (error)
        return error;

    const size_t count = C2D_SpriteSheetCount(page->sheet);
    if (count < page->required_images)
        return "Indice de subtextura fuera de rango.";
    for (size_t i = 0; i < count; ++i) {
        const Tex3DS_SubTexture *subtex = C2D_SpriteSheetGetImage(page->sheet, i).subtex;
        if (!subtex->width || !subtex->height)
            return "Subtextura con dimensiones nulas.";
    }
    C3D_Tex *tex = C2D_SpriteSheetGetImage(page->sheet, 0).tex;
    C3D_TexSetFilter(tex, GPU_NEAREST, GPU_NEAREST);
    *texture_bytes += C3D_TexCalcTotalSize(tex->size, tex->maxLevel);
    return NULL;
}

static const char *load_pages(const CvlyRoom *room, RoomPage *pages, const char *launch_path,
                              size_t *texture_bytes)
{
    for (uint32_t i = 0; i < room->piece_count; ++i) {
        const CvlyPiece *piece = &room->pieces[i];
        const size_t required = (size_t)piece->subtexture + 1;
        if (required > pages[piece->page].required_images)
            pages[piece->page].required_images = required;
    }

    for (unsigned i = 0; i < room->page_count; ++i) {
        char filename[sizeof("page-65535.t3x")];
        char path[PATH_MAX + 1];
        snprintf(filename, sizeof(filename), "page-%u.t3x", i);
        if (!asset_path(path, sizeof(path), launch_path, fallback_directory, filename)) {
            printf("Archivo %s\n", filename);
            return "Ruta de pagina demasiado larga.";
        }
        const char *error = load_page(path, &pages[i], texture_bytes);
        if (error) {
            printf("Archivo\n%s\n", path);
            return error;
        }
    }
    return NULL;
}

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
        const CvlyLayer *layer = &room->layers[i];
        const CvlyProjection projection = cvly_projection(room, layer, camera);
        for (uint32_t j = 0; j < layer->piece_count; ++j) {
            const CvlyPiece *piece = &room->pieces[layer->first_piece + j];
            const C2D_Image image = C2D_SpriteSheetGetImage(pages[piece->page].sheet, piece->subtexture);
            CvlyPoint screen;
            if (!cvly_project(&projection, piece->position, image.subtex->width, image.subtex->height, &screen))
                continue;
            if (!C2D_DrawImageAt(image, screen.x, screen.y, 0.5f, NULL, CVLY_VIEW_SCALE, CVLY_VIEW_SCALE))
                return false;
            ++*drawn;
        }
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

        if (!C3D_FrameBegin(C3D_FRAME_SYNCDRAW))
            continue;
        C2D_TargetClear(top, C2D_Color32(0, 0, 0, 255));
        C2D_SceneBegin(top);
        /* The screen framebuffer's horizontal axis is the reversed display Y axis. */
        C3D_SetScissor(GPU_SCISSOR_NORMAL, SCREEN_HEIGHT - CVLY_VIEW_TOP - CVLY_VIEW_HEIGHT, 0,
                       SCREEN_HEIGHT - CVLY_VIEW_TOP, CVLY_VIEW_WIDTH);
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
    const size_t max_images = room->piece_count < MAX_FRAME_IMAGES ? room->piece_count : MAX_FRAME_IMAGES;
    /* Allow a texture switch and an indexed draw per image, plus setup commands. */
    if (!C3D_Init(C3D_DEFAULT_CMDBUF_SIZE + 160 * max_images))
        return "No se pudo iniciar Citro3D.";
    if (!C2D_Init(max_images)) {
        C3D_Fini();
        return "No se pudo iniciar Citro2D.";
    }
    C2D_Prepare();
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);

    const char *error = "No se pudo preparar la pantalla.";
    C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
    RoomPage *pages = NULL;
    if (top) {
        const u64 start = svcGetSystemTick();
        pages = calloc(room->page_count, sizeof(*pages));
        error = "Memoria insuficiente para las paginas.";
        if (pages) {
            size_t texture_bytes = 0;
            error = load_pages(room, pages, launch_path, &texture_bytes);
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
    if (pages) {
        for (unsigned i = 0; i < room->page_count; ++i) {
            if (pages[i].sheet)
                C2D_SpriteSheetFree(pages[i].sheet);
        }
        free(pages);
    }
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
        return room_error(result);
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
