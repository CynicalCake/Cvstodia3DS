# Conversión de Sala M2 (`room.cvly` v1 + `page-*.t3x`)

> **Estado**: Verificado sobre el paquete sintético compartido (`artifacts/m2-synthetic/`) y sobre la muestra real en franja de `D17Z01S01` (`local-assets/m2/strip/`, Steam AppID `774361` / BuildID `20206233`).  
> **Fecha**: 2026-12-12  
> **Herramientas**: `converters.cvstodia_conv.m2_room`, `tex3ds v2.3.0` (WSL `Ubuntu`, `--atlas -f rgba8 -z none`), AssetRipper `2.0.0.0` (solo lectura).  
> **Nota de propiedad intelectual**: Todas las imágenes `.png`, metadatos `.yaml`/`.json`, scripts de extracción local y paquetes `.cvly`/`.t3x` derivados de `D17Z01S01` permanecen **exclusivamente en `local-assets/m2/`**, fuera de Git. El paquete sintético compartido reside en `artifacts/m2-synthetic/`.

---

## 1. Comandos Reproducibles

Desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace`:

```powershell
# A) Paquete sintético compartido de docs/M2.md (genera room.cvly + page-0.t3x + page-1.t3x)
python -m converters.cvstodia_conv.cli m2-synthetic ..\artifacts\m2-synthetic --fixture-dir ..\artifacts\m2-synthetic-src

# B) Conversión genérica desde cualquier manifiesto JSON + PNGs
python -m converters.cvstodia_conv.cli m2-room <manifest.json> <output_dir>

# C) Construcción de la franja real de D17Z01S01 (scripts locales fuera de Git)
python ..\local-assets\m2\extract_d17z01s01.py   # solo la primera vez, requiere Blasphemous_Data en solo lectura
python ..\local-assets\m2\build_d17z01s01_strip.py

# D) Inspección binaria de room.cvly
python -m converters.cvstodia_conv.cli inspect ..\artifacts\m2-synthetic\room.cvly
python -m converters.cvstodia_conv.cli inspect ..\local-assets\m2\strip\room.cvly

# E) Pruebas unitarias e integración (M0 + M1 + M2)
python -m pytest -v tests/converters/
```

---

## 2. Paquete Sintético Compartido (`artifacts/m2-synthetic/`)

Generado conforme a la sección *Prueba compartida* de [docs/M2.md](../M2.md): escena de referencia `1280 × 360`, cámara inicial `(320, 180)` y límites `(320, 180, 960, 180)`.

### 2.1 Archivos, tamaños y hashes

| Archivo | Tamaño (bytes) | Subtexturas | SHA-256 |
| --- | ---: | ---: | --- |
| `room.cvly` | `256` | — | `970DC4A8F8DCAEBA33167A10D017964C648998C4056612948AF5D5DE4679FBA0` |
| `page-0.t3x` | `1,048,633` | `4` (`0..3`) | `81DC6992EEBDE315E6099626BD981C1B54F2384D54C43447F5F36A8BF4A7CC09` |
| `page-1.t3x` | `262,177` | `2` (`0..1`) | `72B87B5D3E2F86890CFB2DAEE7F28307A0F121D85AB58E09BEB1D74199AFA53C` |

- Cabecera (`40` bytes): `CVLY` v1, `layer_count = 3`, `page_count = 2`, `reserved = 0`, `piece_count = 14`, `ref = (320.0, 180.0)`, `bounds = (320.0, 180.0, 960.0, 180.0)`.
- `room.cvly` exacto = `40 + 3 × 16 + 14 × 12 = 256` bytes.

### 2.2 Capas, piezas y desplazamientos verificados

| Capa | Nombre | `parallax_x` | `parallax_y` | `first_piece` | `piece_count` | Páginas / subtexturas usadas | Δ pantalla (`c_x: 320 → 480`) |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| `0` | `bg_parallax_0_5` | `0.50` | `1.00` | `0` | `4` | `page 0`, subtexturas `1`, `2` | `-50.0 px` |
| `1` | `mg_parallax_1_0` | `1.00` | `1.00` | `4` | `6` | `page 0`, subtexturas `0`, `3` | `-100.0 px` |
| `2` | `fg_parallax_1_25` | `1.25` | `1.00` | `10` | `4` | `page 1`, subtexturas `0`, `1` | `-125.0 px` |

- Las piezas de cada capa se superponen espacialmente y presentan esquinas asimétricas (`TL` rojo, `TR` verde, `BL` azul, `BR` amarillo, diagonal blanca y muesca derecha en piezas borde) y bandas translúcidas (`alpha = 128..200`) en las capas `1` y `2` para comprobar orientación, transparencia y orden de dibujado.
- Clamping verificado en [tests/converters/test_m2_room.py](../../tests/converters/test_m2_room.py): `c_x < 320` produce proyección idéntica a `320.0`, `c_x > 960` idéntica a `960.0` y `c_y` queda fijo en `180.0`.

---

## 3. Investigación Verificada de `D17Z01S01` (`BuildID 20206233`)

Los datos de esta sección provienen de lectura directa de `data.unity3d` (`globalgamemanagers`, `level124` = `D17Z01S01_DECO.unity`, `level126` = `D17Z01S01_LOGIC.unity`), extracción YAML/PNG por AssetRipper `2.0.0.0` e inspección de campos y bytecode IL de `ParallaxController`, `CameraNumericBoundaries` y `ProCamera2DNumericBoundaries`.

### 3.1 Referencia de origen, transforms y horneado de `SpriteRenderer`

- **PPU uniforme**: Los `41` sprites únicos referenciados por los `176` `SpriteRenderer`s de `D17Z01S01_DECO` tienen `m_PixelsToUnits = 32.0`.
- **Material único**: Todos los `176` `SpriteRenderer`s usan `Sprites-Default` (`globalgamemanagers.assets` PathID `2`, sin tinte de color: `m_Color = (1, 1, 1, 1)`).
- **Origen de referencia `CVLY` adoptado para la sala**:
  - Mundo Unity (`+X` derecha, `+Y` arriba, unidades): `ORIGIN_WORLD = (-1006.0, 48.0)` (esquina superior izquierda de la caja de sala de `_LAYOUT` / `LeftBoundary`).
  - Conversión a píxeles de referencia `CVLY` (`+X` derecha, `+Y` abajo):
    - `ref_px_x = (wx - (-1006.0)) * 32.0`
    - `ref_px_y = (48.0 - wy) * 32.0`
- **Jerarquía de transforms en `level124`**:
  - Los contenedores raíz (`BACKGROUND`, `MIDDLEGROUND`, `FOREGROUND`) están desplazados en `(-21.0, +75.0, 0.0)`, por lo que el conversor acumula la cadena padre→hijo completa (posición, rotación Z y escala) antes de proyectar a píxeles de referencia.
  - **`flipX` / `flipY` (`44` casos)** y **escala/rotación no unitaria (`14` escalados, `3` rotados a `63.16°` y `117.18°`)**: se hornean offline (`Image.Resampling.NEAREST`) ajustando el pivote antes de calcular la esquina superior izquierda `(x, y)` y aplicar `auto_crop`.
  - **`m_DrawMode == 2` (`Tiled`)**: Se detectó `1` caso (`MIDDLEGROUND/AfterPlayer/SideWalls/brotherhood-spritesheet_48`, `m_Size = (1.938, 12.0)` u ≈ `62 × 384 px`), horneado offline repitiendo el sprite dentro del rectángulo destino.
  - **Rellenos sólidos escalados (`12` piezas con `uniq_rgba == 1`)**: Los rellenos de color plano (`brotherhodd-start-background_1` y `brotherhood-spritesheet_27` sin rotación, escalados hasta `80.56 × 17.05`) se descomponen en baldosas `64 × 64` (y restos de borde) que se deduplican a una sola subtextura mínima en lugar de ocupar páginas `1024 × 1024` completas.

### 3.2 Orden verificado de `SortingLayer` y `sortingOrder`

Tabla `TagManager.m_SortingLayers` leída de `globalgamemanagers` (`18` capas, índice `0` = fondo a `17` = frente):

| Índice | `SortingLayer` | `uniqueID` | `SpriteRenderer`s en `D17Z01S01_DECO` | `sortingOrder` observados |
| ---: | --- | ---: | ---: | --- |
| `0` | `Skybox` | `2117759935` | `7` (`BackgroundStatic`) | `-1`, `0` |
| `1` | `StaticParalax` | `964798509` | `0` | — |
| `2` | `Background Paralax 4` | `-1999705273` | `8` (`BackgroundParalax4`) | `0`, `5` |
| `3` | `Background Paralax 3` | `-1255907671` | `4` (`BackgroundParalax4`) | `0` |
| `4` | `Background Paralax 2` | `-518115337` | `14` (`BackgroundParallax2`) | `-5`, `0`, `2` |
| `5` | `Background Paralax 1` | `-1633754913` | `0` | — |
| `6` | `Navigable Wall` | `2003979531` | `26` (`Walls`, `CorpsesAfter`, `BackgroundFillers`) | `-10`, `0`, `1` |
| `7` | `Naveigable Floor` | `-1339299561` | `67` (`Floor`, `CorpsesAfter`, `SideWalls`, `BackgroundFillers`) | `-22`, `-20`, `-10`, `0`, `20` |
| `8` | `After Player` | `-1109105099` | `10` (`Props` [7], `Gameplay` [3]) | `-1`, `0`, `5`, `100` |
| `9` | `Default` | `0` | `2` (`Walls` [1], `BackgroundFillers` [1]) | `0` |
| `10` | `Shadows` | `-102850905` | `0` | — |
| `11` | `Player` | `-2023413169` | `0` (reservada al Penitente) | — |
| `12` | `Before Player` | `806151785` | `38` (`BeforePlayer/Props` [34], `SideWalls` [3], `Gameplay` [1]) | `0`, `5`, `10`, `20` |
| `13..15` | `Foreground Paralax 1..3` | `1634806077`, `-1580977831`, `-2057776115` | `0` (contenedores vacíos en esta sala) | — |
| `16..17` | `In-Game UI`, `Canvas UI` | `1490973931`, `1205915277` | `0` | — |

**Hallazgo clave**: En `D17Z01S01_DECO`, los grupos `FOREGROUND/ForegroundParallax1..3` están vacíos (`0` `SpriteRenderer`s). El **primer plano** real de la sala está en `MIDDLEGROUND/BeforePlayer/Props` (`34` piezas) y piezas asociadas en `SortingLayer 12` (`Before Player`), inmediatamente delante del plano del jugador (`SortingLayer 11`). El orden de dibujado del paquete se ordena estrictamente por `(sorting_layer_index, sorting_order, hierarchy_idx)`.

### 3.3 `ParallaxController` y conversión exacta a `CVLY`

En `level124` (`## PARALLAX`, PathID `597`, Transform en `P0 = (-988.0625, 20.5625, 0.0)`):
- `gridSize = 32`, `influenceX = 1.0`, `influenceY = 0.5`.
- Comportamiento verificado en `ParallaxController.MoveLayers`:
  - Cuantiza la velocidad: `q_speed = floor(speed * gridSize) / gridSize`.
  - Traslada cada grupo de fondo en mundo por `(Δcam_x * q_speed * influenceX, Δcam_y * q_speed * influenceY)` respecto a `P0`.
  - En espacio relativo a la cámara (`CVLY`: `centro_vp + (pos - ref - parallax * (cam - ref)) * 5/8`), la velocidad aparente respecto al mundo es `1 - q_speed * influence`:

| Grupo Unity (`level124`) | `speed` raw | `q_speed` (`floor(s*32)/32`) | `parallax_x` (`CVLY`) | `parallax_y` (`CVLY`) | Observación |
| --- | ---: | ---: | ---: | ---: | --- |
| `BackgroundStatic` | `1.0` | `1.0` (`32/32`) | `0.0` | `0.5` | Fijo en X; Y sigue `influenceY = 0.5` |
| `BackgroundParalax4` (incl. `Paralax 3`) | `0.9` | `0.875` (`28/32`) | `0.125` | `0.5625` | Raw sin cuantizar sería `0.10` / `0.55` |
| `BackgroundParallax3` | `0.85` | `0.84375` (`27/32`) | — | — | `0` `SpriteRenderer`s en esta sala |
| `BackgroundParallax2` | `0.5` | `0.5` (`16/32`) | `0.5` | `0.75` | — |
| `BackgroundParallax1` | `0.3` | `0.28125` (`9/32`) | — | — | `0` `SpriteRenderer`s en esta sala |
| `MIDDLEGROUND/AfterPlayer` | — | — | `1.0` | `1.0` | Anclado al mundo, detrás del jugador |
| `MIDDLEGROUND/BeforePlayer` (`SL 12`) | — | — | `1.0` | `1.0` | Anclado al mundo, primer plano delante del jugador |

**Alineamiento inicial y aproximación documentada**:
1. En Unity, `ParallaxController.Start()` fija `oldTargetPosition = P0 = (-988.0625, 20.5625)`. Para que al abrir la sala en `ref_camera` cada pieza de fondo coincida exactamente con su posición tras `MoveLayers`, el script de construcción compensa cada posición inicial por `(1 - parallax) * (ref_world - P0)`.
2. `ParallaxController.PixelPerfectPosition` redondea en Unity la posición del grupo a la rejilla de `1/32` u (`1 px`) por frame; el contrato `CVLY` v1 no aplica redondeo por capa por frame, sino proyección continua en `f32`.

### 3.4 Diferencia entre límites de `_LAYOUT`, límites visuales de `_DECO` y límites de cámara (`CameraNumericBoundaries`)

En `level126` (`D17Z01S01_LOGIC/CAMERAS/CameraBoundaries`, PathID `469`), `CameraNumericBoundaries.SetBoundaries` transfiere literalmente a `ProCamera2DNumericBoundaries` (sin sumar `transform.position` ni `originPos`, que es `(0, 0)`) los cuatro bordes **exteriores del viewport**, y `ProCamera2DNumericBoundaries.AdjustDelta` recorta el centro de cámara restando/sumando la mitad del tamaño visible (`20.0 × 11.25` u → semi-ejes `10.0 u = 320 px` en X, `5.625 u = 180 px` en Y):

| Fuente | Rango X (mundo Unity) | Rango Y (mundo Unity) | Rango en px ref (`ORIGIN = (-1006, 48)`) | Significado |
| --- | --- | --- | --- | --- |
| **Cajas `_LAYOUT` (M0/M1)** | `[-1006.0, -946.0]` (`60.0 u`) | `[4.0, 48.0]` (`44.0 u`) | `X: [0, 1920]`, `Y: [0, 1408]` | Extensión total de colisionadores físicos en `GEO/` |
| **Arte estático `_DECO` (170 no rot.)** | `[-1015.07, -940.50]` (`64.57 u`) | `[-5.53, 46.06]` (`51.59 u`) | `X: [-290.2, 2096.0]`, `Y: [62.1, 1713.0]` | Extensión visual incluyendo `BackgroundFillers` exteriores |
| **`CameraNumericBoundaries` (bordes viewport)** | `[-1006.0, -950.0]` (`56.0 u`) | `[5.375, 44.0]` (`38.625 u`) | `X: [0, 1792]`, `Y: [128, 1364]` | Límites donde se detienen los bordes de la pantalla (`640×360` ref); `4 u` (`128 px`) menos a la derecha que `_LAYOUT` |
| **Centro de cámara sala completa** | `[-996.0, -960.0]` (`36.0 u`) | `[11.0, 38.375]` (`27.375 u`) | `X: [320, 1472]`, `Y: [308, 1184]` | Recorrido real del centro de cámara en la sala completa |
| **Centro de cámara franja M2** | `[-996.0, -960.0]` (`36.0 u`) | `[11.0, 16.875]` (`5.875 u`) | `X: [320, 1472]`, `Y: [996, 1184]` | Mismo barrido horizontal completo; Y acotado a la franja inferior `[5.375, 22.5]` |

---

## 4. Franja Generada de `D17Z01S01` (`local-assets/m2/strip/`)

### 4.1 Alcance de la franja y elementos dinámicos omitidos

- **Banda vertical de la franja**: todo `SpriteRenderer` activo y estático de `D17Z01S01_DECO` cuyo AABB en mundo (tras el ajuste inicial de `ParallaxController`) intersecta `Y_world ∈ [5.375, 22.5]` (nave inferior completa a lo largo de todo el ancho de cámara `X: [-1006, -950]`, pasando por el inicio `DEBUG_Start Point` en `X = -988.0`).
- **Incluidos**: **`131` de `176` `SpriteRenderer`s** (generan `719` piezas en `room.cvly` tras dividir los rellenos sólidos grandes en baldosas `64×64`, y se deduplican a **`60` subtexturas únicas**).
- **Omitidos (`45` de `176` `SpriteRenderer`s + lógica)**:
  - **`6` `DECO_Flies` (`Animator`)**: `MIDDLEGROUND/AfterPlayer/Props/DECO_Flies` .. `(5)` — omitidos por ser sprites animados en bucle.
  - **`39` piezas estáticas superiores**: omitidas únicamente por quedar completamente por encima de `Y_world = 22.5` (se incluirán al ampliar la franja a la sala completa).
  - **Escena `D17Z01S01_LOGIC` (`level126`)**: omitidos `ACT_PrieDieu`, `ACT_Corpse`, `ACT_Door_*`, `ACT_Cherubs*`, `GEO_FaithBlock` (`FaithPlatform`), `GEO_RootsBlock`, `ACT_Collectible`, `FakePenitent`, `TutorialButton`, `PlayMakerFSM` (`Intro`, `TutorialTrigger`) y `CameraAssistedPan` (paneo asistido dinámico).
  - **`ParallaxController.PixelPerfectPosition`**: snap por frame a `1/32` u no aplicado en `CVLY` v1.

### 4.2 Capas, páginas `.t3x` y memoria ocupada

- **Cámara inicial (`ref`)**: `(-988.0, 16.0)` en mundo → **`(576.0, 1024.0)`** en píxeles de referencia.
- **Límites del centro de cámara (`bounds`)**: **`(320.0, 996.0, 1472.0, 1184.0)`** en píxeles de referencia.
- **`room.cvly`**: **`8,748` bytes** (`40 + 5 × 16 + 719 × 12`), SHA-256 `4B48FD6A1E4282020E3E54324CD6E2B3EA4DF6B9F1A017D05646C0970C9AEF9E`.

| Capa `CVLY` | Nombre | `parallax_x` | `parallax_y` | `first_piece` | `piece_count` |
| ---: | --- | ---: | ---: | ---: | ---: |
| `0` | `background_static` | `0.0` | `0.5` | `0` | `5` |
| `1` | `background_parallax4` | `0.125` | `0.5625` | `5` | `131` |
| `2` | `background_parallax2` | `0.5` | `0.75` | `136` | `14` |
| `3` | `middleground_after_player` | `1.0` | `1.0` | `150` | `534` |
| `4` | `foreground_before_player` | `1.0` | `1.0` | `684` | `35` |

| Archivo | Subtexturas | Tamaño (bytes) | Tamaño (MiB) | SHA-256 |
| --- | ---: | ---: | ---: | --- |
| `page-0.t3x` | `2` | `4,194,337` | `4.00` | `A10CEA7CCDA02D53E39A0FF02683EADFFEAE05E9244FA053AB093C78618421F9` |
| `page-1.t3x` | `1` | `2,097,173` | `2.00` | `8A8E1BC3AA22006DE9BE62009CF315F7A697DE555B6DA86841FF42AFCC0DD48E` |
| `page-2.t3x` | `4` | `4,194,361` | `4.00` | `13613B8415B2AD7FE5F257FC5F384F8AAE8415140A665FCD3F027112191C5A29` |
| `page-3.t3x` | `7` | `4,194,397` | `4.00` | `317BDF9E38D79AB129DCFAD7F4CD3E29AD6B40F8AF68F0492D86039E007A46CB` |
| `page-4.t3x` | `46` | `2,097,713` | `2.00` | `5912B7307A944482E130921580BA6CCA58A04ADF629449CF923430B933F696AA` |
| **Total texturas** | **`60`** | **`16,777,981`** | **`16.00`** | — |

### 4.3 Verificación de visibilidad en extremos de cámara

Verificado mediante `project_piece_screen` en `min_x = 320.0`, `ref_x = 576.0` y `max_x = 1472.0` (con `c_y = 1024.0`):
- Las **5 capas** mantienen piezas dentro o cruzando el viewport (`[0, 400] × [7, 232]`) en ambos extremos horizontales.
- Las piezas grandes de `page-0..3` corresponden principalmente a los fondos de arquitectura `brotherhood-background-beginning_0` (`630×776`), `brotherhood-background-beginning_1` (`370×644`), `brotherhodd-start-background_4` (`490×370`), `brotherhodd-start-background_5` (dividido en `1024×220` + `533×220`) y los 3 rellenos negros rotados `brotherhood-spritesheet_27`. Si la medición en hardware de New 3DS muestra presión de Linear RAM con `16.00 MiB` RGBA8, el siguiente paso al ampliar a la sala completa será evaluar recorte/partición de esos bloques grandes o formatos `RGB565` / `RGBA5551` para capas opacas.

---

## 5. Paquete Completo Estático de `D17Z01S01` (`local-assets/m2/full/`)

Ampliación conforme al tramo vigente de [docs/M2.md](../M2.md#tramo-vigente--recorrido-completo), reutilizando los mismos datos extraídos de la build `20206233`, origen `(-1006.0, 48.0)`, alineamiento respecto a `ParallaxController`, capas y orden que la franja (`local-assets/m2/strip/` se conserva intacta para referencia).

### 5.1 Comando reproducible y alcance

```powershell
# Desde E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace
python ..\local-assets\m2\build_d17z01s01_full.py
python -m converters.cvstodia_conv.cli inspect ..\local-assets\m2\full\room.cvly
python tests\engine\verify_m2_pages.py ..\local-assets\m2\full
```

- **Incluidos**: **`170` de `176` `SpriteRenderer`s** (`131` de la franja inferior + los **`39` elementos estáticos superiores** de `BACKGROUND/BackgroundStatic` [3], `BACKGROUND/BackgroundParalax4` [5] y `MIDDLEGROUND/AfterPlayer` [31: `Walls`, `Floor`, `SideWalls`, `CorpsesAfter`, `Gameplay`, `BackgroundFillers`, además de `3` piezas en `SortingLayer 12: Before Player` dentro de `SideWalls`/`Gameplay`]).
- **Omitidos (`6` de `176` `SpriteRenderer`s + dinámica de sala)**: exactamente las mismas `6` animaciones `DECO_Flies` (`Animator`), más la escena `D17Z01S01_LOGIC`, `CameraAssistedPan` y `PixelPerfectPosition` detallados en la sección 4.1.

### 5.2 Cabecera, capas, páginas `.t3x` y comparación con la franja

- **Cámara inicial (`ref`)**: `(-988.0, 16.0)` en mundo → **`(576.0, 1024.0)`** px.
- **Límites del centro de cámara (`bounds`)**: `[-996.0, -960.0] × [11.0, 38.375]` en mundo → **`(320.0, 308.0, 1472.0, 1184.0)`** px.
- **`room.cvly`**: **`10,452` bytes** (`40 + 5 × 16 + 861 × 12`), SHA-256 `1DFD00BE80CD19DFD1C8AE876A03EC15DCAB9705FBB34D95108731BCBBCDD399`.

| Capa `CVLY` | Nombre | `parallax_x` | `parallax_y` | `first_piece` | `piece_count` | Δ vs franja |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `0` | `background_static` | `0.0` | `0.5` | `0` | `8` | `+3` |
| `1` | `background_parallax4` | `0.125` | `0.5625` | `8` | `239` | `+108` |
| `2` | `background_parallax2` | `0.5` | `0.75` | `247` | `14` | `0` |
| `3` | `middleground_after_player` | `1.0` | `1.0` | `261` | `562` | `+28` |
| `4` | `foreground_before_player` | `1.0` | `1.0` | `823` | `38` | `+3` |

| Archivo | Dimensiones RGBA8 | Subtexturas | Bytes en disco | Bytes de textura RGBA8 | SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| `page-0.t3x` | `1024 × 1024` | `2` | `4,194,337` | `4,194,304` | `A10CEA7CCDA02D53E39A0FF02683EADFFEAE05E9244FA053AB093C78618421F9` |
| `page-1.t3x` | `512 × 1024` | `1` | `2,097,173` | `2,097,152` | `8A8E1BC3AA22006DE9BE62009CF315F7A697DE555B6DA86841FF42AFCC0DD48E` |
| `page-2.t3x` | `1024 × 1024` | `4` | `4,194,361` | `4,194,304` | `1FB1C8F611060EDFA5E342164BF753460F1C378D5704B8DE97BAF4C8D3899E11` |
| `page-3.t3x` | `1024 × 1024` | `8` | `4,194,409` | `4,194,304` | `EB0977D2C60F2A32099A9B86A999B18FE2A1BAB8968C95AC5F98653A7892A784` |
| `page-4.t3x` | `1024 × 1024` | `66` | `4,195,105` | `4,194,304` | `AD2BA8944EA21EC7F5AB5D5761EAD75B56502517C25EFB410E35A7FD0BEAFFE4` |
| **Total texturas** | — | **`81`** | **`18,875,385`** | **`18,874,368` (`18.00 MiB`)** | — |

| Métrica | Franja (`local-assets/m2/strip/`) | Sala completa (`local-assets/m2/full/`) |
| --- | ---: | ---: |
| `SpriteRenderer`s estáticos | `131` | `170` |
| Piezas en `room.cvly` (`bytes`) | `719` (`8,748` B) | `861` (`10,452` B) |
| Subtexturas únicas / páginas `.t3x` | `60` / `5` | `81` / `5` |
| Tamaño total `.t3x` en disco | `16,777,981` B | `18,875,385` B |
| Bytes de textura RGBA8 (`verify_m2_pages.py`) | `16,777,216` B (`16.00 MiB`) | `18,874,368` B (`18.00 MiB`) |
| Rango cámara X / Y (px ref) | `320..1472` / `996..1184` | `320..1472` / `308..1184` |

Verificado con [verify_m2_pages.py](../../tests/engine/verify_m2_pages.py): `OK: 861 references and 18874368 texture bytes` en `full/` (y `OK: 719 references and 16777216 texture bytes` en `strip/`).

### 5.3 Cobertura de cámara y visibilidad en extremos 2D

Proyectando todas las piezas con sus tamaños reales de subtextura sobre el viewport `400 × 225` (`[0, 400] × [7, 232]`) dentro de `(320, 308, 1472, 1184)`:

| Posición de cámara `(c_x, c_y)` | Piezas visibles | Desglose por capa (`0..4`) | Cobertura observada |
| --- | ---: | --- | --- |
| Centro inicial `(576, 1024)` | `132` | `[4, 32, 10, 68, 18]` | Todas las capas activas alrededor del inicio |
| Superior izquierda `(320, 308)` | `36` | `[6, 13, 0, 17, 0]` | Cielo, arcos altos (`Parallax 4`) y muro izquierdo |
| Superior centro `(576, 308)` | `16` | `[6, 10, 0, 0, 0]` | Bóveda abierta (`Static` + `Parallax 4`); `Parallax 2` y `BeforePlayer/Props` solo existen en la parte inferior (`Y_world <= 22.5`) |
| Superior derecha `(1472, 308)` | `33` | `[6, 12, 0, 12, 3]` | Cielo, arcos altos, muros/plataforma superior derecha y piezas altas de `SideWalls` en capa `4` |
| Inferior izquierda `(320, 1184)` | `148` | `[1, 31, 9, 98, 9]` | Suelo inferior, cadáveres y primer plano izquierdo |
| Inferior centro `(576, 1184)` | `150` | `[1, 31, 10, 96, 12]` | Nave inferior completa |
| Inferior derecha `(1472, 1184)` | `103` | `[1, 27, 8, 55, 12]` | Salida derecha y primer plano inferior |
| Pico de barrido `(320, 1108)` | `155` | `[4, 32, 10, 95, 14]` | Máximo de piezas simultáneas en malla cada `32 px` |

