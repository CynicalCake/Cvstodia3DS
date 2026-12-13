#ifndef CVSTODIA_ACTOR_ATLAS_H
#define CVSTODIA_ACTOR_ATLAS_H

#include "cvan.h"
#include "player_animation.h"
#include "room_view.h"

typedef struct {
    CvanAtlas animation;
    RoomPage page;
} ActorAtlas;

const char *actor_atlas_load(ActorAtlas *atlas, const char *launch_path, const char *fallback,
                            const char *descriptor, const char *texture, unsigned required_poses,
                            bool optional, size_t *texture_bytes, const char **failed_file);
void actor_atlas_free(ActorAtlas *atlas);

#endif
