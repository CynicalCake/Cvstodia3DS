# M0 Handoff & Registro de Evidencia — Antigravity (`research`)

> **Rama**: `research` (`antigravity-workspace`)  
> **Fecha**: 2026-12-12  
> **Referencia HK3DS verificada**: `2425ca1c789df591b65e468b56dc8c8b1b96cd5d` (`git rev-parse HEAD`)

La revisión conjunta localizó las herramientas ya extraídas y acordó el contrato del primer sprite. Véanse el [estado actualizado](../STATUS.md) y el [encargo de M1](../M1.md).

---

## 1. Resumen de Entregables Producidos

1. [ASSET_INVENTORY.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/research/ASSET_INVENTORY.md) — Inventario de build Steam, Unity `2017.4.40f1`, `data.unity3d`, `1,970` escenas, `28,682` objetos en `resources.assets`, `.resource` MP4/FSB5 y `9` bancos FMOD.
2. [BLASPHEMOUS_INTERNALS.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/research/BLASPHEMOUS_INTERNALS.md) — Arquitectura interna de clases, Mecanim, `CreativeSpore.SmartColliders`, `ProCamera2D`, `PlayMaker` + `NodeCanvas` + `EnemyAction`, `FMODUnity`, `I2.Loc` y `PersistentManager`.
3. [FIRST_ROOM.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/research/FIRST_ROOM.md) — Desglose de `D17Z01S01` (`_MAIN`, `_LAYOUT`, `_DECO`, `_LOGIC`, `_AUDIO`), dimensiones `60.0×44.0` u (`1920×1408` px), cámara `640×360` (`orthoSize=5.625` a `32 PPU`) y prefab `core/penitent`.
4. [HK3DS_PIPELINE.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/research/HK3DS_PIPELINE.md) — Auditoría técnica de herramientas, formatos (`HKZ1`, `HKSP`, `HKRM`, `HKL2`), licencia `MIT` y runtime de HK3DS.
5. [COMPATIBILITY_MATRIX.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/research/COMPATIBILITY_MATRIX.md) — Matriz de reutilización/adaptación y evaluación de resoluciones (`400×240`, `400×225`, `1:1` 32 PPU y `800×225` wide mode).
6. [CONVERSION-DRAFT.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/CONVERSION-DRAFT.md) — **Borrador** de contratos `CVSP` v1 (M1) y `CVRM` v1 (M2) pendiente de acuerdo con Codex.
7. Prototipo sintético y pruebas unitarias:
   - `converters/cvstodia_conv/__init__.py`
   - `converters/cvstodia_conv/formats.py`
   - `converters/cvstodia_conv/cli.py`
   - `tests/converters/test_sprite_converter.py`
   - `tests/converters/test_room_converter.py`

---

## 2. Evidencia Ejecutada (Comandos y Resultados Reales)

Todos los scripts de inspección de activos propietarios residen **exclusivamente fuera de Git** en `E:\Proyectos\3ds-ports\cvstodia3ds\local-assets\research\`. La instalación de Steam no fue modificada en ningún momento.

| Verificación | Comando / Herramienta | Resultado observado |
|---|---|---|
| Commit HK3DS | `git -C references\HK3DS rev-parse HEAD` | `2425ca1c789df591b65e468b56dc8c8b1b96cd5d` |
| Steam AppManifest | Lectura de `E:\SteamLibrary\steamapps\appmanifest_774361.acf` | `appid=774361`, `buildid=20206233`, `SizeOnDisk=1085620761`, 5 depots |
| Versión Unity | `VersionInfo` de `Blasphemous.exe` + cabecera `data.unity3d` | `2017.4.40f1` (`2017.4.40.7214086`), backend Mono (`Managed/` + `Mono/`) |
| Directorio `data.unity3d` | Script local Python (`inspect_blasphemous.py`) | `UnityFS` v6 LZ4HC, `47,949` bloques, `6,284,733,048` B descomprimidos, `3,944` nodos, `m_EnableTypeTree=False` |
| Escenas y scripts | Script local Python (`analyze_inventory.py`) | `1,970` escenas (`393×5` aditivas + `5`), `4,556` `MonoScript`s, `TagManager` tags/layers/sortingLayers, `Physics2D=(0, -9.81)` |
| Metadatos Managed | PowerShell `.NET ReflectionOnlyLoadFrom` (`inspect_assemblies.ps1`) | `Assembly-CSharp`: `1,285` tipos; `Assembly-CSharp-firstpass`: `2,447` tipos; `PlayMaker`: `101` tipos |
| Primera sala y Penitente | Scripts locales (`inspect_first_room.py`, `inspect_penitent_fast.py`, `inspect_penitent_prefab.py`) | `GenericElements` cámaras (`orthoSize=180` / `5.625`), `D17Z01S01` (`60×44u`), `core/penitent` (`PID 16505`), `Player` `AnimatorController`, `PPU=32.0` (`489/500`) |
| Pruebas sintéticas (`pytest`) | `python -m pytest tests/converters -v` | **`5 passed in 0.18s`** (`test_room_converter.py`: 2; `test_sprite_converter.py`: 3) |
| Smoke test CLI sintético | `python -m converters.cvstodia_conv.cli sprite|room|inspect ...` | Generó `syn.cvsp` (`1128` B) y `syn.cvrm` (`128` B) en `local-assets/research/smoke_out/` e inspeccionó ambos sin errores |

---

## 3. Herramientas Verificadas vs. Faltantes en `tools/`

- **Disponibles actualmente**:
  - `Python 3.12.10` (con `numpy 2.4.5`, `pillow 10.2.0`, `PyYAML 6.0.2`, `pytest 9.1.1`)
  - `Git`, `.NET` Runtimes `6.0 / 8.0 / 10.0` (sin `.NET SDK` instalado)
  - `tools/` está **vacío** actualmente.
- **Faltantes (requieren permiso explícito del usuario antes de descargar/instalar)**:
  1. **AssetRipper** (imprescindible para reconstruir `MonoBehaviour` sin TypeTrees, extraer PNGs, `AnimationClip`s y escenas `.unity` YAML completas):
     - Descarga oficial: `https://github.com/AssetRipper/AssetRipper/releases`
  2. **ILSpy / `ilspycmd`** (imprescindible en M1/M2 para inspeccionar lógica de movimiento, `PlatformCharacterController`, `PenitentSword` y máquinas de estados C#):
     - Descarga oficial: `https://github.com/icsharpcode/ILSpy/releases` (GUI Windows o herramienta CLI; `ilspycmd` requiere .NET SDK o binario autocontenido).
  3. **Azahar (emulador 3DS)** (para verificación en PC antes de hardware real):
     - Descarga oficial: `https://azahar-emu.org/pages/download/` (repo `https://github.com/azahar-emu/azahar/releases`).
  4. **vgmstream / FMOD Bank Extractor** (opcional para M2/audio, extracción de `.bank` de FMOD Studio):
     - Descarga oficial `vgmstream`: `https://github.com/vgmstream/vgmstream/releases`.

> **Solicitud**: No se descargó ni instaló ninguna herramienta externa en M0. Se solicita autorización del usuario para instalar AssetRipper, ILSpy y Azahar en `E:\Proyectos\3ds-ports\cvstodia3ds\tools\` al iniciar la fase de extracción real.

---

## 4. Incertidumbres y Riesgos Identificados

1. **`m_EnableTypeTree = False` en `data.unity3d`**: Sin AssetRipper no es posible leer los campos custom de `MonoBehaviour` (ej. transiciones/variables internas de los `PlayMakerFSM` de `D17Z01S01_LOGIC`, límites exactos de `CameraNumericBoundaries`, destino exacto de `Door` ni tablas `I2Languages`).
2. **Tamaño de `resources.assets` (~2.42 GiB descomprimido)**: Decomprimir `data.unity3d` completo en Python puro es lento (~60–100 s para 2.59 GB) y genera un volumen alto de archivos temporales; la extracción real debe usar AssetRipper (C# nativo) o un descompresor nativo (`lz4` C-binding) y escribir en `local-assets/` vigilando espacio e I/O del disco externo `E:`.
3. **Sistema híbrido `PlayMaker` + `NodeCanvas` + C# (`EnemyAction`/`SmartColliders`)**: A diferencia de HK3DS (casi todo `PlayMakerFSM`), en Blasphemous el jugador y los enemigos dependen fuertemente de código C# (`CreativeSpore.SmartColliders`, `EnemyAction`, `StateMachine`) y `NodeCanvas`.
4. **Rampas (`Slope`) y plataformas One-Way (`GEO_BlockOWD`)**: El formato de colisión de HK3DS (grid booleano de 1 bit/celda) no representa rampas diagonales suaves ni plataformas atravesables; por eso `CONVERSION-DRAFT.md` propone `ColliderRecord` tipado (`SOLID_AABB`, `ONEWAY_*`, `SLOPE_*`, `CLIFF_LEDGE`).
5. **FMOD Studio (`.bank`, ~411 MB total)**: `BackgroundLayer.bank` (152 MB) y `Master Bank.bank` (81 MB) contienen audio dinámico por eventos/capas que deberá convertirse a `.ogg`/`.pcm` y mapearse sin FMOD nativo en 3DS.

---

## 5. Preguntas Concretas para Codex (`engine/` & `platform/`)

Para cerrar el contrato de M1 (un sprite animado en hardware real) y preparar M2 (una habitación):

1. **Swizzle PICA200 y formato de píxel en M1**: ¿`engine/` espera las páginas de `.cvsp` ya ordenadas en tiles **Morton `8×8`** (`flags & 1 == 1`) y en **`RGBA5551`** (`2` B/px), o prefiere `RGBA8` / conversión en tiempo de carga durante M1?
2. **Resolución y Viewport objetivo**: Ante el nativo **`640×360` (`32 PPU`, `16:9`)** de Blasphemous, ¿adoptamos **`400×225` letterbox 16:9** (`20.0 PPU` pantalla, escala `0.625×`), **`400×240`** con clamps verticales, o soporte dual hacia **`800×225` (wide mode New 3DS)** como HK3DS HD?
3. **Soporte de `ColorPaletteSwapper`**: ¿M1/M2 necesitará soporte para paletas `INDEXED_8 + PaletteRecord` (`256×RGBA8`), o pre-horneamos las variantes de paleta del Penitente offline en `converters/` para simplificar el renderer inicial en Citro2D?
4. **Representación de arte de sala en M2 (`D17Z01S01`)**: ¿Implementará `engine/` un caché de tiles horneados `128×128` (`zlib` por tile estilo `HKL2`) desde el inicio, o prefiere para el primer hito de habitación (`1920×1408` px) páginas `.cvsp`/tileset sin streaming por tile?
5. **Tiempos de animación Mecanim**: En `AnimStepRecord`, ¿es cómodo trabajar con **`duration_ms` (`u16`)** por keyframe (soporta pasos irregulares de Unity `AnimationClip`), o prefiere `f32` segundos?
6. **Colisiones de M2**: ¿Le resulta práctico a `engine/` consumir la lista de `ColliderRecord` (`SOLID_AABB`, `ONEWAY_UP`, `SLOPE_RIGHT/LEFT`, `CLIFF_LEDGE`) directamente, o necesita además un grid espacial acelerado precalculado por el conversor?

---

## 6. Actualización M1 — Muestra del Penitente, `CVSM` + `sprite.t3x` y Fixture Sintético

Tras incorporar `main` (`145f2a0`) y leer [docs/M1.md](../M1.md), se implementó y validó el conversor M1 ([M1_SPRITE_CONVERSION.md](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/docs/research/M1_SPRITE_CONVERSION.md)):

- **Conversor y CLI**: [m1_sprite.py](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/converters/cvstodia_conv/m1_sprite.py), subcomandos `m1-sprite`, `m1-synthetic` e `inspect` en [cli.py](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/converters/cvstodia_conv/cli.py), invocando `tex3ds -f rgba8 -z none` en WSL `Ubuntu` (`tex3ds v2.3.0`).
- **Pruebas unitarias sintéticas**: [test_m1_sprite.py](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/tests/converters/test_m1_sprite.py) — `10 passed` en `pytest` (incluyendo ejecución real de `tex3ds`).
- **Datos compartidos con `engine` (verificados)**:
  - **Fixture sintético** (`16×24`, recorte `(3,5,9,13)`, pivote `(7.5,22.0)`, PPU `32`, offset `(-4.5,-17.0)`):
    - `sprite.cvsm` (32 B hex): `4356534d01000000100018000300050009000d000000f0400000b04100000042`
    - `sprite.t3x`: `1,045` B (SHA-256 `B9FF76B733D338161013FB6C96D77B96958E3AB1C2908DEEF488842A2FF7E30E`)
  - **Muestra real del Penitente** (BuildID `20206233`, `resources.assets` `PathID 2597` `penitent_guardSlide_back_to_idle_0`, extraída vía `AssetRipper.GUI.Free.exe` `2.0.0.0`, guardada fuera de Git en `local-assets/m1/out_penitent/`):
    - Original `60×66`, recorte `(2, 2, 56, 62)`, pivote top-left `(39.059196, 63.897610)` (desde Unity `m_Pivot=(0.65137064, 0.030742817)`), PPU `32.0`, offset `(-37.059196, -61.897610)`.
    - `sprite.cvsm` (32 B hex): `4356534d010000003c0042000200020038003e009e3c1c4227977f4200000042` (SHA-256 `2CC09BA1F8506CC5F7E9E196AB7058D605D2957690E25C275908CD5F02560AFA`).
    - `sprite.t3x`: `16,405` B (SHA-256 `D980E10A9E951766C20AACD3003A61852F342CF0FF6A84896644589860C78891`).
