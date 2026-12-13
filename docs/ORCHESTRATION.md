# Traspaso de Cvstodia3DS · 13 de diciembre de 2026

> Retoma la coordinación de Cvstodia3DS desde `E:\Proyectos\3ds-ports\cvstodia3ds`. El hito vigente es M6, un recorrido jugable entre dos salas. Consulta el [estado del proyecto](STATUS.md) y comprueba las ramas antes de integrar entregas.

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

## M6 · Del claustro al vestíbulo

El Relicario Centinela patrulla y persigue al jugador en el *Claustro de Ceniza y Latón*. Derrotarlo abre la puerta del vestíbulo. Se puede cruzar en ambos sentidos y comprobar al volver que el Relicario sigue derrotado y que la vida del jugador se conserva durante la sesión. **SELECT** reinicia el recorrido desde el claustro y **START** vuelve a Homebrew Launcher. [Contrato y prueba en consola](M6.md)

- **Codex (`engine`, `ec72960`)** entregó el combate y las transiciones con el atlas de M5 y un vestíbulo de prueba. [Encargo de motor](../prompts/CODEX.md)
- **Antigravity (`research`, `843c373`)** entregó el manifiesto, el vestíbulo con arte propio, la señalización de las puertas y el aviso de ataque revisado. [Encargo de investigación](../prompts/ANTIGRAVITY.md)

El paquete de Codex pasó el combate y los controles de reinicio y salida en New Nintendo 3DS. El ZIP integrado, `artifacts/m6/cvstodia-m6-sd.zip`, conserva ese ejecutable y usa el paquete de datos de Antigravity. Pasó la prueba de ida y vuelta en Azahar. En consola queda cruzar al vestíbulo, volver con la vida conservada y reiniciar desde B. [Entrega y prueba](M6.md#entrega-integrada)

## M7 · Propuesta de contenido externo

Primero, convertir un conjunto pequeño de sprites propios o autorizados a CVAN y T3X y probar reposo, carrera, salto y ataque sobre el recorrido de M6. Después, cargar una sala de muestra cuyos puntos de entrada, umbrales y encuentro se definan en datos. Así se verifica el cambio de contenido y de geometría sin tener que recompilar por cada sala. Usar M6 como referencia de combate y recorrido.

Hay evidencia previa de que el hardware puede dibujar un cuadro convertido del Penitente y cargar las capas estáticas de `D17Z01S01`. El trabajo nuevo es conectar clips, pivotes, colisiones y transiciones en un paquete jugable. Se usarán datos propios o con permiso de uso y la publicación seguirá las reglas de recursos del proyecto. [Estado de M1 y M2](STATUS.md)

## Ramas y entregas

- `project/` aloja `main`. `codex-workspace/` aloja `engine` (Codex) y `antigravity-workspace/` aloja `research` (Antigravity). Los tres worktrees comparten el historial. En su siguiente encargo, cada agente incorpora el `main` local con `git merge --ff-only main`.
- Codex lleva el motor C, la plataforma 3DS y las pruebas de host. Antigravity lleva conversores, arte de prueba y manifiestos. Los agentes pueden avanzar en paralelo con datos sintéticos y entregan ruta, hash, pruebas y commit local para que el coordinador integre.
- M4 se integró en `af7c90c`. La corrección del HUD (`365af54`) se integró en `3039bb6` y el empaquetador M5 (`12f46ff`) en `ec41ef7`. Al cerrar la prueba de M5, los tres worktrees estaban limpios y `engine` y `research` eran ancestros de `main`.
- Guardar recursos originales de terceros, derivados y capturas en `local-assets/`. Los paquetes generados quedan en `artifacts/`, junto a los worktrees. Para las siguientes demos, usar arte propio o autorizado. Verificar lo que entra al índice antes de cada commit. Las entregas de estos hitos quedaron locales.
- El perfil de simulación usa 60 pasos/s. La meta de presentación sigue siendo 30 FPS estables en New 3DS. Compilar ARM con `Cvstodia-M0` y revisar los comandos conocidos del proyecto. [Entorno de compilación](engine/ENVIRONMENT.md)
