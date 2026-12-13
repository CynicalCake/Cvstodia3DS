#include <3ds.h>
#include <errno.h>
#include <stdlib.h>

#include "asset_path.h"
#include "room_view.h"

const char *room_view_error(CvlyResult result)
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

static unsigned read_u16(const u8 *bytes)
{
    return bytes[0] | ((unsigned)bytes[1] << 8);
}

static bool valid_page_data(FILE *file, const u8 header[5], unsigned width, unsigned height)
{
    const unsigned count = read_u16(header);
    for (unsigned i = 0; i < count; ++i) {
        u8 subtexture[12];
        if (fread(subtexture, 1, sizeof(subtexture), file) != sizeof(subtexture))
            return false;
        const unsigned w = read_u16(subtexture), h = read_u16(subtexture + 2);
        const unsigned left = read_u16(subtexture + 4), top = read_u16(subtexture + 6);
        const unsigned right = read_u16(subtexture + 8), bottom = read_u16(subtexture + 10);
        if (!w || !h || left >= right || right > 1024 || top > 1024 || bottom > 1024 || top == bottom)
            return false;
        const bool rotated = top < bottom;
        const unsigned u = rotated ? bottom - top : right - left;
        const unsigned v = rotated ? right - left : top - bottom;
        if (u * width != (rotated ? h : w) * 1024 || v * height != (rotated ? w : h) * 1024)
            return false;
    }

    u8 payload[4];
    if (fread(payload, 1, sizeof(payload), file) != sizeof(payload))
        return false;
    if (payload[0] != 0)
        return true; /* The SDK validates compressed streams. Repository fixtures use raw pages. */
    const unsigned base = width * height * 4;
    unsigned expected = base;
    for (unsigned i = 1; i <= header[4]; ++i)
        expected += base >> (2 * i);
    const unsigned length = read_u16(payload + 1) | ((unsigned)payload[3] << 16);
    const long offset = ftell(file);
    return length == expected && offset >= 0 && fseek(file, 0, SEEK_END) == 0 &&
           ftell(file) == offset + (long)length;
}

const char *room_view_load_page(const char *path, RoomPage *page, size_t *texture_bytes)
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
        } else if (!valid_page_data(file, header, 8u << width_log2, 8u << height_log2)) {
            error = "Tabla o datos T3X invalidos.";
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

const char *room_view_load_pages(const CvlyRoom *room, RoomPage *pages, const char *launch_path,
                                 const char *fallback_directory, size_t *texture_bytes,
                                 const char *subdirectory, unsigned *failed_page)
{
    for (uint32_t i = 0; i < room->piece_count; ++i) {
        const CvlyPiece *piece = &room->pieces[i];
        const size_t required = (size_t)piece->subtexture + 1;
        if (required > pages[piece->page].required_images)
            pages[piece->page].required_images = required;
    }

    for (unsigned i = 0; i < room->page_count; ++i) {
        char filename[PATH_MAX + 1];
        char path[PATH_MAX + 1];
        const int length = snprintf(filename, sizeof(filename), "%s%spage-%u.t3x",
                                    subdirectory ? subdirectory : "", subdirectory ? "/" : "", i);
        const bool has_path = length >= 0 && (size_t)length < sizeof(filename) &&
                              asset_path(path, sizeof(path), launch_path, fallback_directory, filename);
        const char *error = has_path ? room_view_load_page(path, &pages[i], texture_bytes)
                                    : "Ruta de pagina demasiado larga.";
        if (error) {
            if (failed_page)
                *failed_page = i;
            else
                printf("Archivo\n%s\n", has_path ? path : filename);
            return error;
        }
    }
    return NULL;
}

void room_view_free_pages(RoomPage *pages, uint16_t count)
{
    if (pages) {
        for (unsigned i = 0; i < count; ++i) {
            if (pages[i].sheet)
                C2D_SpriteSheetFree(pages[i].sheet);
        }
        free(pages);
    }
}

const char *room_view_init(size_t max_images)
{
    /* Allow a texture switch and an indexed draw per image, plus setup commands. */
    if (!C3D_Init(C3D_DEFAULT_CMDBUF_SIZE + 160 * max_images))
        return "No se pudo iniciar Citro3D.";
    if (!C2D_Init(max_images)) {
        C3D_Fini();
        return "No se pudo iniciar Citro2D.";
    }
    C2D_Prepare();
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    return NULL;
}

bool room_view_begin(C3D_RenderTarget *top)
{
    enum { SCREEN_HEIGHT = 240 };
    if (!C3D_FrameBegin(C3D_FRAME_SYNCDRAW))
        return false;
    C2D_TargetClear(top, C2D_Color32(0, 0, 0, 255));
    C2D_SceneBegin(top);
    /* The screen framebuffer's horizontal axis is the reversed display Y axis. */
    C3D_SetScissor(GPU_SCISSOR_NORMAL, SCREEN_HEIGHT - CVLY_VIEW_TOP - CVLY_VIEW_HEIGHT, 0,
                   SCREEN_HEIGHT - CVLY_VIEW_TOP, CVLY_VIEW_WIDTH);
    return true;
}

bool room_view_draw_layer(const CvlyRoom *room, const CvlyLayer *layer,
                          const RoomPage *pages, CvlyPoint camera, u32 *drawn)
{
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
    return true;
}
