# Borrador de Contrato de Conversión e Intercambio (DRAFT)

El [contrato de M1](M1.md) usa CVSM para el sprite. El [contrato visual de M2](M2.md) usa CVLY para el visor de sala. El [contrato de M3](M3.md) usa CVCO para la geometría de la prueba de movimiento. El empaquetado de combate M4/M5 (`CVAN v1` + `m5-pack-sd`) se detalla en [el informe del paquete de arte M5](research/M5_ART_PACKAGE.md). Los formatos de este borrador quedan como antecedentes de investigación.

> **ADVERTENCIA — BORRADOR NO DEFINITIVO (`M0`)**: Este documento define una propuesta inicial de formatos intermedios entre los conversores (`converters/`) y el motor nativo (`engine/`). **No es un contrato cerrado**: requiere revisión, ajuste y aprobación conjunta con Codex (responsable de `engine/` y `platform/`).

---

## 1. Principios de Diseño para New 3DS

1. **Endianness y Alineamiento**: Todo binario es **little-endian** (ARM11 MPCore). Registros e índices alineados a **4 bytes** para lectura directa o acceso seguro en C.
2. **Convención de Coordenadas**:
   - **Mundo lógico (en `.cvrm` y colisiones)**: Unidades de Unity (`1.0` unidad = `32.0 px` nativos), origen de sala normalizado a `(0, 0)` en la esquina inferior-izquierda del bounding box de la sala (restando `origin_x, origin_y` de las escenas originales, ej. `(-1006, +4)` en `D17Z01S01`), **eje Y hacia arriba** (`+Y up`) para preservar compatibilidad directa con `BoxCollider2D`, `Slope` y física de Unity.
   - **Píxeles / Texturas / Offsets de Sprite (en `.cvsp`)**: Eje **Y hacia abajo** (`+Y down`), origen del frame en esquina superior-izquierda, con `offset_x, offset_y` en píxeles respecto al **pivote del personaje/objeto**, alineado con el estándar `C2D_Image` / `Tex3DS_SubTexture` de Citro2D y HK3DS.
3. **Texturas para GPU PICA200**:
   - Dimensiones potencia de 2 (`8..1024`), orden interno en **tiles `8×8` con curva Morton (Z-order)** — o lineal opcional (`flag` en cabecera) durante prototipos tempranos si el motor prefiere subir vía `C3D_TexUpload` / swizzle en arranque.
   - Formatos soportados:
     - `0 = RGBA8` (4 bytes/px: `A B G R` en memoria para PICA200; capas suaves, glows, gradientes)
     - `1 = RGB565` (2 bytes/px; fondos opacos sin alfa)
     - `2 = RGBA4` (2 bytes/px; efectos translúcidos)
     - `3 = RGBA5551` (2 bytes/px; **recomendado para pixel art de personajes y tiles con alfa binario 1-bit**)
     - `4 = INDEXED_8` (1 byte/px + tabla de paleta de 256 entradas `RGBA8` de `1024` bytes — **propuesta para soportar `ColorPaletteSwapper` de Blasphemous sin duplicar texturas**).
4. **Compresión de transporte opcional**: Envoltorio `CVZ1` (`'CVZ1'` + `u32 raw_size` + stream `zlib`) equivalente a `HKZ1` de HK3DS para descomprimir en `romfs` cuando se integre `tinf`/zlib en `engine/`.

---

## 2. Contrato Mínimo M1 — Contenedor de Sprites y Animaciones (`CVSP`, `.cvsp`)

Diseñado para validar **un sprite animado en hardware real** (M1) y escalar después a enemigos/objetos.

### 2.1 Cabecera binaria (`CVSP` v1, 24 bytes)

| Offset | Tipo | Campo | Descripción |
|---:|---|---|---|
| `0x00` | `char[4]` | `magic` | `'CVSP'` |
| `0x04` | `u16` | `version` | `1` |
| `0x06` | `u16` | `flags` | bit `0`: texturas en orden Morton `8×8` PICA200 (`1`) o lineal RGBA (`0`) |
| `0x08` | `f32` | `ppu` | Píxeles por unidad de origen (ej. `32.0`) |
| `0x0C` | `u16` | `page_count` | Número de páginas de textura (`>= 1`) |
| `0x0E` | `u16` | `frame_count` | Número de frames recortados |
| `0x10` | `u16` | `anim_count` | Número de clips de animación |
| `0x12` | `u16` | `palette_count` | Número de paletas LUT `256×RGBA8` embebidas (`0` si no aplica) |
| `0x14` | `u32` | `anim_frame_count` | Número total de entradas en la tabla de pasos de animación |

### 2.2 Bloques secuenciales (alineados a 4 bytes)

1. **`PageRecord` (`page_count` × 12 bytes + `data_size` padded a 4B)**:
   - `u16 width`, `u16 height` (potencias de 2, `8..1024`)
   - `u8 tex_format` (`0..4`)
   - `u8 compression` (`0 = raw`, `1 = RLE16/32`)
   - `u16 reserved` (`0`)
   - `u32 data_size`
   - `u8 data[data_size]` + padding a múltiplo de 4 bytes.
2. **`PaletteRecord` (`palette_count` × `1056` bytes)**:
   - `char name[32]` (UTF-8 terminado en `\0`)
   - `u32 rgba8[256]` (1024 bytes; para `ColorPaletteSwapper`).
3. **`FrameRecord` (`frame_count` × 16 bytes)**:
   - `u16 page_index`
   - `u16 x, y, w, h` (rectángulo en píxeles top-left dentro de la página)
   - `s16 offset_x, offset_y` (posición de la esquina top-left del frame respecto al pivote, en px, `+Y down`)
   - `u16 flags` (reservado: ej. bit 0 = flipped)
4. **`AnimClipRecord` (`anim_count` × 44 bytes)**:
   - `char name[32]` (nombre del clip, ej. `"Idle"`, `"Run"`)
   - `f32 fps` (tasa nominal, ej. `12.0` o `24.0`)
   - `u8 wrap_mode` (`0 = LOOP`, `1 = ONCE`, `2 = PINGPONG`)
   - `u8 loop_start` (índice de frame donde reinicia el bucle)
   - `u16 first_step` (índice en `AnimStepRecord`)
   - `u16 step_count`
   - `u16 reserved` (`0`)
5. **`AnimStepRecord` (`anim_frame_count` × 8 bytes)**:
   - `u16 frame_index`
   - `u16 duration_ms` (duración explícita por keyframe para curvas `m_Sprite` no uniformes de Mecanim; si `0`, usar `1000 / fps`)
   - `u16 event_id` (`0` = ninguno; mapeo futuro a `AnimatorEvent` / SFX footsteps)
   - `u16 flags`

### 2.3 Insumo JSON de entrada para el conversor M1
```json
{
  "ppu": 32.0,
  "format": "RGBA5551",
  "morton": true,
  "frames": [
    {"name": "idle_0", "image": "idle_0.png", "pivot": [0.5, 0.0]}
  ],
  "animations": [
    {
      "name": "Idle",
      "fps": 10.0,
      "wrap": "LOOP",
      "steps": [{"frame": "idle_0", "duration_ms": 100, "event_id": 0}]
    }
  ]
}
```

---

## 3. Contrato Mínimo M2 — Paquete de Habitación (`CVRM`, `.cvrm`)

Diseñado para cargar una sala base (`D17Z01S01`) con colisiones (incluyendo rampas y plataformas one-way), capas parallax y puertas/spawns.

### 3.1 Cabecera binaria (`CVRM` v1, 96 bytes)

| Offset | Tipo | Campo | Descripción |
|---:|---|---|---|
| `0x00` | `char[4]` | `magic` | `'CVRM'` |
| `0x04` | `u16` | `version` | `1` |
| `0x06` | `u16` | `flags` | reservado (`0`) |
| `0x08` | `char[32]` | `room_id` | Ej. `"D17Z01S01"` |
| `0x28` | `f32` | `origin_x, origin_y` | Origen original en Unity para trazabilidad (ej. `-1006.0, 4.0`) |
| `0x30` | `f32` | `width_units, height_units` | Dimensiones normalizadas en unidades de mundo (ej. `60.0, 44.0`) |
| `0x38` | `f32` | `ppu` | PPU de mundo (`32.0`) |
| `0x3C` | `f32` | `cam_min_x, cam_min_y, cam_max_x, cam_max_y` | Límites numéricos de cámara (normalizados) |
| `0x4C` | `f32` | `spawn_x, spawn_y` | Spawn por defecto (`DEBUG_Start Point` / entrada inicial) |
| `0x54` | `u16` | `layer_count` | Capas visuales / parallax |
| `0x56` | `u16` | `collider_count` | Colisionadores 2D de geometría / triggers |
| `0x58` | `u16` | `door_count` | Puertas / salidas con spawn asociado |
| `0x5A` | `u16` | `entity_count` | Interactuables / puntos lógicos mínimos |
| `0x5C` | `u32` | `reserved` | `0` |

### 3.2 Registros de sala

1. **`LayerDesc` (`layer_count` × 48 bytes)**:
   - `char name[32]` (ej. `"BackgroundParalax4"`, `"Middleground"`)
   - `f32 parallax_x, parallax_y` (`1.0` = plano de juego; `< 1.0` = fondo lejano; `> 1.0` = primer plano)
   - `s16 sort_order` (orden de pintado respecto al jugador: `< 0` detrás, `>= 0` delante)
   - `u8 blend_mode` (`0 = alpha`, `1 = additive`)
   - `u8 flags`
   - `u32 art_ref_hash` (hash/ID de hoja `.cvly` / tileset separado, por definir con Codex)
2. **`ColliderRecord` (`collider_count` × 32 bytes)**:
   - `u8 kind`: `0 = SOLID_AABB`, `1 = ONEWAY_UP`, `2 = ONEWAY_DOWN`, `3 = SLOPE_RIGHT` (sube hacia +X), `4 = SLOPE_LEFT` (baja hacia +X), `5 = CLIFF_LEDGE`, `6 = LADDER`, `7 = TRAP_HAZARD`, `8 = TRIGGER`
   - `u8 layer_id` (capa Unity original)
   - `u16 flags` (ej. bit 0: `is_trigger`, bit 1: `active_on_start`)
   - `f32 x, y, w, h` (centro `(x, y)` y tamaño `(w, h)` en unidades normalizadas)
   - `f32 param0, param1` (para `SLOPE_*`: elevación inicio/fin o ángulo; para `CLIFF_LEDGE`: `root_target_dx, root_target_dy`)
   - `u32 tag_hash` (ID de superficie/material `Material:Stone`, `Material:Wood`, etc. o `0`)
3. **`DoorRecord` (`door_count` × 88 bytes)**:
   - `char id[32]` (ej. `"ACT_Door_D17Z01S01E"`)
   - `char target_room[32]` (ej. `"D17Z01S02"`, vacío si desconocido/deshabilitado)
   - `f32 trig_x, trig_y, trig_w, trig_h` (caja de activación/interacción)
   - `f32 spawn_x, spawn_y` (punto de aparición al entrar desde esa puerta)
4. **`EntityMarker` (`entity_count` × 76 bytes)**:
   - `char name[32]`
   - `char kind[32]` (ej. `"PrieDieu"`, `"Corpse"`, `"FaithPlatform"`, `"EnemySpawn"`)
   - `f32 x, y`
   - `u32 flags`

---

## 4. Preguntas Abiertas para Codex antes de Congelar M1/M2

1. ¿Prefiere `engine/` recibir las páginas de `.cvsp` ya con **swizzle Morton `8×8`** hecho offline (como HK3DS) o textura lineal RGBA y convertir al cargar en M1?
2. Para el prototipo M1 en Citro2D, ¿usamos `RGBA5551` (2 bytes/px, alfa 1-bit perfecto para pixel art opaco/recortado) o `RGBA8` (4 bytes/px) por defecto?
3. Para `ColorPaletteSwapper`, ¿implementamos `INDEXED_8 + PaletteRecord` (requiere shader/LUT o expansión CPU al cargar) o pre-horneamos la paleta base en M1/M2 y dejamos el recolor dinámico para después?
4. En M2 (`CVRM`), para renderizado de `_DECO` y `_LAYOUT`, ¿adoptamos el sistema de tiles horneados `128×128` con `zlib` por tile (`HKL2`-like) de HK3DS, o para la primera habitación (`1920×1408` px) probamos primero con un tileset/atlas `.cvsp` directo y evaluamos memoria/FPS?
5. ¿Qué formato de tiempo en `AnimStepRecord` prefiere `engine/`: `duration_ms` (`u16`) por paso o `duration_ticks` a 60 Hz / `f32` segundos?
