# Estructura de Cvstodia3DS

Raíz general: `E:\Proyectos\3ds-ports\cvstodia3ds`.

| Directorio | Responsabilidad |
| --- | --- |
| `project/` | Worktree principal y fuente oficial en `main` |
| `codex-workspace/` | Worktree de motor, rama `engine` |
| `antigravity-workspace/` | Worktree de investigación y conversión, rama `research` |
| `references/` | Referencias externas, incluido HK3DS en la revisión fijada |
| `tools/` | Herramientas portátiles nuevas, versiones y cachés en E: |
| `local-assets/` | Datos y evidencias privadas, por origen y contrato |
| `artifacts/builds/` | Binarios y logs experimentales por contrato y ejecución |
| `artifacts/graphify/` y `artifacts/rea/` | Corpus privado existente y salidas acotadas de análisis |
| `releases/latest/` | Última prueba integrada publicada |
| `releases/history/` | Entregas integradas preservadas por hito y número de build |
| `archive/` | Índice de experimentos históricos conservados en su ubicación |
| `backups/` | Respaldos locales de coordinación y herramientas |

AssetRipper, ILSpy y Azahar conservan sus rutas de trabajo bajo `E:\Proyectos\3ds-ports\Herramientas`. Los VHDX conservan sus ubicaciones en `E:\WSL`. Las carpetas históricas M0–M8 mantienen las rutas registradas en logs y scripts. Cualquier respaldo independiente de datos privados requiere un destino con espacio y acceso adecuados.

## Dentro del worktree

- `engine/` contiene C reutilizable y lectores. `platform/3ds/` contiene integración con 3DS y entradas compilables.
- `converters/` contiene código de conversión propio. `schemas/` contiene contratos de datos compartidos y sus versiones, aprobados en `main`.
- `scripts/build/` contiene entradas de compilación y empaquetado. Usa `tests/engine/` o `tests/converters/` según el dueño.
- `docs/` conserva las reglas de coordinación. Usa `contracts/` para encargos, `decisions/` para decisiones, `milestones/` para historia y `handoffs/` para informes de tareas. `docs/research/` y `docs/engine/` documentan componentes y herramientas de vida útil más larga.
- Usa rutas relativas a la raíz general en los informes y nombres por contrato para resultados nuevos. Las rutas de instalación locales se documentan donde se configuran. Usa el [formato único de handoff](handoffs/README.md).

## Publicaciones locales

La carpeta `releases/latest/` se llena con `Cvstodia3DS.zip`, `CHANGELOG.md` y `manifest.json` al aprobar la primera entrega integrada. Los paquetes históricos de las demos conservan su ruta anterior. Las builds experimentales no se promueven a latest.

1. Prepara un staging privado con estructura `3ds/<app>/`, su ejecutable `.3dsx` y todos los archivos requeridos por la build. Crea un [recibo v1](../schemas/release-receipt-v1.md) e incluye el SHA-256 esperado de cada archivo.
2. Desde la raíz general ejecuta:

   ```powershell
   py -3 project/scripts/build/package-release.py --stage artifacts/builds/<build>/sd --receipt artifacts/builds/<build>/receipt.json --changelog artifacts/builds/<build>/CHANGELOG.md
   ```

3. El script coteja inventario y hashes, comprueba la estructura básica del ejecutable y arma un ZIP reproducible de entradas ordenadas, con fecha y permisos fijos. Exige compilación y Azahar aprobados con evidencia; hardware puede quedar pendiente para una entrega destinada a probarse en consola. Un fallo declarado impide publicar. El script verifica metadatos y bytes; la coordinación verifica la evidencia.
4. Cada publicación crea `releases/history/<hito>-build-<seis dígitos>/`. El mismo recibo, payload y changelog se pueden reprocesar. Una revisión de evidencia que cambie el manifiesto usa un número de build nuevo. `latest` se actualiza después de preparar los tres archivos y preservar el historial. Para instalar, extrae el ZIP en la raíz de la microSD y comprueba el alcance en el changelog antes de jugar.
