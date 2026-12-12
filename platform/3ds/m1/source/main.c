#include <3ds.h>
#include <citro2d.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>

#include "cvsm.h"
#include "sprite_path.h"

enum { SCREEN_WIDTH = 400, SCREEN_HEIGHT = 240, ANCHOR_X = 200, ANCHOR_Y = 120 };

static const char *read_descriptor(const char *path, CvsmDescriptor *descriptor)
{
    FILE *file = fopen(path, "rb");
    if (!file) {
        const int open_error = errno;
        printf("Error de SD: %s (%d)\n", strerror(open_error), open_error);
        return "No se pudo abrir sprite.cvsm.";
    }

    uint8_t bytes[CVSM_SIZE + 1];
    const size_t size = fread(bytes, 1, sizeof(bytes), file);
    const bool failed = ferror(file);
    fclose(file);
    if (failed)
        return "Error al leer sprite.cvsm.";
    if (!cvsm_decode(bytes, size, descriptor))
        return "sprite.cvsm invalido (CVSM v1).";
    return NULL;
}

static void draw_checkerboard(void)
{
    const u32 colors[] = { C2D_Color32(58, 64, 75, 255), C2D_Color32(125, 133, 148, 255) };
    for (int row = 0; row < 8; ++row)
        for (int col = 0; col < 8; ++col)
            C2D_DrawRectSolid(ANCHOR_X - 32 + col * 8, ANCHOR_Y - 32 + row * 8,
                              0.1f, 8, 8, colors[(row + col) % 2]);
}

static const char *display_sprite(C2D_SpriteSheet sheet, const CvsmDescriptor *descriptor)
{
    if (C2D_SpriteSheetCount(sheet) != 1)
        return "sprite.t3x debe tener una imagen.";

    const C2D_Image image = C2D_SpriteSheetGetImage(sheet, 0);
    if (image.tex->fmt != GPU_RGBA8)
        return "sprite.t3x debe usar RGBA8.";
    if (image.subtex->width != descriptor->crop_width || image.subtex->height != descriptor->crop_height)
        return "El recorte CVSM no coincide con T3X.";
    C3D_TexSetFilter(image.tex, GPU_NEAREST, GPU_NEAREST);

    const CvsmPoint offset = cvsm_draw_origin(descriptor, 0, 0);
    const CvsmPoint origin = cvsm_draw_origin(descriptor, ANCHOR_X, ANCHOR_Y);
    const bool visible = origin.x > -(float)descriptor->crop_width && origin.x < SCREEN_WIDTH &&
                         origin.y > -(float)descriptor->crop_height && origin.y < SCREEN_HEIGHT;

    C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
    if (!top)
        return "No se pudo preparar la pantalla.";

    printf("Datos cargados | RGBA8 | 1:1\n");
    printf("Frame %u x %u\n", descriptor->frame_width, descriptor->frame_height);
    printf("Recorte (%u, %u) %u x %u\n", descriptor->crop_x, descriptor->crop_y,
           descriptor->crop_width, descriptor->crop_height);
    printf("Pivote (%.2f, %.2f)\n", descriptor->pivot_x, descriptor->pivot_y);
    printf("PPU %.2f\n", descriptor->pixels_per_unit);
    printf("Desplazamiento (%.2f, %.2f)\n", offset.x, offset.y);
    if (!visible)
        printf("El pivote deja el sprite fuera de vista.\n");
    printf("Ancla (%d, %d)\n\nA alterna la cruz. START sale.\n", ANCHOR_X, ANCHOR_Y);

    bool show_anchor = true;
    while (aptMainLoop()) {
        hidScanInput();
        const u32 pressed = hidKeysDown();
        if (pressed & KEY_START)
            break;
        if (pressed & KEY_A)
            show_anchor = !show_anchor;
        if (!C3D_FrameBegin(C3D_FRAME_SYNCDRAW))
            continue;

        C2D_TargetClear(top, C2D_Color32(22, 27, 35, 255));
        C2D_SceneBegin(top);
        draw_checkerboard();
        if (visible)
            C2D_DrawImageAt(image, origin.x, origin.y, 0.5f, NULL, 1.0f, 1.0f);
        if (show_anchor) {
            const u32 white = C2D_Color32(255, 255, 255, 255);
            C2D_DrawRectSolid(ANCHOR_X - 3, ANCHOR_Y, 0.8f, 7, 1, white);
            C2D_DrawRectSolid(ANCHOR_X, ANCHOR_Y - 3, 0.8f, 1, 7, white);
        }
        C3D_FrameEnd(0);
    }

    C3D_RenderTargetDelete(top);
    return NULL;
}

static const char *run_sprite(const char *launch_path)
{
    char descriptor_path[PATH_MAX + 1];
    char texture_path[PATH_MAX + 1];
    if (!sprite_path(descriptor_path, sizeof(descriptor_path), launch_path, "sprite.cvsm") ||
        !sprite_path(texture_path, sizeof(texture_path), launch_path, "sprite.t3x"))
        return "La ruta de los archivos es demasiado larga.";

    printf("Datos: %s\n\n", descriptor_path);
    CvsmDescriptor descriptor;
    const char *error = read_descriptor(descriptor_path, &descriptor);
    if (error)
        return error;
    if (!C3D_Init(C3D_DEFAULT_CMDBUF_SIZE))
        return "No se pudo iniciar Citro3D.";

    error = "No se pudo iniciar Citro2D.";
    if (C2D_Init(128)) {
        C2D_Prepare();
        C2D_SpriteSheet sheet = C2D_SpriteSheetLoad(texture_path);
        if (sheet) {
            error = display_sprite(sheet, &descriptor);
            C2D_SpriteSheetFree(sheet);
        } else {
            printf("%s\n", texture_path);
            error = "No se pudo cargar sprite.t3x.";
        }
        C2D_Fini();
    }
    C3D_Fini();
    return error;
}

int main(int argc, char *argv[])
{
    gfxInitDefault();
    consoleInit(GFX_BOTTOM, NULL);
    printf("Cvstodia3DS M1\n\n");

    const char *error = run_sprite(argc > 0 ? argv[0] : NULL);
    if (error) {
        printf("%s\n\nPon ambos archivos junto al .3dsx.\nPulsa START para salir.\n", error);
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
