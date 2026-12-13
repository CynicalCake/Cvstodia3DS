# M7 · Auditoría de Recursos Locales, Conversión Genérica y Desacoplamiento

> **Estado**: **Primera entrega completa + herramienta genérica de conversión lista** (auditoría binaria de `local-assets/m3/ready-for-sd/3ds/cvstodia-m3-real/`, tabla pose por pose de reposo/carrera/salto/caída/deslizamiento/ataque, conversor genérico `m7-pack-cvan` / `m7-pack-local` / `m7-audit-local`, reproducción byte a byte de `Player_Run` y validación de encuentro en `D17Z01S01`).
>
> **Fecha**: 2026-12-13
>
> **Base compartida**: [Contrato M7](../../project/docs/M7.md) · [Encargo de Antigravity](../../project/prompts/ANTIGRAVITY.md) · [Metadatos M3](M3_MOVEMENT_DATA.md).
>
> **Nota de almacenamiento**: Los recursos comerciales, volcados YAML, hojas PNG y paquetes locales permanecen **exclusivamente en `local-assets/`** (fuera de Git). En la rama `research` quedan únicamente el conversor/auditor genérico, las pruebas sintéticas y este informe. La herramienta destinada al usuario final se mantiene planificada para el cierre del proyecto.

---

## 1. Paquete Local Comprobado (`local-assets/m3/ready-for-sd/3ds/cvstodia-m3-real/`)

Ruta verificada para el primer cruce con el motor:
- **`local-assets/m3/ready-for-sd/3ds/cvstodia-m3-real/`** (`12` archivos, `20 120 981` bytes en disco, **`19 415 040` bytes** de textura GPU RGBA8).

### 1.1 Inventario Binario y Lectura Validada

| Archivo | Tamaño (bytes) | SHA-256 | Resultado del lector (`m7-audit-local`) |
|---|---:|---|---|
| `boot.3dsx` | `202 032` | `2ADD0E678ADF8EA665A43BB15E0BCA63943B4DA01E44DED4CF42DEC8BA685618` | Ejecutable 3DSX de M3 |
| `room.cvco` | `200` | `F3B4178A3E349F737D58A955D96338DF6BA5514044B9CEE86752DF1396DF0718` | `read_cvco` OK · `9` formas, `spawn = (576.0, 896.0)` apoyado y despejado |
| `room.cvly` | `10 452` | `1DFD00BE80CD19DFD1C8AE876A03EC15DCAB9705FBB34D95108731BCBBCDD399` | `read_cvly` OK · `5` capas, `5` páginas, `861` piezas, `ref_camera = (576, 1024)`, `bounds = [320, 308, 1472, 1184]` |
| `page-0.t3x` | `4 194 337` | `A10CEA7CCDA02D53E39A0FF02683EADFFEAE05E9244FA053AB093C78618421F9` | `T3X` RGBA8 `1024×1024`, `2` subtexturas (`4 194 304` B GPU) |
| `page-1.t3x` | `2 097 173` | `8A8E1BC3AA22006DE9BE62009CF315F7A697DE555B6DA86841FF42AFCC0DD48E` | `T3X` RGBA8 `512×1024`, `1` subtextura (`2 097 152` B GPU) |
| `page-2.t3x` | `4 194 361` | `1FB1C8F611060EDFA5E342164BF753460F1C378D5704B8DE97BAF4C8D3899E11` | `T3X` RGBA8 `1024×1024`, `4` subtexturas (`4 194 304` B GPU) |
| `page-3.t3x` | `4 194 409` | `EB0977D2C60F2A32099A9B86A999B18FE2A1BAB8968C95AC5F98653A7892A784` | `T3X` RGBA8 `1024×1024`, `8` subtexturas (`4 194 304` B GPU) |
| `page-4.t3x` | `4 195 105` | `AD2BA8944EA21EC7F5AB5D5761EAD75B56502517C25EFB410E35A7FD0BEAFFE4` | `T3X` RGBA8 `1024×1024`, `66` subtexturas (`4 194 304` B GPU) |
| `player.cvan` | `416` | `4ECF94C8C3B54676D79AF0873B4364A46B114BC7A52AC61F174B661B9D414F14` | `read_cvan` OK · `1` clip (`id=1` `run`, `loop=true`), `14` cuadros, `560 000 us` |
| `player.t3x` | `524 465` | `F31BC609F6A15335DFB0144BC502DB0626F12FBFB7D533A273A1B2408F345485` | `T3X` RGBA8 `256×512`, `14` subtexturas (`524 288` B GPU) |
| `sprite.cvsm` | `32` | `2CC09BA1F8506CC5F7E9E196AB7058D605D2957690E25C275908CD5F02560AFA` | `read_cvsm` OK · `crop = 56×62`, `32.0` PPU, `offset = (-37.06, -61.90)` (reserva M1) |
| `sprite.t3x` | `16 405` | `D980E10A9E951766C20AACD3003A61852F342CF0FF6A84896644589860C78891` | `T3X` RGBA8 `64×64`, `1` subtextura (`16 384` B GPU) |

- **Totales GPU**: Sala (`page-0..4.t3x`) = `18 874 368` B (`18.0 MiB`); atlas `player.t3x` = `524 288` B; sprite de reserva `sprite.t3x` = `16 384` B; total = **`19 415 040` bytes**.
- **Alcance de `player.cvan`**: `player_only` parcial (`clip_id = 1` únicamente). No contiene `idle`, `jump`, `fall`, `dash`, `windup`, `active`, `recovery`, `down` ni poses de enemigo (`9..14`). Para esas poses el motor debe recurrir al cuadro estático `sprite.cvsm` + `sprite.t3x` hasta que se aporten sus clips.

---

## 2. Estado Pose por Pose (Auditoría de `local-assets/m3/`)

Estado comprobado de las seis familias de poses solicitadas (`m7-audit-local --raw-dir ..\local-assets\m3\raw --clip-manifest ..\local-assets\m3\clip_run\clip_manifest.json`):

| Pose (`CvanPose`) | Metadatos (`raw/`) | Imagen PNG | Manifiesto (`clip_manifest.json`) | Atlas (`player.cvan` / `player.t3x`) | Prueba de lectura | Pendiente explícito |
|---|---|---|---|---|---|---|
| **Reposo (`idle`, `0`)** | **Sí**: `clip_player_idle_2223.yaml` (`Player_Idle`, `1.17 s`, `loop=1`, `13` PIDs únicos, `14` keyframes) | **No** (solo cuadro estático aparte en `local-assets/m1/raw/penitent_guardSlide_back_to_idle_0.png`) | **No** | **No** (usa reserva `sprite.cvsm`/`sprite.t3x`) | YAML parseado; sin lectura CVAN propia | Exportar los `13` sprites/hoja PNG de `Player_Idle`, generar `clip_manifest.json` y empaquetar en `player.cvan`/`player.t3x` |
| **Carrera (`run`, `1`)** | **Sí**: `clip_player_run_2265.yaml` (`Player_Run`, `0.56 s`, `loop=1`, `14` PIDs únicos, `15` keyframes) | **Sí**: `14` hojas en `raw/clip_run/sheet_-1_*.png` (`512×256` RGBA, SHA-256 `F1575B64...`) | **Sí**: `local-assets/m3/clip_run/clip_manifest.json` (`14` cuadros, `32.0` PPU, rango inferior `-5.0..+1.0 px`) | **Sí**: en `cvstodia-m3-real/` (`416` B CVAN + `524 465` B T3X, `14` subtexturas) | **Pasa** `validate_clip_manifest`, `validate_local_clip_pivots`, `read_cvan` y `inspect_t3x_header` | — (listo para el primer cruce; falta integrar con las demás poses al exportarlas) |
| **Salto (`jump`, `2`)** | **Sí**: `clip_player_jump_2226.yaml` (`Player_Jump`, `0.64 s`, `loop=1` en clip, `5` PIDs únicos, `6` keyframes) | **No** | **No** | **No** (usa reserva `sprite.cvsm`/`sprite.t3x`) | YAML parseado; sin lectura CVAN propia | Exportar PNGs de `Player_Jump` (y revisar `Player_Jump_Forward` si aplica), generar `clip_manifest.json` y empaquetar |
| **Caída (`fall`, `3`)** | **Sí**: `clip_player_fall_2224.yaml` (`Player_Fall`, `0.18 s`, `loop=1`, `3` PIDs únicos, `4` keyframes) | **No** | **No** | **No** (usa reserva `sprite.cvsm`/`sprite.t3x`) | YAML parseado; sin lectura CVAN propia | Exportar los `3` sprites/hoja PNG de `Player_Fall`, generar `clip_manifest.json` y empaquetar |
| **Deslizamiento (`dash`, `4`)** | **Sí**: `clip_penitent_dodge_2204.yaml` (`penitent_dodge_anim`, `0.78 s`, `loop=0`, `13` PIDs únicos, `14` keyframes) | **No** | **No** | **No** (usa reserva `sprite.cvsm`/`sprite.t3x`) | YAML parseado; sin lectura CVAN propia | Exportar los `13` sprites/hoja PNG de `penitent_dodge_anim`, ajustar duración/transición si se corta al terminar impulso, generar `clip_manifest.json` y empaquetar |
| **Ataque (`windup`/`active`/`recovery`, `5..7`)** | **Parcial**: parámetros en `animator_player_2359.yaml` (`ATTACK`, `BASIC_COMBO`, etc.); **sin** `clip_*attack*.yaml` ni sprites extraídos en `local-assets/m3/raw/` | **No** | **No** | **No** (sin clips `5..7`) | Sin clip de ataque local para leer | Localizar/exportar los `AnimationClip` y sprites del combo básico terrestre desde la copia local de Steam, definir mapeo a `windup`/`active`/`recovery`, generar manifiestos y empaquetar |

*(Nota sobre `local-assets/m1/raw/penitent_guardSlide_back_to_idle_0.png`: corresponde al cuadro estático único ya empaquetado como reserva en `sprite.cvsm`/`sprite.t3x`.)*

---

## 3. Conversión Genérica Interna (`converters/cvstodia_conv/m7_local.py`)

Se implementaron tres subcomandos genéricos reutilizando `read_cvsm`, `convert_m2_room`, `read_cvly`, `convert_m3_collision`, `read_cvco`, `validate_clip_manifest`, `pack_cvan`, `read_cvan` e `inspect_t3x_header`:

1. **`m7-audit-local <package_dir> [--raw-dir ...] [--clip-manifest ...]`**:
   - Valida `room.cvco` (soporte de `spawn` y despeje sólido), `room.cvly` + `page-*.t3x`, `sprite.cvsm`/`sprite.t3x` opcionales, `player.cvan`/`player.t3x`, `enemy.cvan`/`enemy.t3x` opcionales, `encounter.json` opcional, manifiestos `clip_manifest.json` y metadatos YAML en `raw/`.
2. **`m7-pack-cvan <out_dir> --clip <manifest> [sheet] ... [--stem player|enemy]`**:
   - Empaqueta de `1` a `15` poses en `<stem>.cvan` + `<stem>.t3x` sin exigir las `15` poses combinadas del fixture M4/M5.
   - Valida secuencia temporal (`time_s`, `duration_s > 0`), `ppu == 32.0`, alfa `crop` exacto, pivote horizontal dentro del recorte (`offset_x < 0 < offset_x + crop_w`), no hundimiento (`offset_y + crop_h <= 2.0`), tolerancia de elevación de pasos reales (`offset_y + crop_h >= -8.0 px` en poses apoyadas) y referencias de subtextura/dimensiones en `T3X`.
3. **`m7-pack-local <local_pack.json> <out_dir>`**:
   - Empaqueta una sala local a partir de manifiestos (`collision_manifest` + `room_manifest`) o binarios previos (`prebuilt_room_dir`), `player_clips`, `fallback_sprite_dir` opcional, `enemy_clips` separado opcional (`enemy.cvan`/`enemy.t3x`) y `encounter.json` validado contra el `room.cvco` real de la sala.

### 3.1 Desacoplamiento de `m5-pack-sd` frente al Fixture de Combate M4/M5

Los siguientes requisitos de `m5_artpack.validate_m5_pack_manifest` pertenecen exclusivamente al fixture de combate de M4/M5 y se desacoplan en `m7_local.py` (`M5_FIXTURE_ONLY_CONSTRAINTS`):

| Restricción en `m5-pack-sd` | Motivo por el que pertenece solo al fixture M4/M5 | Comportamiento genérico en `m7_local.py` |
|---|---|---|
| `spawn == [64.0, 192.0]` | Fijo al claustro sintético M3/M4 | Acepta cualquier `spawn` válido sobre superficie de `room.cvco` (ej. `(576, 896)` en `D17Z01S01`) |
| Suelo sólido obligatorio bajo `(192.0, 192.0)` | Posición fija del blanco de pruebas M4 | Valida `encounter.json` (`start_feet`, `patrol_bounds_x`, `floor_y`) contra el `room.cvco` propio de cada sala |
| `require_all_m4_poses = True` (`0..14` juntas en `player.cvan`) | Impide atlas parciales o separar jugador de enemigo | Admite `1..15` poses en `player.cvan` y atlas separado `enemy.cvan`/`enemy.t3x` |
| `M4_PHASE_BUDGET_US` (`4/6/10` y `6/24/8/16` pasos ±`2000 us`) | Tiempos fijos de la demo sintética M4 | Conserva las duraciones propias de cada `clip_manifest.json` exportado |
| `abs(offset_y + crop_h) <= 2.0` en poses de suelo | Rechaza cuadros reales de carrera donde ambos pies se despegan en zancada | Permite elevación natural hasta `8.0 px` (`Player_Run` llega a `-5.0 px` en cuadros `6`, `7` y `13`) y sigue bloqueando hundimientos `> 2.0 px` |
| `LOOP_TRUE_POSES` fijo | Ignora el flag `loop` declarado por el clip real | Respeta `clip["loop"]` validado del manifiesto de entrada |

---

## 4. Reproducibilidad de `Player_Run` y Encuentro Local Candidato

### 4.1 Reproducción byte a byte de `Player_Run`

Comandos ejecutados desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace` (salidas guardadas fuera de Git en `local-assets/m7/`):

```powershell
python -m converters.cvstodia_conv.cli m7-pack-cvan `
  ..\local-assets\m7\run-verify-1 `
  --clip ..\local-assets\m3\clip_run\clip_manifest.json `
  --stem player --wsl-distro Ubuntu

python -m converters.cvstodia_conv.cli m7-pack-cvan `
  ..\local-assets\m7\run-verify-2 `
  --clip ..\local-assets\m3\clip_run\clip_manifest.json `
  --stem player --wsl-distro Ubuntu
```

Resultado verificado (`run-verify-1` == `run-verify-2` == `local-assets/m3/ready-for-sd/3ds/cvstodia-m3-real/`):
- `player.cvan`: **`416` bytes**, SHA-256 `4ECF94C8C3B54676D79AF0873B4364A46B114BC7A52AC61F174B661B9D414F14` (**idéntico byte a byte**).
- `player.t3x`: **`524 465` bytes** (`256×512` RGBA8, `14` subtexturas, `524 288` B GPU), SHA-256 `F31BC609F6A15335DFB0144BC502DB0626F12FBFB7D533A273A1B2408F345485` (**idéntico byte a byte**).

### 4.2 Propuesta de Primer y Segundo Cruce con Codex

1. **Primer cruce (recuperar recorrido local)**:
   - Usar directamente `local-assets/m3/ready-for-sd/3ds/cvstodia-m3-real/` (`room.cvco`, `room.cvly`, `page-0..4.t3x`, `player.cvan`, `player.t3x`, `sprite.cvsm`, `sprite.t3x`).
   - En ese paquete solo está poblado `CVAN_RUN` (`14` cuadros); el motor carga `player.cvan` sin exigir las `15` poses y usa `sprite.cvsm`/`sprite.t3x` como reserva cuando falte el resto de poses.
2. **Segundo cruce (combate en sala local sin depender del atlas combinado de M4)**:
   - Jugador en `player.cvan`/`player.t3x` (con los clips locales aportados, incluyendo ataque `windup`/`active`/`recovery`), enemigo en `enemy.cvan`/`enemy.t3x` separado (pudiendo reutilizar temporalmente los `6` clips `target_*` de prueba en M5/M6) y ubicación de encuentro definida por datos en `encounter.json`.
   - Tramo verificado con `validate_local_encounter` sobre `local-assets/m3/ready-for-sd/3ds/cvstodia-m3-real/room.cvco`: piso llano este (`bottom_floor`, `y = 1280.0`, `x ∈ [1408, 1920]`):
     - `start_feet = [1580.0, 1280.0]`, `initial_facing = -1`, `patrol_bounds_x = [1480.0, 1680.0]`, `floor_y = 1280.0`, `max_hp = 3`.

---

## 5. Resultados de Verificación

1. **`m7-audit-local ..\local-assets\m3\ready-for-sd\3ds\cvstodia-m3-real --raw-dir ..\local-assets\m3\raw --clip-manifest ..\local-assets\m3\clip_run\clip_manifest.json`**:
   - `"valid": true`, `12` archivos comprobados, `total_gpu_texture_bytes = 19 415 040`, cobertura exacta de `6` familias de poses y pendientes explícitos.
2. **`m7-pack-cvan` (doble ejecución en `local-assets/m7/run-verify-1` y `run-verify-2`)**:
   - Determinismo exacto y coincidencia byte a byte con `cvstodia-m3-real/player.cvan` y `cvstodia-m3-real/player.t3x`.
3. **`validate_local_encounter` contra `cvstodia-m3-real/room.cvco`**:
   - `"valid": true` para el tramo este `[1480.0, 1680.0]` a `y = 1280.0`.
4. **`python -m pytest -v tests/converters/`**:
   - **`47 passed, 2 skipped in 24.65s`** (y en re-ejecución focalizada `test_m1_sprite.py`, `test_m2_room.py`, `test_m7_local.py`: `15 passed, 1 skipped in 24.73s`; todas las `4` pruebas sintéticas nuevas de `test_m7_local.py` pasaron; las omitidas corresponden a pruebas M1/M2 condicionadas a `tex3ds` en PATH nativo).
