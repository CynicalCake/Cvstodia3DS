# Conversión de Sprite M1 (`CVSM` + `sprite.t3x`)

> **Estado**: Verificado sobre la build Steam `20206233` (`E:\SteamLibrary\steamapps\common\Blasphemous\Blasphemous_Data`) y sobre el fixture sintético de [docs/M1.md](../M1.md).  
> **Fecha**: 2026-12-12  
> **Nota de propiedad intelectual**: Las imágenes `.png`, metadatos `.yaml`/`.json` extraídos y los paquetes derivados de la muestra real residen **exclusivamente en `local-assets/m1/`**, fuera de Git.

---

## 1. Pasos en la GUI de AssetRipper (`2.0.0.0`) para Extraer un Solo Frame

Herramienta verificada: `E:\Proyectos\3ds-ports\Herramientas\AssetRipper\AssetRipper.GUI.Free.exe` (versión `2.0.0.0`, interfaz web local).

1. **Abrir AssetRipper** (`AssetRipper.GUI.Free.exe`); se abrirá la interfaz web en el navegador (`http://127.0.0.1:<puerto>`).
2. En el menú superior, ir a **`File -> Open Folder`** y seleccionar `E:\SteamLibrary\steamapps\common\Blasphemous\Blasphemous_Data` en modo solo lectura. Esperar a que finalice la carga (~2–5 min; el log registra `Finished processing assets`). **No usar `Export -> Export All Files`**.
3. Pulsar **`View Loaded Files`** → sección **`Bundles`** → **`data.unity3d`** → sección **`Collections`** → **`resources.assets`**.
4. En la lista de activos de `resources.assets`, localizar el `Sprite` (Class ID `213`) deseado del Penitente, por ejemplo **`penitent_guardSlide_back_to_idle_0`** (`Path ID: 2597`).
5. Abrir el activo y guardar **únicamente** sus dos archivos individuales en `E:\Proyectos\3ds-ports\cvstodia3ds\local-assets\m1\raw\`:
   - Pestaña **`Image`**: pulsar sobre la vista previa o usar el enlace **`Save Raw Data`** / descarga `.png` → guarda el `Texture2D` asociado (`512 × 384` RGBA).
   - Pestaña **`Yaml`**: pulsar **`Save`** → guarda el descriptor `.yaml` del `Sprite` con `m_Rect`, `m_Pivot` y `m_PixelsToUnits`.
6. Cerrar AssetRipper (`Ctrl+C` en consola / cerrar ventana).

### Hallazgo verificado sobre convención de coordenadas en AssetRipper 2.0.0
Al abrir un `Sprite` (`Class ID 213`) en AssetRipper `2.0.0.0` (con `SpriteExportMode: Yaml`), la pestaña **`Image`** entrega la hoja completa del **`Texture2D` padre** (`m_RD.texture`, `512 × 384`), mientras que el **`Yaml`** describe el frame individual mediante:
- `m_Rect`: rectángulo del frame en **coordenadas bottom-left (`+Y` hacia arriba)** dentro de la hoja (`512 × 384`).
- `m_Pivot`: pivote **normalizado `[0..1]` relativo a `m_Rect`**, también en **origen bottom-left (`+Y` hacia arriba)**.
- `m_PixelsToUnits`: `32`.

Para convertir a **`CVSM`** (origen **top-left**, píxeles relativos al frame original `orig_w × orig_h`, **`+Y` hacia abajo**):
1. Extraer la subimagen `m_Rect` de la hoja `(W, H)`: `x0 = round(m_Rect.x)`, `y0 = round(H - (m_Rect.y + m_Rect.height))`, `orig_w = round(m_Rect.width)`, `orig_h = round(m_Rect.height)`.
2. Recortar el bounding box alfa no transparente `(crop_x, crop_y, crop_w, crop_h)` dentro de `orig_w × orig_h` (verificando 0 píxeles fuera de `m_Rect`).
3. Transformar el pivote preservando la posición exacta de `uvTransform` respecto a `(x0, y0)`:
   - `pivot_x = (m_Rect.x + m_Pivot.x * m_Rect.width) - x0`
   - `pivot_y = (H - (m_Rect.y + m_Pivot.y * m_Rect.height)) - y0`

---

## 2. Muestra Real Verificada del Penitente (`BuildID 20206233`)

| Campo | Valor verificado |
|---|---|
| **Steam AppID / BuildID** | `774361` / `20206233` |
| **Colección / Path ID** | `resources.assets` / `PathID 2597` (`Sprite`, `m_RD.texture PathID 240`) |
| **Nombre (`m_Name`)** | `penitent_guardSlide_back_to_idle_0` |
| **Hoja `Texture2D` exportada** | `512 × 384` RGBA |
| **`m_Rect` (Unity bottom-left)** | `x = 36.076122`, `y = 270.0761`, `width = 59.84776`, `height = 65.91097` |
| **Tamaño original del frame (`orig_w × orig_h`)** | `60 × 66` px (borde de 1 px alrededor sin píxeles opacos) |
| **Recorte alfa (`crop_x, crop_y, crop_w, crop_h`)** | `(2, 2, 56, 62)` px |
| **Pivote Unity (`m_Pivot`, bottom-left norm)** | `(0.65137064, 0.030742817)` |
| **Pivote `CVSM` (`pivot_x, pivot_y`, top-left px)** | `(39.059196, 63.897610)` (anclado en los pies) |
| **PPU (`m_PixelsToUnits`)** | `32.0` |
| **Desplazamiento de dibujo (`crop - pivot`)** | `(-37.059196, -61.897610)` |
| **`sprite.cvsm` (32 bytes, hex)** | `4356534d010000003c0042000200020038003e009e3c1c4227977f4200000042` |
| **SHA-256 `sprite.cvsm`** | `2CC09BA1F8506CC5F7E9E196AB7058D605D2957690E25C275908CD5F02560AFA` |
| **`sprite.t3x` (`tex3ds -f rgba8 -z none`)** | `16,405` bytes (`64 × 64` RGBA8 + cabecera 21 B), SHA-256 `D980E10A9E951766C20AACD3003A61852F342CF0FF6A84896644589860C78891` |
| **Ubicación local (fuera de Git)** | `local-assets/m1/out_penitent/` |

---

## 3. Comando Reproducible de Conversión (Muestra Real y Fixture Sintético)

El mismo subcomando `m1-sprite` del paquete [converters/cvstodia_conv](file:///e:/Proyectos/3ds-ports/cvstodia3ds/antigravity-workspace/converters/cvstodia_conv/m1_sprite.py) recorta el PNG, valida y genera `sprite.cvsm` (32 bytes) e invoca `tex3ds -f rgba8 -z none -o sprite.t3x frame.png` (vía `Ubuntu` WSL `tex3ds v2.3.0` si `tex3ds` no está en el `PATH` nativo):

```powershell
# Desde E:\Proyectos\3ds-ports\cvstodia3ds\antigravity-workspace

# A) Muestra real del Penitente (rutas locales fuera de Git)
python -m converters.cvstodia_conv.cli m1-sprite `
  ..\local-assets\m1\raw\penitent_guardSlide_back_to_idle_0.png `
  ..\local-assets\m1\real_meta.json `
  ..\local-assets\m1\out_penitent

# B) Fixture sintético de docs/M1.md (mismo comando m1-sprite)
python -m converters.cvstodia_conv.cli m1-synthetic ..\local-assets\m1\out_synthetic
python -m converters.cvstodia_conv.cli m1-sprite `
  ..\local-assets\m1\out_synthetic\synthetic_frame.png `
  ..\local-assets\m1\out_synthetic\synthetic_meta.json `
  ..\local-assets\m1\out_synthetic

# Inspección del descriptor binario
python -m converters.cvstodia_conv.cli inspect ..\local-assets\m1\out_synthetic\sprite.cvsm
```

---

## 4. Valores de Referencia del Fixture Sintético (para cruce con `engine`)

Según [docs/M1.md](../M1.md):
- **Frame original**: `16 × 24` RGBA
- **Recorte**: `(3, 5, 9, 13)` (`9 × 13` con esquinas asimétricas: rojo TL, verde TR, azul BL, amarillo BR, banda interior translúcida `alpha = 128`)
- **Pivote**: `(7.5, 22.0)` (top-left px), **PPU**: `32.0`
- **Desplazamiento esperado (`crop_origin - pivot`)**: **`(-4.5, -17.0)`**
- **`sprite.cvsm` (32 bytes exactos, little-endian, hex)**:
  ```text
  4356534d01000000100018000300050009000d000000f0400000b04100000042
  ```
  - SHA-256 `sprite.cvsm`: `D1B3C3C04FE0D3C59576BA375B3EBEA4C471FA2A8EC2CEF7396C37A9135C62E2`
  - `sprite.t3x`: `1,045` bytes (`16 × 16` RGBA8 + cabecera 21 B), SHA-256 `B9FF76B733D338161013FB6C96D77B96958E3AB1C2908DEEF488842A2FF7E30E`
  - Ubicación local: `local-assets/m1/out_synthetic/`
