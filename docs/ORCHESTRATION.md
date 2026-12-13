# Traspaso de Cvstodia3DS · 13 de diciembre de 2026

> Retoma la coordinación de Cvstodia3DS desde la carpeta `E:\Proyectos\3ds-ports\cvstodia3ds`. Lee `project/AGENTS.md`, `project/docs/STATUS.md` y `project/docs/M5.md`. M4 ya está cerrado. El ZIP integrado de M5 está listo y la siguiente decisión depende de la prueba en New Nintendo 3DS. Usa este documento como contexto y comprueba el estado actual de las ramas antes de proponer nuevos encargos.

## Estado de los hitos

| Hito | Resultado |
| --- | --- |
| M0 | Toolchain ARM, arranque desde Homebrew Launcher y prueba de render en hardware. |
| M1 | Formato CVSM y primer sprite cargado desde la SD, con pivote verificado. |
| M2 | Sala con capas, cámara y parallax. La prueba de la sala completa registró 59,8 FPS. |
| M3 | Movimiento, salto, dash, rampas y plataformas. Cinco poses sintéticas validadas en hardware. La traza conservó una diferencia de un paso en el dash frente al modelo de PC. La comparación directa de trayectorias de PC sigue abierta. |
| M4 | Combate terrestre en ambos sentidos, daño, contraataque y derrota del blanco. El HUD corregido se vio en consola con 31 cuadros, 59,8 FPS de media y un máximo de 17,04 ms. |
| M5 | Variante visual propia de Antigravity con 47 cuadros y el ejecutable con HUD corregido. ZIP verificado y prueba C de combate aprobada. Falta probar la combinación en consola. |

[Estado detallado](STATUS.md) · [Pruebas de M4](engine/M4.md#resultado-en-new-nintendo-3ds) · [Paquete integrado de M5](M5.md#paquete-integrado)

## Qué hacer en la próxima conversación

1. Probar `artifacts/m5-art/combined-hud/cvstodia-m5-sd.zip` desde la carpeta `cvstodia-m5` en la SD. Confirmar **47 cuadros**, daño en ambos sentidos, derrota, restauración de vidas con **SELECT** y salida con **START**. Anotar FPS y máximo por cuadro. [Pasos de consola](M5.md#prueba-en-consola)
2. Si pasa, registrar la prueba y cerrar M5. Proponer como próximo incremento pequeño un enemigo original que patrulle y se acerque al jugador. Reutilizar el combate y sus cajas antes de ampliar a un jefe. Si hay un fallo reproducible, corregirlo primero sobre el paquete integrado.

## Ramas y entregas

- `project/` aloja `main`. `codex-workspace/` aloja `engine` (Codex) y `antigravity-workspace/` aloja `research` (Antigravity). Los tres worktrees comparten el historial. En su siguiente encargo, cada agente incorpora el `main` local con `git merge --ff-only main`.
- Codex lleva el motor C, la plataforma 3DS y las pruebas de host. Antigravity lleva conversores, arte de prueba y manifiestos. Los agentes pueden avanzar en paralelo con datos sintéticos y entregan ruta, hash, pruebas y commit local para que el coordinador integre.
- M4 se integró en `af7c90c`. La corrección del HUD (`365af54`) se integró en `3039bb6` y el empaquetador M5 (`12f46ff`) en `ec41ef7`. El historial vigente está en el `main` local.
- Guardar recursos originales de terceros, derivados y capturas en `local-assets/`. Los paquetes generados quedan en `artifacts/`, junto a los worktrees. Para las siguientes demos, usar arte propio o autorizado. Verificar lo que entra al índice antes de cada commit. Las entregas de estos hitos quedaron locales.
- El perfil de simulación usa 60 pasos/s. La meta de presentación sigue siendo 30 FPS estables en New 3DS. Compilar ARM con `Cvstodia-M0` y revisar los comandos conocidos del proyecto. [Entorno de compilación](engine/ENVIRONMENT.md)
