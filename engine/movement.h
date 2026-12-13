#ifndef CVSTODIA_MOVEMENT_H
#define CVSTODIA_MOVEMENT_H

#include <stdbool.h>

#include "cvco.h"
#include "cvly.h"

enum { MOVEMENT_HZ = 60, PLAYER_WIDTH = 16, PLAYER_HEIGHT = 32 };

typedef struct {
    float axis;
    bool jump, slide, hold_jump;
} MovementInput;

typedef enum { MOVEMENT_FIXTURE, MOVEMENT_PC } MovementMode;

typedef struct {
    double x, y, vx, vy;
    int facing;
    unsigned slide_steps, cooldown_steps, jump_steps, coyote_steps;
    MovementMode mode;
    bool grounded, reduced_body;
} Player;

Player movement_spawn(const CvcoRoom *room, MovementMode mode);
bool movement_supported(const CvcoRoom *room, double x, double y, double tolerance);
void movement_step(const CvcoRoom *room, Player *player, MovementInput input);
CvlyPoint movement_camera(const CvlyRoom *visual, const Player *player);

#endif
