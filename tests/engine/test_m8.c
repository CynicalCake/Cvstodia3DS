#include "m8.h"

#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    const char *root;
    const Zone *zone;
    CvcoRoom collision;
    bool missing;
    unsigned attempts;
} Fixture;

static FILE *open_data(const char *root, const char *directory, const char *name)
{
    char path[2048];
    const int n = snprintf(path, sizeof(path), "%s/%s%s%s", root, directory ? directory : "",
                           directory ? "/" : "", name);
    assert(n > 0 && (size_t)n < sizeof(path));
    return fopen(path, "rb");
}

static bool load(void *context, size_t room)
{
    Fixture *fixture = context;
    char directory[512];
    const int n = snprintf(directory, sizeof(directory), "rooms/%s", fixture->zone->rooms[room].id);
    assert(n > 0 && (size_t)n < sizeof(directory));
    ++fixture->attempts;
    FILE *file = open_data(fixture->root, directory, fixture->missing ? "missing.cvco" : "room.cvco");
    if (!file)
        return false;
    CvcoRoom destination = {0};
    const CvcoResult result = cvco_read(file, &destination);
    fclose(file);
    assert(result == CVCO_OK);
    assert(!zone_check_room(fixture->zone, room, &destination));
    CvlyRoom visual = {0};
    file = open_data(fixture->root, directory, "room.cvly");
    assert(file && cvly_read(file, &visual) == CVLY_OK);
    fclose(file);
    assert(visual.page_count > 0);
    cvly_free(&visual);
    cvco_free(&fixture->collision);
    fixture->collision = destination;
    return true;
}

static void idle(M8Run *run, Fixture *fixture, unsigned ticks)
{
    for (unsigned i = 0; i < ticks; ++i)
        m8_step(run, &fixture->collision, (MovementInput){0}, false);
}

static void walk(M8Run *run, Fixture *fixture, double x)
{
    for (unsigned i = 0; i < 250; ++i) {
        const double offset = x - run->player.x;
        if (fabs(offset) <= 4 && fabs(run->player.vx) < 5)
            return;
        const float axis = fabs(offset) > fmax(3.0, fabs(run->player.vx) * 0.1) ? (offset < 0 ? -1 : 1) : 0;
        m8_step(run, &fixture->collision, (MovementInput){.axis = axis}, false);
    }
    fprintf(stderr, "No se llego a %.1f desde %.3f\n", x, run->player.x);
    abort();
}

static void checkpoint(FILE *output, const char *label, const M8Run *run)
{
    fprintf(output, "%s,%s,%.3f,%.3f,%d,%u,%u,%zu,%zu,%d\n", label, run->zone->rooms[run->room].id,
            run->player.x, run->player.y, run->player.facing, run->combat.player_hp, run->combat.target_hp,
            run->inventory[ZONE_TONIC], run->inventory[ZONE_KEY], run->victory);
}

static void reject(const char *records)
{
    FILE *file = tmpfile();
    assert(file && fputs(records, file) >= 0);
    Zone zone = {0};
    char error[150];
    assert(!zone_read(file, &zone, error, sizeof(error)) && *error);
    assert(!zone.source);
    fclose(file);
}

static void invalid_zones(void)
{
    reject("CVZONE 2\nroom a\nstart a\nfinish a\n");
    reject("CVZONE 1\nroom A\nstart A\nfinish A\n");
    reject("CVZONE 1\nroom a\nroom a\nstart a\nfinish a\n");
    reject("CVZONE 1\nroom a\nstart a\nfinish a\nentry a west nan 0 1\n");
    reject("CVZONE 1\nroom a\nstart a\nfinish a\nitem a i bad 0 0 always\n");
    reject("CVZONE 1\nroom a\nstart a\nfinish a\nitem a i key 0 0 after_clear\n");
    reject("CVZONE 1\nroom a\nstart a\nfinish a\nitem a i key 0 0 always\nitem a i tonic 0 0 always\n");
    reject("CVZONE 1\nroom a\nstart a\nfinish a\ndoor a 0 1 0 a ghost free\n");
    reject("CVZONE 1\nroom a\nroom b\nstart a\nfinish b\nentry b w 1 0 1\ndoor a 0 1 0 b w free\n");
    reject("CVZONE 1\nroom a\nroom b\nstart a\nfinish b\nentry b w 1 0 1\nentry a e 1 0 1\n"
           "door a 0 1 0 b w key\ndoor b 0 1 0 a e free\nitem b i key 0 0 always\n");
    reject("CVZONE 1\nroom a\nstart a\nfinish a\nentry a w 1 0 1\n"
           "door a 0 3 0 a w free\ndoor a 3 5 4 a w free\n");
}

static CvanAtlas read_atlas(const char *root, const char *name, CvanPose first, CvanPose last)
{
    CvanAtlas atlas = {0};
    FILE *file = open_data(root, NULL, name);
    assert(file && cvan_read(file, &atlas));
    fclose(file);
    for (CvanPose pose = first; pose <= last; ++pose)
        assert(atlas.clips[pose].count);
    return atlas;
}

static void attack_trace(FILE *csv, M8Run *run, Fixture *fixture, const CvanAtlas *player, const CvanAtlas *enemy,
                         unsigned attack, int direction, bool freeze)
{
    const unsigned original_hp = run->combat.target_hp;
    const unsigned player_hp = run->combat.player_hp;
    unsigned phases[5] = {0}, target_phases[5] = {0};
    bool changed_frame = false;
    uint16_t first_frame = 0;
    for (unsigned i = 0; i < 64; ++i) {
        m8_step(run, &fixture->collision, (MovementInput){0}, i == 0);
        const Combat c = run->combat;
        const PlayerAnimation p = m8_player_animation(run), e = m8_enemy_animation(run);
        const CvanFrame *pf = player_animation_frame(player, p), *ef = player_animation_frame(enemy, e);
        assert(pf && ef);
        if (c.attack.phase != COMBAT_IDLE)
            assert(c.attack_facing == direction);
        assert((p.pose == CVAN_ACTIVE) == (c.attack.phase == COMBAT_ACTIVE));
        assert((e.pose == CVAN_TARGET_ACTIVE) == (c.counter.phase == COMBAT_ACTIVE));
        if (i < 4)
            assert(c.target_hp == original_hp);
        else
            assert(c.target_hp == original_hp - 1);
        if (c.attack.phase == COMBAT_ACTIVE) {
            if (!phases[COMBAT_ACTIVE])
                first_frame = pf->subtexture;
            changed_frame |= pf->subtexture != first_frame;
        }
        ++phases[c.attack.phase];
        ++target_phases[c.counter.phase];
        Player actor = run->player;
        actor.facing = direction;
        fprintf(csv, "%u,%d,%u,%.9f,%.9f,%d,%d,%u,%.3f,%.3f,%d,%d,%u,%u,%u\n", attack, direction, i,
                (double)i / MOVEMENT_HZ, (i + 1.0) / MOVEMENT_HZ, c.attack.phase, p.pose, pf->subtexture,
                player_sprite_left(&actor, pf->offset_x, pf->width), pf->offset_y, c.counter.phase, e.pose, ef->subtexture,
                c.player_hp, c.target_hp);
        if (freeze && i == 0) {
            m8_menu(run, (M8Buttons){.start = true});
            idle(run, fixture, 90);
            assert(run->screen == M8_PAUSE && run->combat.attack.steps == 1 && run->combat.target_hp == original_hp);
            m8_menu(run, (M8Buttons){.start = true});
        }
    }
    assert(changed_frame);
    assert(phases[COMBAT_WINDUP] == 4 && phases[COMBAT_ACTIVE] == 6 && phases[COMBAT_RECOVERY] == 10);
    if (original_hp > 1) {
        assert(target_phases[COMBAT_REACT] == 6 && target_phases[COMBAT_WINDUP] == 24 &&
               target_phases[COMBAT_ACTIVE] == 8 && target_phases[COMBAT_RECOVERY] == 16);
        assert(run->combat.player_hp == player_hp - 1);
    }
}

static void inventory(M8Run *run, Fixture *fixture)
{
    const double feet = run->player.x;
    const unsigned invulnerability = run->combat.invulnerability;
    m8_menu(run, (M8Buttons){.start = true});
    m8_menu(run, (M8Buttons){.down = true});
    m8_menu(run, (M8Buttons){.choose = true});
    assert(run->screen == M8_INVENTORY);
    for (unsigned i = 0; i < 90; ++i)
        m8_step(run, &fixture->collision, (MovementInput){.axis = 1, .jump = true}, true);
    assert(run->player.x == feet && run->combat.invulnerability == invulnerability);
    m8_menu(run, (M8Buttons){.down = true});
    m8_menu(run, (M8Buttons){.choose = true});
    assert(run->inventory[ZONE_TONIC] == 1);
    m8_menu(run, (M8Buttons){.up = true});
    m8_menu(run, (M8Buttons){.choose = true});
    m8_menu(run, (M8Buttons){.back = true});
    assert(run->screen == M8_PAUSE);
    m8_menu(run, (M8Buttons){.back = true});
    assert(run->screen == M8_PLAY);
}

static double threshold(const ZoneDoor *door)
{
    return ((double)door->left + door->right) / 2;
}

int main(int argc, char **argv)
{
    assert(argc == 4);
    invalid_zones();
    FILE *file = open_data(argv[1], NULL, "zone.txt");
    FILE *route = fopen(argv[2], "w"), *attacks = fopen(argv[3], "w");
    assert(file && route && attacks);
    Fixture fixture = {.root = argv[1]};
    Zone zone = {0};
    char error[128];
    if (!zone_read(file, &zone, error, sizeof(error))) {
        fputs(error, stderr);
        return EXIT_FAILURE;
    }
    fclose(file);
    assert(zone.room_count == 3 && zone.door_count == 4 && zone.enemy_count == 1 && zone.item_count == 2);
    const ZoneDoor *start_exit = &zone.doors[0], *gallery_west = &zone.doors[1];
    const ZoneDoor *gallery_east = &zone.doors[2], *finish_exit = &zone.doors[3];
    assert(start_exit->room == zone.start && gallery_west->room == gallery_east->room && gallery_east->key);
    assert(finish_exit->room == zone.finish && zone.enemies[0].room == gallery_west->room);
    const double enemy_x = zone.enemies[0].feet.x;
    fputs("event,room,x,y,facing,hp,enemy_hp,tonics,keys,victory\n", route);
    fputs("attack,direction,step,input_time_s,sample_time_s,player_phase,player_pose,player_frame,left_x,offset_y,"
          "enemy_phase,enemy_pose,enemy_frame,hp,enemy_hp\n", attacks);
    CvanAtlas player = read_atlas(argv[1], "player.cvan", CVAN_IDLE, CVAN_DOWN);
    CvanAtlas enemy = read_atlas(argv[1], "enemy.cvan", CVAN_TARGET_IDLE, CVAN_TARGET_DOWN);
    M8Run run;
    fixture.zone = &zone;
    assert(m8_init(&run, &zone) && load(&fixture, zone.start));
    m8_reset(&run, &fixture.collision);
    assert(run.player.x == fixture.collision.spawn_x && run.player.facing == 1 && run.combat.player_hp == 5);
    checkpoint(route, "spawn", &run);
    m8_step(&run, &fixture.collision, (MovementInput){.jump = true}, false);
    assert(!run.player.grounded);
    idle(&run, &fixture, 60);
    walk(&run, &fixture, zone.items[0].feet.x + 10);
    assert(run.inventory[ZONE_TONIC] == 1);
    inventory(&run, &fixture);
    assert(run.notice == M8_FULL_HP && run.inventory[ZONE_TONIC] == 1);
    checkpoint(route, "tonic_at_full_hp", &run);
    walk(&run, &fixture, threshold(start_exit));
    fixture.missing = true;
    const CvcoShape *shapes = fixture.collision.shapes;
    assert(!m8_cross(&run, load, &fixture) && run.room == zone.start && fixture.collision.shapes == shapes);
    checkpoint(route, "missing_destination_keeps_room", &run);
    fixture.missing = false;
    assert(m8_cross(&run, load, &fixture) && run.player.x == zone.entries[start_exit->destination].feet.x &&
           run.player.facing == zone.entries[start_exit->destination].facing);
    checkpoint(route, "first_cross", &run);
    walk(&run, &fixture, threshold(gallery_west));
    assert(m8_cross(&run, load, &fixture) && run.player.x == zone.entries[gallery_west->destination].feet.x &&
           run.player.facing == zone.entries[gallery_west->destination].facing);
    assert(run.inventory[ZONE_TONIC] == 1 && run.combat.player_hp == 5);
    checkpoint(route, "first_return", &run);
    walk(&run, &fixture, threshold(start_exit));
    assert(m8_cross(&run, load, &fixture));
    walk(&run, &fixture, threshold(gallery_east));
    const unsigned attempts = fixture.attempts;
    assert(!m8_cross(&run, load, &fixture) && run.notice == M8_KEY_REQUIRED && fixture.attempts == attempts);
    checkpoint(route, "locked", &run);
    walk(&run, &fixture, enemy_x + 31);
    assert(run.player.facing == -1);
    attack_trace(attacks, &run, &fixture, &player, &enemy, 1, -1, true);
    checkpoint(route, "left_attack_and_counter", &run);
    walk(&run, &fixture, threshold(gallery_west));
    assert(m8_cross(&run, load, &fixture) && run.room == zone.start && run.combat.player_hp == 4);
    assert(run.inventory[ZONE_TONIC] == 1);
    checkpoint(route, "return_with_reduced_hp", &run);
    walk(&run, &fixture, threshold(start_exit));
    assert(m8_cross(&run, load, &fixture) && run.combat.player_hp == 4 && run.combat.target_hp == 2);
    checkpoint(route, "reenter_with_reduced_hp", &run);
    walk(&run, &fixture, enemy_x - 52);
    walk(&run, &fixture, enemy_x - 31);
    assert(run.player.facing == 1);
    attack_trace(attacks, &run, &fixture, &player, &enemy, 2, 1, false);
    assert(run.combat.player_hp == 3);
    inventory(&run, &fixture);
    assert(run.notice == M8_TONIC_USED && run.combat.player_hp == 5 && !run.inventory[ZONE_TONIC]);
    checkpoint(route, "healed_two_hp", &run);
    attack_trace(attacks, &run, &fixture, &player, &enemy, 3, 1, false);
    assert(m8_item_visible(&run, 1));
    checkpoint(route, "enemy_down_key_visible", &run);
    walk(&run, &fixture, zone.items[1].feet.x + 4);
    assert(run.inventory[ZONE_KEY] == 1);
    walk(&run, &fixture, threshold(gallery_east));
    assert(m8_cross(&run, load, &fixture) && run.victory && run.inventory[ZONE_KEY] == 1);
    checkpoint(route, "victory", &run);
    const size_t completed_room = run.room;
    walk(&run, &fixture, threshold(finish_exit));
    assert(m8_cross(&run, load, &fixture) && run.room != completed_room);
    assert(!run.combat.target_hp && run.victory && !m8_item_visible(&run, 1));
    checkpoint(route, "return_through_gallery", &run);
    walk(&run, &fixture, threshold(gallery_west));
    assert(m8_cross(&run, load, &fixture) && run.room == zone.start && !m8_item_visible(&run, 0));
    checkpoint(route, "return_to_start", &run);
    m8_menu(&run, (M8Buttons){.diagnostic = true});
    assert(run.diagnostic);
    m8_menu(&run, (M8Buttons){.start = true});
    m8_menu(&run, (M8Buttons){.down = true});
    m8_menu(&run, (M8Buttons){.down = true});
    assert(m8_menu(&run, (M8Buttons){.choose = true}) == M8_RESET_SESSION);
    m8_reset(&run, &fixture.collision);
    assert(m8_item_visible(&run, 0) && run.combat.player_hp == 5 && run.enemy_hp[0] == 3 && !run.victory);
    assert(!run.inventory[ZONE_KEY] && !run.inventory[ZONE_TONIC]);
    checkpoint(route, "reset", &run);
    m8_menu(&run, (M8Buttons){.start = true});
    m8_menu(&run, (M8Buttons){.up = true});
    assert(m8_menu(&run, (M8Buttons){.choose = true}) == M8_LEAVE_GAME);

    /* Exercise the defeat and reset path with one HP at the start of a counterattack. */
    m8_menu(&run, (M8Buttons){.start = true});
    walk(&run, &fixture, threshold(start_exit));
    assert(m8_cross(&run, load, &fixture));
    walk(&run, &fixture, enemy_x - 31);
    run.combat.player_hp = 1;
    m8_step(&run, &fixture.collision, (MovementInput){0}, true);
    idle(&run, &fixture, 50);
    assert(!run.combat.player_hp && m8_player_animation(&run).pose == CVAN_DOWN && !m8_near_door(&run));
    m8_menu(&run, (M8Buttons){.start = true});
    m8_menu(&run, (M8Buttons){.down = true});
    m8_menu(&run, (M8Buttons){.down = true});
    assert(m8_menu(&run, (M8Buttons){.choose = true}) == M8_RESET_SESSION);
    assert(load(&fixture, zone.start));
    m8_reset(&run, &fixture.collision);
    assert(run.combat.player_hp == 5 && run.enemy_hp[0] == 3 && m8_item_visible(&run, 0));
    assert(fclose(route) == 0 && fclose(attacks) == 0);
    cvan_free(&player);
    cvan_free(&enemy);
    cvco_free(&fixture.collision);
    m8_free(&run);
    zone_free(&zone);
    puts("M8: lector, cruce transaccional, combate a ambos lados, inventario, pausa, victoria, regreso y reinicio OK");
    return EXIT_SUCCESS;
}
