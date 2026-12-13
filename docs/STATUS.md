# Estado de Cvstodia3DS al 13 de diciembre de 2026

## M0 completado

- [x] Toolchain ARM validado en la distribución WSL2 `Cvstodia-M0`. Ubuntu 24.04.5 y glibc 2.39 permiten ejecutar GCC 16.1.0 de devkitARM r68. El VHDX reside en E:. Véase [Entorno M0](engine/ENVIRONMENT.md).
- [x] Build sintético reproducible. `artifacts/engine/cvstodia-m0.3dsx` tiene 172 512 bytes y SHA-256 `79c1017641818a6212ca03920b5fabc7aa81a7badd15df8968530109d50435f7`. El verificador comprobó el ELF ARM32, el SMDH incrustado y la ausencia de RomFS.
- [x] Prueba en una New Nintendo 3DS física confirmada por el responsable del proyecto el 12 de diciembre de 2026. Arrancó desde Homebrew Launcher, mostró el modelo y ambas pantallas, hubo movimiento y START regresó al launcher. La foto de la prueba se conserva fuera del repositorio.
- [x] Investigación de la build Steam `20206233` y de HK3DS en el commit `2425ca1c789df591b65e468b56dc8c8b1b96cd5d`. Los fixtures sintéticos CVSP y CVRM se reprodujeron byte por byte. Véanse las entregas de [motor](engine/HANDOFF.md) e [investigación](research/HANDOFF.md).
- [x] Trabajo de `engine` y `research` integrado con su historial. Se acordó el [contrato de M1](M1.md).

La prueba física cubrió el arranque, el render sintético y la salida.

## M1 completado

- [x] El visor cargó el fixture sintético en hardware. El responsable del proyecto confirmó A para alternar la cruz y START para regresar al launcher.
- [x] La conversión de un frame del Penitente de Steam `20206233` produjo el descriptor CVSM y la textura RGBA8 que acepta el lector del motor. Véase la [conversión de M1](research/M1_SPRITE_CONVERSION.md).
- [x] El Penitente se vio en la New Nintendo 3DS física el 12 de diciembre de 2026. La foto muestra la carga junto a `boot.3dsx` desde `sdmc:/3ds/cvstodia-m1-prueba/`, frame `60 × 66`, recorte `56 × 62`, pivote `(39.06, 63.90)` y PPU `32`. Véase la [evidencia de hardware de M1](engine/M1.md#resultado-en-hardware).
- [x] Las ramas de motor y conversión se integraron con sus historiales.

## M2 completado

- [x] El visor cargó el paquete sintético compartido en New 3DS física. El responsable del proyecto confirmó desplazamiento de cámara y parallax.
- [x] La franja real de `D17Z01S01` se recorrió en New 3DS física el 12 de diciembre de 2026. La foto registra 59,8 FPS, media de 16,71 ms, máximo de 18,48 ms, pico de 141 piezas dibujadas, 16 MiB de texturas y 2,83 s de carga. Véase el [registro de hardware de M2](engine/M2.md#resultados-en-hardware).
- [x] Ampliar el paquete local al recorrido visual completo y validar sus límites, cobertura y coste en host y Azahar.
- [x] El paquete estático completo se recorrió en la New 3DS física. La foto registra 59,8 FPS, media de 16,73 ms, máximo de 26,53 ms, pico de 159 piezas dibujadas, 18 MiB de texturas y 3,16 s de carga. Véase el [registro del paquete completo](engine/M2.md#medición-física-del-paquete-completo).

## M3 · Cierre técnico

- [x] Probar en host la simulación de movimiento y la geometría sintética compartida.
- [x] Integrar nueve formas de colisión de la muestra real, el perfil de movimiento extraído de PC y el clip de carrera de 14 cuadros.
- [x] El responsable del proyecto probó el control, la vista de colisiones y el reinicio en una New 3DS física. La foto registra 59,8 FPS medios y 31,29 ms de máximo por frame. Véase la [primera prueba en hardware](engine/M3.md#primera-prueba-en-hardware).
- [x] Validar las cinco poses con el paquete sintético de 19 cuadros en New Nintendo 3DS física. El responsable confirmó controles, cambios de pose, colisiones y plataformas. La foto muestra 59,8 FPS medios y un máximo de 16,99 ms. [Prueba de las cinco poses](engine/M3.md#prueba-de-las-cinco-poses-en-hardware)
- [x] Comparar la traza `MOVEMENT_PC` con el modelo a 60 Hz y documentar la diferencia del dash. Quedan abiertos el contraste con mediciones directas en PC y el arte final. [Traza por paso](engine/M3.md#traza-por-paso-del-perfil-pc)

## M4 · Cerrado en consola

- [x] La demo de combate con arte propio cargó en New 3DS física. El responsable confirmó movimiento, colisiones, reposo, daño y derrota del blanco. El HUD registró 59,8 FPS. [Resultado en hardware](engine/M4.md#resultado-en-new-nintendo-3ds)
- [x] Acierto, fallo, daño único y restauración con SELECT verificados en host o Azahar. El HUD corregido quedó legible en la segunda prueba física y el responsable confirmó daño al jugador. SELECT y START se incluyen en la siguiente pasada de hardware.

## M5 · Cerrado en consola

- [x] Integrar el empaquetador, la variante de 47 cuadros y el binario con HUD corregido. [Paquete integrado](M5.md#paquete-integrado)
- [x] La variante de 47 cuadros cargó en New Nintendo 3DS física. Se confirmó daño en ambos sentidos, derrota del blanco, reinicio con **SELECT** y regreso al lanzador con **START**. El HUD registró 59,8 FPS de media y un máximo de 17,12 ms por cuadro. [Resultado en consola](M5.md#resultado-en-new-nintendo-3ds)

## M6 · Recorrido cerrado en consola

- [x] Implementar patrulla, persecución y ataque anunciado. Construir el vestíbulo y empaquetar las dos salas con el ejecutable de motor. [Paquete integrado y verificaciones](M6.md#entrega-integrada)
- [x] Validar en host y Azahar la ida, la vuelta, la vida conservada y el reinicio con los datos integrados.
- [x] Confirmar en New Nintendo 3DS las dos derrotas, el estado de la puerta, **SELECT** y **START** con el paquete del motor. [Resultado físico](M6.md#prueba-física-del-paquete-de-codex)
- [x] Confirmar en New Nintendo 3DS el cambio de sala, el regreso con el estado conservado y el reinicio con **SELECT** en el paquete integrado. [Cierre físico](M6.md#cierre-físico-del-paquete-integrado)

## M7 · Retomar el recorrido con datos locales

- [x] Inventariar y comprobar el paquete jugable de M3 y registrar dónde se interrumpió su integración.
- [x] Recuperar la prueba del tramo M3 en el motor posterior a M6. Se cargan las cinco páginas de sala, las colisiones de la muestra, el clip de carrera y el cuadro de reserva.
- [x] Preparar el encuentro local con combate y conservar el sprite del jugador durante el ataque provisional. [Paquete y faltantes de M7](M7.md#variante-de-encuentro-local)
- [x] Completar el encuentro con el destello y el sprite de reserva en New Nintendo 3DS. El HUD de la foto registra 59,0 FPS medios y 33,49 ms de máximo. [Prueba física](M7.md#prueba-en-new-nintendo-3ds)
- [ ] Completar los atlas animados de jugador y enemigo en la siguiente entrega.

## M8 · Tres salas, combate animado e inventario

- [x] Definir el contrato y dejar los encargos para motor, datos y el grafo interno de desarrollo.
- [ ] Probar el recorrido con puertas y estado de sesión cargados desde los datos de una zona.
- [ ] Cotejar trazas de frenado, salto, dash y ataque y dejar registradas las diferencias y su procedencia.
- [ ] Integrar tres salas propias, dos atlas, HUD, pausa y dos ítems con funciones distintas.
- [ ] Preparar un solo ZIP y verificarlo en Azahar y después en New Nintendo 3DS. [Contrato, entregas y aceptación](M8.md)

Las herramientas Windows extraídas están en `E:\Proyectos\3ds-ports\Herramientas`. Se identificaron AssetRipper 2.0.0, ILSpy 11.3.0.10298 y el núcleo Azahar libretro para Windows. El núcleo requiere un frontend compatible y queda disponible para diagnóstico.
