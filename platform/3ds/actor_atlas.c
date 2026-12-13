#include "actor_atlas.h"
#include "asset_path.h"

#include <errno.h>

const char *actor_atlas_load(ActorAtlas *atlas, const char *launch_path, const char *fallback,
                            const char *descriptor, const char *texture, unsigned required_poses,
                            bool optional, size_t *texture_bytes, const char **failed_file)
{
    char path[PATH_MAX + 1];
    *failed_file = descriptor;
    if (!asset_path(path, sizeof(path), launch_path, fallback, descriptor))
        return "Ruta de CVAN demasiado larga.";
    FILE *file = fopen(path, "rb");
    if (!file)
        return optional && errno == ENOENT ? NULL : strerror(errno);
    const bool loaded = cvan_read(file, &atlas->animation);
    fclose(file);
    if (!loaded)
        return "Descriptor CVAN v1 invalido.";
    for (unsigned i = 0; i < CVAN_CLIP_COUNT; ++i)
        if ((required_poses & (1u << i)) && !atlas->animation.clips[i].count)
            return "Faltan poses requeridas en CVAN.";

    *failed_file = texture;
    if (!asset_path(path, sizeof(path), launch_path, fallback, texture))
        return "Ruta de atlas T3X demasiado larga.";
    for (uint16_t i = 0; i < atlas->animation.count; ++i) {
        const size_t required = (size_t)atlas->animation.frames[i].subtexture + 1;
        if (required > atlas->page.required_images)
            atlas->page.required_images = required;
    }
    const char *error = room_view_load_page(path, &atlas->page, texture_bytes);
    if (error)
        return error;
    for (uint16_t i = 0; i < atlas->animation.count; ++i) {
        const CvanFrame *frame = &atlas->animation.frames[i];
        const C2D_Image image = C2D_SpriteSheetGetImage(atlas->page.sheet, frame->subtexture);
        if (image.subtex->width != frame->width || image.subtex->height != frame->height)
            return "Las dimensiones T3X no coinciden con CVAN.";
    }
    return NULL;
}

void actor_atlas_free(ActorAtlas *atlas)
{
    if (atlas->page.sheet)
        C2D_SpriteSheetFree(atlas->page.sheet);
    cvan_free(&atlas->animation);
    *atlas = (ActorAtlas){0};
}
