# Auditoría de la Pipeline de HK3DS (`references/HK3DS`)

> **Commit verificado**: `2425ca1c789df591b65e468b56dc8c8b1b96cd5d` (`git rev-parse HEAD`).  
> **Licencia**: `MIT` para el código y herramientas propias de HK3DS (`references/HK3DS/LICENSE`), excluyendo activos propietarios de Team Cherry y librerías en `source/ext/`, `host/`, `install/segno/` que conservan sus propias licencias.

---

## 1. Flujo General de Conversión (`tools/build.py`)

HK3DS separa completamente la **exportación/conversión en PC** (Python + AssetRipper + `ffmpeg`) del **runtime nativo en 3DS** (C con `libctru`/`Citro2D`/`Citro3D`).

Pasos de `tools/build.py`:
1. `check`: Verifica Python 3.9+, `numpy`, `Pillow`, `PyYAML`, `cryptography`, `ffmpeg` y la carpeta `hkdata/` (`ex/` proyecto Unity exportado + `hs/Texture2D/` PNGs primarios).
2. `index` (`index_export.py`, `alpha_cache.py`, `match_textures.py`): Indexa GUIDs y resuelve texturas de atlas sin `.meta` mediante correlación alfa.
3. `lookups` (`make_lookups.py`): Genera tablas por nombre para cues de música/atmósfera, plantillas FSM, materiales y sprites.
4. `objects` (`build_objs.py`, `build_knight.py`): Extrae árboles de `GameObject`, prefabs y máquinas de estados `PlayMakerFSM` a JSON (`<Room>.obj.json`, `_Knight.obj.json`).
5. `rooms` (`hk_extract_room.py`, `bake_scene.py`, `build_room.py`): Extrae malla de colisión de `tk2dTileMap` + `Collider2D` y **hornea (`bake`)** todas las capas visuales (`SpriteRenderer`s) en tiles `128×128` por bandas de parallax (`GROUPS` en `bake_scene.py`).
6. `install` (`lyr_v2.py` / enlaces / `masks.py`): Convierte `.lyr` a `HKL2` (zlib por tile) y enlaza transiciones/puertas.
7. `pack` (`pack_objs.py`, `obj_particles.py`, `tk_colliders.py`): Empaqueta `<Room>.obj` (`HKZ1`), `<Room>_objs.spr` (`HKSP`), partículas y audio SFX a `.pcm` (`22050 Hz` mono `s16le` vía `ffmpeg`).
8. `particles` (`particles.py`) y `gamedata`: Sprites del héroe/UI/fuentes/música (`.ogg`), textos (`port_text.py` en Latin-1).
9. `compile`: Empaqueta `romfs/` (`tools/mkromfs.py`, compatible con `mkromfs3ds`, alineado a 4 bytes, hashes UTF-16LE) y compila `.3dsx`/`.cia`.
10. `hd_*` (`--hd`): Repite artefactos visuales con `HK_XD=2` (doble densidad horizontal de texels) para el modo ancho `800×240` de New 3DS.

---

## 2. Formatos Binarios de HK3DS (Verificados en Código)

### 2.1 Envoltorio comprimido `HKZ1` (`source/gfx.c`, `pack_objs.py`)
- Cabecera: `'HKZ1'` (4B) + `u32 rawSize` (LE) + flujo `zlib`.
- En runtime (`source/gfx.c`), se descomprime **in-place** leyendo el stream comprimido al final del buffer con margen `INPLACE_MARGIN(raw) = 65536 + (raw >> 12)` usando `ext/tinf.h`, evitando duplicar el pico de RAM al cargar salas.

### 2.2 Hojas de sprites y animaciones `HKSP` (`tools/build_sprites.py`, `source/gfx.h`, `tools/texpack.py`)
- **Little-endian**:
  - Header: `'HKSP'` + `u16 npages, nframes, nanims, nnames`.
  - Pages: `u16 w, h`, `u8 fmt` (`0=RGBA8`, `1=RGB565`, `2=RGBA4`, `3=RGBA5551`; bit `0x80` = RLE de 2/4B), `u8 pad`, `u16 pad`, `u32 size`, `data[size]`.
  - **Orden de GPU 3DS (`texpack.py`)**: Texturas potencia de 2 (`>= 8×8`), divididas en **tiles de `8×8` con orden Morton (Z-order)** dentro de cada tile (`MORTON` LUT) y orden de bytes `A B G R` para `RGBA8` o `u16` little-endian para 16-bit.
  - `spr_to_rgba4.py`: Re-codifica páginas `RGBA8` a `RGBA4` con dithering Bayer `4×4` en RGB y RLE (`0x8000 | run`) para ahorrar ~50% de RAM/SD.
  - Frames: `u16 page, x, y, w, h`, `s16 ox, oy` (offset top-left relativo al pivote, en píxeles, eje Y hacia abajo), `u16 dens` (0 o densidad HD).
  - Anims: `char name[32], f32 fps, u8 wrap, u8 loopStart, u16 first, u16 count, u16 pad`.
  - AnimFrames: `u16 frame, u16 flags` (bit 0 = trigger event).
  - Names: `char name[32], u16 frame, u16 pad`.

### 2.3 Datos de sala `HKRM` v3 (`tools/build_room.py`, `source/room.c`)
- Header: `'HKRM'`, `u16 version=3, w, h, nents`, `f32 spawnx, spawny`, `char music[32], ambience[32], title[32], subtitle[32]`, `u16 res=4, reservado=0`.
- Grid de colisión sólido: `h × res` filas (bottom-up) de `ceil(w × res / 8)` bytes empaquetados a bit (1 bit por celda).
- Entidades (`RoomEnt`): `u8 kind, ai`, `u16 pad`, `f32 x, y, w, h`, `s16 hp, geo`, `char name[32], target[32], extra[96]`.

### 2.4 Capas horneadas `HKLY` / `HKL2` (`tools/bake_scene.py`, `tools/lyr_v2.py`, `source/room.c`)
- Las capas de fondo/primer plano se agrupan en bandas de parallax `F` (`CAM_D = 38.1`) y se trocean en tiles de `128×128` píxeles.
- En `HKL2`, cada tile se almacena como su propio stream `zlib` (o 4 bytes si es color sólido) para mantener la sala comprimida en RAM y descomprimir solo tiles visibles bajo demanda en un caché LRU (`CACHE_N = 400` std / `640` HD para 16-bit; `CACHE8_N = 64` / `112` para capas suaves `RGBA8` a mitad de resolución).
- En New 3DS HD (`source/room.c`), un hilo trabajador en el tercer núcleo (`core 2`) descomprime tiles anticipadamente.

### 2.5 Objetos, FSMs, Cámara y Audio
- **Objetos y FSMs (`<Room>.obj`)**: JSON comprimido con `HKZ1` ejecutado por el intérprete `PlayMaker 1.9` en C (`source/fsm.c`, `source/fsm_actions.c`), mientras que el protagonista (`source/hero.c`, `hero.h`) corre sobre código C portado a **50 Hz fijos** (`HERO_FIXED_DT = 0.02f`) usando el grid de colisión en lugar de Box2D.
- **Cámara (`source/camera.c`)**: `HALF_X = 14.6f`, `HALF_Y = 8.3f` (mantiene los límites originales de HK dentro de la vista 3DS de `25×15` unidades a `16 PPU`), con zonas de bloqueo desde `<room>.cam`.
- **Mecanim residual (`tools/uanim.py`)**: Parser de `.anim` (`AnimationClip`) para efectos simples (`m_Sprite` PPtr curves, color/escala/posición).
- **Audio (`source/audio.c`)**: `stb_vorbis` en hilo trabajador para 2 streams `.ogg` (música + ambiente) y NDSP para 15 canales SFX one-shot + 5 canales en bucle (`.pcm` 22050 Hz mono s16, presupuesto `14 MB` std / `8 MB` HD en linear RAM).
