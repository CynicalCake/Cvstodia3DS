#ifndef CVSTODIA_M8_H
#define CVSTODIA_M8_H

#include "combat.h"
#include "player_animation.h"
#include "zone.h"

typedef enum { M8_PLAY, M8_PAUSE, M8_INVENTORY } M8Screen;
typedef enum { M8_CONTINUE, M8_OPEN_INVENTORY, M8_RESTART, M8_EXIT, M8_PAUSE_OPTIONS } M8PauseOption;
typedef enum { M8_NO_COMMAND, M8_RESET_SESSION, M8_LEAVE_GAME } M8Command;
typedef enum {
    M8_NO_NOTICE, M8_KEY_REQUIRED, M8_GOT_TONIC, M8_GOT_KEY, M8_TONIC_USED, M8_FULL_HP, M8_NO_TONIC, M8_DOWN
} M8Notice;

typedef struct {
    bool start, back, up, down, choose, diagnostic;
} M8Buttons;

typedef struct {
    const Zone *zone;
    size_t room, enemy;
    unsigned *enemy_hp;
    bool *collected;
    size_t inventory[ZONE_ITEM_TYPES];
    bool victory, diagnostic;
    M8Screen screen;
    M8PauseOption option;
    ZoneItemType item;
    M8Notice notice;
    unsigned notice_steps;
    Player player;
    PlayerAnimation animation;
    uint64_t player_down_steps, enemy_pose_steps;
    CvanPose enemy_pose;
    Combat combat;
} M8Run;

bool m8_init(M8Run *run, const Zone *zone);
void m8_free(M8Run *run);
void m8_reset(M8Run *run, const CvcoRoom *collision);
const ZoneDoor *m8_near_door(const M8Run *run);
bool m8_door_locked(const M8Run *run, const ZoneDoor *door);
typedef bool (*M8LoadRoom)(void *context, size_t room);
/* The loader owns the transaction for graphics/collision and returns false with the old room still in place. */
bool m8_cross(M8Run *run, M8LoadRoom load, void *context);
bool m8_item_visible(const M8Run *run, size_t item);
M8Command m8_menu(M8Run *run, M8Buttons pressed);
void m8_step(M8Run *run, const CvcoRoom *collision, MovementInput input, bool attack_pressed);
PlayerAnimation m8_player_animation(const M8Run *run);
PlayerAnimation m8_enemy_animation(const M8Run *run);

#endif
