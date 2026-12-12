# Inventario de Recursos y Estructura — Blasphemous (Steam)

> **Estado**: Verificado sobre la instalación local de Steam (solo lectura, sin modificaciones).  
> **Fecha**: 2026-12-12

---

## 1. Instalación de Steam y Versionado (Verificado)

- **Ruta de instalación**: `E:\SteamLibrary\steamapps\common\Blasphemous`
- **Manifiesto Steam**: `E:\SteamLibrary\steamapps\appmanifest_774361.acf`
  - `appid`: `774361`
  - `buildid`: `20206233`
  - `SizeOnDisk`: `1,085,620,761` bytes (~1.01 GiB)
  - Depots instalados: `774362` (base, ~895 MB), `774365` (`dlcappid` `1143853`), `1143850` (~173.7 MB, `dlcappid` `1143850`), `1143851` (~10.7 MB, `dlcappid` `1143851`), `1143854` (~5.8 MB).
- **Motor Unity**: `2017.4.40f1` (`ProductVersion` / `FileVersion`: `2017.4.40.7214086` en `Blasphemous.exe` y `UnityPlayer.dll`; cabecera `UnityFS`: `2017.4.40f1`).
- **Compañía / Producto (`app.info`)**: `TheGameKitchen` / `Blasphemous`.
- **Backend de scripting**: **Mono** (carpeta `Blasphemous_Data/Mono/` y `Blasphemous_Data/Managed/` presentes; sin `GameAssembly.dll` ni metadatos IL2CPP).

---

## 2. Estructura de `Blasphemous_Data/`

### 2.1 Archivos raíz y streams `.resource`

| Archivo / Carpeta | Tamaño (bytes) | Formato / Propósito verificado |
|---|---:|---|
| `data.unity3d` | `182,050,510` | Contenedor `UnityFS` v6 (`flags=0x43`, compresión LZ4/LZ4HC) |
| `resources.resource` | `35,264` | Cabecera `FSB5` (FMOD Sample Bank embebido para audio Unity residual) |
| `sharedassets78.resource` | `7,183,787` | MP4 (`ftypmp42`) — vídeo/cinemática |
| `sharedassets126.resource` | `46,383,181` | MP4 (`ftypmp42`) |
| `sharedassets193.resource` | `3,667,442` | MP4 (`ftypmp42`) |
| `sharedassets235.resource` | `14,004,612` | MP4 (`ftypmp42`) |
| `sharedassets355.resource` | `27,414,080` | MP4 (`ftypmp42`) |
| `sharedassets690.resource` | `15,141,911` | MP4 (`ftypmp42`) |
| `sharedassets1075.resource` | `22,446,401` | MP4 (`ftypmp42`) |
| `sharedassets1205.resource` | `58,080,547` | MP4 (`ftypmp42`) |
| `sharedassets1220.resource` | `8,962,081` | MP4 (`ftypmp42`) |
| `sharedassets1491.resource` | `9,526,819` | MP4 (`ftypmp42`) |
| `DLC/digital_deluxe_dlc` | `3,018` | Marcador/paquete DLC |

### 2.2 `StreamingAssets/` — Bancos FMOD Studio

Todos los archivos `.bank` tienen cabecera `RIFF ... FEV FMT ` (FMOD Studio Bank):

| Archivo | Tamaño (bytes) | Tamaño aprox. |
|---|---:|---:|
| `BackgroundLayer.bank` | `159,460,288` | 152.1 MiB |
| `Master Bank.bank` | `84,767,552` | 80.8 MiB |
| `BossMusic.bank` | `69,819,904` | 66.6 MiB |
| `VoiceOver_EN.bank` | `45,928,352` | 43.8 MiB |
| `VoiceOver_ES.bank` | `39,836,352` | 38.0 MiB |
| `CutScenes.bank` | `6,410,976` | 6.1 MiB |
| `KeyEvents.bank` | `5,011,136` | 4.8 MiB |
| `Master Bank.strings.bank` | `48,302` | 47.2 KiB |
| `Voices.bank` | `2,870` | 2.8 KiB |

> **Total audio FMOD**: ~`411.3 MB` (`~392.2 MiB`), separado del contenedor `data.unity3d`.

### 2.3 Plugins nativos (`Blasphemous_Data/Plugins/`)

- `fmodstudio.dll`, `fmodstudiol.dll` (FMOD Studio runtime + logging)
- `steam_api64.dll`, `EOSSDK-Win64-Shipping.dll`, `Galaxy64.dll`, `GalaxyCSharpGlue.dll` (SDKs de plataforma)
- `AVProMovieCapture.dll`, `gvraudio.dll`, `resonanceaudio.dll`

---

## 3. Anatomía de `data.unity3d` (`UnityFS`)

- **Formato**: `UnityFS`, versión de archivo `6`, `unity_ver="5.x.x"`, `unity_rev="2017.4.40f1"`.
- **Compresión**: `flags=0x43` (`comp_type=3`, LZ4HC por bloques).
- **Bloques**: `47,949` bloques.
  - Tamaño comprimido de datos: `181,872,643` bytes (~173.4 MiB) + directorio `177,817` bytes.
  - Tamaño descomprimido total: **`6,284,733,048` bytes (~5.85 GiB)**.
- **Nodos internos**: `3,944` archivos serializados:
  - `1,970` escenas (`level0` .. `level1969`)
  - `1,970` archivos de recursos por nivel (`sharedassets0.assets` .. `sharedassets1969.assets`)
  - `globalgamemanagers` (`1,751,416` bytes)
  - `globalgamemanagers.assets` (`2,788,716` bytes)
  - `Resources/unity_builtin_extra` (`334,844` bytes)
  - `resources.assets` (`2,594,347,548` bytes = **~2.42 GiB** sin comprimir)

> **Nota crítica para herramientas**: En todos los `SerializedFile` inspeccionados (`globalgamemanagers`, `globalgamemanagers.assets`, `resources.assets` y escenas `level*`), **`m_EnableTypeTree` es `False`**. Unity eliminó los TypeTrees al compilar la build de distribución. Las clases nativas de Unity (`GameObject`, `Transform`, `Sprite`, `Texture2D`, `BoxCollider2D`, `Camera`, etc.) conservan layout binario fijo de Unity `2017.4`, pero los campos serializados personalizados de `MonoBehaviour` (CID `114`) requieren reconstrucción de esquema vía **AssetRipper** + `Assembly-CSharp.dll`.

---

## 4. Escenas (`BuildSettings`, 1,970 entradas)

Cada sala jugable y el menú principal están divididos en **5 sub-escenas aditivas**:

| Sufijo | Cantidad | Rol verificado en `D17Z01S01` y `MainMenu` |
|---|---:|---|
| `_MAIN` | 393 | Raíz de escena, `BundleLoader`, `DebugSpawn` |
| `_LAYOUT` | 393 | Geometría colisionable (`GEO_Block`, `Slope`, `CliffLede`, `LayoutElement`) |
| `_DECO` | 393 | Arte visual estático y capas parallax (`ParallaxController`, `SpriteRenderer`s) |
| `_LOGIC` | 393 | `LevelInitializer`, puertas (`Door`), interactuables, cámaras, `PlayMakerFSM`, enemigos |
| `_AUDIO` | 393 | `SceneAudio`, emisores globales (`AU_GlobalEmitter`) |
| Sin sufijo / Plataforma | 5 | `Landing.unity`, `GenericElements.unity`, `Preload_Windows/OSX/Linux.unity` |
| **Total** | **1,970** | `393 × 5 + 5 = 1,970` (**392 salas** + `MainMenu` + 5 escenas base) |

### Distribución por distritos (`#CVSTODIA`, sub-escenas / 5 = salas)

| Distrito | Sub-escenas | Salas aprox. |
|---|---:|---:|
| `D01 - Feudal District` | 360 | 72 |
| `D02 - Convent District` | 230 | 46 |
| `D03 - Inverted Bell District` | 205 | 41 |
| `D04 - Prima Church District` | 180 | 36 |
| `D05 - Forbidden Knowledge District` | 205 | 41 |
| `D06 - Roofs District` | 130 | 26 |
| `D07 - Cathedral District` | 25 | 5 |
| `D08 - Bridge` | 40 | 8 |
| `D09 - Walls` | 70 | 14 |
| `D13 - The Lake` | 5 | 1 |
| `D14 - Dream Sea` | 15 | 3 |
| `D17 - Brotherhood of the Penitent One` | 90 | 18 |
| `D18 - Moonchild` | 5 | 1 |
| `D19 - Confessor Arena` | 35 | 7 |
| `D20 - Maze of the Sleepers` | 135 | 27 |
| `D21 - Amanecidas Room` | 20 | 4 |
| `D22 - Boss Rush` | 100 | 20 |
| `D22 - Endless Processions` | 5 | 1 |
| `D23 - Miriam Challenges` | 25 | 5 |
| `D25 - Demake` | 80 | 16 |

---

## 5. Distribución de Objetos en `resources.assets` y `globalgamemanagers.assets`

### `globalgamemanagers.assets` (`4,563` objetos)
- **`MonoScript` (CID 115)**: `4,556` scripts indexados:
  - `Assembly-CSharp-firstpass.dll`: `2,171`
  - `Assembly-CSharp.dll`: `1,993`
  - `PlayMaker.dll`: `90`
  - `UnityEngine.UI.dll`: `82`
  - `Rewired_Core.dll`: `37`
  - `TextMeshPro-2017.3-Runtime.dll`: `36`
  - Otros (`Timeline`, `Networking`, `Sirenix`, `DOTween`, etc.): `147`

### `resources.assets` (`28,682` objetos)
- `Sprite` (CID 213): `13,879`
- `MonoBehaviour` (CID 114): `4,891`
- `GameObject` (CID 1): `2,514`
- `Transform` (CID 4): `1,978`
- `AnimationClip` (CID 74): `1,143`
- `Texture2D` (CID 28): `969` (muestra escaneada completa: `888` en formato `4` = `RGBA32`, `51` en `3` = `RGB24` —incluyendo LUTs de paleta `256×1`—, `13` en `1` = `Alpha8`, `9` en `12` = `DXT5`, `7` en `10` = `DXT1`, `1` en `17` = `ETC2_RGB` o similar)
- `SpriteRenderer` (CID 212): `578`
- `RectTransform` (CID 224): `536`
- `Animator` (CID 95): `426`
- `CanvasRenderer` (CID 222): `409`
- `BoxCollider2D` (CID 61): `330`
- `Rigidbody2D` (CID 50): `191`
- `AnimatorController` (CID 91): `186`
- `Material` (CID 21): `130`
- `CircleCollider2D` (CID 58): `102`
- `AnimatorOverrideController` (CID 221): `89`
- `PolygonCollider2D` (CID 60): `75`
- `ParticleSystem` / `Renderer` (198/199): `59` / `59`
- `Shader` (CID 48): `51`
- `Font` (CID 128): `14`
- `TextAsset` (CID 49): `9`
- `AudioClip` (CID 83): `1` (el audio principal reside en los `.bank` de FMOD)

### `ResourceManager` (`1,115` rutas en `globalgamemanagers`)
Prefijos principales: `dialog` (`448`), `inventory` (`208`), `teleport` (`76`), `fmodcatalogs` (`70`), `sharedcommands` (`46`), `maps` (`43`), `fonts & materials` (`19`), `skill` (`17`), `tutorial` (`17`), `palettes` (`15`), `shaders` (`13`), `prefabs` (`10`), `core/penitent` (`1`).

---

## 6. Ensamblados Managed (`Blasphemous_Data/Managed/`)

- `Assembly-CSharp.dll` (`3,375,104` bytes): `1,285` definiciones de tipo (`Framework`: `178`, `Gameplay`: `170`, `Tools`: `28`, `RewiredConsts`: `10`, `I2`: `8`, `<global>`: `889`).
- `Assembly-CSharp-firstpass.dll` (`3,040,256` bytes): `2,447` definiciones de tipo (plugins y librerías de terceros).
- `PlayMaker.dll` (`209,408` bytes): `101` tipos (`HutongGames.PlayMaker`).
- Otros clave: `DOTween*.dll`, `Rewired_Core.dll`, `Rewired_Windows_Lib.dll`, `Sirenix.Serialization.dll` / `Sirenix.OdinInspector.Attributes.dll`, `TextMeshPro-2017.3-Runtime.dll`, `ConditionalExpression.dll`.
