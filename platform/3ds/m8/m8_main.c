#include "m8_view.h"
#include "asset_path.h"

#include <errno.h>
#include <inttypes.h>
#include <stdlib.h>

static const char fallback[] = "sdmc:/3ds/cvstodia-m8/";

typedef struct {
    const char *launch;
    Zone zone;
    M8Run run;
    M8Scene scene;
    ActorAtlas player, enemy;
    M8Status status;
    char zone_error[128];
    uint64_t steps, session;
    u64 last_frame, frame_ticks, worst_frame;
    unsigned intervals;
} Game;

static double milliseconds(u64 ticks)
{
    return ticks * 1000.0 / SYSCLOCK_ARM11;
}

static FILE *data_file(const Game *game, const char *name, const char *mode)
{
    char path[PATH_MAX + 1];
    if (!asset_path(path, sizeof(path), game->launch, fallback, name)) {
        errno = ENAMETOOLONG;
        return NULL;
    }
    return fopen(path, mode);
}

static void free_scene(M8Scene *scene)
{
    room_view_free_pages(scene->pages, scene->visual.page_count);
    cvly_free(&scene->visual);
    cvco_free(&scene->collision);
    *scene = (M8Scene){0};
}

static const char *load_scene(Game *game, M8Scene *scene, size_t room)
{
    const char *id = game->zone.rooms[room].id;
    char directory[PATH_MAX - 31];
    char *name = game->status.file;
    const size_t capacity = sizeof(game->status.file);
    const int length = snprintf(directory, sizeof(directory), "rooms/%s", id);
    if (length < 0 || (size_t)length >= sizeof(directory)) {
        snprintf(name, capacity, "rooms/%.60s", id);
        return "Ruta de sala demasiado larga.";
    }
    snprintf(name, capacity, "%s/room.cvco", directory);
    FILE *file = data_file(game, name, "rb");
    if (!file)
        return strerror(errno);
    const CvcoResult collision = cvco_read(file, &scene->collision);
    fclose(file);
    if (collision != CVCO_OK)
        return "Colision CVCO invalida o incompleta.";
    const char *anchor = zone_check_room(&game->zone, room, &scene->collision);
    if (anchor)
        return anchor;

    snprintf(name, capacity, "%s/room.cvly", directory);
    file = data_file(game, name, "rb");
    if (!file)
        return strerror(errno);
    const CvlyResult visual = cvly_read(file, &scene->visual);
    fclose(file);
    if (visual != CVLY_OK)
        return room_view_error(visual);
    const uint64_t capacity_needed = (uint64_t)scene->visual.piece_count + 4ull * scene->collision.count +
                                     3ull * game->zone.item_count + M8_VIEW_UI_ITEMS;
    if (capacity_needed > ROOM_VIEW_MAX_IMAGES)
        return "Demasiados elementos en esta sala.";
    scene->pages = calloc(scene->visual.page_count, sizeof(*scene->pages));
    if (!scene->pages)
        return "Memoria insuficiente para paginas.";
    unsigned page;
    const char *error = room_view_load_pages(&scene->visual, scene->pages, game->launch, fallback,
                                              &scene->texture_bytes, directory, &page);
    if (error)
        snprintf(name, capacity, "%s/page-%u.t3x", directory, page);
    return error;
}

static bool switch_scene(void *context, size_t room)
{
    Game *game = context;
    M8Scene destination = {0};
    const u64 start = svcGetSystemTick();
    C3D_FrameSync();
    M8Status *s = &game->status;
    s->error = load_scene(game, &destination, room);
    s->last_peak_bytes = s->shared_bytes + game->scene.texture_bytes + destination.texture_bytes;
    if (s->last_peak_bytes > s->peak_bytes)
        s->peak_bytes = s->last_peak_bytes;
    if (s->error) {
        free_scene(&destination);
    } else {
        free_scene(&game->scene);
        game->scene = destination;
        s->file[0] = '\0';
    }
    s->load_ms = milliseconds(svcGetSystemTick() - start);
    game->last_frame = 0;
    return !s->error;
}

static const char *load_game(Game *game)
{
    strcpy(game->status.file, "zone.txt");
    FILE *file = data_file(game, game->status.file, "rb");
    if (!file)
        return strerror(errno);
    const bool ready = zone_read(file, &game->zone, game->zone_error, sizeof(game->zone_error));
    fclose(file);
    if (!ready)
        return game->zone_error;
    if (!m8_init(&game->run, &game->zone))
        return "No hay memoria para la sesion.";

    const char *asset;
    const unsigned player_poses = (1u << CVAN_TARGET_IDLE) - 1;
    const unsigned enemy_poses = ((1u << CVAN_CLIP_COUNT) - 1) ^ player_poses;
    const char *error = actor_atlas_load(&game->player, game->launch, fallback, "player.cvan", "player.t3x",
                                         player_poses, false, &game->status.shared_bytes, &asset);
    if (!error)
        error = actor_atlas_load(&game->enemy, game->launch, fallback, "enemy.cvan", "enemy.t3x",
                                  enemy_poses, false, &game->status.shared_bytes, &asset);
    if (error) {
        strcpy(game->status.file, asset);
        return error;
    }
    if (!switch_scene(game, game->zone.start))
        return game->status.error;
    m8_reset(&game->run, &game->scene.collision);
    game->session = 1;
    return NULL;
}

static void trace_state(FILE *file, const Game *game, const char *event)
{
    const M8Run *run = &game->run;
    const PlayerAnimation player = m8_player_animation(run), enemy = m8_enemy_animation(run);
    const CvanFrame *frame = player_animation_frame(&game->player.animation, player);
    const CvanFrame *target = player_animation_frame(&game->enemy.animation, enemy);
    fprintf(file, "%" PRIu64 ",%" PRIu64 ",%s,%d,%d,%d,%d,%d,%.3f,%.3f,%d,%u,%u,%zu,%zu,%d,%d,%u,%d,%u,%d,"
                  "%.3f,%zu,%zu,%zu,%.3f,%.3f,%s,%.3f,%d,%d,%s\n",
            game->session, game->steps, game->zone.rooms[run->room].id, run->screen, run->option, run->item,
            run->diagnostic, run->notice, run->player.x, run->player.y, run->player.facing, run->combat.player_hp,
            run->combat.target_hp, run->inventory[ZONE_TONIC], run->inventory[ZONE_KEY], run->victory,
            player.pose, frame ? frame->subtexture : 0, enemy.pose, target ? target->subtexture : 0,
            run->combat.attack.phase, game->status.load_ms, game->scene.texture_bytes, game->status.last_peak_bytes,
            game->status.peak_bytes, game->status.fps, game->status.max_ms,
            game->status.error ? game->status.file : "", run->player.vx, run->player.grounded,
            run->combat.attack_facing, event);
    fflush(file);
}

static FILE *open_trace(const Game *game)
{
    FILE *flag = data_file(game, "m8-trace.on", "rb");
    if (!flag)
        return NULL;
    fclose(flag);
    FILE *file = data_file(game, "m8-run.csv", "w");
    if (file)
        fputs("session,step,room,screen,option,item,diagnostic,notice,x,y,facing,hp,enemy_hp,tonics,keys,victory,"
              "pose,frame,enemy_pose,enemy_frame,attack,load_ms,room_bytes,switch_peak_bytes,peak_bytes,fps,max_ms,error,"
              "vx,grounded,attack_facing,event\n", file);
    return file;
}

static void record_frame(Game *game)
{
    const u64 now = svcGetSystemTick();
    if (game->last_frame) {
        const u64 elapsed = now - game->last_frame;
        game->frame_ticks += elapsed;
        ++game->intervals;
        if (elapsed > game->worst_frame)
            game->worst_frame = elapsed;
        game->status.fps = (double)game->intervals * SYSCLOCK_ARM11 / game->frame_ticks;
        game->status.max_ms = milliseconds(game->worst_frame);
    }
    game->last_frame = now;
}

static const char *play(Game *game, C3D_RenderTarget *top, C3D_RenderTarget *bottom, C2D_TextBuf text)
{
    u64 last = svcGetSystemTick(), accumulator = 0;
    MovementInput input = {0};
    bool attack = false;
    FILE *trace = open_trace(game);
    const char *error = NULL;
    while (aptMainLoop()) {
        hidScanInput();
        const u32 pressed = hidKeysDown();
        const M8Screen before = game->run.screen;
        const M8Buttons buttons = {pressed & KEY_START, pressed & KEY_B, pressed & KEY_DUP, pressed & KEY_DDOWN,
                                   pressed & KEY_A, pressed & KEY_X};
        const M8Command command = m8_menu(&game->run, buttons);
        if (command == M8_LEAVE_GAME) {
            if (trace)
                trace_state(trace, game, "exit");
            break;
        }
        bool reset_clock = before != M8_PLAY || game->run.screen != M8_PLAY;
        if (command == M8_RESET_SESSION) {
            if (game->run.room == game->zone.start || switch_scene(game, game->zone.start)) {
                game->status.error = NULL;
                m8_reset(&game->run, &game->scene.collision);
                ++game->session;
                game->steps = 0;
            }
        } else if (!reset_clock && buttons.up) {
            const ZoneDoor *door = m8_near_door(&game->run);
            reset_clock = door && !m8_door_locked(&game->run, door);
            m8_cross(&game->run, switch_scene, game);
        }
        const u64 now = svcGetSystemTick();
        if (reset_clock) {
            accumulator = 0;
            input = (MovementInput){0};
            attack = false;
        } else {
            circlePosition pad;
            hidCircleRead(&pad);
            input.axis = pad.dx / 156.0f;
            input.hold_jump = (hidKeysHeld() & KEY_A) != 0;
            input.jump |= (pressed & KEY_A) != 0;
            input.slide |= (pressed & KEY_B) != 0;
            attack |= (pressed & KEY_Y) != 0;
            const u64 elapsed = now - last, cap = SYSCLOCK_ARM11 / 10;
            accumulator += (elapsed < cap ? elapsed : cap) * MOVEMENT_HZ;
            while (accumulator >= SYSCLOCK_ARM11) {
                m8_step(&game->run, &game->scene.collision, input, attack);
                ++game->steps;
                input.jump = input.slide = attack = false;
                accumulator -= SYSCLOCK_ARM11;
            }
        }
        last = now;
        if (!m8_view_draw(top, bottom, text, &game->run, &game->scene, &game->player, &game->enemy, &game->status)) {
            error = "Demasiados elementos visibles por cuadro.";
            break;
        }
        if (game->run.screen == M8_PLAY)
            record_frame(game);
        else
            game->last_frame = 0;
        if (trace)
            trace_state(trace, game, "");
    }
    if (trace)
        fclose(trace);
    return error;
}

int main(int argc, char *argv[])
{
    gfxInitDefault();
    Game *game = calloc(1, sizeof(*game));
    const char *error = game ? room_view_init(ROOM_VIEW_MAX_IMAGES) : "No hay memoria para iniciar M8.";
    if (!error) {
        game->launch = argc > 0 ? argv[0] : NULL;
        C3D_RenderTarget *top = C2D_CreateScreenTarget(GFX_TOP, GFX_LEFT);
        C3D_RenderTarget *bottom = C2D_CreateScreenTarget(GFX_BOTTOM, GFX_LEFT);
        C2D_TextBuf text = C2D_TextBufNew(M8_VIEW_UI_ITEMS);
        error = top && bottom && text ? load_game(game) : "No se pudo iniciar la interfaz.";
        if (!error)
            error = play(game, top, bottom, text);
        C3D_FrameSync();
        if (text)
            C2D_TextBufDelete(text);
        free_scene(&game->scene);
        actor_atlas_free(&game->player);
        actor_atlas_free(&game->enemy);
        C2D_Fini();
        C3D_Fini();
    }
    if (error) {
        consoleInit(GFX_BOTTOM, NULL);
        printf("Cvstodia3DS M8\n\n%s\n%s\n\nSTART sale.\n", game ? game->status.file : "", error);
        while (aptMainLoop()) {
            hidScanInput();
            if (hidKeysDown() & KEY_START)
                break;
            gspWaitForVBlank();
        }
    }
    if (game) {
        m8_free(&game->run);
        zone_free(&game->zone);
        free(game);
    }
    gfxExit();
    return error ? EXIT_FAILURE : EXIT_SUCCESS;
}
