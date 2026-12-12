# Entrega M0 de motor

12 de diciembre de 2026. El entorno de compilación está en `Cvstodia-M0` (WSL2, Ubuntu 24.04.5 con el VHDX en E:). devkitARM r68 y GCC 16.1.0 compilaron y enlazaron la prueba sintética del commit `6a1b819` en `engine`. El SDK generó SMDH y `.3dsx`.

## Artefacto y pruebas

| Elemento | Resultado |
| --- | --- |
| Ejecutable | `E:\Proyectos\3ds-ports\cvstodia3ds\artifacts\engine\cvstodia-m0.3dsx`, 172 512 bytes |
| SHA-256 | `79c1017641818a6212ca03920b5fabc7aa81a7badd15df8968530109d50435f7` |
| ELF | ARM ELF32 little-endian, EABI5 hard-float, punto de entrada `0x100000` |
| Verificación del paquete | Cabecera 3DSX, SMDH incrustado y ausencia de RomFS incrustada. El verificador rechazó una cabecera truncada, un SMDH truncado y un offset RomFS agregado a la copia en memoria. |
| Repetición | Una recompilación forzada dio el mismo SHA-256 de la `.3dsx`. La siguiente invocación de `make` reutilizó el build sin cambios. |
| Emulador | Queda pendiente. No se encontró Azahar/Citra en las herramientas del proyecto, los programas instalados consultados o el PATH de los entornos comprobados. |
| New Nintendo 3DS física | Prueba confirmada por el usuario el 12 de diciembre de 2026. Arrancó desde Homebrew Launcher, mostró `Modelo: New 3DS` y ambas pantallas, las figuras se movieron y START regresó al launcher. Véase el [estado de M0](../STATUS.md). |

## Reproducir desde PowerShell

```powershell
$worktree = '/mnt/e/Proyectos/3ds-ports/cvstodia3ds/codex-workspace'
wsl.exe -d Cvstodia-M0 -u cvstodia --cd $worktree --exec bash scripts/build/build-m0.sh
wsl.exe -d Cvstodia-M0 -u cvstodia --cd $worktree --exec python3 tests/engine/verify-smoke.py ../artifacts/engine
```

El script usa `/opt/devkitpro` por defecto y acepta un directorio de salida alternativo. Guarda `.elf`, `.smdh`, `.3dsx` y los objetos intermedios junto al artefacto externo. [Entorno y versiones](ENVIRONMENT.md) · [Makefile](../../platform/3ds/smoke/Makefile) · [Verificador](../../tests/engine/verify-smoke.py)

## Prueba física

1. Copiar `cvstodia-m0.3dsx` a `SD:/3ds/cvstodia-m0/cvstodia-m0.3dsx` y abrir **Cvstodia3DS M0** en Homebrew Launcher.
2. Comprobar que la pantalla superior dice `Modelo: New 3DS`. Ambas pantallas deben mostrar texto, tres cuadros de colores y un cuadro que recorre una barra. Si aparece la pantalla de error, anotar el mensaje mostrado.
3. Pulsar START y comprobar el regreso a Homebrew Launcher. Registrar modelo, versión del launcher y resultado de cada pantalla y de START.

## Coordinación con Antigravity

El manifiesto Steam de la aplicación `774361` apunta a `E:\SteamLibrary\steamapps\common\Blasphemous` y registra el BuildID `20206233`. Se comprobó la existencia del directorio. El inventario de contenido, la confirmación de DLC y la verificación de AssetRipper e ILSpy corresponden a investigación y conversión. [Ficha oficial de Steam](https://store.steampowered.com/app/774361/Blasphemous/)

La revisión de HK3DS documenta el render, la carga por sala y el host, con licencias y símbolos de referencia. Las preguntas sobre escala, pivotes, colisión, clips y atlas quedan en el borrador para acordar un fixture sintético y un contrato de datos durante la revisión conjunta previa a M1. [Informe de HK3DS](HK3DS_ENGINE.md) · [Borrador de arquitectura](../ARCHITECTURE-DRAFT.md)
