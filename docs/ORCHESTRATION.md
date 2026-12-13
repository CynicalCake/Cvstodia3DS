# Traspaso de Cvstodia3DS · 13 de diciembre de 2026

> Retoma la coordinación de Cvstodia3DS desde `E:\Proyectos\3ds-ports\cvstodia3ds`. M7 tiene un encuentro local validado en consola con la pose de reserva. M8 es la primera zona de tres salas con combate animado, HUD, pausa e inventario. Consulta el [estado del proyecto](STATUS.md) y comprueba las ramas antes de integrar entregas.

## Estado de los hitos

| Hito | Resultado |
| --- | --- |
| M0 | Toolchain ARM, arranque desde Homebrew Launcher y prueba de render en hardware. |
| M1 | Formato CVSM y primer sprite cargado desde la SD, con pivote verificado. |
| M2 | Sala con capas, cámara y parallax. La prueba de la sala completa registró 59,8 FPS. |
| M3 | Dos pruebas físicas. La sala local de `D17Z01S01` ya tuvo al Penitente controlable con un clip de carrera de 14 cuadros. Las cinco poses se probaron después con el fixture sintético. Siguen pendientes los clips convertidos restantes y la comparación directa de trayectorias con PC. |
| M4 | Combate terrestre en ambos sentidos, daño, contraataque y derrota del blanco. El HUD corregido se vio en consola con 31 cuadros, 59,8 FPS de media y un máximo de 17,04 ms. |
| M5 | Variante visual de 47 cuadros validada en New Nintendo 3DS. Daño en ambos sentidos, derrota del blanco, reinicio con SELECT y salida con START. 59,8 FPS de media y 17,12 ms de máximo por cuadro. |
| M6 | Dos salas conectadas, centinela móvil, estado conservado al regresar y reinicio. ZIP integrado validado en hardware a 59,8 FPS de media y 17,04 ms de máximo en la foto del claustro. |
| M7 | Encuentro en el tramo local con el atlas de carrera y el sprite de reserva. Victoria confirmada en hardware a 59,0 FPS y 33,49 ms de máximo. El ataque todavía se representa con un destello. |

[Estado detallado](STATUS.md) · [Pruebas de M4](engine/M4.md#resultado-en-new-nintendo-3ds) · [Resultado de M5](M5.md#resultado-en-new-nintendo-3ds)

## M6 · Del claustro al vestíbulo

El Relicario Centinela patrulla y persigue al jugador en el *Claustro de Ceniza y Latón*. Derrotarlo abre la puerta del vestíbulo. Se puede cruzar en ambos sentidos y comprobar al volver que el Relicario sigue derrotado y que la vida del jugador se conserva durante la sesión. **SELECT** reinicia el recorrido desde el claustro y **START** vuelve a Homebrew Launcher. [Contrato y prueba en consola](M6.md)

- **Codex (`engine`, `ec72960`)** entregó el combate y las transiciones con el atlas de M5 y un vestíbulo de prueba. [Encargo de motor](../prompts/CODEX.md)
- **Antigravity (`research`, `843c373`)** entregó el manifiesto, el vestíbulo con arte propio, la señalización de las puertas y el aviso de ataque revisado. [Encargo de investigación](../prompts/ANTIGRAVITY.md)

El ZIP integrado, `artifacts/m6/cvstodia-m6-sd.zip`, conserva ese ejecutable y usa el paquete de datos de Antigravity. El responsable del proyecto confirmó en consola la ida y vuelta, el estado conservado y **SELECT**. [Entrega y cierre físico](M6.md#cierre-físico-del-paquete-integrado)

## M7 · Encuentro local

La variante de encuentro está en `local-assets/m7/encuentro-local/`. Carga el tramo y atlas de carrera de M3, el enemigo de prueba y el destello de ataque. Se conserva como referencia para comprobar la carga con un atlas parcial. [Auditoría y resultado de M7](M7.md#prueba-en-new-nintendo-3ds)

## M8 · Próxima entrega integrada

Ambos agentes pueden empezar desde su entrega M7 usando el ejemplo de `zone.txt`. Antigravity prepara el recorrido, los atlas, el registro de evidencias de PC y el grafo interno de desarrollo. Codex implementa el lector de zona, el estado entre salas, HUD, pausa e inventario, y comprueba las trazas de movimiento y ataque. Cuando lleguen los dos informes, la sesión de coordinación puede ensamblar `artifacts/m8/cvstodia-m8-sd.zip` y verificar las tres salas de principio a fin. [Contrato M8](M8.md) · [Codex](../prompts/CODEX.md) · [Antigravity](../prompts/ANTIGRAVITY.md)

## Ramas y entregas

- `project/` aloja `main`. `codex-workspace/` aloja `engine` (Codex) y `antigravity-workspace/` aloja `research` (Antigravity). Las entregas M7 están en `engine` (`7334204`) y `research` (`cb0838b`). Para M8 cada agente consulta el contrato y los encargos en `project/` y trabaja sobre la entrega de su rama. Al preparar el ZIP se verifican las revisiones y los hashes entregados por ambos.
- Codex lleva el motor C, la plataforma 3DS y las pruebas de host. Antigravity lleva conversores, arte de prueba y manifiestos. Los agentes pueden avanzar en paralelo con datos sintéticos y entregan ruta, hash, pruebas y commit local para que el coordinador integre.
- M4 se integró en `af7c90c`. La corrección del HUD (`365af54`) se integró en `3039bb6` y el empaquetador M5 (`12f46ff`) en `ec41ef7`. Al cerrar la prueba de M5, los tres worktrees estaban limpios y `engine` y `research` eran ancestros de `main`.
- Guardar los recursos del juego, sus derivados, capturas y paquetes privados en `local-assets/`. Los ejecutables de prueba y los paquetes con arte del proyecto quedan en `artifacts/`. La publicación contendrá el código propio. El usuario final aportará su copia del juego y la herramienta destinada a preparar sus recursos se entregará al final del proyecto.
- El perfil de simulación usa 60 pasos/s. La meta de presentación sigue siendo 30 FPS estables en New 3DS. Compilar ARM con `Cvstodia-M0` y revisar los comandos conocidos del proyecto. [Entorno de compilación](engine/ENVIRONMENT.md)
