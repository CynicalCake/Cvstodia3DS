# M6 · Manifiesto Compartido y Paquete Reproducible de Dos Salas

> **Estado**: **Entregado y verificado** (primera entrega: `artifacts/m6/research/m6-fixture.json` con `11` casos simulados a `60 Hz` y cotejo contra `CVCO`; segunda entrega: paquete reproducible `artifacts/m6/research/data/` con `room-a/`, `room-b/`, atlas compartido de `47` cuadros en `15` poses, determinismo byte a byte entre dos ejecuciones con `tex3ds` v2.3.0, validación estructural completa y lectura en C con `test-m4`).
>
> **Fecha**: 2026-12-13
>
> **Base compartida**: [Contrato M6](../M6.md) · [Encargo de Antigravity](../../prompts/ANTIGRAVITY.md) · [Empaquetador de M5](M5_ART_PACKAGE.md).
>
> **Nota de almacenamiento**: Todos los JSON generados, hojas PNG de trabajo, capturas de revisión (`artifacts/m6/research/preview/`) y binarios empaquetados (`artifacts/m6/research/data/`) permanecen fuera de Git bajo `artifacts/m6/research/`. En la rama `research` quedan únicamente los módulos Python, pruebas unitarias y este informe.

---

## 1. Primera Entrega · Manifiesto Compartido (`m6-fixture.json`)

- **Ruta**: `artifacts/m6/research/m6-fixture.json`
- **Tamaño**: **`22 761` bytes**
- **SHA-256**: `9A78EA26E6FBC10D610084BB202E8C53E7496F9613B6760ACECBAEC7D5E57D0A`
- **Commit local en `research`**: `54ac3b8`
- **Sistema de coordenadas**: `reference_px` a `32.0` PPU, `+X` derecha, `+Y` abajo, simulación fija a `60 Hz` (`16.666667 ms/paso`), solapamiento de cajas por interior abierto estricto (`strict_open_interior`).

### 1.1 Parámetros del Relicario Centinela (`m6_reliquary_sentinel`) y Jugador

| Parámetro | Valor | Notas / contrato |
|---|---|---|
| Jugador · inicio y vida | `(64, 192)`, `facing = +1`, `5 PV` | Caja receptora `[-8, -32, 8, 0]` (`[-8, -15, 8, 0]` reducida), `18` pasos de invulnerabilidad |
| Jugador · ataque terrestre **Y** | `[8, -30, 44, -6]`, `1 PV`, max `1` impacto | Fases `startup = 4`, `active = 6`, `recovery = 10` (`20` pasos totales) |
| Centinela · inicio y vida | `(192, 192)` en `room-a`, `facing = -1`, `3 PV` | Estado inicial `patrol`; `solid_collision = false`, `contact_damage = 0` |
| Centinela · tramo y piso | `X = 160.0…240.0` sobre `Y = 192.0` | Caja receptora `[-12, -40, 12, 0]`; libre respecto a plataforma (`x1 = 176`) y rampa (`x0 = 272`) |
| Centinela · velocidades | Patrulla `0.75 px/paso`, persecución `1.25 px/paso` | Clamped en `[160, 240]`; en empate en `X` conserva su `facing` actual |
| Centinela · rangos absolutos | Detección `|dx| <= 88, |dy| <= 24`; aviso `|dx| <= 32, |dy| <= 24` | Evalúa solo cuando no está en fase de ataque |
| Centinela · ataque | `windup = 24`, `active = 8`, `recovery = 16` (`48` pasos) | Caja activa `[0, -32, 48, -4]`, `1 PV`, max `1` impacto por activación; fija `facing` y se detiene al entrar en `windup` hasta acabar `recovery` |
| Golpes durante fases | No letal conserva fase; `0 PV` cancela ataque | Al llegar a `0 PV` pasa a `defeated` en su posición final y abre la puerta de `room-a` |

### 1.2 Puertas, Puntos de Entrada y Cotejo `CVCO`

| Sala | `CVCO` (`size` / `SHA-256`) | Zona de puerta (**↑** nueva + en suelo ±`2 px`) | Condición | Destino y llegada |
|---|---|---|---|---|
| `room-a` (*Claustro de Ceniza y Latón*) | `140` B · `E455DF217CEF33B162186118B7A81F379C8D5951300C4012113A4E6D5F7FE60C` | `X = 368…392`, `Y = 160` (descansillo `336…400`) | `sentinel_defeated` (si viva: HUD `Puerta cerrada`) | `room-b` en `(72, 192)`, `facing = +1` |
| `room-b` (*Vestíbulo de Caliza y Verdigrís*) | `80` B · `615BB2CFDB846AF5397320265E9EFAC48328CC7A96EAFE38F70DD47C7B9D8630` | `X = 32…56`, `Y = 192` (suelo `0…320`) | `always_open` | `room-a` en `(352, 160)`, `facing = -1` |

Cotejo verificado por `validate_m6_fixture_manifest`:
- La zona de puerta de `room-a` (`368…392` a `Y = 160`) y la entrada de regreso `(352, 160)` quedan íntegramente sobre `solid_landing` (`336…400, Y = 160`), sin solapar muros y manteniendo la llegada (`[344, 360]`) fuera de la zona de puerta (`[368, 392]`).
- La zona de puerta de `room-b` (`32…56` a `Y = 192`) y la entrada desde A `(72, 192)` quedan sobre `solid_floor` (`0…320, Y = 192`), con llegada (`[64, 80]`) fuera de la zona de puerta (`[32, 56]`).
- **SELECT** reinicia desde cualquiera de las dos salas (incluido `player_hp == 0`) a `room-a`, `(64, 192)`, `facing = +1`, `5/5` y `3/3` PV, centinela en `(192, 192)` `patrol` `facing = -1` y puerta A cerrada. **START** vuelve a Homebrew Launcher.

### 1.3 Casos Esperados Verificados (`11/11`)

| # | ID del caso | Resultado verificado (`60 Hz`) |
|---:|---|---|
| 1 | `patrol_from_spawn_turns_at_bounds` | Jugador quieto en `(64, 192)`: centinela patrulla a la izquierda, invierte en `160.0` (paso `42`) y en `240.0` (paso `149`) sin detectar |
| 2 | `chase_clamps_to_bounds_and_tie_facing` | Jugador en `(120, 192)`: persigue y se detiene en `160.0` (paso `25`); empate en `X = 160.0` (paso `30`) conserva `facing = -1` al entrar en `windup` |
| 3 | `windup_and_single_hit_from_left` | Desde `(168, 192)`: `windup` en `0..23`, `active` en `24..31` con daño único en paso `24` (`5 -> 4` PV), `recovery` en `32..47` |
| 4 | `windup_and_single_hit_from_right` | Simetría por derecha en `(216, 192)`: fija `facing = +1` y causa `1` impacto único en paso `24` (`5 -> 4` PV) |
| 5 | `whiff_on_retreat_during_windup` | Retirada a `(120, 192)` en paso `12`: completa `active`/`recovery` sin daño y reevalúa a `chase` en paso `48` |
| 6 | `whiff_on_cross_behind_during_windup` | Cruce de lado a `(216, 192)` en paso `12`: conserva `facing = -1` hasta el fin de `recovery` (paso `47`, `0` impactos), gira a `+1` e inicia nuevo `windup` en paso `48` |
| 7 | `nonlethal_hit_keeps_phase_and_defeat_opens_door` | Golpes no letales en `windup` (paso `4`) y `active` (paso `24`) conservan fase; el 3.º golpe (paso `44`) derrota al centinela, cancela `recovery` y abre la puerta A |
| 8 | `door_locked_while_sentinel_alive` | Pulsación **↑** en `(380, 160)` con centinela vivo mantiene al jugador en `room-a` y muestra `"Puerta cerrada"` |
| 9 | `round_trip_preserves_reduced_hp_and_defeat` | Tras perder `1` PV (`4/5`) y derrotar al centinela en `185.75`, cruza `room-a -> room-b` a `(72, 192)` (`facing = +1`, `4/5` PV) y regresa `room-b -> room-a` a `(352, 160)` (`facing = -1`, `4/5` PV, temporizador de ataque limpio y centinela `defeated` en `185.75`) |
| 10 | `reset_select_from_room_b_restores_initial_state` | **SELECT** desde `room-b` restaura `room-a`, `(64, 192)`, `5/5`, `3/3`, `patrol` y puerta cerrada |
| 11 | `reset_select_from_player_defeat_in_room_a` | Con `player_hp == 0` en `room-a`, **SELECT** restaura el estado inicial completo |

---

## 2. Datos de las Dos Salas y Auditoría del Atlas de 47 Cuadros

### 2.1 Sala A · *Claustro de Ceniza y Latón* (`room-a/`)

- **Procedencia**: Arte pixel original del proyecto (`converters/cvstodia_conv/m6_two_room.py` sobre la base de `m5_artpack.py`).
- **Geometría**: Idéntica a M5 (`6` formas: suelo `0..448, y=192`, muros `-16..0` y `448..464`, plataforma atravesable `96..176, y=136`, rampa `272,192 -> 336,160` y descansillo `336..400, y=160`).
- **Señalización añadida**:
  - Arco de piedra y latón sobre el descansillo alineado exactamente a la zona de puerta `X = 368…392, Y = 160` (con umbral luminoso dorado, resplandor interior turquesa hacia el vestíbulo y emblema de flecha **↑** encima del arco). Se repintó el paño mural tras el arco para retirar el ventanal solapado en esa esquina.
  - Sutiles tachuelas de latón en el suelo en `X = 160` y `X = 240` marcando los extremos del tramo de patrulla/persecución.

### 2.2 Sala B · *Vestíbulo de Caliza y Verdigrís* (`room-b/`)

- **Procedencia**: Arte pixel original del proyecto (`_render_room_b_vestibule_image`, `640×360` en `4` piezas externas `320×180`, origen en `(-160, -24)`).
- **Distinción visual**: Paleta fría de pizarra, caliza pálida y cobre oxidado verdigrís (claramente diferenciable de la paleta cálida borgoña/latón del claustro), con bóvedas acanaladas, dos nichos claristorio turquesa, tres faroles de cobre oxidado y un pequeño altar relicario en el extremo este (`X = 244…296`).
- **Geometría y puerta**: Suelo llano en `X = 0…320, Y = 192` (`solid_floor`), muros extremos (`-16…0` y `320…336`), `spawn = (72.0, 192.0)` y puerta de regreso alineada exactamente a `X = 32…56, Y = 192` con portal de resplandor ámbar cálido (hacia el claustro), umbral verdigrís y emblema **↑**.

### 2.3 Revisión del Atlas de 47 Cuadros y Ajuste en `target_windup`

- **Revisión realizada** (`artifacts/m6/research/preview/sentinel_facing_review.png`): Se inspeccionaron `target_idle`, `target_windup[0..5]`, `target_active[0..2]` y `target_down` en ambas orientaciones (`facing = +1` y `facing = -1`) anclados a `feet = (32.0, 50.0)`.
- **Hallazgo al alternar patrulla/persecución y ataque**: En el paquete completo de M5 (`artifacts/m5-art/complete-src/clips/target_windup/clip_manifest.json`), los cuadros `0` y `1` tenían `crop = [20, 10, 60, 40]` y `[20, 10, 56, 40]` con `draw_offset_px = [-12.0, -40.0]`: la maza comenzaba a `py - 38` sin sobresalir de la cresta `py - 40` de `target_idle`, de modo que al pasar de marcha (`target_idle`) a aviso (`target_windup`), la silueta superior permanecía igual durante los primeros `8` pasos (~`133 ms`).
- **Ajuste mínimo aplicado (solo dentro de `target_windup`, manteniendo las `15` poses, `47` cuadros, celda `88×56`, pivote `(32.0, 50.0)`, `loop = false` y duración exacta `400 000 us` / `24` pasos)**:
  - Elevación inmediata de la maza desde el cuadro `0` (`lifts = (4, 5, 6, 8, 9, 10)` -> `crop_y = 7..2`, `crop_h = 43..48`, `draw_offset_y = -43.0..-48.0`), con borde oscuro de silueta de `1 px` alrededor del incensario.
  - Marcadores de peligro en el suelo (`[px + 4, px + 48]`, `py - 4..py`) alternando ámbar carmesí `(238, 92, 42)` y oro brillante `(255, 232, 128)` para asegurar lectura simétrica mirando a izquierda y derecha.
- **Origen de los clips**: Los `14` clips restantes (`idle`, `run`, `jump`, `fall`, `dash`, `windup`, `active`, `recovery`, `down`, `target_idle`, `target_active`, `target_recovery`, `target_hit`, `target_down`) se reutilizan sin cambios desde `artifacts/m5-art/complete-src/pack_manifest.json`.

---

## 3. Conversión Reproducible, Archivos y Métricas

### 3.1 Comandos Reproducibles (desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace`)

```powershell
# 1) Primera entrega: generar y validar m6-fixture.json
python -m converters.cvstodia_conv.cli m6-fixture-manifest `
  ..\artifacts\m6\research `
  --room-a-cvco ..\artifacts\m5-art\sd\3ds\cvstodia-m5\room.cvco

python -m converters.cvstodia_conv.cli m6-validate-manifest `
  ..\artifacts\m6\research\m6-fixture.json `
  --room-a-cvco ..\artifacts\m5-art\sd\3ds\cvstodia-m5\room.cvco

# 2) Fuentes de dos salas + revisión visual (PNGs fuera de Git)
python -m converters.cvstodia_conv.cli m6-generate-art `
  ..\artifacts\m6\research\src `
  --m5-source ..\artifacts\m5-art\complete-src\pack_manifest.json `
  --preview-dir ..\artifacts\m6\research\preview

# 3) Conversión reproducible con tex3ds (WSL Ubuntu) -> data/
python -m converters.cvstodia_conv.cli m6-pack-data `
  ..\artifacts\m6\research\src `
  ..\artifacts\m6\research\data `
  --wsl-distro Ubuntu

# 4) Validar referencias CVAN/CVLY/CVCO, cabeceras T3X y manifiesto M6
python -m converters.cvstodia_conv.cli m6-validate-data `
  ..\artifacts\m6\research\data `
  ..\artifacts\m6\research\m6-fixture.json

# 5) Pruebas unitarias y verificación en lector C host (WSL Ubuntu)
python -m pytest -v tests/converters/
wsl.exe -d Ubuntu -- /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/engine/m4/test-m4 `
  /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/m6/research/data/room-a/room.cvco `
  /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/m6/research/data/room-a/room.cvly `
  /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/m6/research/data/player.cvan
```

### 3.2 Árbol de Entrega (`artifacts/m6/research/data/`) y Determinismo

Dos ejecuciones independientes con `tex3ds` v2.3.0 (`artifacts/m6/research/run1/data` y `artifacts/m6/research/run2/data`) produjeron **exactamente los mismos tamaños y SHA-256 en los 8 archivos**:

| Archivo relativo en `data/` | Origen / conversor | Tamaño (bytes) | SHA-256 (`run1 == run2 == data/`) |
|---|---|---:|---|
| `player.cvan` | `m5-pack-sd` (`15` clips, `47` cuadros) | `1 452` | `3AE178A9E24E7086D86293AC83DE2C9F34A73CA8ABA741F1028FB0635083FF6C` |
| `player.t3x` | `m5-pack-sd` + `tex3ds` (`256×256` RGBA8, `47` subtexturas) | `262 717` | `FEC24B5BF925B498D41520411814C5E6CD7623CCAF4F182FC48CC0861CA513F1` |
| `room-a/room.cvco` | `m5-pack-sd` (`6` formas, spawn `[64, 192]`) | `140` | `E455DF217CEF33B162186118B7A81F379C8D5951300C4012113A4E6D5F7FE60C` |
| `room-a/room.cvly` | `m5-pack-sd` (`1` capa, `4` piezas, `1` página) | `104` | `0150930C249B3BC594B9B2F7E604781F20F0B68182E0F5DEE01EB42F307CFC29` |
| `room-a/page-0.t3x` | `m5-pack-sd` + `tex3ds` (`512×1024` RGBA8, `4` subtexturas) | `2 097 209` | `91E12DC6FB4810ECD9B74767D28F24575746331C57DBBF6E2668B4F3F5DC325C` |
| `room-b/room.cvco` | `m3-collision` (`3` formas, spawn `[72, 192]`) | `80` | `615BB2CFDB846AF5397320265E9EFAC48328CC7A96EAFE38F70DD47C7B9D8630` |
| `room-b/room.cvly` | `m2-room` (`1` capa, `4` piezas, `1` página) | `104` | `893CB9F6E848C4A03DE3831058354112CA4079828A596A2BAFF622692FEAB9D6` |
| `room-b/page-0.t3x` | `m2-room` + `tex3ds` (`512×1024` RGBA8, `4` subtexturas) | `2 097 209` | `07CCCB0BAC64EC7E29AFA8B8DE748582CB2DFCE9A09D8C97A25BF1FB9DEE5498` |

### 3.3 Páginas y Bytes de Textura GPU por Sala

| Concepto | Páginas | Dimensiones (RGBA8) | Textura GPU (bytes) |
|---|---:|---|---:|
| Atlas compartido de actores (`player.t3x`) | `1` (`47` subtexturas) | `256 × 256` | `262 144` |
| Sala A (`room-a/page-0.t3x`) | `1` (`4` subtexturas) | `512 × 1024` | `2 097 152` |
| Sala B (`room-b/page-0.t3x`) | `1` (`4` subtexturas) | `512 × 1024` | `2 097 152` |
| Estacionario en `room-a` (`player.t3x` + `room-a`) | `2` | — | **`2 359 296`** |
| Estacionario en `room-b` (`player.t3x` + `room-b`) | `2` | — | **`2 359 296`** |
| Pico teórico durante transición (`player` + `room-a` + `room-b`) | `3` | — | **`4 456 448`** (`4.25 MiB`) |

---

## 4. Resultados de Verificación y Notas para Codex / Coordinación

1. **`python -m pytest -v tests/converters/`**: **`45 passed in 5.92s`** (`0` fallos, `0` omitidas; incluye `4` pruebas de `test_m6_fixture.py` y `4` de `test_m6_two_room.py`).
2. **`m6-validate-data`**: Validó los `8` archivos de `artifacts/m6/research/data/`, cabeceras T3X, los `15` clips / `47` cuadros de `player.cvan`, los índices de página/subtextura de ambos `room.cvly`, la geometría de ambos `room.cvco` y los `11` casos de `m6-fixture.json`.
3. **Lector C host (`artifacts/engine/m4/test-m4` en WSL Ubuntu)**: Imprimió `M4 OK: fases, alcance, impacto unico, aviso, vida y reinicio` usando `room-a/room.cvco`, `room-a/room.cvly` y `player.cvan` del paquete M6.
4. **Duda / observación para integración final**:
   - En el contrato M6, la fase `hit_reaction` (`6` pasos, `CVAN_TARGET_HIT`) de M4 ya no interrumpe el ataque del centinela («Un golpe no letal conserva la fase del Relicario»), pero `player.cvan` conserva igualmente las `15` poses obligatorias de M5 (`0..14`) para compatibilidad binaria estricta con `engine/cvan.h`.
   - Para armar el ZIP final `artifacts/m6/cvstodia-m6-sd.zip` (`3ds/cvstodia-m6/`), basta copiar `boot.3dsx` de Codex junto al contenido de `artifacts/m6/research/data/`.
