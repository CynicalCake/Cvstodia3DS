#ifndef CVSTODIA_COMBAT_H
#define CVSTODIA_COMBAT_H

#include "movement.h"

enum { COMBAT_PLAYER_HP = 5, COMBAT_TARGET_HP = 3, COMBAT_INVULNERABILITY_STEPS = 18 };

typedef enum { COMBAT_IDLE, COMBAT_REACT, COMBAT_WINDUP, COMBAT_ACTIVE, COMBAT_RECOVERY } CombatPhase;
typedef enum { COMBAT_NONE, COMBAT_HIT, COMBAT_MISS, COMBAT_DEFEATED } CombatResult;
typedef enum { COMBAT_TARGET_FIXED, COMBAT_TARGET_PATROL, COMBAT_TARGET_CHASE } CombatTargetMotion;

typedef struct {
    double left, top, right, bottom;
} CombatBox;

typedef struct {
    CombatPhase phase;
    unsigned steps;
    bool hit;
} CombatAction;

typedef struct {
    CombatAction attack, counter;
    CombatResult attack_result, counter_result;
    unsigned player_hp, target_hp, invulnerability;
    int attack_facing, counter_facing;
    CvlyPoint target_feet;
    CombatTargetMotion target_motion;
    int patrol_facing;
} Combat;

extern const CvlyPoint combat_target_position;

Combat combat_spawn(void);
Combat combat_spawn_at(CvlyPoint feet);
Combat combat_spawn_mobile(void);
void combat_step(Combat *combat, const Player *player, bool attack_pressed);
CombatBox combat_player_hurtbox(const Player *player);
CombatBox combat_target_hurtbox(const Combat *combat);
CombatBox combat_player_hitbox(const Player *player, int facing);
CombatBox combat_target_hitbox(const Combat *combat);

#endif
