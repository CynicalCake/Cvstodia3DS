# Prompt inicial — Antigravity (M0)

M0 está completado. Para el encargo vigente, lee [M1 — Antigravity](../docs/M1.md#antigravity--research).

Trabaja únicamente en `antigravity-workspace`, rama `research`. Lee AGENTS.md y docs/STATUS.md. Te encargas del análisis técnico de Blasphemous (2019) y la futura conversión de recursos. Codex trabaja en infraestructura y motor; no lo dupliques.

1. Localiza la instalación legítima de Steam y las herramientas de análisis en tools/. Si falta alguna, indica descarga oficial y solicita permiso antes de instalar. Registra versión/build, Unity, backend de scripting y estructura. Trabaja en lectura; no modificar archivos originales ni eludir DRM.
2. Haz un inventario de archivos, escenas, tipos de recursos y ensamblados. Estudia metadatos y relaciones localmente con AssetRipper, ILSpy u otras herramientas justificadas. Prioriza muestras pequeñas; no extraigas todo indiscriminadamente. Guarda derivados privados exclusivamente en local-assets/research, fuera de Git. No envíes archivos propietarios ni código descompilado a servicios remotos: usa inventarios, observaciones propias y fixtures sintéticos.
3. Investiga la primera habitación y el Penitente: sprites, atlas, pivotes, escalas, animaciones, cámara, parallax, tilemaps y colisiones. Examina estructura de movimiento, combate, enemigos, transiciones, audio, diálogos y guardado. Verifica si usa PlayMaker, Animator, sistemas C# personalizados u otros; no supongas equivalencia con Hollow Knight. Distingue lo comprobado de lo pendiente.
4. Lee scripts reales de references/HK3DS y documentación pública de modding; compara mecanismos y formatos. Identifica qué puede reutilizarse, qué necesita adaptación y qué no puede inferirse. Cita archivos, clases o metadatos verificables, no código propietario extenso. Evalúa alternativas de resolución 400x240, 400x225 y escala entera con cámara ajustada.
5. Diseña un borrador de contrato intermedio y un pequeño prototipo de conversión con datos sintéticos y pruebas. Identifica insumos mínimos para M1 (un sprite) y M2 (una habitación). No fijes interfaces finales sin Codex ni implementes un motor paralelo.
6. Entrega `docs/research/BLASPHEMOUS_INTERNALS.md`, `docs/research/ASSET_INVENTORY.md`, `docs/research/HK3DS_PIPELINE.md`, `docs/research/COMPATIBILITY_MATRIX.md`, `docs/research/FIRST_ROOM.md`, `docs/research/HANDOFF.md` y `docs/CONVERSION-DRAFT.md`. HANDOFF debe incluir evidencia, comandos, resultados, incertidumbres, riesgos y preguntas concretas para Codex. Commits locales pequeños; no merge/push.

No necesitas que devkitARM funcione para comenzar. No comiences M1 sin revisar los hallazgos de M0. Si una herramienta o permiso impide una investigación, informa el bloqueo y continúa con las otras tareas.
