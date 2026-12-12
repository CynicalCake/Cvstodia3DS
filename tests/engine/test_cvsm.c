#include "cvsm.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static const uint8_t reference[CVSM_SIZE] = {
    'C', 'V', 'S', 'M', 1, 0, 0, 0,
    16, 0, 24, 0, 3, 0, 5, 0, 9, 0, 13, 0,
    0x00, 0x00, 0xf0, 0x40, 0x00, 0x00, 0xb0, 0x41, 0x00, 0x00, 0x00, 0x42,
};

static void reject_field(size_t offset, uint32_t bits, size_t width)
{
    uint8_t malformed[CVSM_SIZE];
    memcpy(malformed, reference, sizeof(malformed));
    for (size_t i = 0; i < width; ++i)
        malformed[offset + i] = (uint8_t)(bits >> (8 * i));

    CvsmDescriptor descriptor;
    if (cvsm_decode(malformed, sizeof(malformed), &descriptor)) {
        fprintf(stderr, "Accepted invalid field at offset %zu\n", offset);
        assert(false);
    }
}

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s sprite.cvsm\n", argv[0]);
        return 2;
    }

    FILE *file = fopen(argv[1], "rb");
    if (!file) {
        perror(argv[1]);
        return 1;
    }
    uint8_t fixture[CVSM_SIZE + 1];
    const size_t size = fread(fixture, 1, sizeof(fixture), file);
    assert(!ferror(file));
    fclose(file);
    assert(size == sizeof(reference));
    assert(memcmp(fixture, reference, sizeof(reference)) == 0);

    CvsmDescriptor descriptor;
    assert(cvsm_decode(fixture, size, &descriptor));
    assert(descriptor.frame_width == 16 && descriptor.frame_height == 24);
    assert(descriptor.crop_x == 3 && descriptor.crop_y == 5);
    assert(descriptor.crop_width == 9 && descriptor.crop_height == 13);
    assert(descriptor.pivot_x == 7.5f && descriptor.pivot_y == 22.0f);
    assert(descriptor.pixels_per_unit == 32.0f);
    CvsmPoint offset = cvsm_draw_origin(&descriptor, 0, 0);
    assert(offset.x == -4.5f && offset.y == -17.0f);
    CvsmPoint origin = cvsm_draw_origin(&descriptor, 200, 120);
    assert(origin.x == 195.5f && origin.y == 103.0f);

    for (size_t len = 0; len < CVSM_SIZE; ++len)
        assert(!cvsm_decode(fixture, len, &descriptor));
    assert(!cvsm_decode(fixture, sizeof(fixture), &descriptor));
    reject_field(0, 'X', 1);
    reject_field(4, 2, 2);
    reject_field(6, 1, 2);
    reject_field(8, 0, 2);
    reject_field(10, 0, 2);
    reject_field(12, 0xffff, 2);
    reject_field(14, 12, 2);
    reject_field(16, 0, 2);
    reject_field(18, 0, 2);
    reject_field(20, 0x7fc00000, 4);  // NaN pivot
    reject_field(24, 0xff800000, 4);  // Infinite pivot
    reject_field(28, 0x00000000, 4);  // Zero PPU
    reject_field(28, 0xbf800000, 4);  // Negative PPU
    reject_field(28, 0x7f800000, 4);  // Infinite PPU

    puts("OK: bytes CVSM, recorte, pivote fraccional fuera del recorte y descriptores invalidos");
    return 0;
}
