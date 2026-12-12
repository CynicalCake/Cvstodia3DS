# Análisis de la Primera Habitación Jugable (`D17Z01S01`) y el Penitente

> **Fuente**: Lectura directa de `data.unity3d` (`level123`..`level127` + `resources.assets` PID `16505` + `GenericElements` `level1`) y `globalgamemanagers` (`TagManager`, `BuildSettings`, `ResourceManager`).  
> **Estado**: Datos estructurales verificados; valores internos de `MonoBehaviour` pendientes de AssetRipper por ausencia de TypeTrees en la build compilada.

---

## 1. Identificación de la Primera Habitación

- **Grupo de escenas**: `Assets/#Design/#CVSTODIA/D17 - Brotherhood of the Penitent One/D17Z01 - Brotherhood/D17Z01S01 - Brotherhood/`
- **Sub-escenas en `BuildSettings`**:
  1. `level123` — `D17Z01S01_AUDIO.unity`
  2. `level124` — `D17Z01S01_DECO.unity`
  3. `level125` — `D17Z01S01_LAYOUT.unity`
  4. `level126` — `D17Z01S01_LOGIC.unity`
  5. `level127` — `D17Z01S01_MAIN.unity`
- **Confirmación de sala inicial**: `D17Z01S01_LOGIC` contiene `SCRIPTS/Intro` (`PlayMakerFSM`), `SCRIPTS/FakePenitent` (`PlayMakerFSM` + `ColorPaletteSwapper`), `SCRIPTS/TutorialTrigger` (`PlayMakerFSM` + `BoxCollider2D`), `SCRIPTS/TutorialButton` (`Tools.UI.InputIcon`) y `INTERACTABLES/ACT_Corpse` (`PlayMakerFSM`), correspondientes a la secuencia inicial de la Hermandad del Lamento Mudo.

---

## 2. Dimensiones, Coordenadas y Cámara

- **Bounding Box de colisionadores activos (`D17Z01S01_LAYOUT`)**:
  - `x`: `[-1006.0, -946.0]` → **Ancho = `60.0` unidades de mundo** = **`1,920 px`** (a `32 PPU`).
  - `y`: `[4.0, 48.0]` → **Alto = `44.0` unidades de mundo** = **`1,408 px`** (a `32 PPU`).
  - *(Nota: los grupos raíz `GEO`, `NAVIGATION`, `DOORS`, `CAMERAS`, `LOGIC` tienen un transform padre desplazado en `(-21.0, +75.0, 0.0)`, mientras sus hijos están alrededor de `(-980..-929, -69..-25)` en local, resultando en mundo en `X ≈ [-1006, -946]`, `Y ≈ [4, 48]`.)*
- **Escala y Cámara (verificada en `GenericElements.unity`)**:
  - `Virtual Camera`: `orthographicSize = 180.0` (`640 × 360` virtual).
  - `Camera` principal: `orthographicSize = 5.625` (`20.0 × 11.25` unidades visibles a `32 PPU`).
  - En `D17Z01S01_LOGIC/CAMERAS`:
    - `AssistedCameraPan` (`CameraAssistedPan`)
    - `CameraBoundaries` (`CameraNumericBoundaries`)
    - `CameraIntroTarget`
- **Relación con tamaño de pantalla nativa**: La sala mide aproximadamente `3.0 × 3.91` pantallas de `640×360` (`1920×1408` px).

---

## 3. Desglose por Sub-Escena

### 3.1 `D17Z01S01_MAIN.unity` (3 `GameObject`s)
- `## GRID ORGANIZER` (`Framework.Editor.BundleToolset`)
- `## BUNDLE LOADER` (`Tools.BundleLoader`)
- `DEBUG_Start Point` (`Tools.Level.Layout.DebugSpawn`) en `(-988.00, 20.44, 0.00)`.

### 3.2 `D17Z01S01_LAYOUT.unity` (96 `GameObject`s)
- **Sin `UnityEngine.Tilemap`**: toda la arquitectura física está compuesta por prefabs modulares en `GEO/`:
  - `BoxCollider2D`: `64` (bloques como `GEO_Block (256x128)`, `GEO_Block (64x128)`, `GEO_Block (128x64)`, `GEO_Block (128x32)`, `GEO_Block (32x64)` y plataformas unidireccionales `GEO_BlockOWD (64x32)` / `(128x32)` en capa `13`).
  - `PolygonCollider2D`: `18` + `Slope`: `14` (rampas `GEO_Ramp (128x64L)`, `GEO_Ramp (64x32R/L)`, `GEO_Ramp (128x32R/L)`).
  - `SpriteRenderer`: `84` (con una `Palette` desactivada `act=False` con los prototipos de bloques).
  - `Tools.Level.Layout.LayoutElement`: `82`.
- **`NAVIGATION/`** (capa `14`):
  - `NAV_Left Grab` y `NAV_Right Grab` (`CliffLede` + `CliffLedeRootTarget` + `BoxCollider2D` trigger + `ClimbPreview`) para el agarre automático de salientes.

### 3.3 `D17Z01S01_DECO.unity` (206 `GameObject`s)
- `## PARALLAX`: `Gameplay.GameControllers.Environment.ParallaxController` (`1` componente).
- **`176` `SpriteRenderer`s** y **`6` `Animator`s** organizados en:
  - `BACKGROUND/` (`BackgroundStatic`, `BackgroundParalax4`, `BackgroundParallax3`, `BackgroundParallax2`, ...) usando sprites como `brotherhodd-start-background_*` y `brotherhood-background-beginning_*` en distintas `SortingLayer`s y `sortingOrder`s.
  - `MIDDLEGROUND/`
  - `FOREGROUND/`

### 3.4 `D17Z01S01_LOGIC.unity` (119 `GameObject`s)
- **`DOORS/`** (5 `Tools.Level.Interactables.Door`, cada uno con `UniqueId`, `Spawn Point`, `Interactable` con `BoxCollider2D` trigger + `CollisionSensor`, `Interactor` con `ColorPaletteSwapper` + `AnimatorEvent`, `Input Notificator`):
  - `ACT_Door_D17Z01S01E (W)` (activa — salida oeste/este hacia `D17Z01S01E` o siguiente sala)
  - `ACT_Door_D17Z01S03SE (W)` (`act=False`)
  - `ACT_Cherubs1`, `ACT_Cherubs` (×2) (portales/conexiones de querubines).
- **`## GAMEPLAY LOGIC`**: `LevelInitializer`, `PoolManager`, `Effects/` (`BlobShadowManager`, `DamagedFlash`, `PermaBloodSpawner`, `LevelEffectsStore`), `Audio/` (`AudioReleaser`, `AudioLoader`).
- **`INTERACTABLES/`**:
  - `ACT_Corpse` (`PlayMakerFSM` ×2)
  - `GEO_FaithBlock (64x32)` ×3 (`Tools.Level.Actionables.FaithPlatform`)
  - `ACT_PrieDieu` (`Tools.Level.Interactables.PrieDieu`, `UniqueId`)
  - `SPAWN_CHERUB` (`CherubCaptorPersistentObject`, `BezierSpline`)
  - `GEO_RootsBlock (1)` (`TileableGeo`)
  - `CherubsTeleport` ×3 (`BoxCollider2D` trigger + `PlayMakerTriggerEnter2D` / `Stay2D`)
  - `ACT_Collectible` (`ActivateIfDLCInstalled`, `CollectibleItem`, `InteractableInvAdd`, `UniqueId`).
- **`SCRIPTS/`**: `Intro` (`PlayMakerFSM`), `TutorialTrigger` (`PlayMakerFSM`), `TutorialButton` (`Tools.UI.InputIcon`), `FakePenitent` (`PlayMakerFSM`, `ColorPaletteSwapper`).
- **`CHARACTERS/`**: `ENEMIES/` y `NPCs/` (los contenedores existen en la escena; detalle de enemigos instanciados dentro de `_LOGIC` pendiente de inspección completa del sub-árbol con AssetRipper).

### 3.5 `D17Z01S01_AUDIO.unity` (3 `GameObject`s)
- `AU_GlobalEmitter` (`LayoutElement`, `Tools.Audio.SceneAudio`) + `AUDIO/AU_Example (Audio)`.

---

## 4. El Penitente (`core/penitent`): Sprites, Pivotes, Atlas y Animaciones

Datos verificados en `resources.assets` (PID `16505` y activos asociados):

- **PPU**: **`32.0`** píxeles por unidad de mundo.
- **Hitbox / Hurtbox verificados**:
  - Hurtbox (`#Constitution/Body`, `BoxCollider2D` trigger): `offset = (0.0, 0.921)`, `size = (0.665, 1.866)` unidades (`~21.3 × 59.7 px`).
  - Pies (`#Constitution/Feet`, `BoxCollider2D` trigger): `offset = (-0.18, -1.23)`, `size = (0.97, 0.5)` unidades (`~31 × 16 px`).
  - Espada (`#Constitution/Weapon/Attack Area`, `BoxCollider2D` trigger): `offset = (1.3, 1.8)`, `size = (2.8, 1.0)` unidades (`~89.6 × 32 px`).
  - Habilidades (`#Abilities`, `BoxCollider2D` trigger): `offset = (0.0, 0.0)`, `size = (0.8, 0.5)` unidades.
- **Atlas y Texturas (`146` texturas `Penitent`/`TPO` en `resources.assets`)**:
  - No hay un único mega-atlas de `4096×4096` como en Hollow Knight; Blasphemous usa **múltiples hojas por acción/animación** en formato **`RGBA32` (`TextureFormat = 4`)** y tamaños típicos de **`128×64` a `512×512`** (ej. `penitent_running_anim` `512×256`, `penitent_dodge_anim` `512×256`, `penitent_jum_forward_anim` `512×256`, `penintent_ladder_climb_loop_anim` `256×256`, `penitent_verticalattack_start_anim` `256×256`; excepciones cinemáticas como `penitent_respawning_hw_crisanta` de `1792×1536`).
  - **Paletas LUT (`256×1`, `RGB24`)**: `PAL_Penitent_ALT2`, `PAL_Penitent_GB`, `PAL_Penitent_ISIDORA`, `PENITENT_PE03`, etc.
- **Pivotes y `Sprite` rects de muestra**:
  - `penitent_jum_forward_anim_0`: `rect=(294, 119, 42, 79)`, `ppu=32.0`, `pivot=(0.545, 0.0)` (anclado abajo, cerca del centro horizontal).
  - `penitent_verticalattack_falling_anim_0`: `rect=(43, 71, 36, 74)`, `ppu=32.0`, `pivot=(0.386, -0.027)`.
  - `penitent_upward_attack_slash_lvl2_red_0`: `rect=(0, 0, 128, 128)`, `ppu=32.0`, `pivot=(0.508, 0.0)`.
- **Controladores Mecanim**:
  - `Player` (`AnimatorController`, `68,028` bytes) + controladores de VFX (`Penitent_Attack_Dust1/2/_Strong`, `Penitent_Jump_Dust`, `Penitent_Landing_dust`, `Penitent_Running_Dust`, `Penitent_stop_running_dust`, `penitentBeam`, `PenitentRespawning`).
  - **Pendiente**: Extraer la tabla completa de `AnimationClip`s referenciados por `Player` (duración, FPS, eventos `AnimatorEvent` y secuencia exacta de `Sprite` PPtrs por frame) mediante exportación con AssetRipper.
