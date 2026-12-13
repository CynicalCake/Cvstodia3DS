# Datos de Geometría, Movimiento y Animación M3 (`D17Z01S01`)

> **Estado**: Geometría `CVCO` v1 (sintético + muestra real de `D17Z01S01_LAYOUT`), parámetros de movimiento en PC y primer clip (`Player_Run`) verificados y documentados.
>
> **Fecha**: 2026-12-12
>
> **Fuente**: Lectura directa en solo lectura de `E:\SteamLibrary\steamapps\common\Blasphemous\Blasphemous_Data\data.unity3d` (`globalgamemanagers`, `level125` = `D17Z01S01_LAYOUT`, `level126` = `D17Z01S01_LOGIC`, `level127` = `D17Z01S01_MAIN`, `resources.assets`), exportación dirigida vía `AssetRipper 2.0.0.0 --headless` en `local-assets/m3/raw/` y metadatos/IL `.NET` de `Assembly-CSharp.dll` / `Assembly-CSharp-firstpass.dll` (Steam AppID `774361`, BuildID `20206233`).
>
> **Nota de propiedad intelectual**: Los binarios reales (`local-assets/m3/sample/room.cvco`), volcados YAML, hojas PNG, manifiesto de clip y scripts de extracción permanecen **exclusivamente en `local-assets/m3/`**, fuera de Git. El fixture sintético compartido reside en `artifacts/m3-synthetic/`.

---

## 1. Comandos Reproducibles

Desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace`:

```powershell
# A) Paquete sintético compartido de docs/M3.md (120 bytes exactos)
python -m converters.cvstodia_conv.cli m3-synthetic ..\artifacts\m3-synthetic

# B) Conversión genérica desde manifiesto JSON a room.cvco
python -m converters.cvstodia_conv.cli m3-collision <manifest.json> <output.cvco>

# C) Construcción de la muestra real de D17Z01S01 (script local fuera de Git)
python ..\local-assets\m3\build_d17z01s01_cvco.py

# D) Inspección binaria de room.cvco
python -m converters.cvstodia_conv.cli inspect ..\artifacts\m3-synthetic\room.cvco
python -m converters.cvstodia_conv.cli inspect ..\local-assets\m3\sample\room.cvco

# E) Pruebas unitarias e integración (M0 + M1 + M2 + M3)
python -m pytest -v tests/converters/
```

---

## 2. Paquete Sintético Compartido (`artifacts/m3-synthetic/room.cvco`)

Generado conforme a [docs/M3.md](../M3.md) con `converters.cvstodia_conv.m3_collision`:

- **Ruta**: `artifacts/m3-synthetic/room.cvco`
- **Tamaño**: **`120` bytes** (`20 + 5 × 20`)
- **SHA-256**: `7481FD3FC7F14D8764A3BF8B7757C1C472CB581ED50B6325929BC89883E66547`
- **Pies iniciales (`spawn`)**: `(64.0, 192.0)` (cuerpo `16 × 32` px)

| Índice | `tipo` | `(x0, y0, x1, y1)` | Rol en fixture |
| ---: | :---: | --- | --- |
| `0` | `0` | `(0.0, 192.0, 448.0, 224.0)` | Suelo sólido |
| `1` | `0` | `(448.0, 80.0, 464.0, 224.0)` | Pared sólida |
| `2` | `1` | `(96.0, 136.0, 176.0, 136.0)` | Plataforma horizontal superior (`OneWay`) |
| `3` | `2` | `(272.0, 192.0, 336.0, 160.0)` | Rampa izquierda→derecha |
| `4` | `0` | `(336.0, 160.0, 400.0, 224.0)` | Descanso sólido |

---

## 3. Muestra Real `D17Z01S01_LAYOUT` (`local-assets/m3/sample/room.cvco`)

- **Ruta local**: `local-assets/m3/sample/room.cvco`
- **Tamaño**: **`200` bytes** (`20 + 9 × 20`)
- **SHA-256**: `F3B4178A3E349F737D58A955D96338DF6BA5514044B9CEE86752DF1396DF0718`
- **Origen y escala (`CVLY`/`CVCO`)**: `ORIGIN_WORLD = (-1006.0, 48.0)`, `32.0` px/unidad → `x = (wx + 1006.0) × 32.0`, `y = (48.0 - wy) × 32.0`.
- **Tramo cubierto**: geometría estática activa completa del recinto transitable de `D17Z01S01_LAYOUT` (`x ∈ [0, 1920]`, `y ∈ [0, 1408]`), cubriendo íntegramente el tramo bajo de prueba (`y ∈ [896, 1280]`): descanso izquierdo, rampa ascendente izquierda, meseta central de aparición, rampa descendente derecha, piso inferior continuo hasta el umbral derecho y paredes laterales; además se incluye la repisa sólida superior izquierda (`y = 736`) y la plataforma unidireccional superior derecha (`y = 512`) para conservar la única geometría `OneWayDown` real existente en `_LAYOUT`.
- **Punto de aparición elegido (sin aproximación manual)**: **`(576.0, 896.0)`** px de referencia (`(-988.0, 20.0)` en mundo Unity).
  - **Evidencia verificada**:
    1. En `D17Z01S01_LOGIC` (`level126`), `LOGIC/FakePenitent` está exactamente en mundo `(-988.0, 20.0)` → **`(576.0, 896.0)`** px.
    2. En `D17Z01S01_LAYOUT` (`level125`), el bloque `GEO/GEO_Block (128x128) (3)` (PID `273`) abarca `x = [512.0, 640.0]`, `y = [896.0, 1024.0]`, por lo que `(576.0, 896.0)` apoya exactamente los pies en el centro de la meseta superior.
    3. En `D17Z01S01_MAIN` (`level127`), `DEBUG_Start Point` está en `(-988.0, 20.4375)` → `(576.0, 882.0)` (`14.0` px por encima del mismo piso).
    4. En `local-assets/m2/full/room.cvly`, `ref_camera = (576.0, 1024.0)` y `bounds = (320.0, 308.0, 1472.0, 1184.0)`, por lo que el spawn abre centrado horizontalmente en `ref_x = 576.0`.

### 3.1 Comportamiento de capas y componentes verificado en ensamblados

Lectura directa de `TagManager` (`globalgamemanagers`) y metadatos `.NET` en `Assembly-CSharp-firstpass.dll` / `Assembly-CSharp.dll`:

- **Capa `19 = Floor`**: asignada a los `GEO_Block` sólidos y `GEO_Ramp` de `GEO/`. En `SmartCollider2D`, `LayerCollision` define los colisionadores sólidos impasables desde cualquier dirección.
- **Capa `13 = OneWayDown`**: asignada a `GEO_BlockOWD (64x32) (1)` y `GEO_BlockOWD (128x32)`. En `SmartCollider2D`, `OneWayCollisionDown` permite atravesar desde abajo hacia arriba y apoyar desde arriba al descender; `PlatformCharacterController` guarda/restaura `m_savedOneWayCollisionDown` durante `m_platformDropTime` (`m_platformDropTimer`) para permitir bajar a través de ella.
- **Componente `Slope` (`Assembly-CSharp.dll`) + `PolygonCollider2D` (capa `19 = Floor`)**: `SmartPlatformCollider` expone `CalculateSlopeAngle` y `DoSolveStaticCollisions`, junto con `PlatformCharacterController.m_maxSlope` / `SlopeAngle` para caminar suavemente sobre los triángulos rectángulos `GEO_Ramp (128x64L)` (`scale = (±1, 1)`).
- **Constatación sobre plataforma `OneWayDown` en el tramo bajo**: tras auditar los `64` `BoxCollider2D` y `18` `PolygonCollider2D` de `D17Z01S01_LAYOUT`, **no existe ninguna plataforma `OneWayDown` a altura de salto en la nave baja (`y ∈ [896, 1280]`)**. Las únicas plataformas `GEO_BlockOWD` reales de `_LAYOUT` están en el nicho superior derecho (`y = 512.0`, `x = [1536.0, 1728.0]`), y en `_LOGIC` hay 3 `GEO_FaithBlock` dinámicas en `x ≈ 224..352`, `y ≈ 544..688` (también fuera del salto raso desde el suelo). No se ha inventado ninguna plataforma sintética dentro de la muestra real: para validar el paso desde abajo y aterrizaje sobre `tipo = 1` en aislamiento se usa `artifacts/m3-synthetic/room.cvco`.

### 3.2 Formas incluidas (`9` registros, `200` bytes)

Todos los elementos de `GEO/` heredan el transform padre `GEO` con traslación `(-21.0, +75.0, 0.0)`, rotación identidad y escala `(1.0, 1.0, 1.0)`.

| # | `tipo` | `(x0, y0, x1, y1)` px | Mundo Unity `(x, y)` | Capa (`TagManager`) | Origen (`level125` PIDs) y motivo de inclusión |
| ---: | :---: | --- | --- | --- | --- |
| `0` | `0` | `(0.0, 0.0, 64.0, 1280.0)` | `[-1006, -1004] × [8, 48]` | `19 (Floor)` | **Pared izquierda**: fusión vertical de 10 `GEO_Block (64x128)` colineales (`PIDs 230, 217, 250, 243, 229, 228, 212, 270, 224, 248`) sin costuras horizontales entre bloques. |
| `1` | `0` | `(64.0, 1088.0, 192.0, 1152.0)` | `[-1004, -1000] × [12, 14]` | `19 (Floor)` | **Descanso izquierdo**: `GEO_Block (128x64) (5)` (`PID 268`, pos `(-1002, 13)`). Expone tramo plano `x ∈ [64, 128]` al pie de la rampa izquierda; su mitad derecha (`128..192`) queda bajo la rampa sin sobresalir. |
| `2` | `2` | `(128.0, 1088.0, 512.0, 896.0)` | `[-1002, -990] × [14, 20]` | `19 (Floor)` + `Slope` | **Rampa ascendente izquierda** (pendiente `-0.5`): fusión de 3 `GEO_Ramp (128x64L)` colineales con `scale=(-1, 1)` (`PIDs 197, 207, 203`). Los triángulos originales miden `[256→128]`, `[384→256]`, `[512→384]` subiendo `64 px` cada `128 px`. |
| `3` | `0` | `(512.0, 896.0, 640.0, 1024.0)` | `[-990, -986] × [16, 20]` | `19 (Floor)` | **Meseta central de aparición**: `GEO_Block (128x128) (3)` (`PID 273`, pos `(-988, 18)`). Soporta el spawn `(576, 896)` y conecta exactamente ambas rampas. |
| `4` | `2` | `(640.0, 896.0, 1408.0, 1280.0)` | `[-986, -962] × [8, 20]` | `19 (Floor)` + `Slope` | **Rampa descendente derecha** (pendiente `+0.5`): fusión de 6 `GEO_Ramp (128x64L)` colineales con `scale=(1, 1)` (`PIDs 195, 200, 209, 198, 194, 204`). Conecta la meseta `(640, 896)` con el piso inferior `(1408, 1280)`. |
| `5` | `0` | `(0.0, 1280.0, 1920.0, 1408.0)` | `[-1006, -946] × [4, 8]` | `19 (Floor)` | **Piso inferior continuo**: fusión horizontal de 8 `GEO_Block` (`PIDs 240, 234, 236, 247, 246, 214, 249, 255`). Suelo transitable en `x ∈ [1408, 1920]` y base del cuarto bajo el montículo. |
| `6` | `0` | `(1728.0, 0.0, 1792.0, 1152.0)` | `[-952, -950] × [12, 48]` | `19 (Floor)` | **Pared derecha sobre salida**: fusión vertical de 9 `GEO_Block (64x128)` (`PIDs 264, 218, 235, 237, 219, 222, 266, 253, 238`). Deja abierta la puerta este en `y ∈ [1152, 1280]` (`ACT_Door_D17Z01S01E (W)` en `x = 1792`). |
| `7` | `0` | `(32.0, 736.0, 160.0, 768.0)` | `[-1005, -1001] × [24, 25]` | `19 (Floor)` | **Repisa sólida superior izquierda**: `GEO_Block (128x32) (3)` (`PID 225`, pos `(-1005, 25)`, `off=(2, -0.5)`, `sz=(4, 1)`). Forma sólida activa en el hueco izquierdo (sobre `ACT_Corpse`). |
| `8` | `1` | `(1536.0, 512.0, 1728.0, 512.0)` | `[-958, -952] × [32, 32]` | `13 (OneWayDown)` | **Plataforma unidireccional superior derecha**: fusión horizontal de `GEO_BlockOWD (64x32) (1)` (`PID 221`, `off=(1, 0.5)`, `x=[1536, 1600]`) y `GEO_BlockOWD (128x32)` (`PID 263`, `off=(2, -0.5)`, `x=[1600, 1728]`), ambas con superficie superior exacta en `y = 512.0`. |

**Alineación verificada frente a `local-assets/m2/full/` (`room.cvly`) y comprobación cruzada AssetRipper YAML (`level125`)**:
- **Verificación cruzada YAML**: se inspeccionaron directamente los YAML de AssetRipper para `GEO_BlockOWD (64x32) (1)` (`Transform 191`, `BoxCollider2D 221`: `pos=(-937, -44)`, `off=(1, 0.5)`, `sz=(2, 1)`), `GEO_BlockOWD (128x32)` (`Transform 137`, `BoxCollider2D 263`: `pos=(-935, -43)`, `off=(2, -0.5)`, `sz=(4, 1)`), `GEO_Ramp (128x64L) (8)` (`Transform 162`, `PolygonCollider2D 195`: vértices `(-2, -1)`, `(+2, -1)`, `(-2, +1)`, `Slope 379`) y `GEO_Block (128x128) (3)` (`Transform 133`, `BoxCollider2D 273`: `pos=(-967, -57)`, `off=(0, 0)`, `sz=(4, 4)`), confirmando al 100% las coordenadas de `local-assets/m3/sample/room.cvco`.
- **Meseta de aparición (`y = 896.0`)**: el sprite de piso `Floor/brotherhood-spritesheet_2` (`66×28`, `pivot=[0.5, 0.5]`, `anchor=(547.0, 901.0)`) sitúa su borde superior visual en `887.0` px (~`9` px de bisel/piedra sobre la superficie física `y = 896.0`).
- **Piso este (`y = 1280.0`)**: los tramos `Floor/brotherhood-spritesheet_0 (1..5)` (`64×36`, `anchor_y = 1289.0`) sitúan su borde superior visual en `1271.0` px (superficie pisable en `y = 1280.0` bajo el bisel superior).
- **Repisa izquierda (`y = 736.0`) y plataforma derecha (`y = 512.0`)**: los sprites `Floor/brotherhood-spritesheet_0 (7)` / `_1` (`anchor_y = 743.0`) y `Floor/brotherhood-spritesheet_41` (`anchor_y = 518.0`) coinciden exactamente con el borde superior de los colisionadores de `_LAYOUT`.
- **Nota sobre el umbral derecho (`x = 1728..1920`, `y = 1152..1280`)**: la salida `ACT_Door_D17Z01S01E (W)` está abierta en el collider de `_LAYOUT`; el borde visible derecho de la cámara (`CameraNumericBoundaries.RightBoundary = -950.0` u = `1792.0` px) coincide con la pared derecha (`x1 = 1792.0`). El piso inferior continúa hasta `x = 1920.0` bajo la puerta. Si la prueba en 3DS necesita encerrar al personaje dentro de `x <= 1792`, la puerta este se comporta como límite de transición de sala en el juego original.

### 3.3 Formas excluidas (`32` de `64` `BoxCollider2D` + `9` de `18` `PolygonCollider2D` en `_LAYOUT`, más `_LOGIC`)

Todas las formas de `D17Z01S01_LAYOUT` (`level125`) no incluidas en los `9` registros quedan contabilizadas exactamente:

1. **Prototipos desactivados en `GEO/Palette/` (`19` formas: `10` `BoxCollider2D` + `9` `PolygonCollider2D`)**: `Palette` tiene `m_IsActive = False` (posición alrededor de `x ≈ -832..-576` px).
   - `BoxCollider2D` (`PIDs 213, 231, 233, 242, 257, 259, 262, 265, 269, 271`).
   - `PolygonCollider2D` (`PIDs 193, 196, 199, 201, 202, 205, 206, 208, 210`).
2. **Bloques inactivos fuera de sala (`3` `BoxCollider2D`)**: `GEO_Block (128x32) (2)`, `(4)` y `(25)` (`PIDs 226, 227, 251`, `m_IsActive = False`, en `x = [2144, 2528]`, `y = [352, 384]`).
3. **Duplicado superpuesto exacto (`1` `BoxCollider2D`)**: `GEO_Block (64x128) (2)` (`PID 254`, `[0, 1024, 64, 1152]`), idéntico en coordenadas al `PID 224` dentro de la pared izquierda.
4. **Relleno interior enterrado bajo las rampas y meseta (`15` `BoxCollider2D`)**: completamente contenidos dentro del polígono cerrado formado por la rampa izquierda, la meseta central, la rampa derecha y el piso inferior (`x ∈ [64, 1408]`, `y ∈ [960, 1280]`):
   - `PID 239` `(384, 960, 512, 1024)`, `PID 241` `(640, 960, 768, 1024)` — bajo la base de las rampas superiores; excluidos porque el contrato `CVCO` evalúa la rampa (`tipo 2`) como superficie inclinada continua y tener una caja sólida tocando el vértice superior puede atrapar esquinas AABB en la transición rampa↔meseta.
   - `PID 260` `(256, 1024, 384, 1088)`, `PID 256` `(384, 1024, 640, 1152)`, `PID 211` `(640, 1024, 896, 1152)`
   - `PID 232` `(192, 1088, 320, 1152)`, `PID 215` `(320, 1088, 384, 1216)`, `PID 220` `(896, 1088, 1024, 1152)`
   - `PID 258` `(64, 1152, 192, 1280)`, `PID 274` `(192, 1152, 320, 1280)`, `PID 245` `(320, 1152, 384, 1280)`, `PID 261` `(384, 1152, 640, 1280)`, `PID 216` `(640, 1152, 896, 1280)`, `PID 252` `(896, 1152, 1152, 1280)`
   - `PID 223` `(1152, 1216, 1280, 1280)`
5. **Bloque exterior tras la pared derecha (`1` `BoxCollider2D`)**: `GEO_Block (128x128) (5)` (`PID 244`, `[1792, 512, 1920, 640]`), detrás de la pared derecha (`x = 1728..1792`) e inalcanzable.
6. **Triggers de agarre de saliente (`2` `BoxCollider2D` trigger en capa `14 = Climbing`)**:
   - `NAVIGATION/NAV_Left Grab` (`PID 267`, `[144, 736, 176, 768]`, `isTrigger = True`, `CliffLede`)
   - `NAVIGATION/NAV_Right Grab` (`PID 272`, `[1520, 512, 1552, 544]`, `isTrigger = True`, `CliffLede`)
   - Excluidos por ser triggers de escalada/saliente, no geometría sólida de soporte M3.
7. **Colisionadores dinámicos/lógicos fuera de `_LAYOUT` (`D17Z01S01_LOGIC`)**: omitidos `GEO_FaithBlock (64x32)` ×3 (plataformas condicionales de fe en `y = 544..688`), `GEO_RootsBlock (1)` (raíz accionable en `[124.6, 718.8, 169.4, 754.0]`), triggers de puertas/teletransporte/tutorial/cadáver/coleccionable y bloques auxiliares alrededor de `CherubsTeleport`.

---

## 4. Parámetros de Movimiento Verificados en PC

Datos verificados directamente en los componentes del prefab `core/penitent` (`resources.assets`, PID raíz `16505`) extraídos a YAML en `local-assets/m3/raw/` y en la lógica compilada de `Assembly-CSharp-firstpass.dll` (`PlatformCharacterPhysics`, `PlatformCharacterController`, `SmartPlatformCollider`) y `Assembly-CSharp.dll` (`PlatformCharacterInput`, `GravityScaleManager`, `Dash`, `EntityStats`, `LevelManager`). Conversión espacial a referencia M3: `1.0 u = 32.0 px` (con `+Y` invertido en pantalla/CVCO).

### 4.1 Tabla de parámetros serializados y efectivos en PC

| Parámetro | Valor PC (Unity) | Valor en px ref (`× 32`) | Fuente verificada | Notas de comportamiento |
| --- | --- | --- | --- | --- |
| **Caja de colisión (de pie)** | `size = (0.5, 1.15)` u, `center = (0, 0.67)` u | **`16.0 × 36.8 px`** (`bottom_y = 0.095 u`, skin `0.1 u`) | `smart_collider_25015.yaml` | `m_pixelSnapEnabled = 1`, `m_pixelToUnits = 32`. El fixture sintético de `docs/M3.md` usa `16 × 32 px` (ancho idéntico `16 px`; altura de pie real `~37 px`). |
| **Caja de colisión (Dash)** | `DashCollisionSize = (0.5, 0.6)` u, `center = (0, 0.36)` u | **`16.0 × 19.2 px`** | `dash_28594.yaml` | Activa durante todo el dash (`SetDashSkinCollision`); `UpperBlockLayer = 19 (Floor)`. |
| **Pendiente máxima caminable** | `m_maxSlope = 60°` | `60°` | `platform_controller_25014.yaml` | Las rampas de `D17Z01S01` tienen `±0.5` (`atan(0.5) ≈ 26.57°`), muy por debajo de `60°`. |
| **Velocidad máx. de carrera** | `m_maxWalkingSpeed = 5.0 u/s` | **`160.0 px/s`** | `platform_controller_25014.yaml` | En `PlatformCharacterPhysics.UpdatePhysics`, `disp.x` se recorta a `±maxHSpeed * dt`, manteniendo desplazamiento neto constante de `160.0 px/s` tras `4` pasos (`0.067 s`). |
| **Aceleración en suelo** | `m_walkingAcc = 110.0 u/s²` | **`3520.0 px/s²`** | `platform_controller_25014.yaml` | Aplicada al pulsar izquierda/derecha en suelo (`IsGrounded`). |
| **Drag horizontal (suelo/aire)** | `m_walkingDrag = 10.0 s⁻¹` | `10.0 s⁻¹` | `platform_controller_25014.yaml` | Aplicado al final de cada paso como `vel.x *= Clamp01(1 - drag * dt)`. Al soltar dirección desde velocidad máxima en `60 Hz`, recorre `~13.19 px` y frena en `~0.42 s`. |
| **Aceleración en aire** | `m_airborneAcc = 150.0 u/s²` | **`4800.0 px/s²`** | `platform_controller_25014.yaml` | Sustituye a `m_walkingAcc` cuando `!IsGrounded`. |
| **Umbral de stick / entrada** | `AxisMovingThreshold = 0.4`, `UseAxisAsSpeedFactor = 0` | `|axis| > 0.4` → factor `1.0` | `platform_input_25013.yaml` | La marcha no es analógica gradual en velocidad: superado `0.4`, aplica `HorizontalSpeedScale = 1.0`. |
| **Velocidad inicial de salto** | `m_jumpingSpeed = 10.0 u/s` | **`320.0 px/s`** (hacia arriba) | `platform_controller_25014.yaml` | Asignada a `VSpeed` al iniciar el salto (con `m_isGrounded = false`). |
| **Aceleración de salto mantenido** | `m_jumpingAcc = 9.799991 u/s²` | **`313.6 px/s²`** (hacia arriba) | `platform_controller_25014.yaml` | Se suma mientras se mantiene pulsado el botón de salto, hasta `timeInputJumpHold = 0.25 s` (`PlatformCharacterInput.JumpButtonHold`), momento en que `BlockJump = true` corta el empuje extra aunque `m_jumpingTime = 1.0 s`. |
| **Coyote time (`GhostJump`)** | `m_ghostJumpDelay = 0.1 s` | `0.1 s` (`6` pasos a `60 Hz`) | `platform_controller_25014.yaml` | Permite saltar hasta `0.1 s` tras abandonar un borde sin haber saltado. |
| **Gravedad base y efectiva** | `m_gravity = (0, -9.8, 0)`, `GravityScale = 3.0` → **`g_eff = -29.4 u/s²`** | **`940.8 px/s²`** (hacia abajo) | `platform_controller_25014.yaml`, `gravity_scale_manager_26922.yaml`, `LevelManager` | En el prefab, `GravityScaleManager.gravityScaleEnabled = 0` y `m_gravityScale = 0`; al activar una sala, `LevelManager+<LoadAndActivateLevel>` fija `GravityScale = 3.0` (`Rigidbody2D.m_GravityScale` también es `3`). `m_terminalVel = 0` (sin tope en `UpdatePhysics`). |
| **Tiempo de descenso `OneWay`** | `m_platformDropTime = 0.01 s`, `timeToJumpOff = 0.25 s` | `0.01 s` / `0.25 s` | `platform_controller_25014.yaml`, `platform_input_25013.yaml` | `PlatformCharacterController` desactiva `OneWayCollisionDown` durante `0.01 s` tras bajar de una plataforma unidireccional (`Down + Jump` en `PlatformCharacterInput`). |
| **Deslizamiento (`Dash`)** | `DashMaxWalkingSpeed = 13.0 u/s`, `DashDrag = 2.0 s⁻¹`, `DashRideBase = 0.35 s`, `DashCooldownBase = 1.0 s` | **`416.0 px/s`**, `drag = 2.0 s⁻¹`, **`0.35 s`** (`21` pasos a `60 Hz`), CD `1.0 s` | `dash_28594.yaml`, `penitent_26374.yaml`, `Dash.cs` IL | `Dash.AddDashForce` aplica `m_walkingAcc` (`110 u/s²` = `3520 px/s²`) con tope `13 u/s` y `drag = 2.0` mientras esté en el suelo y sin `FRONT_BLOCKED`. Cancela de inmediato si `!IsGrounded` o choca con pared frontal. `Dash.OnAwake` copia los defaults de `PlatformCharacterController` en `DefaultMoveSetting` y los restaura en `OnCastEnd`. |

### 4.2 Ley discreta de `PlatformCharacterPhysics.UpdatePhysics` y traslado a `60 Hz`

La simulación original en `Assembly-CSharp-firstpass.dll` ejecuta cada paso `dt` así (verificado en IL de `PlatformCharacterPhysics.UpdatePhysics`):

1. `acc += gravity * gravityScale` (con `gravity = (0, -9.8)`, `gravityScale = 3.0` → `g_eff = -29.4 u/s² = -940.8 px/s²`).
2. Acotar `vel.x` a `[-maxHSpeed, +maxHSpeed]` (y `vel.y >= -terminalVel` solo si `terminalVel > 0`).
3. `disp = vel * dt + 0.5 * acc * dt * dt`, acotando `disp.x` a `[-maxHSpeed * dt, +maxHSpeed * dt]`.
4. `pos += disp`; `vel += acc * dt`; volver a acotar `vel.x` (y `vel.y`).
5. Aplicar rozamiento multiplicativo: `vel.x *= Clamp01(1.0 - drag.x * dt)`.
6. Reiniciar `acc = (0, 0, 0)`.

**Métricas verificadas al simular estas ecuaciones a `dt = 1/60 s` (`× 32 px/u`)**:
- **Salto corto** (`0` frames extra de `jumpingAcc`): ápice = **`54.40 px`** (`1.70 u`) en `0.333 s`, tiempo total en aire = `0.683 s`.
- **Salto mantenido** (`0.25 s` = `15` frames con `jumpingAcc = +313.6 px/s²`, aceleración neta `627.2 px/s²`): ápice = **`74.53 px`** (`2.33 u`) en `0.417 s`, tiempo total en aire = `0.833 s`.
- **Dash desde reposo** (`0.35 s` = `21` frames): recorre **`118.82 px`** (`3.71 u`) y alcanza `402.13 px/s` al finalizar (si parte corriendo a velocidad de crucero, alcanza el tope de `416.0 px/s`).

**Qué parámetros gobiernan la prueba real de M3 (`60` pasos/s)**:
- Para pasar del fixture sintético a la muestra real de `D17Z01S01`, los valores anteriores se trasladan directamente en píxeles de referencia por segundo:
  - `run_speed = 160.0 px/s`, `run_acc = 3520.0 px/s²`, `air_acc = 4800.0 px/s²`, `walk_drag = 10.0 s⁻¹`.
  - `jump_speed = 320.0 px/s`, `jump_hold_acc = 313.6 px/s²` (máximo `0.25 s` mientras se mantiene `A`), `gravity = 940.8 px/s²`.
  - `dash_speed = 416.0 px/s`, `dash_drag = 2.0 s⁻¹`, `dash_duration = 0.35 s`, `dash_cooldown = 1.0 s`, deteniendo el dash ante pared frontal o pérdida de suelo.
  - Caja física de pie `16.0 × 36.8 px` (o `16 × 32 px` en el fixture; la diferencia de `4.8 px` de altura no afecta los despejes de techo de la nave baja, aunque sí conviene usar `16 × 19.2 px` o `16 × 20 px` durante el dash si se prueba paso agachado).
  - En la nave baja de `D17Z01S01` (`y ∈ [896, 1280]`), un salto de `54..74 px` permite saltar sin dificultad sobre las rampas de pendiente `±0.5`; las plataformas altas en `y = 736` (repisa izquierda a `352 px` sobre el descanso `y = 1088` o `160 px` sobre la meseta `y = 896`) y `y = 512` (`OneWayDown` a `768 px` sobre el piso este `y = 1280`) corresponden en el juego completo a tramos posteriores / habilidades de escalada, por lo que en la prueba real el salto verifica despegue, arco variable y aterrizaje sobre suelo y rampa, mientras la plataforma `OneWay` a altura de salto (`56 px`) se verifica con `artifacts/m3-synthetic/room.cvco`.

---

## 5. Primer Clip Verificado (`Player_Run`)

Clip **`Player_Run`** extraído de `resources.assets` (`AnimationClip` PID `2265`) junto a sus `14` `Sprite`s (`m_RD.texture` común: `penitent_running_anim`, `Texture2D` PID `210`, `512 × 256` RGBA, SHA-256 `F1575B6464B57DA81599721BCFFEAA749C49E744D2B8B0D2A682D1C374B424E1`).

- **Manifiesto legible generado (fuera de Git)**: `local-assets/m3/clip_run/clip_manifest.json` (`10,407` bytes, SHA-256 `AF664AEA57BD7FF653720F221ABCD3041CB9A77BBB988EF537CC5EA87D4C079A`).
- **Propiedades del clip**:
  - `m_SampleRate = 100` Hz, `m_StopTime = 0.55999994 s` (**`0.56 s`** exactos), `m_LoopTime = 1` (bucle continuo).
  - **`14` frames únicos** a paso uniforme **`0.04 s`** (**`25.0 FPS`** efectivos; `raw_keyframes = 15` porque Unity duplica el último sprite PID `10324` en `t = 0.55` para cerrar el intervalo hasta `0.56 s`).
  - **`m_PixelsToUnits = 32.0`** uniforme en los `14` sprites.
  - **Recorte alfa**: en los `14` frames, `m_Rect` ya viene empaquetado sin borde transparente (`crop = [0, 0, orig_w, orig_h]`). En `m_Pivot`, los valores negativos pequeños de `m_Pivot.y` (p. ej. `-0.02985` en frame `0`) sitúan el pivote entre `0` y `5 px` **por debajo** del borde inferior del rectángulo cuando ambos pies se despegan del suelo, manteniendo nivelado el plano de los pies sin saltos verticales del torso.
- **Eventos (`m_Events`)**:
  - `t = 0.04 s` (`frame 1`): `PlayFootStep`
  - `t = 0.20 s` (`frame 5`): `GetStepDust` (además `StepDustRoot` anima su posición local de `(0, 0, 0)` en `t = 0` a `(-0.4, 0, 0)` en `t = 0.20`)
  - `t = 0.32 s` (`frame 8`): `PlayFootStep`
  - `t = 0.48 s` (`frame 12`): `GetStepDust`

### 5.1 Secuencia completa, duraciones, recortes y pivotes (`Player_Run`)

| # | PID | Sprite (`m_Name`) | `t` (s) | Dur. (s) | `orig_w × orig_h` | `crop` (`x,y,w,h`) | `pivot_unity` (`u, v`) | `pivot_top_left` (`px`) | `draw_offset` (`crop - piv`) |
| ---: | ---: | --- | ---: | ---: | :---: | --- | --- | --- | --- |
| `0` | `2574` | `penitent_running_anim_0` | `0.00` | `0.04` | `71 × 67` | `(0, 0, 71, 67)` | `(0.674592, -0.029851)` | `(47.896004, 69.0)` | `(-47.896004, -69.0)` |
| `1` | `3332` | `penitent_running_anim_1` | `0.04` | `0.04` | `71 × 67` | `(0, 0, 71, 67)` | `(0.674592, 0.0)` | `(47.896004, 67.0)` | `(-47.896004, -67.0)` |
| `2` | `4049` | `penitent_running_anim_2` | `0.08` | `0.04` | `76 × 67` | `(0, 0, 76, 67)` | `(0.656526, 0.0)` | `(49.896006, 67.0)` | `(-49.896006, -67.0)` |
| `3` | `4757` | `penitent_running_anim_3` | `0.12` | `0.04` | `76 × 67` | `(0, 0, 76, 67)` | `(0.669684, 0.014925)` | `(50.896001, 66.0)` | `(-50.896001, -66.0)` |
| `4` | `5439` | `penitent_running_anim_4` | `0.16` | `0.04` | `73 × 68` | `(0, 0, 73, 68)` | `(0.697206, 0.014706)` | `(50.896004, 67.0)` | `(-50.896004, -67.0)` |
| `5` | `6093` | `penitent_running_anim_5` | `0.20` | `0.04` | `70 × 69` | `(0, 0, 70, 69)` | `(0.698514, 0.014493)` | `(48.896004, 68.0)` | `(-48.896004, -68.0)` |
| `6` | `6728` | `penitent_running_anim_6` | `0.24` | `0.04` | `69 × 65` | `(0, 0, 69, 65)` | `(0.679652, -0.061538)` | `(46.896002, 69.0)` | `(-46.896002, -69.0)` |
| `7` | `7347` | `penitent_running_anim_7` | `0.28` | `0.04` | `68 × 65` | `(0, 0, 68, 65)` | `(0.674941, -0.046154)` | `(45.896004, 68.0)` | `(-45.896004, -68.0)` |
| `8` | `7937` | `penitent_running_anim_8` | `0.32` | `0.04` | `66 × 67` | `(0, 0, 66, 67)` | `(0.680242, 0.0)` | `(44.896005, 67.0)` | `(-44.896005, -67.0)` |
| `9` | `8497` | `penitent_running_anim_9` | `0.36` | `0.04` | `67 × 66` | `(0, 0, 67, 66)` | `(0.685015, 0.0)` | `(45.896002, 66.0)` | `(-45.896002, -66.0)` |
| `10` | `9015` | `penitent_running_anim_10` | `0.40` | `0.04` | `68 × 66` | `(0, 0, 68, 66)` | `(0.689647, 0.0)` | `(46.896006, 66.0)` | `(-46.896006, -66.0)` |
| `11` | `9488` | `penitent_running_anim_11` | `0.44` | `0.04` | `72 × 69` | `(0, 0, 72, 69)` | `(0.679111, 0.0)` | `(48.896006, 69.0)` | `(-48.896006, -69.0)` |
| `12` | `9929` | `penitent_running_anim_12` | `0.48` | `0.04` | `78 × 70` | `(0, 0, 78, 70)` | `(0.652513, 0.0)` | `(50.896002, 70.0)` | `(-50.896002, -70.0)` |
| `13` | `10324` | `penitent_running_anim_13` | `0.52` | `0.04` | `76 × 65` | `(0, 0, 76, 65)` | `(0.656526, -0.076923)` | `(49.896006, 70.0)` | `(-49.896006, -70.0)` |

### 5.2 Propuesta de representación de consola para acordar con Codex (`CVAN` v1 + `.t3x`)

El [formato CVAN v1 que quedó implementado](../engine/M3.md#clip-de-carrera) guarda duraciones en microsegundos enteros e incluye un campo reservado por cuadro. La propuesta inicial se conserva a continuación como antecedente.

Para pasar del sprite estático M1 (`sprite.cvsm` + `sprite.t3x`) al primer clip animado (`Player_Run`) y después al resto de estados (`Idle`, `Jump`, `Fall`, `Dash`), se propone un par mínimo independiente de la sala:

- **Textura de atlas**: `player.t3x` generado con `tex3ds --atlas -f rgba8 -z none`, empaquetando cada frame recortado de forma independiente (evitando el borde extrudido `1 px` de Unity entre subrectángulos). Los `14` frames de `Player_Run` (~`70×67` cada uno) caben cómodamente en una sola página `512 × 512` RGBA8 (`1.0 MiB`, vs `18.0 MiB` de la sala).
- **Descriptor binario propuesto (`player.cvan` v1, little-endian, `f32`)**:
  - **Cabecera (`16` bytes)**: `char magic[4] = "CVAN"`, `u16 version = 1`, `u16 flags = 0`, `u16 clip_count`, `u16 frame_count`, `u16 page_count`, `u16 reserved = 0`.
  - **Tabla de clips (`8` bytes/clip)**: `u16 clip_id` (`0=Idle, 1=Run, 2=Jump, 3=Fall, 4=Dash`), `u16 flags` (`bit0 = loop`), `u16 first_frame`, `u16 frame_count`.
  - **Tabla de frames (`28` bytes/frame)**: `u16 page`, `u16 subtexture`, `u16 crop_w`, `u16 crop_h`, `f32 offset_x`, `f32 offset_y` (`draw_offset` = `crop_origin - pivot` cuando mira a la derecha; al voltear a la izquierda `flipX`, `offset_x_left = -(offset_x + crop_w)`), `f32 duration_s`, `f32 ppu` (o `u32 reserved` si `ppu = 32` va en cabecera).
- En la prueba inicial de animación con `Player_Run`, `clip_count = 1` (`clip_id = 1`, `loop = 1`, `frame_count = 14`), manteniendo el pivote exacto en los pies `(x_feet, y_feet)` y aplicando el escalado `5/8` de viewport de M1/M2. Queda pendiente de acuerdo con `engine` antes de generar el binario definitivo.

*(Referencia secundaria extraída en `local-assets/m3/raw/` para los siguientes estados tras validar `Player_Run`: `Player_Idle` PID `2223` `1.17 s` en bucle, `Player_Jump` PID `2226` `0.64 s`, `Player_Fall` PID `2224` `0.18 s` en bucle, `penitent_dodge_anim` PID `2204` `0.78 s`.)*

---

## 6. Manifiestos Sintéticos de Animación para Pruebas (`CVAN` v1)

Generados con arte propio determinista mediante `converters.cvstodia_conv.m3_clips` (`python -m converters.cvstodia_conv.cli m3-synthetic-clips ..\artifacts\m3-synthetic-clips --pose ...`), siguiendo el mismo esquema de `clip_manifest.json` de `Player_Run` y compatibles directamente con `scripts/build/pack-m3-run.py` y `engine/cvan.c` (`32.0` PPU).

### 6.1 Entrega temprana: Reposo (`idle`, `clip_id = 0`)

- **Manifiesto**: `artifacts/m3-synthetic-clips/idle/clip_manifest.json` (`2,488` bytes, SHA-256 `2DAE693734244C85F13D368A33B47EC5B33570889875CCE18A93D00A9449E74D`)
- **Hoja RGBA**: `artifacts/m3-synthetic-clips/idle/sheet.png` (`256 × 64` px, `506` bytes, SHA-256 `09378D3CADE5461F257D0089A292D4BBB7D5C12DB045674B06858E9CE6DF99B0`)
- **Bucle y duración**: `loop = true`, `4` cuadros × `0.18 s` = **`0.72 s`** (`720,000 µs`).

| # | Nombre | `t` (s) | Dur. (s) | `unity_rect` (`x,y,w,h`) | `orig` (`w×h`) | `crop` (`x,y,w,h`) | `pivot_unity` (`u, v`) | `pivot_top_left` (`px`) | `draw_offset` (`px`) |
| ---: | --- | ---: | ---: | --- | :---: | --- | --- | --- | --- |
| `0` | `synthetic_idle_0` | `0.00` | `0.18` | `(2, 14, 40, 48)` | `40 × 48` | `(8, 6, 23, 36)` | `(0.4875, 0.125)` | `(19.5, 42.0)` | `(-11.5, -36.0)` |
| `1` | `synthetic_idle_1` | `0.18` | `0.18` | `(46, 14, 40, 48)` | `40 × 48` | `(8, 6, 23, 36)` | `(0.4875, 0.125)` | `(19.5, 42.0)` | `(-11.5, -36.0)` |
| `2` | `synthetic_idle_2` | `0.36` | `0.18` | `(90, 14, 40, 48)` | `40 × 48` | `(8, 6, 23, 36)` | `(0.4875, 0.125)` | `(19.5, 42.0)` | `(-11.5, -36.0)` |
| `3` | `synthetic_idle_3` | `0.54` | `0.18` | `(134, 14, 40, 48)` | `40 × 48` | `(8, 6, 23, 36)` | `(0.4875, 0.125)` | `(19.5, 42.0)` | `(-11.5, -36.0)` |

Ejemplo mínimo de cabecera y cuadro `0` en `artifacts/m3-synthetic-clips/idle/clip_manifest.json`:

```json
{
  "clip_id": 0,
  "pose": "idle",
  "clip_name": "Synthetic_Idle",
  "loop": true,
  "sample_rate_hz": 100.0,
  "duration_s": 0.72,
  "frame_count": 4,
  "source_sheet": {
    "path": "sheet.png",
    "size": [256, 64],
    "sha256": "09378D3CADE5461F257D0089A292D4BBB7D5C12DB045674B06858E9CE6DF99B0"
  },
  "frames": [
    {
      "index": 0,
      "name": "synthetic_idle_0",
      "time_s": 0.0,
      "duration_s": 0.18,
      "ppu": 32.0,
      "unity_rect": [2.0, 14.0, 40.0, 48.0],
      "orig_size": [40, 48],
      "crop": [8, 6, 23, 36],
      "pivot_unity_norm": [0.4875, 0.125],
      "pivot_top_left_px": [19.5, 42.0],
      "draw_offset_px": [-11.5, -36.0]
    }
  ]
}
```

*`jump`, `fall`, `dash`, auditoría de transiciones en PC y comparación de los 4 casos de movimiento en curso (siguiente commit).*

