# Traspaso de Cvstodia3DS · 13 de diciembre de 2026

> Retoma la coordinación de Cvstodia3DS desde la carpeta `E:\Proyectos\3ds-ports\cvstodia3ds`. Consulta `project/AGENTS.md`, `project/docs/STATUS.md` y el resultado de M5. El siguiente incremento propuesto es un enemigo móvil en la sala ya validada. Comprueba el estado actual de las ramas antes de integrar entregas.

## Estado de los hitos

| Hito | Resultado |
| --- | --- |
| M0 | Toolchain ARM, arranque desde Homebrew Launcher y prueba de render en hardware. |
| M1 | Formato CVSM y primer sprite cargado desde la SD, con pivote verificado. |
| M2 | Sala con capas, cámara y parallax. La prueba de la sala completa registró 59,8 FPS. |
| M3 | Movimiento, salto, dash, rampas y plataformas. Cinco poses sintéticas validadas en hardware. La traza conservó una diferencia de un paso en el dash frente al modelo de PC. La comparación directa de trayectorias de PC sigue abierta. |
| M4 | Combate terrestre en ambos sentidos, daño, contraataque y derrota del blanco. El HUD corregido se vio en consola con 31 cuadros, 59,8 FPS de media y un máximo de 17,04 ms. |
| M5 | Variante visual de 47 cuadros validada en New Nintendo 3DS. Daño en ambos sentidos, derrota del blanco, reinicio con SELECT y salida con START. 59,8 FPS de media y 17,12 ms de máximo por cuadro. |

[Estado detallado](STATUS.md) · [Pruebas de M4](engine/M4.md#resultado-en-new-nintendo-3ds) · [Resultado de M5](M5.md#resultado-en-new-nintendo-3ds)

## M6 · Relicario Centinela en movimiento

La primera entrega propuesta añade un Relicario Centinela móvil al tramo llano del *Claustro de Ceniza y Latón*. Patrulla entre dos límites, se acerca al jugador cuando lo detecta y ataca al entrar en alcance. Se detiene y fija su orientación al iniciar el aviso. Si el jugador se aparta, el golpe falla. Al terminar la recuperación reanuda la patrulla o la aproximación según dónde esté el jugador.

- **Codex (`engine`).** Prototipar con los datos de M5 y valores de prueba. Mover el sprite y las cajas de daño y ataque desde la misma posición de los pies. Conservar las fases de combate a 60 Hz, el daño único por ataque y la alternancia de cajas con **X**. Probar en host la patrulla, detección, ataque desde ambos lados, retirada durante el aviso, derrota y reinicio de vidas, posiciones y estado. Repetir las pruebas de M4, compilar ARM y entregar un ZIP con carpeta `3ds/cvstodia-m6/` y título visible **Cvstodia3DS M6**.
- **Antigravity (`research`).** Entregar primero un manifiesto de prueba con posición inicial, límites de patrulla, velocidad, distancias de detección y ataque y resultados esperados. Usar píxeles de referencia con Y hacia abajo y pasos a 60 Hz. Revisar con arte propio la lectura del aviso, el golpe y la derrota al mirar a ambos lados. Reutilizar las poses, los pivotes y el empaquetador CVAN v1 de M5. Si se ajusta el arte, aportar una variante reproducible con los mismos formatos y sus pruebas.

El manifiesto sirve para cotejar valores y casos entre ambas ramas. El prototipo de motor puede avanzar con los recursos de M5 mientras llega esa entrega. El coordinador revisa las dos entregas y prepara un solo paquete para la prueba física.

En New Nintendo 3DS, observar que el Relicario patrulla y se aproxima, provocar un fallo retrocediendo durante el aviso, recibir un golpe, derrotarlo con **Y** y verificar que **SELECT** devuelve a ambos a sus posiciones y vidas iniciales. Confirmar que **START** regresa a Homebrew Launcher. Registrar FPS medios y máximo por cuadro con la meta de 30 FPS estables.

## Ramas y entregas

- `project/` aloja `main`. `codex-workspace/` aloja `engine` (Codex) y `antigravity-workspace/` aloja `research` (Antigravity). Los tres worktrees comparten el historial. En su siguiente encargo, cada agente incorpora el `main` local con `git merge --ff-only main`.
- Codex lleva el motor C, la plataforma 3DS y las pruebas de host. Antigravity lleva conversores, arte de prueba y manifiestos. Los agentes pueden avanzar en paralelo con datos sintéticos y entregan ruta, hash, pruebas y commit local para que el coordinador integre.
- M4 se integró en `af7c90c`. La corrección del HUD (`365af54`) se integró en `3039bb6` y el empaquetador M5 (`12f46ff`) en `ec41ef7`. Al cerrar la prueba de M5, los tres worktrees estaban limpios y `engine` y `research` eran ancestros de `main`.
- Guardar recursos originales de terceros, derivados y capturas en `local-assets/`. Los paquetes generados quedan en `artifacts/`, junto a los worktrees. Para las siguientes demos, usar arte propio o autorizado. Verificar lo que entra al índice antes de cada commit. Las entregas de estos hitos quedaron locales.
- El perfil de simulación usa 60 pasos/s. La meta de presentación sigue siendo 30 FPS estables en New 3DS. Compilar ARM con `Cvstodia-M0` y revisar los comandos conocidos del proyecto. [Entorno de compilación](engine/ENVIRONMENT.md)
