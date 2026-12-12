# Estado de Cvstodia3DS al 12 de diciembre de 2026

## M0 completado

- [x] Toolchain ARM validado en la distribución WSL2 `Cvstodia-M0`. Ubuntu 24.04.5 y glibc 2.39 permiten ejecutar GCC 16.1.0 de devkitARM r68. El VHDX reside en E:. Véase [Entorno M0](engine/ENVIRONMENT.md).
- [x] Build sintético reproducible. `artifacts/engine/cvstodia-m0.3dsx` tiene 172 512 bytes y SHA-256 `79c1017641818a6212ca03920b5fabc7aa81a7badd15df8968530109d50435f7`. El verificador comprobó el ELF ARM32, el SMDH incrustado y la ausencia de RomFS.
- [x] Prueba en una New Nintendo 3DS física confirmada por el responsable del proyecto el 12 de diciembre de 2026. Arrancó desde Homebrew Launcher, mostró el modelo y ambas pantallas, hubo movimiento y START regresó al launcher. La foto de la prueba se conserva fuera del repositorio.
- [x] Investigación de la build Steam `20206233` y de HK3DS en el commit `2425ca1c789df591b65e468b56dc8c8b1b96cd5d`. Los fixtures sintéticos CVSP y CVRM se reprodujeron byte por byte. Véanse las entregas de [motor](engine/HANDOFF.md) e [investigación](research/HANDOFF.md).
- [x] Trabajo de `engine` y `research` integrado con su historial. Se acordó el [contrato de M1](M1.md).

La prueba física cubre el arranque, el render sintético y la salida. El rendimiento con recursos del juego, los tiempos de carga y la ejecución en emulador quedan por medir.

## M1 en preparación

- [ ] `engine`: compilar un homebrew que lea el paquete local de un sprite y verificar el anclaje con un fixture sintético.
- [ ] `research`: convertir una muestra local del Penitente al mismo paquete y documentar cómo reproducirla.
- [ ] Probar el paquete original en una New 3DS física y registrar orientación, transparencia, pivote y salida mediante START.

Las herramientas Windows extraídas están en `E:\Proyectos\3ds-ports\Herramientas`. Se identificaron AssetRipper 2.0.0, ILSpy 11.3.0.10298 y el núcleo Azahar libretro para Windows. El núcleo requiere un frontend compatible y su uso es opcional para M1.
