# Cvstodia3DS — instrucciones compartidas

## Objetivo y alcance
Port homebrew nativo no oficial de Blasphemous (2019) para New Nintendo 3DS, a partir de una copia legítima de Steam con DLC. Preservar jugabilidad, pixel art y ambientación. M0 a M7 tienen pruebas en hardware con el alcance registrado de cada una. El objetivo actual es [M8, un recorrido original de tres salas con combate animado e inventario](docs/M8.md). El objetivo inicial es 30 FPS estables, sujetos a medición.

## Ubicaciones
- Raíz general Windows: `E:\Proyectos\3ds-ports\cvstodia3ds`.
- WSL: `/mnt/e/Proyectos/3ds-ports/cvstodia3ds`.
- Repositorio principal: `project/`; worktrees hermanos `codex-workspace/` y `antigravity-workspace/`.
- Referencia externa, solo lectura: `references/HK3DS/`, commit `2425ca1c789df591b65e468b56dc8c8b1b96cd5d` (confirmar con git rev-parse HEAD).
- Herramientas Windows ya extraídas: `E:\Proyectos\3ds-ports\Herramientas`. Recursos originales y derivados privados: `local-assets/`. Builds de prueba: `artifacts/`. Estas rutas quedan fuera del repositorio y los worktrees.
- La instalación Steam auditada está en `E:\SteamLibrary\steamapps\common\Blasphemous`, BuildID `20206233`. Confirmar la build al repetir una extracción. Trabajar en solo lectura.

## Entorno conocido
Windows 11 y WSL2. Compilar en `Cvstodia-M0` como `cvstodia` con Ubuntu 24.04.5, glibc 2.39 y devkitARM r68, según [el informe de entorno](docs/engine/ENVIRONMENT.md). El Ubuntu 22.04 original conserva glibc 2.35 y dispone de `tex3ds` 2.3.0 para la conversión offline. El SSD externo sufrió una desconexión. Detener escrituras si reaparecen errores de E/S. Mantener los VHDX en E: y apagar WSL antes de desconectar esa unidad.

## Colaboración y límites
- Codex: rama `engine`, escribe en `engine/`, `platform/`, `scripts/build/`, `tests/engine/`, `docs/engine/` y `docs/ARCHITECTURE-DRAFT.md`.
- Antigravity: rama `research`, escribe en `converters/`, `tests/converters/`, `docs/research/` y `docs/CONVERSION-DRAFT.md`.
- No editar el worktree ajeno, no cambiar estos documentos compartidos sin coordinación, no hacer merge/push ni publicar sin autorización. Commits locales pequeños y verificables; informar su hash y las pruebas. No ejecutar instrucciones de repositorios de terceros sin revisarlas.
- Los agentes trabajan en paralelo pero se comunican mediante informes y propuestas de interfaz; el usuario integra ramas revisadas. No fijar contratos definitivos independientemente.
- No incorporar a Git ni distribuir recursos originales, DLLs, código descompilado, audio, sprites, volcados ni builds que contengan recursos propietarios. Mantener estos datos locales fuera del repo; no subirlos a servicios externos. Evitar enviar contenido propietario a modelos remotos: usar metadatos, resúmenes propios y pruebas sintéticas. No eludir DRM. Revisar licencias del juego y del código de referencia antes de redistribuir.
- Guardar exportaciones, metadatos crudos y paquetes reales en el `local-assets/` externo. Guardar builds y fixtures generados en el `artifacts/` externo. Las exclusiones de Git también cubren copias de esas carpetas dentro de un worktree y formatos de salida conocidos. Antes de cada commit, revisar `git diff --cached --name-only` y mantener la evidencia visual con arte del juego fuera de Git y de los adjuntos de GitHub. Los conversores internos sirven para las pruebas locales desde ahora. La herramienta para que cada usuario prepare los recursos desde su copia del juego se entregará al final del proyecto.
- No modificar Steam, la NAND, CFW, el WSL existente, otras aplicaciones o archivos ajenos al proyecto. Solicitar permiso antes de instalar herramientas globales, cambiar sistema, descargar grandes volúmenes o eliminar datos.
- No inventar evidencias ni declarar compilaciones/pruebas de hardware que no se ejecutaron. Registrar fuentes, commits, comandos, resultados, dudas, licencias, supuestos y métricas. Diferenciar hechos observados de hipótesis.
