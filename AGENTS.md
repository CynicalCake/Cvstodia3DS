# Cvstodia3DS

El objetivo del propietario es un port nativo no oficial de Blasphemous (2019) para New Nintendo 3DS con fidelidad comprobable y archivos locales aportados por él. El alcance excluye salas, gráficos, HUD y conductas que sustituyan contenido del juego. Las demos M4–M8 tienen valor histórico.

Empieza por [STATUS](docs/STATUS.md), [ROADMAP](docs/ROADMAP.md) y el contrato activo. Usa [cvstodia-orchestrator](.agents/skills/cvstodia-orchestrator/SKILL.md) al dirigir, revisar o reasignar trabajo. El orquestador publica las revisiones oficiales en `main` y verifica su sincronización.

| Rol | Worktree | Escritura ordinaria |
| --- | --- | --- |
| Orquestador | `project/ · main` | Reglas, contratos, decisiones, coordinación, integración y publicaciones locales autorizadas |
| Codex | `codex-workspace/ · engine` | `engine/`, `platform/`, `scripts/build/`, `tests/engine/` y su handoff |
| Antigravity | `antigravity-workspace/ · research` | `converters/`, `tests/converters/`, `docs/research/` y su handoff |

El contrato puede reducir estas rutas. Cada agente entrega un único informe en `docs/handoffs/<contrato>/<rol>.md`. Usa [el formato común](docs/handoffs/README.md). Los artefactos se entregan por ruta relativa a la raíz general, hash SHA-256 y comando de reproducción. Los cambios compartidos de esquema o contrato pasan por `main`. Mantén separado el estado de cada tarea del estado del proyecto.

## Datos y límites comunes

Mantén el material propietario y sus derivados en almacenamiento local privado. Git público, servicios remotos y sus logs reciben exclusivamente código y metadatos compartibles. Las compilaciones que incluyan datos privados son de uso local. Documenta procedencia y licencia una vez por fuente. Respeta las restricciones aplicables y los límites concretos de la herramienta o del agente.

Reporta cada impedimento con su alcance, evidencia e impacto. Continúa las tareas independientes autorizadas y deja la tarea afectada en `BLOCKED` o `PARTIAL`. Conserva trabajos ajenos, estados históricos y configuraciones existentes. Los agentes entregan commits locales y el orquestador coordina la integración aprobada. No hagas push.

El estado de compilación, la ejecución en Azahar y la validación física se registran por separado. [Estructura y publicaciones](docs/PROJECT_STRUCTURE.md) · [Flujo de trabajo](docs/ORCHESTRATION.md)
