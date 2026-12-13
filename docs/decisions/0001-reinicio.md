# 0001 · Reinicio de coordinación

Estado: aprobado por el propietario. Base de la revisión: `restart/r0-governance` desde `d9899d1`. Las ramas comparten el ancestro `8518aaa`.

| Estado preservado | Commit | Tag local |
| --- | --- | --- |
| main | `d9899d16531b2ab9db06eb76d82167fa1b5cc2e6` | `pre-restart/main` |
| engine | `e18bceffed6af65ffe3ac44acf1c76d1a0a76cb6` | `pre-restart/engine` |
| research | `caa8aa9d2ad93498fa731ba8098d43f1c8108a00` | `pre-restart/research` |

Promover la revisión de coordinación a `main` por avance rápido y copiar a cada rama solo el conjunto revisado de archivos comunes. Mantener los historiales de motor y conversores separados. Los estados originales pueden consultarse mediante `git show pre-restart/<rama>`.

Conservar infraestructura genérica, evidencia M2/M3, herramientas, HK3DS y el grafo privado. M4–M8 quedan en su ubicación histórica con índice en [milestones](../milestones/README.md). Conservar rutas existentes evita duplicar paquetes y romper referencias de pruebas. La copia independiente de datos externos requiere un destino de respaldo identificado.
