# Cvstodia3DS

Investigación de un port nativo no oficial de Blasphemous (2019) para New Nintendo 3DS con referencia a la copia local del propietario.

Consulta el [estado vigente](docs/STATUS.md), el [contrato R1-001](docs/contracts/R1-001.md) y la [estructura del proyecto](docs/PROJECT_STRUCTURE.md). La evidencia de M2 y M3 y los experimentos previos están enlazados en [hitos históricos](docs/milestones/README.md).

El build de diagnóstico M0 se ejecuta en WSL2 desde el worktree de coordinación. La compilación histórica usa devkitARM con libctru, Citro2D y Citro3D. Usa una ruta nueva dentro de `artifacts/builds/` para cada prueba. [Entorno de compilación](docs/engine/ENVIRONMENT.md)
