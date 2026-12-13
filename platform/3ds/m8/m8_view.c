#include "m8_view.h"

#include <stdarg.h>
#include <string.h>

static const u32 ink = 0xff182026, panel = 0xff26333b, paper = 0xfff3f2e8, muted = 0xffb5c3c8;
static const u32 gold = 0xff74dafa, mint = 0xffc1e6a1, red = 0xff7b8df6, dim = 0xff56636a;

static void label(C2D_TextBuf buffer, float x, float y, float scale, u32 color, const char *format, ...)
{
    char str[128];
    va_list args;
    va_start(args, format);
    vsnprintf(str, sizeof(str), format, args);
    va_end(args);
    C2D_Text text;
    C2D_TextParse(&text, buffer, str);
    C2D_TextOptimize(&text);
    C2D_DrawText(&text, C2D_WithColor, x, y, 0.5f, scale, scale, color);
}

static void rect(float x, float y, float w, float h, u32 color)
{
    C2D_DrawRectSolid(x, y, 0.5f, w, h, color);
}

static CvlyPoint at(CvlyPoint camera, double x, double y)
{
    return (CvlyPoint){CVLY_VIEW_WIDTH / 2.0f + (x - camera.x) * CVLY_VIEW_SCALE,
                       CVLY_VIEW_TOP + CVLY_VIEW_HEIGHT / 2.0f + (y - camera.y) * CVLY_VIEW_SCALE};
}

static bool actor(const ActorAtlas *atlas, PlayerAnimation animation, CvlyPoint camera,
                  double x, double y, int facing)
{
    const CvanFrame *frame = player_animation_frame(&atlas->animation, animation);
    if (!frame)
        return false;
    const C2D_Image image = C2D_SpriteSheetGetImage(atlas->page.sheet, frame->subtexture);
    const double left = player_sprite_left(&(Player){.x = x, .facing = facing}, frame->offset_x, frame->width);
    const CvlyPoint p = at(camera, left, y + frame->offset_y);
    if (p.x + frame->width * CVLY_VIEW_SCALE < 0 || p.x > CVLY_VIEW_WIDTH ||
        p.y + frame->height * CVLY_VIEW_SCALE < CVLY_VIEW_TOP || p.y > CVLY_VIEW_TOP + CVLY_VIEW_HEIGHT)
        return true;
    return C2D_DrawImageAt(image, p.x, p.y, 0.5f, NULL, facing * CVLY_VIEW_SCALE, CVLY_VIEW_SCALE);
}

static bool edge(CvlyPoint camera, double x1, double y1, double x2, double y2, u32 color)
{
    const CvlyPoint a = at(camera, x1, y1), b = at(camera, x2, y2);
    return (a.x < 0 && b.x < 0) || (a.x > 400 && b.x > 400) || (a.y < 0 && b.y < 0) ||
           (a.y > 240 && b.y > 240) || C2D_DrawLine(a.x, a.y, color, b.x, b.y, color, 1.0f, 0.5f);
}

static bool box(CvlyPoint camera, CombatBox b, u32 color)
{
    return edge(camera, b.left, b.top, b.right, b.top, color) &&
           edge(camera, b.right, b.top, b.right, b.bottom, color) &&
           edge(camera, b.right, b.bottom, b.left, b.bottom, color) &&
           edge(camera, b.left, b.bottom, b.left, b.top, color);
}

static bool diagnostics(const M8Run *run, const CvcoRoom *collision, CvlyPoint camera)
{
    for (uint32_t i = 0; i < collision->count; ++i) {
        const CvcoShape s = collision->shapes[i];
        const bool drawn = s.type == CVCO_SOLID ? box(camera, (CombatBox){s.x0, s.y0, s.x1, s.y1}, dim) :
                                                 edge(camera, s.x0, s.y0, s.x1, s.y1, mint);
        if (!drawn)
            return false;
    }
    const Combat *c = &run->combat;
    return (!c->player_hp || box(camera, combat_player_hurtbox(&run->player), paper)) &&
           (!c->target_hp || box(camera, combat_target_hurtbox(c), mint)) &&
           (c->attack.phase != COMBAT_ACTIVE || box(camera, combat_player_hitbox(&run->player, c->attack_facing), gold)) &&
           (c->counter.phase != COMBAT_ACTIVE || box(camera, combat_target_hitbox(c), red));
}

static void draw_items(const M8Run *run, CvlyPoint camera)
{
    for (size_t i = 0; i < run->zone->item_count; ++i) {
        if (!m8_item_visible(run, i))
            continue;
        const ZoneItem item = run->zone->items[i];
        const CvlyPoint p = at(camera, item.feet.x, item.feet.y);
        if (p.x < -16 || p.x > 416 || p.y < 0 || p.y > 256)
            continue;
        if (item.type == ZONE_TONIC) {
            rect(p.x - 3, p.y - 10, 6, 9, red);
            rect(p.x - 2, p.y - 12, 4, 2, paper);
        } else {
            rect(p.x - 5, p.y - 9, 5, 5, gold);
            rect(p.x - 1, p.y - 7, 7, 2, gold);
            rect(p.x + 4, p.y - 6, 2, 2, gold);
        }
    }
}

static bool draw_world(const M8Run *run, const M8Scene *scene, const ActorAtlas *player, const ActorAtlas *enemy)
{
    const CvlyRoom *room = &scene->visual;
    const CvlyPoint camera = movement_camera(room, &run->player);
    const unsigned actor_layer = room->layer_count > 1 ? room->layer_count - 1 : room->layer_count;
    u32 drawn = 0;
    for (unsigned i = 0; i <= room->layer_count; ++i) {
        if (i == actor_layer) {
            const Combat c = run->combat;
            draw_items(run, camera);
            if (run->enemy != ZONE_NONE && !actor(enemy, m8_enemy_animation(run), camera,
                                                c.target_feet.x, c.target_feet.y, c.counter_facing))
                return false;
            const int facing = c.attack.phase == COMBAT_IDLE ? run->player.facing : c.attack_facing;
            if (!actor(player, m8_player_animation(run), camera, run->player.x, run->player.y, facing))
                return false;
        }
        if (i < room->layer_count && !room_view_draw_layer(room, &room->layers[i], scene->pages, camera, &drawn))
            return false;
    }
    return !run->diagnostic || diagnostics(run, &scene->collision, camera);
}

static const char *phase_name(CombatPhase phase)
{
    static const char *const names[] = {"", "Reacción", "Preparación", "Impacto", "Recuperación"};
    return names[phase];
}

static const char *message(M8Notice notice)
{
    static const char *const messages[] = {
        "", "Puerta cerrada · falta la llave", "Vial recogido", "Llave recogida", "Vial usado · vida recuperada",
        "Vida llena · conservas el vial", "Sin viales disponibles", "Derrota · Reiniciar desde pausa"
    };
    return messages[notice];
}

static void scene_notices(C2D_TextBuf text, const M8Run *run)
{
    if (run->room == run->zone->finish && run->victory) {
        rect(98, 20, 204, 28, ink);
        label(text, 113, 23, 0.69f, mint, "Zona completada");
    }
    if (run->screen != M8_PLAY)
        return;
    const ZoneDoor *door = m8_near_door(run);
    if (door) {
        const bool locked = m8_door_locked(run, door);
        rect(92, 195, 216, 30, ink);
        label(text, 102, 200, 0.54f, locked ? gold : paper, locked ? "Puerta cerrada · falta la llave" : "↑  Cruzar puerta");
    }
    if (run->combat.counter.phase == COMBAT_WINDUP || run->combat.counter.phase == COMBAT_ACTIVE) {
        rect(126, 51, 148, 23, ink);
        label(text, 135, 53, 0.52f, red, run->combat.counter.phase == COMBAT_WINDUP ? "Vigía · aviso" : "Vigía · golpe");
    }
}

static void health(C2D_TextBuf text, unsigned hp)
{
    label(text, 17, 47, 0.46f, muted, "VIDA");
    for (unsigned i = 0; i < COMBAT_PLAYER_HP; ++i)
        rect(60 + i * 22, 51, 18, 11, i < hp ? red : dim);
    label(text, 177, 46, 0.51f, paper, "%u / %u", hp, COMBAT_PLAYER_HP);
}

static void display_error(C2D_TextBuf text, const M8Status *status)
{
    const size_t len = strlen(status->file);
    const char *file = len > 47 ? status->file + len - 47 : status->file;
    label(text, 17, 150, 0.46f, red, "Error al cargar el destino");
    label(text, 17, 168, 0.44f, paper, "%s", file);
    label(text, 17, 184, 0.42f, muted, "%.57s", status->error);
}

static void hud(C2D_TextBuf text, const M8Run *run, const M8Scene *scene, const M8Status *status)
{
    const char *room = run->zone->rooms[run->room].id;
    const char first = room[0] >= 'a' && room[0] <= 'z' ? room[0] - ('a' - 'A') : room[0];
    label(text, 17, 9, 0.84f, paper, "%c%.31s", first, room + 1);
    if (run->victory)
        label(text, 189, 21, 0.45f, mint, "Zona completada");
    health(text, run->combat.player_hp);
    rect(16, 73, 288, 36, panel);
    label(text, 28, 81, 0.56f, red, "Vial   × %zu", run->inventory[ZONE_TONIC]);
    label(text, 161, 81, 0.56f, gold, "Llave   × %zu", run->inventory[ZONE_KEY]);
    if (run->combat.attack.phase != COMBAT_IDLE)
        label(text, 17, 115, 0.52f, gold, "Ataque · %s", phase_name(run->combat.attack.phase));
    else if (run->enemy != ZONE_NONE)
        label(text, 17, 115, 0.52f, mint, run->combat.target_hp ? "Vigía   %u / %u" : "Vigía derrotado",
              run->combat.target_hp, COMBAT_TARGET_HP);
    if (status->error) {
        display_error(text, status);
    } else if (run->diagnostic) {
        label(text, 17, 142, 0.49f, muted, "%.1f FPS   Máx. %.2f ms", status->fps, status->max_ms);
        label(text, 17, 162, 0.44f, paper, "X %.1f   Y %.1f   Carga %.2f ms", run->player.x, run->player.y, status->load_ms);
        label(text, 17, 181, 0.42f, paper, "Sala %zu B   Pico %zu B", scene->texture_bytes, status->peak_bytes);
    } else if (run->notice || !run->combat.player_hp) {
        label(text, 17, 155, 0.52f, gold, "%s", message(run->combat.player_hp ? run->notice : M8_DOWN));
    }
    label(text, 17, 215, 0.43f, muted, "A Salto   B Desliza   Y Ataque   START Pausa");
}

static void menu(C2D_TextBuf text, const M8Run *run, const M8Status *status)
{
    static const char *const options[] = {"Continuar", "Inventario", "Reiniciar", "Salir"};
    const bool inventory = run->screen == M8_INVENTORY;
    label(text, 17, 9, 0.84f, paper, inventory ? "Inventario" : "Pausa");
    if (inventory) {
        health(text, run->combat.player_hp);
        for (unsigned i = 0; i < ZONE_ITEM_TYPES; ++i) {
            const float y = 80 + i * 40;
            rect(16, y, 288, 32, run->item == i ? dim : panel);
            label(text, 28, y + 6, 0.60f, paper, "%s", i == ZONE_TONIC ? "Vial" : "Llave");
            label(text, 239, y + 6, 0.60f, gold, "× %zu", run->inventory[i]);
        }
        if (run->notice)
            label(text, 17, 166, 0.51f, gold, "%s", message(run->notice));
        label(text, 17, 215, 0.46f, muted, run->item == ZONE_TONIC ? "A Usar vial   B Volver" : "B Volver");
    } else {
        for (unsigned i = 0; i < M8_PAUSE_OPTIONS; ++i) {
            const float y = 45 + i * 32;
            rect(16, y, status->error ? 131 : 288, 28, run->option == i ? dim : panel);
            label(text, 28, y + 4, 0.60f, paper, "%s", options[i]);
        }
        if (status->error) {
            label(text, 156, 61, 0.46f, red, "Error de carga");
            label(text, 156, 83, 0.43f, paper, "%.26s", status->file);
        }
        label(text, 17, 215, 0.46f, muted, "A Elegir   B Volver   START Continuar");
    }
}

bool m8_view_draw(C3D_RenderTarget *top, C3D_RenderTarget *bottom, C2D_TextBuf text, const M8Run *run,
                  const M8Scene *scene, const ActorAtlas *player, const ActorAtlas *enemy, const M8Status *status)
{
    if (!room_view_begin(top))
        return true;
    C2D_TextBufClear(text);
    const bool complete = draw_world(run, scene, player, enemy);
    scene_notices(text, run);
    C2D_TargetClear(bottom, ink);
    C2D_SceneBegin(bottom);
    C3D_SetScissor(GPU_SCISSOR_DISABLE, 0, 0, 0, 0);
    if (run->screen == M8_PLAY)
        hud(text, run, scene, status);
    else
        menu(text, run, status);
    C3D_FrameEnd(0);
    return complete;
}
