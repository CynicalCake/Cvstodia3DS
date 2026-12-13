#include "movement.h"

#include <math.h>

/* Fixture tuning in reference pixels and seconds. */
enum {
    RUN_SPEED = 180, GROUND_ACCEL = 1080, AIR_ACCEL = 720,
    JUMP_SPEED = 390, GRAVITY = 1050, FALL_SPEED = 600,
    SLIDE_SPEED = 300, SLIDE_STEPS = 18, CAMERA_LIFT = 48
};
static const double step_seconds = 1.0 / MOVEMENT_HZ;
static const double half_width = PLAYER_WIDTH / 2.0;
static const double contact_epsilon = 1e-6;
static const double standing_height_pc = 36.8;
static const double slide_height_pc = 19.2;

static bool overlaps_x(const CvcoShape *shape, double x)
{
    return x + half_width > shape->x0 && x - half_width < shape->x1;
}

static double body_height(const Player *player)
{
    if (player->mode == MOVEMENT_FIXTURE)
        return PLAYER_HEIGHT;
    return player->reduced_body ? slide_height_pc : standing_height_pc;
}

static bool can_stand(const CvcoRoom *room, const Player *player)
{
    const double new_head = player->y - standing_height_pc;
    const double head = player->y - slide_height_pc;
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape *box = &room->shapes[i];
        if (box->type == CVCO_SOLID && overlaps_x(box, player->x) && new_head < box->y1 && head > box->y0)
            return false;
    }
    return true;
}

static double ramp_height(const CvcoShape *ramp, double x)
{
    const double fraction = (fmin(ramp->x1, fmax(ramp->x0, x)) - ramp->x0) /
                            ((double)ramp->x1 - ramp->x0);
    return ramp->y0 + fraction * ((double)ramp->y1 - ramp->y0);
}

/* At a continuous ramp seam the center of the feet controls the transition. */
static const CvcoShape *ramp_at_edge(const CvcoRoom *room, const CvcoShape *box, bool left, double x)
{
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape *ramp = &room->shapes[i];
        if (ramp->type != CVCO_RAMP || x < ramp->x0 || x > ramp->x1)
            continue;
        const double edge_x = left ? box->x0 : box->x1;
        const double endpoint_x = left ? ramp->x1 : ramp->x0;
        const double endpoint_y = left ? ramp->y1 : ramp->y0;
        if (fabs(edge_x - endpoint_x) <= contact_epsilon && fabs(box->y0 - endpoint_y) <= contact_epsilon)
            return ramp;
    }
    return NULL;
}

static bool walks_to_box(const CvcoRoom *room, const CvcoShape *box, bool left, double x, double y)
{
    const CvcoShape *ramp = ramp_at_edge(room, box, left, x);
    return ramp && fabs(y - ramp_height(ramp, x)) <= contact_epsilon;
}

static double move_x(const CvcoRoom *room, const Player *player, double target)
{
    const double x = player->x;
    const double y = player->y;
    if (target == x)
        return x;
    const bool right = target > x;
    const double head = y - body_height(player);
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape *box = &room->shapes[i];
        if (box->type != CVCO_SOLID || y <= box->y0 + contact_epsilon || head >= box->y1)
            continue;
        const double boundary = right ? box->x0 - half_width : box->x1 + half_width;
        const bool crosses = right ? x <= boundary && target > boundary : x >= boundary && target < boundary;
        if (crosses && !(player->grounded && walks_to_box(room, box, right, x, y)))
            target = boundary;
    }
    return target;
}

static double move_up(const CvcoRoom *room, const Player *player, double x, double target)
{
    const double height = body_height(player);
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape *box = &room->shapes[i];
        if (box->type != CVCO_SOLID || !overlaps_x(box, x))
            continue;
        const double bottom = box->y1 + height;
        if (player->y >= bottom && target < bottom)
            target = bottom;
    }
    return target;
}

static bool choose_support(const CvcoRoom *room, const Player *player, double x, double target, double *y)
{
    bool found = false;
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape *shape = &room->shapes[i];
        double surface = shape->y0;
        double previous_surface = surface;
        bool follow = false;
        if (shape->type == CVCO_RAMP) {
            if (x < shape->x0 || x > shape->x1)
                continue;
            surface = ramp_height(shape, x);
            previous_surface = ramp_height(shape, player->x);
            follow = player->grounded && fabs(player->y - previous_surface) <= contact_epsilon;
        } else {
            if (!overlaps_x(shape, x))
                continue;
            if (shape->type == CVCO_SOLID) {
                if ((x < shape->x0 && ramp_at_edge(room, shape, true, x)) ||
                    (x > shape->x1 && ramp_at_edge(room, shape, false, x)))
                    continue;
                follow = player->grounded &&
                    ((player->x < shape->x0 && x >= shape->x0 &&
                      walks_to_box(room, shape, true, player->x, player->y)) ||
                     (player->x > shape->x1 && x <= shape->x1 &&
                      walks_to_box(room, shape, false, player->x, player->y)));
            }
        }
        const bool crosses = player->y <= previous_surface + contact_epsilon && target >= surface - contact_epsilon;
        if ((follow || crosses) && (!found || surface < *y)) {
            *y = surface;
            found = true;
        }
    }
    return found;
}

Player movement_spawn(const CvcoRoom *room, MovementMode mode)
{
    Player player = {.x = room->spawn_x, .y = room->spawn_y, .facing = 1, .mode = mode};
    double support;
    player.grounded = choose_support(room, &player, player.x, player.y, &support);
    if (player.grounded)
        player.y = support;
    return player;
}

bool movement_supported(const CvcoRoom *room, double x, double y, double tolerance)
{
    const Player feet = {.x = x, .y = y - tolerance, .mode = MOVEMENT_PC};
    double floor;
    if (!choose_support(room, &feet, x, y + tolerance, &floor))
        return false;
    for (uint32_t i = 0; i < room->count; ++i) {
        const CvcoShape *shape = &room->shapes[i];
        if (shape->type == CVCO_SOLID && overlaps_x(shape, x) &&
            floor > shape->y0 + contact_epsilon && floor - body_height(&feet) < shape->y1)
            return false;
    }
    return true;
}

static double clamp_speed(double speed, double limit)
{
    return fmax(-limit, fmin(speed, limit));
}

static double fixture_horizontal(Player *player, double axis)
{
    if (player->slide_steps) {
        player->vx = player->facing * SLIDE_SPEED;
    } else {
        const double change = axis * RUN_SPEED - player->vx;
        const double limit = (player->grounded ? GROUND_ACCEL : AIR_ACCEL) * step_seconds;
        player->vx += clamp_speed(change, limit);
    }
    return player->vx * step_seconds;
}

static double pc_horizontal(Player *player, double axis)
{
    const bool dash = player->slide_steps != 0;
    const double direction = dash ? player->facing : axis;
    const double limit = dash ? 416.0 : 160.0;
    const double acc = direction * (player->grounded ? 3520.0 : 4800.0);
    const double drag = dash ? 2.0 : 10.0;
    const double vx = clamp_speed(player->vx, limit);
    const double dx = clamp_speed((vx + 0.5 * acc * step_seconds) * step_seconds, limit * step_seconds);
    player->vx = clamp_speed(vx + acc * step_seconds, limit) * (1.0 - drag * step_seconds);
    if (direction == 0.0 && fabs(player->vx) < 1.0)
        player->vx = 0.0;
    return dx;
}

void movement_step(const CvcoRoom *room, Player *player, MovementInput input)
{
    const bool pc = player->mode == MOVEMENT_PC;
    double axis = clamp_speed(input.axis, 1.0);
    if (pc)
        axis = fabs(axis) > 0.4 ? copysign(1.0, axis) : 0.0;
    if (player->slide_steps)
        --player->slide_steps;
    if (player->cooldown_steps)
        --player->cooldown_steps;
    if (!player->slide_steps && axis != 0.0)
        player->facing = axis > 0.0 ? 1 : -1;
    const bool was_grounded = player->grounded;
    const bool jumping = input.jump && (was_grounded || player->coyote_steps);
    if (jumping) {
        player->vy = pc ? -320.0 : -JUMP_SPEED;
        player->grounded = false;
        player->slide_steps = 0;
        player->coyote_steps = 0;
        player->jump_steps = pc ? 15 : 0;
    } else if (input.slide && was_grounded && !player->slide_steps && !player->cooldown_steps) {
        player->slide_steps = pc ? 21 : SLIDE_STEPS;
        player->cooldown_steps = pc ? MOVEMENT_HZ : 0;
    }
    if (pc) {
        if (player->slide_steps)
            player->reduced_body = true;
        else if (player->reduced_body && can_stand(room, player))
            player->reduced_body = false;
    }

    const double target_x = player->x + (pc ? pc_horizontal(player, axis) : fixture_horizontal(player, axis));
    double x = move_x(room, player, target_x);
    double dy;
    if (pc) {
        if (!input.hold_jump || player->vy >= 0.0)
            player->jump_steps = 0;
        const double gravity = player->jump_steps ? 940.8 - 313.6 : 940.8;
        if (player->jump_steps)
            --player->jump_steps;
        dy = (player->vy + 0.5 * gravity * step_seconds) * step_seconds;
        player->vy += gravity * step_seconds;
    } else {
        player->vy = fmin(FALL_SPEED, player->vy + GRAVITY * step_seconds);
        dy = player->vy * step_seconds;
    }
    const double target_y = player->y + dy;
    double y = target_y;
    bool grounded = false;
    if (dy < 0.0) {
        y = move_up(room, player, x, target_y);
        if (y != target_y) {
            player->vy = 0.0;
            player->jump_steps = 0;
        }
    } else {
        grounded = choose_support(room, player, x, target_y, &y);
        if (grounded && y < player->y && move_up(room, player, x, y) != y) {
            /* Stop moving uphill when the rising body would enter a ceiling. */
            x = player->x;
            y = target_y;
            grounded = choose_support(room, player, x, target_y, &y);
        }
        if (grounded)
            player->vy = 0.0;
    }

    if (x != target_x)
        player->vx = 0.0;
    player->x = x;
    player->y = y;
    player->grounded = grounded;
    if (pc && was_grounded && !jumping && !grounded)
        player->coyote_steps = 6;
    else if (grounded)
        player->coyote_steps = 0;
    else if (player->coyote_steps)
        --player->coyote_steps;
    if (!grounded || x != target_x)
        player->slide_steps = 0;
}

CvlyPoint movement_camera(const CvlyRoom *visual, const Player *player)
{
    return cvly_clamp_camera(visual, (CvlyPoint){(float)player->x, (float)(player->y - CAMERA_LIFT)});
}
