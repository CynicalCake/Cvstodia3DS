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

__all__ = [
    "COLLIDER_KINDS",
    "TEX_FMT_RGBA8",
    "TEX_FMT_RGB565",
    "TEX_FMT_RGBA4",
    "TEX_FMT_RGBA5551",
    "WRAP_MODES",
    "convert_room_manifest",
    "convert_sprite_manifest",
    "read_cvrm",
    "read_cvsp",
]
