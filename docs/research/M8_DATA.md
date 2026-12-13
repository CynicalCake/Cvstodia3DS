# M8 · Zona de 3 Salas, Dos Atlas Originales, Registro PC y Grafo Privado

> **Estado**: **Entregables M8 completos** (fixture plano en `artifacts/m8/research/fixture/`, zona jugable de 3 salas + 2 atlas originales + paquete reproducible `artifacts/m8/research/data/`, registro de evidencias PC `artifacts/m8/research/pc_reference_register.json` y grafo privado Graphify verificado en `artifacts/graphify/`).
>
> **Fecha**: 2026-12-13
>
> **Base compartida**: [Contrato M8](../../project/docs/M8.md) · [Encargo de Antigravity](../../project/prompts/ANTIGRAVITY.md) · [Orquestación](../../project/docs/ORCHESTRATION.md) · [Auditoria Local M7](M7_LOCAL_DATA.md) · [Metadatos M3](M3_MOVEMENT_DATA.md).
>
> **Nota de almacenamiento**: Todo binario empaquetado (`.cvco`, `.cvly`, `.cvan`, `.t3x`, `zone.txt` empaquetado), fuentes PNG/manifest de M8, previsualizaciones PNG, registros y grafo privado permanecen fuera de Git bajo `artifacts/m8/research/` y `artifacts/graphify/`.

---

## 1. Fixture Plano del Primer Cruce (`artifacts/m8/research/fixture/`)

Generado y validado en el primer commit de M8 (`f81a24f`) con `converters/cvstodia_conv/m8_zone.py` (`m8-generate-fixture` + `m8-validate-zone --strict-atlases`) para desbloquear de inmediato el cargador `zone.txt` (`CVZONE 1`) y la transición de salas en el motor:

- **Topología**: `start = atrio` -> `galeria` (puerta `free` ida/vuelta + enemigo `vigia` que suelta `llave_1` `after_clear`) -> `refugio` (puerta `key`, retorno `free`, `finish = refugio`), más `vial_1` (`tonic`, `always`) en `atrio`.
- **Conteo y presupuesto GPU**: `14` archivos en total; `zone.txt` (`486` B, SHA-256 `459A28FF252DC7D51CB3623A7F0C57DF7569982EF05E41278AFCE8294BC6A2EF`), `shared_actor_gpu_bytes = 98 304`, `steady_max_gpu_bytes = 622 592`, `peak_transition_gpu_bytes = 1 146 880`.
- **Validación**: `valid = true`, `round_trip_confirmed = true`, todas las puertas conectan con entradas válidas y apoyadas en superficie sólida, sin errores de alcance ni formato.

---

## 2. Zona Jugable Original de Tres Salas (`artifacts/m8/research/data/`)

La entrega principal de M8 usa el conversor dedicado `converters/cvstodia_conv/m8_assets.py` (`m8-generate-art`, `m8-pack-zone`) empaquetando con `tex3ds` v2.3.0 (WSL `Ubuntu`, RGBA8, `mip_levels = 0`):

### 2.1 `zone.txt` (`CVZONE 1`) Exacto

```text
CVZONE 1
start atrio
room atrio
room galeria
room refugio
entry atrio este 336 168 -1
entry galeria oeste 96 192 1
entry galeria este 352 192 -1
entry refugio oeste 96 192 1
door atrio 364 388 168 galeria oeste free
door galeria 36 60 192 atrio este free
door galeria 384 408 192 refugio oeste key
door refugio 36 60 192 galeria este free
enemy galeria vigia 224 192 -1
item atrio vial_1 tonic 120 192 always
item galeria llave_1 key 272 192 after_clear
finish refugio
```

### 2.2 Geometría y Contraste Visual por Sala (lienzo original `640×360` px -> `page-0.t3x` `512×1024`)

| Sala (`id`) | Título y paleta | `origin` / `ref_camera` | Formas `room.cvco` y soporte clave | Entradas / Puertas / Entidades |
|---|---|---|---|---|
| `atrio` | **Atrio de las Cenizas** (noche índigo, arenisca gris cálida, arcos con velas) | `(-112, -24)` / `(208, 156)` | `6` formas (`spawn = (64, 192)`): suelo `[0..416, 192..224]`, muros laterales, plataforma unidireccional `[152..240, 144]`, rampa este `(272, 192)->(320, 168)` y rellano `[320..416, 168..224]` | `vial_1` (`tonic`, `always`) en `(120, 192)`; puerta `free` `[364..388, 168]` -> `galeria:oeste`; entrada `este (336, 168, -1)` |
| `galeria` | **Galeria de la Vigia** (ladrillo carmesí profundo, cobre y áureo, altar central y pasarela) | `(-96, -24)` / `(224, 156)` | `4` formas (`spawn = (96, 192)`): suelo `[0..448, 192..224]`, muros laterales, pasarela unidireccional `[160..288, 136]` | Entradas `oeste (96, 192, 1)` y `este (352, 192, -1)`; puerta `free` `[36..60, 192]` -> `atrio:este`; puerta `key` `[384..408, 192]` -> `refugio:oeste`; enemigo `vigia` en `(224, 192, -1)`; `llave_1` (`key`, `after_clear`) en `(272, 192)` |
| `refugio` | **Refugio del Alba** (mármol turquesa-pizarra iluminado por rosetón dorado) | `(-160, -24)` / `(160, 156)` | `5` formas (`spawn = (96, 192)`): suelo `[0..320, 192..224]`, muros laterales, rampa `(176, 192)->(208, 176)` y estrado `[208..304, 176..224]` con relicario | Entrada `oeste (96, 192, 1)`; puerta `free` `[36..60, 192]` -> `galeria:este`; `finish refugio` |

### 2.3 Inventario Binario, Determinismo y Presupuesto GPU (`14` archivos, `6 688 051` bytes en disco)

| Archivo | Tamaño (B) | SHA-256 | Detalles técnicos / GPU |
|---|---:|---|---|
| `zone.txt` | `486` | `7D7AC87FBC2E739694A6AC883CA093A2F4C376E0D5B3CE0C7536D8D575C5AC97` | `CVZONE 1`, `start=atrio`, `finish=refugio` |
| `player.cvan` | `900` | `69FFFB3DBCCD9F7327D8A0846068D6A7F16B6F4F05053DC46BFDE71A46FAADEE` | `9` clips (`0..8`), `29` cuadros |
| `player.t3x` | `131 429` | `5E4D04AEBB13F7A9D3FC1FE285605C2744EDD97E5D7897391A8A4AE357B53E35` | `128×256` RGBA8, `29` subtexturas (`131 072` B GPU) |
| `enemy.cvan` | `568` | `A54487A64231E0071228826A82CCB4F29956E54CB4F8142BDA3A753C511EF88F` | `6` clips (`9..14`), `18` cuadros |
| `enemy.t3x` | `262 369` | `FFA7C5F1D5C3387A9032722799BCC0C7856B5C60CCAF60992165255A49EF871F` | `256×256` RGBA8, `18` subtexturas (`262 144` B GPU) |
| `rooms/atrio/room.cvco` | `140` | `ACCC851694C68E9F3F0EED2FA038BFDE481232D8A1F2987E15237FFBE7E378D0` | `spawn=(64.0, 192.0)`, `6` formas |
| `rooms/atrio/room.cvly` | `104` | `6363CBC602176AD12A3A900FE17D1D01151E1BD64C04251842EFC1A3448F8645` | `1` capa, `4` piezas |
| `rooms/atrio/page-0.t3x` | `2 097 209` | `E93CEF9312D0AF920EABA776BDBB475B90305FE9C96D71637F0409E4D11065E0` | `512×1024` RGBA8, `4` subtexturas (`2 097 152` B GPU) |
| `rooms/galeria/room.cvco` | `100` | `1085FA3C1CA03BB7C144C4B32D5CC934A2EAA991CC25C7FDA2AF06729D3B91FD` | `spawn=(96.0, 192.0)`, `4` formas |
| `rooms/galeria/room.cvly` | `104` | `5EDA84E2E32C9CC255A4AAB8ED60488A21824AF1F7ED6FBD96C253F128EE811A` | `1` capa, `4` piezas |
| `rooms/galeria/page-0.t3x` | `2 097 209` | `5DB133FB408265B05445D991AB569F38AB788945552C68B273626F4D6B9C620B` | `512×1024` RGBA8, `4` subtexturas (`2 097 152` B GPU) |
| `rooms/refugio/room.cvco` | `120` | `B49395DACF0676C7E98EB261067F8ACDE28A38F167C2B4D3B4B9E04B56DA9948` | `spawn=(96.0, 192.0)`, `5` formas |
| `rooms/refugio/room.cvly` | `104` | `893CB9F6E848C4A03DE3831058354112CA4079828A596A2BAFF622692FEAB9D6` | `1` capa, `4` piezas |
| `rooms/refugio/page-0.t3x` | `2 097 209` | `B4515B2E88DB557D233FEEE774AFDC70AE516923D4DF7CC1551D62C18D2AF9D3` | `512×1024` RGBA8, `4` subtexturas (`2 097 152` B GPU) |

- **Determinismo byte a byte**: la doble ejecución limpia `m8-pack-zone` (`artifacts/m8/research/run1/data` vs `run2/data` vs `data`) produjo **`14/14` archivos con SHA-256 idénticos** (`RUN1==RUN2: True`, `RUN1==DATA: True`).
- **Presupuesto GPU RGBA8**: `shared_actor_gpu_bytes = 393 216` B (`player.t3x` + `enemy.t3x`), cada sala ocupa `2 097 152` B, **`steady_max_gpu_bytes = 2 490 368` B**, **`peak_transition_gpu_bytes = 4 587 520` B**.
- **Inspección visual de previsualizaciones**: revisadas directamente las 5 hojas generadas en `artifacts/m8/research/preview/` (`atrio_preview.png`, `galeria_preview.png`, `refugio_preview.png`, `player_attack_review.png`, `enemy_combat_review.png`), confirmando alineación de marcos de puerta, ítems, enemigo, arcos activos de ataque y legibilidad de telegrafía en ambos sentidos (`facing = +1` y `-1`).

---

## 3. Dos Atlas Originales (`player.cvan` + `enemy.cvan`) y Brecha Frente a Datos Locales de PC

### 3.1 Atlas del Jugador (`player.cvan`/`player.t3x`: **Custodio de Ceniza y Acero**, `9` poses, `29` cuadros)

| `clip_id` | Pose (`CVAN`) | Bucle | Cuadros (`first..count`) | Duración (`us`) | Origen y alineación visual / hitbox |
|---:|---|---|---:|---:|---|
| `0` | `idle` | `true` | `0` (`4`) | `720 000` | Arte original M8; celulosa `72×52` anclada en `(24, 48)` |
| `1` | `run` | `true` | `4` (`6`) | `480 000` | Arte original M8; zancada cobalto + manto óseo; local PC completo existe aparte (`Player_Run` `14` c.) |
| `2` | `jump` | `false` | `10` (`3`) | `240 000` | Arte original M8; elevación vertical con hoja alzada |
| `3` | `fall` | `true` | `13` (`3`) | `210 000` | Arte original M8; descenso y manto ondeante |
| `4` | `dash` | `false` | `16` (`4`) | `260 000` | Arte original M8; embestida rasante con estela de ceniza |
| `5` | `windup` | `false` | `20` (`2`) | `66 667` | Arte original M8; mandoble hacia atrás (`2` cuadros, `4` pasos de contrato en motor) |
| `6` | `active` | `false` | `22` (`3`) | `100 000` | Arte original M8; arco cian-marfil dentro del hitbox `[8, -30, 44, -6]` respecto a pies (espejo verificable en `-1` y `+1`) |
| `7` | `recovery` | `false` | `25` (`3`) | `166 667` | Arte original M8; recogida del mandoble (`10` pasos en motor) |
| `8` | `down` | `false` | `28` (`1`) | `100 000` | Arte original M8; caída/derrota en reposo |

### 3.2 Atlas del Enemigo (`enemy.cvan`/`enemy.t3x`: **Vigia de Hierro y Brasa**, `6` poses, `18` cuadros)

| `clip_id` | Pose (`CVAN`) | Bucle | Cuadros (`first..count`) | Duración (`us`) | Rol y telegrafía |
|---:|---|---|---:|---:|---|
| `9` | `target_idle` | `true` | `0` (`2`) | `500 000` | Arte original M8; alabarda erguida y núcleo turquesa estable |
| `10` | `target_windup` | `false` | `2` (`6`) | `400 000` | Arte original M8; alabarda ígnea alzada por encima del yelmo y marcadores en suelo (`24` pasos = `400 ms` de aviso claro) |
| `11` | `target_active` | `false` | `8` (`3`) | `133 333` | Arte original M8; tajo de fuego llenando `[0, -32, 48, -4]` respecto a pies |
| `12` | `target_recovery` | `false` | `11` (`4`) | `266 667` | Arte original M8; retorno de alabarda y enfriamiento |
| `13` | `target_hit` | `false` | `15` (`2`) | `100 000` | Arte original M8; destello blanco-dorado con retroceso de impacto |
| `14` | `target_down` | `false` | `17` (`1`) | `100 000` | Arte original M8; armadura caída |

### 3.3 Estado de Datos Locales de PC Por Pose (según Auditoría M7)

En `local-assets/m3/` **solo `run`** (`Player_Run`, `14` cuadros, `clip_manifest.json` + `raw/clip_run/sheet_-1_*.png` + `player.cvan` parcial en `cvstodia-m3-real/`) dispone de hojas PNG, manifiesto y atlas validado de Steam; `idle` (`clip_player_idle_2223.yaml`), `jump` (`clip_player_jump_2226.yaml`), `fall` (`clip_player_fall_2224.yaml`) y `dash` (`clip_penitent_dodge_2204.yaml`) tienen **metadatos YAML sin sprites exportados ni `clip_manifest.json`** (existe un único cuadro estático de reserva en `local-assets/m1/raw/`), y el **ataque del jugador** (`windup`/`active`/`recovery`) solo tiene parámetros del controlador en `animator_player_2359.yaml` **sin `AnimationClip` YAML ni sprites extraídos**. Para no usar datos de prueba ficticios como si fueran capturas ni distribuir recursos comerciales en M8, ambos atlas de `artifacts/m8/research/data/` son **100 % originales M8**.

---

## 4. Registro de Referencia PC y Tiempos (`artifacts/m8/research/pc_reference_register.json`)

Archivo generado con `m8-pc-register` (`10 946` bytes, SHA-256 `94204A0AB5B4353808B1EB16AEDD36A01AA4D1389504AE7B8EF1047286DA9B11`, `7` casos) y clasificado estrictamente por `evidence_type`:

| `id` | `evidence_type` | Origen verificado | Hallazgo y distinción clave |
|---|---|---|---|
| `pc_movement_braking` | `bytecode_model` | `local-assets/m3/pc-traces/summary.json` (`PlatformCharacterPhysics` IL + YAML) | A `60 Hz`, `t = 0.45 s` y `d = 13.2363 px` coinciden exactamente entre modelo PC `60 Hz` y `engine_60hz` (`74 Hz`: `13.7385 px`; `144 Hz`: `14.7923 px`). Captura de vídeo en vivo pendiente (`measurement`). |
| `pc_movement_air_reverse` | `bytecode_model` | `summary.json` (`PlatformCharacterPhysics` + `air_reverse.json`) | Cruce por cero en `0.033333 s`, rebase `+1.6296 px`, `-1.7202 px` al alcanzar velocidad inversa (`0.066667 s`), coincidencia exacta `60 Hz`. |
| `pc_movement_jump_short_and_hold` | `bytecode_model` | `summary.json` (`JumpButtonHold` + `jump_short_hold.json`) | Tap `1` f (`56.1618 px`, `0.70 s` vuelo), `4` f (`61.0595 px` / `61.0596 px` en motor), full hold (`74.5333 px`, `0.833333 s`). |
| `pc_movement_dash_from_rest` | `bytecode_model` | `summary.json` + [M3](M3_MOVEMENT_DATA.md) (`Dash.cs` IL + `clip_penitent_dodge_2204.yaml`) | **Diferencias abiertas frente a PC**: (1) `engine/movement.c` ejecuta **`22` pasos frente a `21` en PC `60 Hz`** (`121.4835 px` vs `114.5502 px`, `+6.85 px` / `+1` paso); (2) duración visual del clip `penitent_dodge_anim` = **`0.78 s`** (`14` keyframes, bloqueo en `DashBehaviour` con cancelación temprana `> 0.39 s`), distinta del impulso físico `DashRideBase` (**`0.35 s`**). |
| `pc_clip_player_run_read` | `data_read` | `resources.assets` PID `2265` + `local-assets/m3/clip_run/clip_manifest.json` | `14` cuadros, `0.56 s` (`560 000 us`), `loop = true`, eventos `PlayFootStep` / `GetStepDust`, `damage_window = null`. |
| `m8_player_ground_attack_fixture` | `test_fixture` | Contrato M4/M7/M8 (`engine/combat.c` + `docs/M8.md`) | **Ventana de daño != animación total**: giro visual = `20` pasos (`333.33 ms` en contrato, dividido `4 + 6 + 10`), pero el daño solo se aplica en los **`6` pasos activos (`steps 4..9`)** dentro de `[8, -30, 44, -6]`. Clip de ataque y eventos de PC pendientes de extraer de Steam. |
| `m8_enemy_counterattack_fixture` | `test_fixture` | Contrato M4/M7/M8 (`engine/combat.c` + `docs/M8.md`) | **Ventana de daño != ciclo de respuesta**: ciclo completo = `54` pasos (`900 ms`: `6` hit + `24` windup + `8` active + `16` recovery), ventana de daño estricta en **`steps 30..37`** (`target_active = 133.33 ms`, `[0, -32, 48, -4]`). |

*(No se inventaron mediciones empíricas de vídeo `measurement` sin capturarlas; el tipo `measurement` queda definido en la leyenda para capturas futuras.)*

---

## 5. Comandos Reproducibles y Resultados

Desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace`:

```powershell
python -m converters.cvstodia_conv.cli m8-generate-fixture ..\artifacts\m8\research\fixture --wsl-distro Ubuntu
python -m converters.cvstodia_conv.cli m8-validate-zone ..\artifacts\m8\research\fixture --strict-atlases
python -m converters.cvstodia_conv.cli m8-generate-art ..\artifacts\m8\research\src --preview-dir ..\artifacts\m8\research\preview
python -m converters.cvstodia_conv.cli m8-pack-zone ..\artifacts\m8\research\src ..\artifacts\m8\research\run1\data --wsl-distro Ubuntu
python -m converters.cvstodia_conv.cli m8-pack-zone ..\artifacts\m8\research\src ..\artifacts\m8\research\run2\data --wsl-distro Ubuntu
python -m converters.cvstodia_conv.cli m8-validate-zone ..\artifacts\m8\research\data --strict-atlases
python -m converters.cvstodia_conv.cli m8-pc-register ..\artifacts\m8\research\pc_reference_register.json --pc-traces-summary ..\local-assets\m3\pc-traces\summary.json
python -m pytest -v tests/converters/
```

- **`python -m pytest -v tests/converters/`**: **`55 passed, 1 skipped in 13.27s`** (`0` fallos; omitida únicamente `tests/converters/test_m1_sprite.py::test_cli_synthetic_end_to_end_with_tex3ds` al no existir `tex3ds` nativo en `PATH` de Windows; pasaron todas las pruebas M2..M8, incluidas las `7` pruebas nuevas de `test_m8_zone.py` y `test_m8_assets.py`).
- **`m8-validate-zone ..\artifacts\m8\research\data --strict-atlases`**: `"valid": true`, `"round_trip_confirmed": true`, `14` archivos comprobados, `RUN1==RUN2==DATA`.

---

## 6. Grafo Privado de Desarrollo (Graphify)

### 6.1 Plugin, corpus deduplicado y antecedentes

- **Instalación verificada**: `Graphify-Labs/graphify` (`464e551a`) instalado como `graphifyy==0.9.129` (`uv tool install`) y habilidades refrescadas (`antigravity-windows`, `agents`, `gemini`, `claude`); todo resultado permanece fuera de Git en `artifacts/graphify/`.
- **Ensamblaje del corpus (`artifacts/graphify/build_corpus.py` -> `corpus_manifest.json`)**: `133` archivos con una única copia por ruta:

| Origen | Revision (`short` / completa) | Alcance incluido | Archivos |
|---|---|---|---:|
| `main` (`project`) | `d9899d1` (`d9899d16531b2ab9db06eb76d82167fa1b5cc2e6`) | `AGENTS.md`, `README.md`, `docs/*.md`, `prompts/*.md` | `16` |
| `engine` (`codex-workspace`) | `7334204` (`7334204d6c34bc3957d0f3b3302285747843b00c`) | `engine/`, `platform/`, `scripts/build/`, `tests/engine/`, `docs/engine/` | `71` |
| `research` (`antigravity-workspace`) | `7280658` (`7280658d0e04ae9bcf6d00601a1f537ed86b3c60`) | `converters/`, `tests/converters/`, `docs/research/` | `41` |
| Fichas privadas (`meta_cards/*.md`) | `7280658` | Resúmenes propios de `local-assets/` (`m1`, `m2`, `m3`, `m7`) y entregables M8 | `5` |

- **Fuentes omitidas (con motivo)**: `.gitignore` y `scripts/build/.gitattributes` (configuración Git), `local-assets/` crudos (PNGs/YAML/AssetRipper logs/binarios T3X-CV* resumidos mediante las 5 fichas), `references/HK3DS/` (repositorio de referencia externo), `E:/SteamLibrary/steamapps/common/Blasphemous/Blasphemous_Data/` (instalación comercial propietaria), `artifacts/m8/` binarios/previsualizaciones y `E:/Proyectos/3ds-ports/Herramientas/`.

### 6.2 Métricas del grafo y actualización incremental

- **Salidas generadas en `artifacts/graphify/graphify-out/`**: `graph.json`, `GRAPH_REPORT.md`, `graph.html` y `manifest.json` (más `artifacts/graphify/corpus_manifest.json` y `artifacts/graphify/query_results.md`).
- **Métricas observadas**: `112` archivos analizados (`68` código AST + `44` documentos/fichas, `~124,478` palabras, `0` archivos omitidos como sensibles), **`947` nodos**, **`2991` aristas**, **`35` comunidades** etiquetadas, `93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS`, `0` ciclos de importación y **`0` aristas semánticas colgantes** (`434` referencias AST externas a cabeceras estándar/3DS materializadas por Graphify).
- **Prueba de actualización incremental (`detect_incremental`)**: tras añadir la línea de verificación al fichero `meta_cards/m8_deliverables_and_pc_register.md`, `detect_incremental` detectó **`1`** cambio (`{'document': 1}`); tras re-exportar grafo, manifiesto e informe, una segunda ejecución devolvió **`0`** cambios y `0` eliminaciones.

### 6.3 Consultas contractuales verificadas (`--budget 1200` y `graphify path`)

Todas las consultas se ejecutaron desde `artifacts/graphify/` con `--budget 1200` y quedaron archivadas en `artifacts/graphify/query_results.md`:

| Consulta (`docs/M8.md`) | Evidencia en grafo (`query` / `path`) | Símbolos y archivos verificados |
|---|---|---|
| 1. Emisor y lector de `zone.txt` (`CVZONE 1`) | `CVZONE 1 zone.txt Format` ↔ `m8_zone.py` ↔ `test_m8_zone.py` (`1` salto `EXTRACTED`); antecedente `m6_enter()` | **Emite/valida (`research` `7280658`)**: `parse_zone_txt()`, `serialize_zone_txt()`, `validate_zone_data()` en `m8_zone.py` + `pack_m8_zone()` en `m8_assets.py`. **Lectura (`engine` `7334204`)**: aún sin lector C de `CVZONE 1`; antecedente M6 en `engine/m6.c` (`m6_enter()`). |
| 2. Ventana de daño para `CVAN` del jugador | `Player CVAN Attack Damage Window vs Visual Clip` -> `test_attack()` -> `combat_step()` (`2` saltos) y `CVAN 1` -> `combat_player_hitbox()` (`3` saltos) | `engine/combat.c` (`player_timing[] = {windup=4, active=6, recovery=10}`, `combat_step()`, `combat_player_hitbox()`, `overlaps()`): daño limitado a los `6` pasos activos (`4..9`), nunca a todo el giro (`20` pasos). |
| 3. Prueba de estado al cambiar de sala | `Room Transition Session & State Preservation` -> `assert_arrival()` <- `test_m6.c` -> `test_rooms()` (`3` saltos `EXTRACTED`) | `tests/engine/test_m6.c` (`test_rooms()`, `assert_arrival()`, `walk_to_door()` llamando a `m6_enter()`): conserva HP jugador/objetivo y posición/orientación del enemigo; limpia velocidad y estados transitorios. |
| 4. Diferencias de `dash` abiertas frente a PC | `Open Dash Differences vs PC Reference` <- `trace_m3_pc.c` (`1` salto `INFERRED 0.95`) + `movement_step()` | `engine/movement.c` (`22` pasos vs `21` en PC `60 Hz`, `+6.85 px`), desacople `0.78 s` `penitent_dodge_anim` (`>0.39 s` cancel en `DashBehaviour`) vs `0.35 s` `DashRideBase`, y captura de vídeo `measurement` aún pendiente. |
| 5. Recursos faltantes por pose en datos locales | `Missing Local PC Pose Assets Per Pose` -> `test_m7.c` (`1` salto `EXTRACTED`) + `audit_local_package()` (`m7_local.py`) | Solo `run` (`1`) está completo; `idle`/`jump`/`fall`/`dash` tienen YAML pero carecen de PNGs y `clip_manifest.json`; ataque terrestre (`5..7`) sin YAML ni sprites/eventos; `down` (`8`) y enemigo (`9..14`) ausentes localmente. |
