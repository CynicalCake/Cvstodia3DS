"""Cvstodia3DS M0 synthetic asset converter prototype (DRAFT formats CVSP/CVRM)."""

from .formats import (
    COLLIDER_KINDS,
    TEX_FMT_RGBA8,
    TEX_FMT_RGB565,
    TEX_FMT_RGBA4,
    TEX_FMT_RGBA5551,
    WRAP_MODES,
    convert_room_manifest,
    convert_sprite_manifest,
    read_cvrm,
    read_cvsp,
)
from .m1_sprite import (
    CVSM_MAGIC,
    CVSM_STRUCT,
    CVSM_VERSION,
    compute_draw_offset,
    convert_m1_sprite,
    generate_synthetic_m1_fixture,
    pack_cvsm,
    read_cvsm,
    unity_pivot_to_top_left_px,
)

__all__ = [
    "COLLIDER_KINDS",
    "CVSM_MAGIC",
    "CVSM_STRUCT",
    "CVSM_VERSION",
    "TEX_FMT_RGBA8",
    "TEX_FMT_RGB565",
    "TEX_FMT_RGBA4",
    "TEX_FMT_RGBA5551",
    "WRAP_MODES",
    "compute_draw_offset",
    "convert_m1_sprite",
    "convert_room_manifest",
    "convert_sprite_manifest",
    "generate_synthetic_m1_fixture",
    "pack_cvsm",
    "read_cvrm",
    "read_cvsm",
    "read_cvsp",
    "unity_pivot_to_top_left_px",
]
