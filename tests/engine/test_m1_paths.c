#include <assert.h>

#include "sprite_path.h"

int main(void)
{
    char path[128];
    const char *renamed_app = "sdmc:/3ds/M1 prueba/boot.3dsx";
    assert(sprite_path(path, sizeof(path), renamed_app, "sprite.cvsm"));
    assert(strcmp(path, "sdmc:/3ds/M1 prueba/sprite.cvsm") == 0);
    assert(sprite_path(path, sizeof(path), renamed_app, "sprite.t3x"));
    assert(strcmp(path, "sdmc:/3ds/M1 prueba/sprite.t3x") == 0);

    assert(sprite_path(path, sizeof(path), "/3ds/cvstodia-m1.3dsx", "sprite.cvsm"));
    assert(strcmp(path, "sdmc:/3ds/sprite.cvsm") == 0);
    assert(sprite_path(path, sizeof(path), "sdmc:/", "sprite.cvsm"));
    assert(strcmp(path, "sdmc:/sprite.cvsm") == 0);

    assert(sprite_path(path, sizeof(path), NULL, "sprite.cvsm"));
    assert(strcmp(path, "sdmc:/3ds/cvstodia-m1/sprite.cvsm") == 0);
    assert(sprite_path(path, sizeof(path), "cvstodia-m1.3dsx", "sprite.cvsm"));
    assert(strcmp(path, "sdmc:/3ds/cvstodia-m1/sprite.cvsm") == 0);
    assert(!sprite_path(path, 8, renamed_app, "sprite.cvsm"));
    assert(!sprite_path(path, 28, renamed_app, "sprite.cvsm"));

    const char *m2_fallback = "sdmc:/3ds/cvstodia-m2/";
    assert(asset_path(path, sizeof(path), "/3ds/M2 prueba/boot.3dsx", m2_fallback, "room.cvly"));
    assert(strcmp(path, "sdmc:/3ds/M2 prueba/room.cvly") == 0);
    assert(asset_path(path, sizeof(path), NULL, m2_fallback, "page-1.t3x"));
    assert(strcmp(path, "sdmc:/3ds/cvstodia-m2/page-1.t3x") == 0);

    puts("OK: ruta junto al .3dsx, respaldo y rechazo de truncamiento");
    return 0;
}
