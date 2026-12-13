# Coordinación

1. El orquestador comprueba el worktree, rama y commit, carga la skill y toma el contrato oficial de `main`.
2. Cada agente confirma ID, revisión del contrato y base de su rama. Un contrato define dueño, rutas, entradas, salidas, pruebas y criterio de parada.
3. Codex y Antigravity trabajan por separado y publican un [handoff](handoffs/README.md) cada uno. Las discrepancias de interfaz se llevan al orquestador, que versiona el esquema antes de reactivar consumidores.
4. El orquestador revisa diffs, logs, hashes y evidencia. Registra aprobación o bloqueo por tarea en [STATUS](STATUS.md). Solo una integración autorizada y validada puede publicarse según [el procedimiento de releases](PROJECT_STRUCTURE.md#publicaciones-locales).

## Investigación

- **Graphify** consulta en lectura el grafo privado de `artifacts/graphify/graphify-out/` para dependencias, contratos, arquitectura y evidencia. Comprueba los hallazgos contra archivos canónicos. Actualiza las fuentes del corpus si hay cambios estructurales o el grafo queda obsoleto para una pregunta. La edición rutinaria de Markdown no dispara un rebuild completo.
- **REA** se usa de forma focalizada cuando sus proveedores aportan evidencia sobre binarios, formatos o artefactos propios o autorizados. Su [informe](research/REA.md) indica disponibilidad y alcance por proveedor. Dirige las salidas a `artifacts/rea/<contrato>/`.
- **AssetRipper e ILSpy** se preservan como herramientas especializadas de Unity y .NET. Registra capacidades, versiones y límites en el handoff. Conserva la evidencia previa respaldada.
- En el handoff indica herramienta y versión, entrada, resultado, comprobación independiente y preguntas abiertas. Etiqueta la procedencia como `LOCAL_FILE`, `PC_OBSERVED`, `PUBLIC_REFERENCE`, `INFERRED` o `UNKNOWN`. Resume resultados compartibles en Git.
