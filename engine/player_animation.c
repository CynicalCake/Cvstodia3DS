#include "player_animation.h"

CvanPose player_pose(const Player *player)
{
    if (!player->grounded)
        return player->vy < 0.0 ? CVAN_JUMP : CVAN_FALL;
    if (player->slide_steps)
        return CVAN_DASH;
    return player->vx != 0.0 ? CVAN_RUN : CVAN_IDLE;
}

void player_animation_step(PlayerAnimation *animation, const Player *player)
{
    const CvanPose pose = player_pose(player);
    animation->steps = pose == animation->pose ? animation->steps + 1 : 0;
    animation->pose = pose;
}

const CvanFrame *player_animation_frame(const CvanAtlas *atlas, PlayerAnimation animation)
{
    return cvan_frame(atlas, animation.pose, animation.steps * UINT64_C(1000000) / MOVEMENT_HZ);
}

double player_sprite_left(const Player *player, float offset_x, uint16_t width)
{
    return player->x + (player->facing > 0 ? (double)offset_x : -(double)offset_x - width);
}
