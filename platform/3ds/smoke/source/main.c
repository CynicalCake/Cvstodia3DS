#include <3ds.h>
#include <citro2d.h>
#include <stdio.h>
#include <stdlib.h>

static void wait_for_start(void)
{
    while (aptMainLoop()) {
        hidScanInput();
        if (hidKeysDown() & KEY_START)
            break;
        gspWaitForVBlank();
    }
}

static void draw_screen(C3D_RenderTarget *target, float width, u32 accent,
                        float progress, const C2D_Text *title, const C2D_Text *detail)
{
    const u32 white = C2D_Color32(245, 245, 245, 255);
    const float track_width = width - 48.0f;
    C2D_TargetClear(target, C2D_Color32(22, 27, 35, 255));
    C2D_SceneBegin(target);

    C2D_DrawText(title, C2D_WithColor, 24, 24, 0.5f, 0.8f, 0.8f, white);
    C2D_DrawText(detail, C2D_WithColor, 24, 62, 0.5f, 0.6f, 0.6f, white);
    C2D_DrawRectSolid(24, 120, 0.3f, track_width, 28, C2D_Color32(54, 65, 80, 255));
    C2D_DrawRectSolid(24 + (track_width - 28) * progress, 120, 0.5f, 28, 28, accent);
    C2D_DrawRectSolid(24, 174, 0.5f, 24, 24, C2D_Color32(255, 60, 60, 255));
    C2D_DrawRectSolid(56, 174, 0.5f, 24, 24, C2D_Color32(60, 255, 60, 255));
    C2D_DrawRectSolid(88, 174, 0.5f, 24, 24, C2D_Color32(60, 60, 255, 255));
}

int main(void)
{
    bool is_new_3ds = false;
    Result model_result = APT_CheckNew3DS(&is_new_3ds);
    char model[64];
    if (R_FAILED(model_result)) {
        snprintf(model, sizeof(model), "Modelo desconocido (0x%08lX)",
                 (unsigned long)(u32)model_result);
    } else {
        snprintf(model, sizeof(model), "Modelo: %s", is_new_3ds ? "New 3DS" : "Old 3DS");
    }

    gfxInitDefault();
    const bool citro3d_ready = C3D_Init(C3D_DEFAULT_CMDBUF_SIZE);
    const bool citro2d_ready = citro3d_ready && C2D_Init(512);
    const char *error = "No se pudo iniciar Citro3D o Citro2D.";
    int result = EXIT_FAILURE;
    if (citro2d_ready) {
        C2D_Prepare();
        C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
        C3D_RenderTarget *bottom = C2D_CreateScreenTarget(GFX_BOTTOM, GFX_LEFT);
        C2D_TextBuf text = C2D_TextBufNew(256);
        error = "No se pudieron preparar las pantallas o el texto.";

        if (top && bottom && text) {
            C2D_Text top_title, top_detail, bottom_title, bottom_detail;
            C2D_TextParse(&top_title, text, "Cvstodia3DS M0");
            C2D_TextParse(&top_detail, text, model);
            C2D_TextParse(&bottom_title, text, "Pantalla inferior");
            C2D_TextParse(&bottom_detail, text, "Pulsa START para salir");

            const u64 start = osGetTime();
            while (aptMainLoop()) {
                hidScanInput();
                if (hidKeysDown() & KEY_START)
                    break;

                const u64 phase = (osGetTime() - start) % 2000;
                const float progress = (phase < 1000 ? phase : 2000 - phase) / 1000.0f;
                if (C3D_FrameBegin(C3D_FRAME_SYNCDRAW)) {
                    draw_screen(top, 400, C2D_Color32(255, 185, 85, 255),
                                progress, &top_title, &top_detail);
                    draw_screen(bottom, 320, C2D_Color32(75, 220, 215, 255),
                                1 - progress, &bottom_title, &bottom_detail);
                    C3D_FrameEnd(0);
                }
            }
            result = EXIT_SUCCESS;
        }

        if (text)
            C2D_TextBufDelete(text);
        C2D_Fini();
    }
    if (citro3d_ready)
        C3D_Fini();

    if (result != EXIT_SUCCESS) {
        consoleInit(GFX_BOTTOM, NULL);
        printf("Cvstodia3DS M0\n%s\n\n%s\nPulsa START para salir.\n", model, error);
        wait_for_start();
    }
    gfxExit();
    return result;
}
