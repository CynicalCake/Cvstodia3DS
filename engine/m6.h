#ifndef CVSTODIA_M6_H
#define CVSTODIA_M6_H

#include "combat.h"
#include "player_animation.h"

typedef enum { M6_CLOISTER, M6_VESTIBULE } M6Room;
typedef enum { M6_DOOR_OUT_OF_REACH, M6_DOOR_LOCKED, M6_DOOR_READY } M6DoorAccess;

typedef struct {
    double left, right, floor;
} M6Door;

typedef struct {
    Player player;
    PlayerAnimation animation;
    Combat combat;
    M6Room room;
} M6Run;

extern const M6Door m6_doors[2];

M6Run m6_reset(const CvcoRoom *cloister);
void m6_step(M6Run *run, const CvcoRoom *collision, MovementInput input, bool attack_pressed);
M6DoorAccess m6_door_access(const M6Run *run);
M6Room m6_other_room(M6Room room);
/* Apply the arrival after the platform has loaded the destination successfully. */
void m6_enter(M6Run *run, const CvcoRoom *destination);

#endif
