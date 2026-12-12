# Prompt inicial — Codex (M0)

M0 y M1 están completados. Para el trabajo vigente, lee [el encargo de Codex en M2](../docs/M2.md#encargo-para-codex). El prompt de abajo es el registro de M0.

Trabaja únicamente en `codex-workspace`, rama `engine`. Lee AGENTS.md y docs/STATUS.md. Estás encargado de infraestructura y motor nativo de Cvstodia3DS. Antigravity investiga el juego y los conversores en paralelo.

1. Verifica entorno y rutas, confirma commit de HK3DS, comprueba GCC y documenta la incompatibilidad GLIBC_2.36. Propón la solución más segura: Ubuntu 24.04 separado en E: (o alternativa justificada), sin modificar Ubuntu actual, glibc ni Docker. Solicita aprobación para instalar o cambiar el sistema. Verifica VHDX de la nueva distro en E: y registra versiones. Instala solo dependencias justificadas tras aprobación; si hay errores detente y documenta.
2. Lee código real de HK3DS (solo lectura) y sus scripts. Identifica arquitectura, dependencias, compilación, render, gestión de memoria, audio, input, físicas, carga de habitaciones y host de pruebas. Distingue código genérico del dependiente de Hollow Knight/PlayMaker; cita archivos y símbolos concretos. Revisa licencias de cada componente que propongas reutilizar.
3. Implementa una prueba homebrew mínima con la plantilla oficial de devkitPro (sin recursos comerciales), salida mediante START, identificación de New 3DS, texto y prueba gráfica simple en ambas pantallas. Compila de verdad con comandos reproducibles; produce `.3dsx` en artifacts/engine y conserva código y pruebas sintéticas en tu rama. Si hay emulador disponible prueba e informa; la validación física la realizará el usuario. No afirmes que se ejecutó en la consola si no es así.
4. Diseña un borrador de separación de lógica/plataforma, formatos de datos y pruebas host. No fijes esquema final ni implementes gameplay todavía. Formula preguntas concretas para Antigravity (unidades, pivotes, colisiones, animaciones, atlas, etc.).
5. Entrega `docs/engine/ENVIRONMENT.md`, `docs/engine/HK3DS_ENGINE.md`, `docs/engine/HANDOFF.md`, `docs/ARCHITECTURE-DRAFT.md`, scripts y código mínimo. En HANDOFF registra estado, bloqueos, comandos, rutas, pruebas, métricas si existen, y decisiones pendientes. Trabaja con commits locales pequeños, sin merge/push.

No necesitas esperar a Antigravity. Si la instalación está bloqueada, continúa con la investigación y la prueba sintética a nivel de código, dejando claro qué no pudo compilarse. No hagas cambios globales sin autorización. No descargues ni copies recursos propietarios. No comiences M1 sin revisión conjunta.
