# Arquitectura Interna de Blasphemous (2019)

> **Criterio de rigor**: Todo lo indicado bajo **Verificado** proviene de inspección directa de metadatos PE/.NET (`Assembly-CSharp.dll`, `Assembly-CSharp-firstpass.dll`, `PlayMaker.dll`) y objetos binarios de `data.unity3d`. Las secciones marcadas como **Hipótesis / Pendiente** requieren decompilación con ILSpy o exportación con AssetRipper.

---

## 1. Resumen Ejecutivo: Diferencias Clave frente a Hollow Knight

Blasphemous **NO** usa `tk2d` (2D Toolkit) ni el modelo de escena única de Hollow Knight:

| Subsistema | Hollow Knight | Blasphemous (Verificado) |
|---|---|---|
| Sprites y Tilemaps | `tk2dSprite` + `tk2dTileMap` + `tk2dSpriteAnimator` | Sprites nativos Unity (`SpriteRenderer` a **32 PPU**) + **Mecanim** (`Animator` + `AnimatorController` + `StateMachineBehaviour`). **No usa `UnityEngine.Tilemap`** en salas. |
| Física / Plataformas | `HeroController` sobre `BoxCollider2D` / `Rigidbody2D` | **`CreativeSpore.SmartColliders`** (`PlatformCharacterController`, `SmartPlatformCollider`) + `Rigidbody2D` + `Slope` + `CliffLede`. |
| Cámara | `CameraController` + `CameraLockArea` propios | **`ProCamera2D`** (`Com.LuisPedroFonseca.ProCamera2D`, `CameraNumericBoundaries`, `CameraAssistedPan`) + `Virtual Camera` (640×360). |
| Lógica de sala e interactuables | `PlayMakerFSM` masivo en casi todo | **Híbrido**: `PlayMakerFSM` (`Tools.Playmaker2.Action`: 120 scripts, `Tools.PlayMaker.Action`: 18) para scripts de sala/cutscenes/interactuables + C# nativo (`Gameplay.*`, `Tools.Level.*`). |
| IA de enemigos y jefes | Principalmente `PlayMakerFSM` | **Custom C# StateMachine / Action** (`EnemyAction`: 94 subclases, `EntityState`: 58 subclases) + **NodeCanvas** (`ActionTask`: 61, `ConditionTask`: 26). |
| Audio | Unity `AudioSource` / `AudioMixer` (`.ogg`/`.wav`) | **FMOD Studio** (`FMODUnity`, `FMODAudioManager`, 9 bancos `.bank`). |
| Localización y diálogos | `Language.Get` / `TextAsset` | **`I2.Loc`** (`I2Languages`, `I2.Loc.Localize`: 526 usos solo en `GenericElements`) + `DialogManager` + assets `dialog/*`. |
| Guardado | JSON (`System.Text.Json`/Newtonsoft) AES | **`PersistentManager`** (`GameSystem` + `28` clases `PersistentData`) con **`Sirenix.Serialization`** / **`FullSerializer`**. |

---

## 2. Sistemas Verificados por Subsistema

### 2.1 Escenas Aditivas y Carga de Nivel
- Cada sala consta de **5 escenas aditivas**: `<ID>_MAIN`, `<ID>_LAYOUT`, `<ID>_DECO`, `<ID>_LOGIC`, `<ID>_AUDIO`.
- `LevelManager` (`Framework.Managers`) coordina transiciones y `LevelInitializer` (`Tools.Level.Layout`) inicializa la sala en `<ID>_LOGIC`, junto a `PoolManager`, `AudioLoader`/`AudioReleaser`, `BlobShadowManager`, `DamagedFlash`, `PermaBloodSpawner`, `LevelEffectsStore`.
- Las puertas (`Tools.Level.Interactables.Door`) llevan `UniqueId`, `Spawn Point`, `CollisionSensor` (`BoxCollider2D` trigger) y `InputNotifier`.
- `GenericElements.unity` contiene objetos persistentes de UI, `EventSystem`, `Rewired Input Manager`, `Virtual Camera`, `ProCamera2D` y `UICamera`.

### 2.2 Sistema de Animación y Paletas
- **Mecanim nativo**: `186` `AnimatorController` + `89` `AnimatorOverrideController` + `1,143` `AnimationClip` en `resources.assets`.
- El jugador usa el controlador `Player` (`68,028` bytes en `resources.assets`), que contiene sub-máquinas de estados (`Base Layer.Movement.Dash.Dash`, `Base Layer.Health Actions.Healing`, `WallClimb.*`, `Ladder Climbing.*`) y parámetros booleanos/triggers (`GROUNDED`, `AIR_ATTACKING`, `CROUCH_ATTACKING`, `IS_ATTACK_HOLD`, `IS_JUMPING_OFF`, `WallClimbContact`).
- Existen `21+` clases en `Gameplay.GameControllers.AnimationBehaviours.Player.Attack` (comportamientos ligados a estados de Animator / ataques).
- **Resolución y PPU**: De `500` sprites muestreados en `resources.assets`, **`489` (`97.8%`) usan `PPU = 32.0`** (con casos puntuales a `16.0`, `100.0`, `200.0`).
- **Intercambio de paleta (`ColorPaletteSwapper`)**: El Penitente y otros objetos usan `Gameplay.GameControllers.Effects.Player.Recolor.ColorPaletteSwapper` junto a texturas LUT de **`256×1` píxeles (`RGB24`)** (ej. `PAL_Penitent_ALT2`, `PAL_Penitent_GB`, `PAL_Penitent_ISIDORA`, `PENITENT_PE03`) para skins/estados sin duplicar sprite sheets.

### 2.3 El Penitente: Movimiento y Combate (Verificado en Prefab `core/penitent`)
El prefab `Penitent` (`GameObject` PID `16505`) se compone de una jerarquía clara:
- **Raíz (`Penitent`, capa `18 = Penitent`)**:
  - `Penitent`, `PlatformCharacterInput`, `CreativeSpore.SmartColliders.PlatformCharacterController`, `CreativeSpore.SmartColliders.SmartPlatformCollider`, `Rigidbody2D`, `AnimatorInyector`, `MotionLerper`, `GravityScaleManager`, `PhysicsSwitcher`, `EntityRumble`, `StateMachine`, `FreeFallSensor`.
- **`#Constitution/Body`**:
  - `SpriteRenderer` + `Animator` (`Player` controller) + `ColorPaletteSwapper` + `MasterShaderEffects` + `GhostTrailGenerator` + `ReplicateSprite`.
  - Hurtbox: `BoxCollider2D(trigger=True, offset=(0.0, 0.921), size=(0.665, 1.866))` + `PenitentDamageArea` + `ThrowBack`.
  - `PenitentMoveAnimations`, `PenitentAttackAnimations`, polvo/efectos (`PushBackDust`, `ParryDust`, `WallClimbDust`, `StepDustRoot`).
- **`#Constitution/Weapon`**:
  - `PenitentAttack`, `PenitentSword`.
  - `Attack Area`: `BoxCollider2D(trigger=True, offset=(1.3, 1.8), size=(2.8, 1.0))` + `AttackArea`.
  - `Slash`: `SpriteRenderer`, `Animator`, `SwordAnimatorInyector`.
- **`#Constitution/Feet`**:
  - `FloorDistanceChecker`, `StepDustSpawner`, `PenitentAudio`, `CheckTrap`, `BoxCollider2D(trigger=True, offset=(-0.18, -1.23), size=(0.97, 0.5))`.
- **`#Abilities` y `#Traits`**:
  - `Dash`, `GrabCliffLede`, `GrabLadder`, `ChargedAttack`, `VerticalAttack`, `PrayerUse`, `Healing`, `Parry`, `RangeAttack`, `LungeAttack`, `Combo`, `WallJump`, `MapShow`, `GuiltDropRecover`, `PlayerIdleMode`, `CloisteredGemProjectileAttack`, más nodos de plegarias (`StuntPrayer`, `ShieldPrayer`, `CherubPrayer`, `ZambraTearsHarvestPrayer`).

### 2.4 Cámara y Parallax
- En `GenericElements.unity` coexisten:
  - `Virtual Camera`: `orthographic=True`, **`orthographicSize = 180.0`** → altura virtual de **`360 px`** → resolución virtual nativa de **`640 × 360`** (16:9).
  - `Camera` principal: `orthographic=True`, **`orthographicSize = 5.625`** → `11.25` unidades de mundo de alto × `20.0` unidades de ancho (`11.25 × 32 PPU = 360 px`; `20.0 × 32 PPU = 640 px`).
  - `UICamera`: `orthographic=True`, `orthographicSize = 5.0`, `cullingMask = 0x20` (capa `5 = UI`).
- Cada sala usa `CameraNumericBoundaries` y `CameraAssistedPan` (`Gameplay.GameControllers.Camera`) integrados con `ProCamera2D`.
- El parallax se gestiona mediante `Gameplay.GameControllers.Environment.ParallaxController` y las `SortingLayers` de `TagManager`:
  `Virtual Screen`, `Skybox`, `StaticParalax`, `Background Paralax 4..1`, `Navigable Wall`, `Naveigable Floor`, `After Player`, `Default`, `Shadows`, `Player`, `Before Player`, `Foreground Paralax 1..3`, `In-Game UI`, `Canvas UI`.

### 2.5 Colisiones y Geometría de Sala
- **Física 2D**: Gravedad verificada en `Physics2DSettings`: **`(0.0, -9.81)`** (aunque `SmartPlatformController` y `GravityScaleManager` gobiernan la física del personaje).
- **Capas de colisión** (`TagManager`): `Wall` (5), `PassThrough` (6), `OneWayUp` (7), `OneWayRight` (8), `OneWayLeft` (9), `OneWayDown` (10), `Climbing` (11), `Gate` (12), `Enemy` (13), `Ladder` (14), `Penitent` (15), `Floor` (16), `Trap` (17), `CameraOffsetArea` (18), `EnemyPlatform` (19), `Breakable` (20), `Boundary` (21), `PatrolBlock` (22), `ProjectileBarrier` (23). *(Nota: los índices exactos de capa en `TagManager` incluyen las 5 capas built-in de Unity 0..4 y las de usuario a partir de 8+, ej. `19` en `GEO_Block` de `_LAYOUT`, `13`/`14`/`15` en plataformas one-way, agarres y puertas).*
- **Rampas y agarres**: Las pendientes usan el componente `Slope` junto a `PolygonCollider2D` (`18` en `D17Z01S01_LAYOUT`). Los salientes agarrables usan `CliffLede` + `CliffLedeRootTarget`.

### 2.6 Enemigos, Jefes y Lógica (`PlayMaker` + `NodeCanvas` + `EnemyAction`)
- Se verificaron **`27` subclases de `Framework.Managers.GameSystem`** (arquitectura modular de managers en `Core`).
- Enemigos y jefes usan:
  - `Gameplay.GameControllers.Enemies.Framework.IA.EnemyAction` (`94` subclases, ej. `AmanecidasBehaviour+*_EnemyAction` con `StartAction`, `DoOnStop`, `BaseCoroutine`).
  - `Gameplay.GameControllers.Entities.StateMachine.State` (`58` subclases).
  - `NodeCanvas` (`89` `ActionTask`/`ConditionTask` en `Assembly-CSharp-firstpass`).
  - `PlayMakerFSM` en escenas `_LOGIC` (`Intro`, `TutorialTrigger`, `FakePenitent`, `ACT_Corpse`, triggers `PlayMakerTriggerEnter2D` / `Stay2D` / `Exit2D`), apoyado por `120` acciones en `Tools.Playmaker2.Action` y `18` en `Tools.PlayMaker.Action`.

### 2.7 Audio, Diálogos, Localización y Guardado
- **Audio**: `FMODAudioManager` + `70` prefabs `FMODAudioCatalog` (`PenitentFMODAudioCatalog` etc.) + `SceneAudio` + `AudioLoader`/`AudioReleaser`. Los sonidos reales están en los 9 `.bank` de `StreamingAssets/`.
- **Diálogos y texto**: `448` assets bajo `dialog/*` en `ResourceManager` (`DialogManager+DialogLines` tiene `Text`, `LongText`, `AudioKey`, `StopAudio`, `Image`, `Additional`) combinados con `I2.Loc` (`I2Languages`, `Localize` en UI).
- **Guardado**: `PersistentManager` (`SaveGame`, `LoadGame`, `ExistSlot`, `PrepareForNewGamePlus`, `28` clases `PersistentData`, `PersitentPersistenceData`) usando `serializer` (Sirenix/FullSerializer).

---

## 3. Hipótesis y Pendientes (Requieren ILSpy / AssetRipper)

1. **Parámetros numéricos exactos de movimiento y combate**: velocidades de carrera/salto/dash, curvas de gravedad de `PlatformCharacterController` / `GravityScaleManager`, frames de invulnerabilidad, ventanas de parry (`Parry`) y duración exacta de `AnimationClip`s de `Player` (solo accesibles reconstruyendo los campos de `MonoBehaviour` con AssetRipper y leyendo constantes en métodos con ILSpy).
2. **Contenido de los `PlayMakerFSM` de sala**: Estados, transiciones y variables de `Intro`, `ACT_Corpse`, `TutorialTrigger` y `FakePenitent` en `D17Z01S01_LOGIC` están en bloques `MonoBehaviour` sin TypeTree.
3. **Formato exacto en disco del archivo de guardado** (cifrado/codificación/ruta en `%USERPROFILE%\AppData\LocalLow\TheGameKitchen\Blasphemous`) y esquema exacto de `DialogLines` y `I2Languages`.
4. **Mapeo de eventos FMOD (`Master Bank.strings.bank` -> pistas PCM/Vorbis dentro de `.bank`)**: Requiere extractor FMOD (ej. `vgmstream` o `fsb5`/`fmod_bank_tools`) para auditar tamaños de música/SFX.
5. **Reconstrucción de `AnimationClip`s del Penitente**: Aunque `1,143` `AnimationClip` están en `resources.assets`, el árbol completo de `Player` (`AnimatorController`, 68 KB) y las curvas `m_Sprite` PPtr se inspeccionarán con precisión completa tras exportar con AssetRipper.
