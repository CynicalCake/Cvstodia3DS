#ifndef CVSTODIA_PLAYER_ANIMATION_H
#define CVSTODIA_PLAYER_ANIMATION_H

#include "cvan.h"
#include "movement.h"

typedef struct {
    CvanPose pose;
    uint64_t steps;
} PlayerAnimation;

CvanPose player_pose(const Player *player);
void player_animation_step(PlayerAnimation *animation, const Player *player);
const CvanFrame *player_animation_frame(const CvanAtlas *atlas, PlayerAnimation animation);
double player_sprite_left(const Player *player, float offset_x, uint16_t width);

#endif
