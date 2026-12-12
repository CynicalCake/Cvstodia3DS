# Matriz de Compatibilidad: HK3DS vs. Blasphemous (3DS)

> **Propósito**: Evaluar qué componentes de `references/HK3DS` pueden reutilizarse, cuáles deben adaptarse o sustituirse, y qué opciones de resolución convienen para el pixel art de Blasphemous en New Nintendo 3DS.

---

## 1. Matriz por Subsistema

| Subsistema | En HK3DS | En Blasphemous (Verificado) | Veredicto | Notas técnicas |
|---|---|---|---|---|
| **Empaquetado RomFS y compresión** | `tools/mkromfs.py`, `HKZ1` + `ext/tinf` in-place | N/A (pipeline 3DS) | **Reutilizable directo** | `mkromfs.py` genera imágenes `.romfs` sin `devkitPro` y `HKZ1` ahorra pico de RAM en carga de salas. |
| **Codificador GPU 3DS (Morton 8×8)** | `tools/texpack.py`, `spr_to_rgba4.py`, `gfx.c` | Texturas `RGBA32` / `RGB24` a 32 PPU | **Reutilizable con adaptación** | El swizzle `8×8` Morton y `RGBA5551`/`RGBA8` aplican igual, pero **NO** usar `Image.LANCZOS` ni `RGBA4` con dithering sobre el pixel art del Penitente/enemigos si se preserva escala limpia (preferir `RGBA5551` para alfa binario 1-bit o `RGBA8` para transparencias suaves). |
| **Sprite Sheets y Animaciones** | `tk2d` (`tk2d.py` + `HKSP`) + `uanim.py` parcial | **Mecanim nativo** (`AnimatorController` + `AnimationClip` + `SpriteRenderer`) + `ColorPaletteSwapper` (LUT `256×1`) | **Requiere formato/conversor nuevo** | No hay `tk2d`. Hay que extraer `AnimationClip`s (`m_Sprite` curves, FPS, eventos) y estados/parámetros de `AnimatorController`, además de soportar **paletas LUT 256×1** (o pre-hornear variantes de paleta). |
| **Estructura de Salas** | 1 archivo `.unity` por sala + `tk2dTileMap` | **5 sub-escenas aditivas** (`_MAIN`, `_LAYOUT`, `_DECO`, `_LOGIC`, `_AUDIO`), sin `UnityEngine.Tilemap` | **Requiere extractor nuevo** | El extractor debe fusionar las 5 sub-escenas por `BuildIndex`/nombre, resolver los transforms padres (`(-21, +75)`, etc.) y separar `_LAYOUT`, `_DECO` y `_LOGIC`. |
| **Arte de Fondo y Parallax (`HKL2`)** | `bake_scene.py` (`128×128` tiles zlib por banda `F`) + caché LRU en `room.c` | `_DECO` con múltiples `SpriteRenderer`s y `ParallaxController` (`Background Paralax 4..1`, `Foreground Paralax 1..3`) | **Muy adaptable** | El horneado por bandas de parallax en tiles `128×128` `zlib` es ideal para evitar cientos de draw calls de `SpriteRenderer` por frame en 3DS, manteniendo `RGBA5551`/`RGBA8` según capa. |
| **Colisiones y Física de Sala** | Grid de bits `1` bit/celda (`HKRM`) | `BoxCollider2D` modulares (`GEO_Block`) + **`Slope`** (`PolygonCollider2D`) + **plataformas One-Way** (`GEO_BlockOWD`) + **`CliffLede`** | **Requiere adaptación importante** | Un grid booleano puro rompe las rampas (`Slope`) y plataformas unidireccionales (`OneWayUp/Down`). Conviene soportar **AABBs + rampas/polígonos simples + flags por collider** (sólido, one-way, rampa, ladder, trigger/ledge), o un grid enriquecido con tipos de celda + rampas. |
| **Lógica de Sala e Interactuables** | `PlayMakerFSM` en casi todos los objetos | **Híbrido**: `PlayMakerFSM` en `_LOGIC` + C# nativo (`Door`, `PrieDieu`, `FaithPlatform`, `CollisionSensor`) | **Parcialmente reutilizable / Híbrido** | El runtime `fsm.c` de HK3DS implementa acciones PlayMaker 1.9; sirve como referencia para eventos/triggers de `_LOGIC`, pero las acciones custom `Tools.Playmaker2.Action` (120) y scripts C# propios deben portarse específicamente. |
| **Protagonista, Enemigos y Jefes** | `hero.c` (port de `HeroController` en C) + `PlayMakerFSM` para enemigos | `Penitent` (`SmartPlatformCollider`, `AnimatorInyector`, `PenitentSword`), enemigos con **`EnemyAction`/`EntityState` + `NodeCanvas`** | **No reutilizable directo** | La lógica C# de movimiento/combate/parry/IA no equivale a HK. Debe portarse en C desde el análisis funcional/decompilado (fuera de alcance M0; solo preparar datos). |
| **Cámara** | `CameraController` + `CameraLockArea` (`.cam`) | `ProCamera2D` + `CameraNumericBoundaries` + `CameraAssistedPan` | **Concepto adaptable** | Los límites numéricos (`CameraNumericBoundaries`) pueden exportarse a un formato equivalente a `.cam`, ajustando el half-size al viewport 3DS elegido. |
| **Audio** | `stb_vorbis` `.ogg` + `.pcm` 22050 Hz | **FMOD Studio** (`.bank` con eventos, música por capas `BackgroundLayer.bank`) | **Requiere pipeline de extracción FMOD** | El runtime `audio.c` (`ogg` + `pcm` vía NDSP) es reutilizable, pero los `.bank` de FMOD requieren extracción previa a `.ogg`/`.pcm` y mapeo de claves FMOD → pistas. |
| **Diálogos y Localización** | Hojas Latin-1 desde `TextAsset` | `I2.Loc` + `DialogManager` (`448` assets) + voces FMOD | **Requiere extractor nuevo** | Extraer tabla `I2Languages` y `dialog/*` a formato compacto UTF-8/Latin-1 en `romfs`. |
| **Guardado** | JSON propio | `PersistentManager` + `Sirenix.Serialization` | **Adaptable** | En 3DS conviene un binario o JSON compacto propio en `sdmc:/3ds/cvstodia3ds/` con las banderas equivalentes. |

### Lo que NO puede inferirse sin herramientas adicionales (Bloqueo parcial M0)
- Campos serializados exactos de `MonoBehaviour` en `data.unity3d` (`m_EnableTypeTree = false`), incluidos los datos internos de `PlayMakerFSM`, `CameraNumericBoundaries`, `Door.targetScene`, `Slope` e `I2Languages` → requiere **AssetRipper**.
- Parámetros numéricos de física/combate y máquinas de estados C# (`Penitent`, `PlatformCharacterController`, `EnemyAction`, `NodeCanvas`) → requiere **ILSpy / `ilspycmd`**.

---

## 2. Análisis de Resolución y Escalado en New Nintendo 3DS

### Base verificada de Blasphemous
- `Virtual Camera` (`GenericElements.unity`): `orthographicSize = 180.0` → **`640 × 360`** píxeles virtuales (relación **16:9 = 1.7778**).
- `Camera` principal: `orthographicSize = 5.625` → **`20.0 × 11.25`** unidades de mundo visibles a **`32 PPU`**.
- Sprites del Penitente y entorno: authoring nativo en pixel art a **32 PPU** (ej. un frame de salto mide `42 × 79` px; hitbox del cuerpo `~21 × 60` px).

### Comparativa de alternativas en New 3DS (`400 × 240` / `800 × 240` modo ancho)

| Opción | Viewport (px) | Escala desde 640×360 | PPU efectivo | Unidades visibles | Pros | Contras |
|---|---:|---:|---:|---:|---|---|
| **A. `400×240` ancho completo (16:9→5:3 expandiendo Y)** | `400 × 240` | `0.625×` (`5:8`) | `20.0 PPU` | `20.0 × 12.0` (`+6.7%` alto) | Usa el 100% de la pantalla sin bandas negras; preserva ancho completo `20.0u`. | Escalado fraccional `0.625×` (shimmer en pixel art con `nearest`, suavizado con `linear`); muestra 0.75u extra arriba/abajo que podría asomar bordes si la cámara no limita a `11.25u`. |
| **B. `400×240` alto completo (recorte X)** | `400 × 240` | `0.667×` (`2:3`) | `21.33 PPU` | `18.75 × 11.25` (`-6.25%` ancho) | Mantiene exactamente `11.25u` verticales; rellena pantalla. | Pierde `1.25u` (`40 px` nativos) de visión horizontal en combate/plataformas; escala fraccional `2/3×`. |
| **C. `400×225` letterbox 16:9** | `400 × 225` | `0.625×` (`5:8`) | `20.0 PPU` | `20.0 × 11.25` (exacto) | **Encuadre 1:1 con PC** (`20.0×11.25u`); sin bugs de límites de cámara; barras negras mínimas (`7`–`8 px` arriba/abajo). | Escalado fraccional `0.625×` vertical y horizontal; deja `15 px` verticales sin usar. |
| **D. Escala entera `1:1` con cámara ajustada** | `400 × 240` | `1.000×` (nativo) | `32.0 PPU` | `12.5 × 7.5` (`41.7%` del área) | **Pixel art 100% nítido** sin ningún artefacto ni reescalado. | Reduce el FOV a `41.7%` del original (`-37.5%` ancho, `-33.3%` alto); rompe arenas de jefes, ataques a distancia y lectura de trampas/abismos. |
| **E. New 3DS `800×240` wide mode (`800×225` o `800×240`)** | `800 × 225` (o `240`) | `1.25×` X, `0.625×` Y (o pre-horneado `1.25×`/`1×`) | `40 PPU` X / `20 PPU` Y (o `20 PPU` lógico con **2× texels en X**) | `20.0 × 11.25` (o `12.0`) | Como en HK3DS HD, aprovecha los `800 px` horizontales de New 3DS para dar **mucha mayor nitidez en texto, HUD y sprites** sin sacrificar FOV ni aspect ratio. | Requiere activar wide mode (`gfxSetWide(true)` — sin 3D estereoscópico), ~2× más ancho de banda de píxel y VRAM para texturas HD. |

### Recomendación técnica para M1–M2 (sujeta a acuerdo con Codex)
1. **Lógica y mundo**: Mantener el encuadre **16:9 exacto (`400 × 225`, Opción C)** o **400×240 con clamps de cámara a `11.25u` (Opción A)** como línea base en `PPU_WORLD = 32.0` (coordenadas de juego sin alterar respecto a PC, proyección a `20.0 PPU` de pantalla = escala `0.625`).
2. **Evaluar en hardware real (M1/M2)** entre **Opción C (`400×225`)** y **Opción E (`800×225` wide mode en New 3DS)**:
   - Dado que el proyecto apunta específicamente a **New Nintendo 3DS** (`AGENTS.md`), el modo ancho `800×240` (`800×225` útil 16:9) permite renderizar texto de `I2.Loc`/diálogos y pixel art reescalado con mucha menos pérdida horizontal que `400 px`, mientras que a nivel de coordenadas lógicas el juego sigue operando exactamente a `20.0 × 11.25` unidades (`16:9`).
   - En M1 (primer sprite en pantalla real), es trivial comparar `400×225` (con filtro bilineal vs nearest) frente a `800×225` y `1:1` (32 PPU) sobre el hardware físico.
