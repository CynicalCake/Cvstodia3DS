#ifndef CVSTODIA_MOVEMENT_H
#define CVSTODIA_MOVEMENT_H

#include <stdbool.h>

#include "cvco.h"
#include "cvly.h"

enum { MOVEMENT_HZ = 60, PLAYER_WIDTH = 16, PLAYER_HEIGHT = 32 };

typedef struct {
    float axis;
    bool jump, slide;
} MovementInput;

typedef struct {
    double x, y, vx, vy;
    int facing;
    unsigned slide_steps;
    bool grounded;
} Player;

Player movement_spawn(const CvcoRoom *room);
void movement_step(const CvcoRoom *room, Player *player, MovementInput input);
CvlyPoint movement_camera(const CvlyRoom *visual, const Player *player);

#endif
