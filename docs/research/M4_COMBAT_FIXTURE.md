# Fixture de Combate M4 — Blanco de Prueba y Contraataque Anunciado

> **Estado**: **Fase 1 entregada** (manifiesto determinista del blanco, cajas, vida, daño, tiempos a `60 Hz` y `8` casos esperados para el primer cruce con `engine/`). **Fase 2 pendiente** (clips sintéticos de aviso, golpe y reacción del blanco + ataque terrestre del jugador).
>
> **Fecha**: 2026-12-12
>
> **Base compartida**: [Alcance y encargos de M4](../M4.md) · [Geometría sintética `M3_Synthetic_Fixture`](M3_MOVEMENT_DATA.md#2-paquete-sintético-compartido-artifactsm3-syntheticroomcvco) (`artifacts/m3-synthetic/room.cvco`, SHA-256 `7481FD3FC7F14D8764A3BF8B7757C1C472CB581ED50B6325929BC89883E66547`).
>
> **Nota de almacenamiento**: El manifiesto generado reside fuera de Git en `artifacts/m4-combat/target_manifest.json`. Los generadores, el simulador de referencia y las pruebas unitarias quedan en la rama `research`.

---

## 1. Artefacto Generado y Comandos Reproducibles

- **Ruta del manifiesto**: `artifacts/m4-combat/target_manifest.json`
- **Tamaño exacto**: **`12 519` bytes**
- **SHA-256**: `9E537B0A86E3BAC649244621A10511C8CA4FB16EAF6F8B2F3E7F9B870D80B6C1`
- **Esquema**: `schema_version = 1`, `target.id = "m4_training_dummy"`, `8` casos verificados en simulación determinista a `60 Hz`.

Desde `E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace`:

```powershell
# 1) Generar y validar el manifiesto en artifacts/m4-combat/target_manifest.json
python -m converters.cvstodia_conv.cli m4-target-manifest ..\artifacts\m4-combat

# 2) Revalidar un manifiesto existente
python -m converters.cvstodia_conv.cli m4-validate-manifest ..\artifacts\m4-combat\target_manifest.json

# 3) Ejecutar todas las pruebas unitarias de conversores (M0..M4)
python -m pytest -v tests/converters/
```

Resultado verificado de `python -m pytest -v tests/converters/`: **`31 passed in 2.45s`** (incluidas las `6` pruebas de `tests/converters/test_m4_combat.py`).

---

## 2. Convenciones de Coordenadas y Simulación

- **Espacio**: píxeles de referencia a **`32.0` PPU**, eje **+X hacia la derecha** y **+Y hacia abajo** (idéntico a `CVLY` y `CVCO`).
- **Formato de caja**: `[x0, y0, x1, y1]` con `x0 < x1` e `y0 < y1`.
- **Resolución por orientación (`facing ∈ {-1, +1}`)**:
  - `facing = +1` (mirando a la derecha): `[feet_x + rx0, feet_y + ry0, feet_x + rx1, feet_y + ry1]`.
  - `facing = -1` (espejo horizontal): `[feet_x - rx1, feet_y + ry0, feet_x - rx0, feet_y + ry1]`.
- **Regla de impacto (`strict_open_interior`)**: dos cajas solapan si `ax0 < bx1` y `bx0 < ax1` y `ay0 < by1` y `by0 < ay1`. Tocar únicamente el borde (`ax1 == bx0` o `ay1 == by0`) **no** cuenta como impacto.
- **Paso temporal**: simulación fija a **`60 Hz`** (`1` paso ≈ `16.666667 ms`). Las duraciones se expresan en pasos exactos; las cifras en milisegundos son equivalencias informativas (`pasos × 1000 / 60`).

---

## 3. Especificación del Blanco (`m4_training_dummy`)

### 3.1 Posición, caja receptora y vida

| Campo | Valor | Notas / verificación |
|---|---|---|
| `id` | `"m4_training_dummy"` | Identificador fijo del blanco de prueba |
| `position_feet` | `[192.0, 192.0]` | Apoyado en el suelo plano de `M3_Synthetic_Fixture` (`y = 192`, tramo `x ∈ [0, 272)`), `128 px` al este del spawn `(64, 192)` |
| `initial_facing` | `-1` | Mira inicialmente a la izquierda, hacia el punto de aparición del jugador |
| `solid_collision` | `false` | Caja de daño independiente de la colisión sólida `CVCO` |
| `max_hp` | `3` | Vida inicial del blanco |
| `contact_damage` | `0` | Tocar la caja receptora del blanco no daña al jugador; solo daña la fase `active` del contraataque |
| `hurtbox_rel` | `[-12.0, -40.0, 12.0, 0.0]` | Caja receptora simétrica de `24 × 40` px respecto a `position_feet` |
| `hurtbox_world` | `[180.0, 152.0, 204.0, 192.0]` | Libre respecto a la plataforma superior (`x1 = 176`) y la rampa (`x0 = 272`) |

### 3.2 Contraataque anunciado (`counterattack`)

| Campo | Valor | Notas |
|---|---|---|
| `trigger` | `"on_nonlethal_hit_while_idle"` | Se dispara cuando recibe un golpe no letal (`hp > 0`) estando en `idle` |
| `face_attacker_on_trigger` | `true` | Al dispararse desde `idle`, orienta `facing = -1` si `player.x < target.x` o `+1` si `player.x > target.x` |
| `rehit_while_busy` | `"apply_damage_keep_phase_cancel_if_defeated"` | Un golpe posterior durante `hit_reaction`/`telegraph`/`active`/`recovery` resta vida sin reiniciar la fase; si `hp` llega a `0`, pasa inmediatamente a `defeated` y cancela el contraataque |
| `damage` | `1` | Daño aplicado al jugador por activación |
| `max_hits_per_activation` | `1` | Un único golpe aunque el solapamiento dure varios pasos |
| `hitbox_rel_right` | `[0.0, -32.0, 48.0, -4.0]` | Caja de ataque de `48 × 28` px (`36 px` de alcance más allá del borde de la caja receptora) |
| `hitbox_world_right` | `[192.0, 160.0, 240.0, 188.0]` | Caja activa cuando `facing = +1` |
| `hitbox_world_left` | `[144.0, 160.0, 192.0, 188.0]` | Caja activa cuando `facing = -1` |

#### Tiempos por fase del contraataque (`60 Hz`)

| Fase | Pasos (`60 Hz`) | Equivalencia aprox. | Comportamiento |
|---|---:|---:|---|
| `hit_reaction` | `6` | `100.00 ms` | Reacción al impacto inicial |
| `telegraph` | `24` | `400.00 ms` | Aviso visual legible antes del golpe (`hitbox` inactiva) |
| `active` | `8` | `133.33 ms` | `hitbox` activa; como máximo `1` impacto al jugador |
| `recovery` | `16` | `266.67 ms` | Recuperación post-golpe (`hitbox` inactiva) |
| **Ciclo completo** | **`54`** | **`900.00 ms`** | Regresa a `idle` al terminar `recovery` |

---

## 4. Perfil de Referencia del Jugador (`player_reference`)

Los siguientes valores se incluyen en `player_reference` como base determinista para validar el manifiesto (los valores de `spawn_feet` y el cuerpo base `16 × 32` px proceden de `M3_Synthetic_Fixture` / `engine/movement.h`; las cifras de vida, invulnerabilidad y tiempos del ataque terrestre son una propuesta de referencia que `engine/` puede adoptar o ajustar al integrar):

| Parámetro | Valor | Notas |
|---|---|---|
| `spawn_feet` | `[64.0, 192.0]` | Coincide con `room.cvco` sintético de M3 |
| `initial_facing` | `1` | Mira a la derecha en reposo inicial |
| `max_hp` | `5` | Vida inicial del jugador |
| `hurtbox_rel` | `[-8.0, -32.0, 8.0, 0.0]` | Caja receptora de `16 × 32` px independiente de la colisión de suelo |
| `invulnerability_steps` | `18` | `300.00 ms` de invulnerabilidad tras recibir daño |
| `ground_attack.button` | `"Y"` | Ataque terrestre según [docs/M4.md](../M4.md) |
| `ground_attack.damage` | `1` | Daño por golpe único |
| `ground_attack.max_hits_per_swing` | `1` | Máximo un impacto por espadazo aunque solape varios pasos |
| `ground_attack.hitbox_rel_right` | `[8.0, -30.0, 44.0, -6.0]` | Caja ofensiva frontal de `36 × 24` px |
| `ground_attack.phase_steps` | `startup: 4`, `active: 6`, `recovery: 10` | Total `20` pasos (`333.33 ms`) |

---

## 5. Casos Esperados Verificados (`expected_cases`)

Todos los casos están codificados en `target_manifest.json` y comprobados paso a paso con `simulate_m4_case`:

| ID del caso | Condición inicial / entradas (`60 Hz`) | Pasos de impacto | Resultado esperado |
|---|---|---|---|
| `hit_from_left_and_counterattack_once` | Jugador en `(156, 192)`, `facing = +1`, pulsa **Y** en paso `0` | Jugador→blanco `[4]`; blanco→jugador `[34]` | Golpe único pese a solapamiento en pasos `4..9` (`target_hp: 3→2`), `facing = -1`, `telegraph` en `10..33`, contraataque único en `34` pese a ventana `34..41` (`player_hp: 5→4`), vuelve a `idle` en paso `58` |
| `hit_from_right_and_counterattack_once` | Jugador en `(228, 192)`, `facing = -1`, pulsa **Y** en paso `0` | Jugador→blanco `[4]`; blanco→jugador `[34]` | Simetría por la derecha: gira el blanco a `facing = +1`, `target_hp = 2`, contraataque a derecha en `34` (`player_hp = 4`), `idle` en `58` |
| `miss_out_of_range_spawn` | Jugador en spawn `(64, 192)`, `facing = +1`, pulsa **Y** en paso `0` | `[]` / `[]` | Sin contacto; `player_hp = 5`, `target_hp = 3`, `target_state = "idle"` |
| `miss_out_of_range_left` | Jugador en `(124, 192)`, `facing = +1`, pulsa **Y** en paso `0` | `[]` / `[]` | La hitbox `[132, 162, 168, 186]` queda `12 px` a la izquierda de `x0 = 180` |
| `miss_out_of_range_right` | Jugador en `(260, 192)`, `facing = -1`, pulsa **Y** en paso `0` | `[]` / `[]` | La hitbox `[216, 162, 252, 186]` queda `12 px` a la derecha de `x1 = 204` (sobre suelo plano antes de la rampa en `272`) |
| `counterattack_evade_during_telegraph` | Jugador en `(156, 192)`, **Y** en `0`, se retira a `(124, 192)` en paso `25` | Jugador→blanco `[4]`; blanco→jugador `[]` | Evade durante el aviso (`telegraph`); `player_hp = 5`, `target_hp = 2`, `target_state = "idle"` |
| `target_defeat_cancels_counterattack` | Jugador en `(156, 192)`, **Y** en pasos `0`, `60`, `80` y `100` | Jugador→blanco `[4, 64, 84]`; blanco→jugador `[34]` | El tercer golpe en paso `84` (durante `telegraph` tras el segundo golpe) reduce `target_hp` a `0`, pasa a `defeated`, cancela el contraataque antes del paso `94` y el cuarto ataque no reduce por debajo de `0` |
| `reset_select_restores_initial_state` | Jugador en `(228, 192)`, `facing = -1`, **Y** en `0`, **SELECT** en paso `36` | Jugador→blanco `[4]`; blanco→jugador `[34]` | **SELECT** en medio de `active` e invulnerabilidad restaura `player_feet = (64, 192)`, `player_facing = +1`, `player_hp = 5`, `target_hp = 3`, `target_state = "idle"`, `target_facing = -1` y `last_hit_result = "none"` |

---

## 6. Plan de Clips Sintéticos (Fase 2)

Los clips sintéticos del blanco reutilizarán el pipeline `clip_manifest.json` + `sheet.png` (`32.0` PPU, `+Y` abajo) con el presupuesto exacto de pasos de `target.planned_clips`:

| Estado / clip | Bucle (`loop`) | Presupuesto (`pasos` a `60 Hz`) | Propósito visual en consola |
|---|---|---:|---|
| `idle` | `true` | continuo | Silueta base neutra mirando según `facing` |
| `hit_reaction` | `false` | `6` (`100 ms`) | Destello y retroceso breve al recibir daño |
| `telegraph` | `false` | `24` (`400 ms`) | Aviso claro de carga antes del golpe |
| `active` | `false` | `8` (`133.33 ms`) | Estocada / barrido frontal coincidente con `hitbox_rel_right` |
| `recovery` | `false` | `16` (`266.67 ms`) | Retracción tras el contraataque |
| `defeated` | `false` | estado final | Pose abatida tras `hp == 0` |
