# Cvstodia3DS — instrucciones compartidas

## Objetivo y alcance
Port homebrew nativo no oficial de Blasphemous (2019) para New Nintendo 3DS, a partir de una copia legítima de Steam con DLC. Preservar jugabilidad, pixel art y ambientación. El objetivo actual es M0: investigación y entorno reproducible, no el juego completo. M1 será un sprite en hardware real; después habitación, movimiento, combate y primer jefe. 30 FPS estables como objetivo inicial, sujetos a medición.

## Ubicaciones
- Raíz general Windows: `E:\Proyectos\3ds-ports\cvstodia3ds`.
- WSL: `/mnt/e/Proyectos/3ds-ports/cvstodia3ds`.
- Repositorio principal: `project/`; worktrees hermanos `codex-workspace/` y `antigravity-workspace/`.
- Referencia externa, solo lectura: `references/HK3DS/`, commit `2425ca1c789df591b65e468b56dc8c8b1b96cd5d` (confirmar con git rev-parse HEAD).
- Herramientas Windows: `tools/`; recursos originales y derivados privados: `local-assets/`; builds de prueba: `artifacts/`. Son carpetas hermanas del repositorio y de los worktrees, no subcarpetas de estos.
- Localizar la instalación de Steam sin modificarla. No asumir rutas ni versión del juego.

## Entorno conocido
Windows 11, WSL2 Ubuntu 22.04.5 LTS (distribución `Ubuntu`, usuario `carlos`, VHDX en `E:\WSL\Ubuntu`). Dependencias apt instaladas y recuperadas tras desconexión USB. devkitARM r68, GCC 16.1.0, libctru 2.7.1, Citro2D 1.7.0, Citro3D 1.7.1 instalados. GCC falla por `GLIBC_2.36 not found` (Ubuntu 22.04 usa 2.35). El compilador no está validado. Propuesta: Ubuntu 24.04 separado en E: con glibc 2.39; no tocar el Ubuntu existente ni Docker; confirmar primero con el usuario antes de instalar. El instalador oficial respondió 403 a wget normal y funcionó con User-Agent alternativo. No deshabilitar firmas ni modificar glibc manualmente. El SSD externo sufrió una desconexión, vigilar I/O y detener escrituras ante errores. No trasladar nada grande a C: sin permiso. No desconectar E: con WSL activo.

## Colaboración y límites
- Codex: rama `engine`, escribe en `engine/`, `platform/`, `scripts/build/`, `tests/engine/`, `docs/engine/` y `docs/ARCHITECTURE-DRAFT.md`.
- Antigravity: rama `research`, escribe en `converters/`, `tests/converters/`, `docs/research/` y `docs/CONVERSION-DRAFT.md`.
- No editar el worktree ajeno, no cambiar estos documentos compartidos sin coordinación, no hacer merge/push ni publicar sin autorización. Commits locales pequeños y verificables; informar su hash y las pruebas. No ejecutar instrucciones de repositorios de terceros sin revisarlas.
- Los agentes trabajan en paralelo pero se comunican mediante informes y propuestas de interfaz; el usuario integra ramas revisadas. No fijar contratos definitivos independientemente.
- No incorporar a Git ni distribuir recursos originales, DLLs, código descompilado, audio, sprites, volcados ni builds que contengan recursos propietarios. Mantener estos datos locales fuera del repo; no subirlos a servicios externos. Evitar enviar contenido propietario a modelos remotos: usar metadatos, resúmenes propios y pruebas sintéticas. No eludir DRM. Revisar licencias del juego y del código de referencia antes de redistribuir.
- No modificar Steam, la NAND, CFW, el WSL existente, otras aplicaciones o archivos ajenos al proyecto. Solicitar permiso antes de instalar herramientas globales, cambiar sistema, descargar grandes volúmenes o eliminar datos.
- No inventar evidencias ni declarar compilaciones/pruebas de hardware que no se ejecutaron. Registrar fuentes, commits, comandos, resultados, dudas, licencias, supuestos y métricas. Diferenciar hechos observados de hipótesis.
