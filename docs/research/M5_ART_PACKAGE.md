# Paquete de Arte Intercambiable M5 — *Claustro de Ceniza y Latón*

> **Estado**: **Entregado y verificado** (comando reproducible `m5-pack-sd`, variante visual mínima + variante completa de 47 cuadros en 15 poses, determinismo byte a byte entre dos ejecuciones, validación con `test-m4` en WSL UBSan y ensayo funcional en Azahar con el `boot.3dsx` de M4).
>
> **Fecha**: 2026-12-12
>
> **Base compartida**: [Encargos de M5](../M5.md) · [Resultado de M4 en consola](../engine/M4.md) · [Fixture de combate M4](M4_COMBAT_FIXTURE.md).
>
> **Nota de almacenamiento**: Los manifiestos externos, hojas PNG, paquetes SD, ZIP y capturas de Azahar residen fuera de Git en `artifacts/m5-art/`. En la rama `research` quedan los conversores, pruebas unitarias y este informe.

---

## 1. Procedencia y Alcance Visual

Todo el arte del paquete (**"Claustro de Ceniza y Latón"**) es **arte pixel original generado proceduralmente** dentro del pipeline del proyecto (`converters/cvstodia_conv/m5_artpack.py`). No contiene recursos extraídos de terceros ni elementos de depuración en pantalla.

- **Sala (`640×360` en 4 piezas externas `320×180`)**: claustro gótico en paleta borgoña/obsidiana/ocre/latón con ventanales ojivales, faroles colgantes, sillería, muros laterales (`x = -16..0` y `448..464`), plataforma atravesable de madera y latón (`x = 96..176, y = 136`), rampa (`272,192 → 336,160`) y tarima (`336..400, y = 160..224`). Conserva exactamente las 6 formas y el spawn `(64, 192)` del fixture M4.
- **Jugador ("Peregrino de Hierro")**: yelmo puntiagudo de hierro, capa carmesí, túnica marfil y botas ancladas en `feet_y`. Cubre las 5 poses de movimiento (`idle`, `run`, `jump`, `fall`, `dash`), el ataque terrestre (`windup`, `active`, `recovery`) y la pose abatida (`down`).
- **Blanco ("Relicario Centinela")**: autómata de piedra y bronce en `(192, 192)` con núcleo reactivo. Cubre reposo (`target_idle`), impacto con destello y chispas (`target_hit`), aviso con maza alzada y brasas sobre `[0, +48]` (`target_windup`), barrido ígneo activo (`target_active`), recuperación (`target_recovery`) y derrota derrumbada en el suelo (`target_down`).

---

## 2. Comandos Reproducibles

Desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace`:

```powershell
# 1) Generar fuentes externas (manifiestos + PNGs) para la variante mínima o completa
python -m converters.cvstodia_conv.cli m5-generate-art ..\artifacts\m5-art\complete-src --variant complete

# 2) Empaquetar manifiestos y PNG externos en carpeta SD + ZIP determinista compatible con M4
python -m converters.cvstodia_conv.cli m5-pack-sd `
  ..\artifacts\m5-art\complete-src\pack_manifest.json `
  ..\artifacts\m5-art `
  --executable ..\artifacts\engine\m4\sd\3ds\cvstodia-m4\boot.3dsx `
  --sd-subdir 3ds/cvstodia-m5 `
  --zip ..\artifacts\m5-art\cvstodia-m5-sd.zip

# 3) Inspeccionar el descriptor CVAN v1 generado
python -m converters.cvstodia_conv.cli inspect ..\artifacts\m5-art\sd\3ds\cvstodia-m5\player.cvan

# 4) Ejecutar pruebas unitarias (M0..M5)
python -m pytest -v tests/converters/
```

Verificación con el binario host de M4 (WSL Ubuntu):

```powershell
wsl.exe -d Ubuntu -- /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/engine/m4/test-m4 `
  /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/m5-art/sd/3ds/cvstodia-m5/room.cvco `
  /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/m5-art/sd/3ds/cvstodia-m5/room.cvly `
  /mnt/e/Proyectos/3ds-ports/cvstodia3ds/artifacts/m5-art/sd/3ds/cvstodia-m5/player.cvan
```

---

## 3. Esquema de Entrada y Validaciones (`pack_manifest.json`)

El comando `m5-pack-sd` reutiliza `convert_m3_collision` (`m3_collision.py`), `convert_m2_room` (`m2_room.py`) y `validate_clip_manifest` (`m3_clips.py`), y añade `pack_cvan` / `read_cvan` / `validate_m5_pack_manifest` (`m5_artpack.py`):

1. **Archivos y referencias faltantes**: comprueba existencia de `pack_manifest.json`, `provenance` (`origin`, `license`), `collision_manifest`, `room_manifest`, cada PNG de cada pieza de sala, las **15 poses obligatorias** (`0..14`) de `engine/cvan.h`, cada `clip_manifest.json`, cada `sheet.png` (con SHA-256 y dimensiones exactas) y la cabecera `3DSX` del ejecutable si se proporciona.
2. **Geometría M4**: verifica `spawn = [64.0, 192.0]` y suelo sólido (`type = 0`, `y0 = 192.0`) bajo jugador `(64, 192)` y blanco `(192, 192)`.
3. **Pivotes de pies (`32.0` PPU, `+Y` abajo)**:
   - Poses apoyadas en suelo (`idle`, `run`, `dash`, `windup`, `active`, `recovery`, `down` y las `6` del blanco): exige `|offset_y + crop_h| <= 2.0 px` y pivote horizontal estrictamente dentro del ancho recortado (`offset_x < 0 < offset_x + crop_w`) para preservar el espejado simétrico de `player_sprite_left`.
   - Poses aéreas (`jump`, `fall`): exige `offset_y < 0`, `offset_y + crop_h <= 2.0` y pivote horizontal dentro del recorte.
4. **Fases y bucles de M4 (`60 Hz`)**: valida `loop = true` solo en `idle`, `run`, `fall`, `target_idle` y comprueba la duración total de las poses de combate dentro de `±2000 us` respecto a `engine/combat.c`.

---

## 4. Inventario de Poses (`player.cvan` — Variante Completa)

| ID | Pose | Bucle | Cuadros | Duración (`us`) | Duración (`pasos @ 60 Hz`) |
|---:|---|---|---:|---:|---|
| 0 | `idle` | `true` | 4 | `720 000` | ciclo continuo |
| 1 | `run` | `true` | 6 | `480 000` | ciclo continuo |
| 2 | `jump` | `false` | 3 | `240 000` | — |
| 3 | `fall` | `true` | 3 | `210 000` | ciclo continuo |
| 4 | `dash` | `false` | 4 | `260 000` | — |
| 5 | `windup` | `false` | 2 | `66 667` | `4` pasos |
| 6 | `active` | `false` | 3 | `100 000` | `6` pasos |
| 7 | `recovery` | `false` | 3 | `166 667` | `10` pasos |
| 8 | `down` | `false` | 1 | `100 000` | estado final |
| 9 | `target_idle` | `true` | 2 | `500 000` | ciclo continuo |
| 10 | `target_windup` | `false` | 6 | `400 000` | `24` pasos |
| 11 | `target_active` | `false` | 3 | `133 333` | `8` pasos |
| 12 | `target_recovery` | `false` | 4 | `266 667` | `16` pasos |
| 13 | `target_hit` | `false` | 2 | `100 000` | `6` pasos |
| 14 | `target_down` | `false` | 1 | `100 000` | estado final |
| **Total** | **15 clips** | — | **47** | — | — |

---

## 5. Artefactos, Hashes y Determinismo

### 5.1 Variante Mínima (`artifacts/m5-art/minimal-pkg/`)

- **ZIP**: `artifacts/m5-art/minimal-pkg/cvstodia-m5-minimal-sd.zip` (`112 342` bytes, SHA-256 `971E6E06C1541C8E0E05484E533EB1EAD5E4CB434D59B221E46E52BC056EC260`).
- **CVAN**: `15` clips, `15` cuadros (`player.cvan` `556` bytes, SHA-256 `C181D7EDB97638D775AF757C9A5F120401F18F68BA9B9FEBD75DF3ADFA3EE135`; `player.t3x` `131 261` bytes, SHA-256 `405534F311F126FE6DE182BDBEB9AB4FF7A31C9822C36F9A660F07207AC8097B`).

### 5.2 Variante Completa (`artifacts/m5-art/cvstodia-m5-sd.zip`)

Dos ejecuciones independientes (`artifacts/m5-art/run1` y `artifacts/m5-art/run2`) usando `tex3ds` v2.3.0 y `artifacts/engine/m4/sd/3ds/cvstodia-m4/boot.3dsx` produjeron **exactamente los mismos bytes y SHA-256** en los 6 archivos y en el ZIP final:

| Entrada en ZIP (`3ds/cvstodia-m5/...`) | Tamaño (bytes) | SHA-256 (`run1` == `run2` == final) |
|---|---:|---|
| `cvstodia-m5-sd.zip` | `120 135` | `DFCD019E8AF8B24F05C0E7393BD2BACE1A4194ACA1D328D507A20814FA63139A` |
| `boot.3dsx` (copia M4) | `204 448` | `E62156E8D785B28CD7C08A9C3D9B7626DBD980649DDDDC338DD0DFCA5BCC1D6E` |
| `page-0.t3x` | `2 097 209` | `47552E7B4967D938C3B1C2298CBA0832793361AE58286AA1CAB80969699A3FB6` |
| `player.cvan` | `1 452` | `4EEC9AB00C077922668C330AB29EDD89E8AF35F188A96B7BDC01AB73CB7FF4F4` |
| `player.t3x` | `262 717` | `299341807126F4FB0837F3B5F69CD91CA0A5BA290DFDFE446F388BA1B69072B9` |
| `room.cvco` | `140` | `E455DF217CEF33B162186118B7A81F379C8D5951300C4012113A4E6D5F7FE60C` |
| `room.cvly` | `104` | `0150930C249B3BC594B9B2F7E604781F20F0B68182E0F5DEE01EB42F307CFC29` |

---

## 6. Resultados de Verificación

1. **`pytest -v tests/converters/`**: **`37 passed in 3.72s`** (incluidas las `6` pruebas nuevas de `tests/converters/test_m5_artpack.py`).
2. **Integridad ZIP**: `ZipFile.testzip()` devolvió `None` con exactamente las 6 entradas esperadas bajo `3ds/cvstodia-m5/`.
3. **Prueba en host (`artifacts/engine/m4/test-m4` en WSL)**: tanto el paquete mínimo como el completo imprimieron `M4 OK: fases, alcance, impacto unico, aviso, vida y reinicio`.
4. **Ensayo en Azahar (`azahar_libretro.dll` + `boot.3dsx` de M4)**:
   - Directorio de ensayo y capturas: `artifacts/m5-art/azahar-verify/` (`azahar-m5-probe.ps1`, `693` cuadros ejecutados).
   - Métricas registradas en el HUD: `Formas 6 | carga 1360.06 ms`, `Texturas 2359296 bytes`, `Animacion CVAN | 47 cuadros`, `Piezas 4 | pico 4`, `Media 16.71 ms | 59.8 FPS | max 16.71 ms`.
   - Secuencia verificada visualmente en las capturas PNG: reposo (`spawn.png`), carrera (`run.png`), preparación y tajo del jugador (`player-windup.png`, `attack-right.png`), reacción de impacto (`target-hit.png`), aviso ámbar con maza y brasas (`counter-warning.png`), contraataque activo (`counter-active.png`), derrota derrumbada en `0/3` (`target-defeat.png`), restauración completa con **SELECT** (`select-reset.png`), deslizamiento (`dash.png`), salto y aterrizaje en plataforma a `Y = 136.0` (`jump.png`, `platform.png`), alineación de cajas y colisiones con **X** (`overlay-on.png`) y salida con **START** (`after-start.png`).

---

## 7. Cruce Final con el Binario Actualizado de Codex

Cuando Codex entregue el binario `cvstodia-m4.3dsx` actualizado con la corrección del HUD de M5, basta con re-empaquetar pasando su ruta en `--executable` (o sustituir `boot.3dsx` dentro de `3ds/cvstodia-m5/`):

```powershell
python -m converters.cvstodia_conv.cli m5-pack-sd `
  ..\artifacts\m5-art\complete-src\pack_manifest.json `
  ..\artifacts\m5-art `
  --executable <ruta-al-nuevo-cvstodia-m4.3dsx> `
  --sd-subdir 3ds/cvstodia-m5 `
  --zip ..\artifacts\m5-art\cvstodia-m5-sd.zip
```
