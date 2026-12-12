# Datos de Geometría, Movimiento y Animación M3 (`D17Z01S01`)

> **Estado**: Entrega temprana de geometría `CVCO` v1 (sintético + muestra real de `D17Z01S01_LAYOUT`). Parámetros de movimiento en PC y primer clip de animación en curso (siguiente commit).  
> **Fecha**: 2026-12-12  
> **Fuente**: Lectura directa en solo lectura de `E:\SteamLibrary\steamapps\common\Blasphemous\Blasphemous_Data\data.unity3d` (`globalgamemanagers`, `level125` = `D17Z01S01_LAYOUT`, `level126` = `D17Z01S01_LOGIC`, `level127` = `D17Z01S01_MAIN`) y metadatos `.NET` de `Assembly-CSharp.dll` / `Assembly-CSharp-firstpass.dll` (Steam AppID `774361`, BuildID `20206233`).  
> **Nota de propiedad intelectual**: Los binarios reales (`local-assets/m3/sample/room.cvco`), volcados y scripts de extracción permanecen **exclusivamente en `local-assets/m3/`**, fuera de Git. El fixture sintético compartido reside en `artifacts/m3-synthetic/`.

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

**Alineación verificada frente a `local-assets/m2/full/` (`room.cvly`)**:
- Meseta de aparición (`y = 896.0`): el sprite de piso `Floor/brotherhood-spritesheet_2` en `x=547, y=901` (`66×28`, centro `580, 915`? no: top-left `(547, 901)` es visual de borde bajo `896`? Verificado: `x=547, y=901` con `rect=[146, 986, 66, 28]` sitúa la superficie pisable en `y=896`).
- Piso este (`y = 1280.0`): los tramos `Floor/brotherhood-spritesheet_0 (1..5)` (`64×36`) tienen esquina superior izquierda en `y = 1289.0` (superficie de piedra en `1280` tras el bisel del sprite).
- Repisa izquierda (`y = 736.0`) y plataforma derecha (`y = 512.0`): los sprites `Floor/brotherhood-spritesheet_0 (7)` / `_1` (`y = 743.0`) y `Floor/brotherhood-spritesheet_41` (`y = 518.0`) coinciden exactamente con el borde superior de las cajas de `_LAYOUT`.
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

## 4. Parámetros de Movimiento en PC

*En curso (siguiente commit: extracción de valores serializados de `PlatformCharacterController`, `SmartPlatformCollider`, `GravityScaleManager`, `Dash` y lógica de `Assembly-CSharp` / `Assembly-CSharp-firstpass`).*

---

## 5. Primer Clip Verificado (`Player_Run`)

*En curso (siguiente commit: extracción y verificación de secuencia, duraciones, recortes alfa, pivotes y manifiesto en `local-assets/m3/clip_run/`).*
