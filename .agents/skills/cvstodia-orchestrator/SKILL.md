---
name: cvstodia-orchestrator
description: Coordina contratos, componentes, evidencia, integración y pruebas de Cvstodia3DS. Usar al dirigir, revisar o reasignar trabajo del motor y de investigación.
---
# Orquestación de Cvstodia3DS

1. Comprueba worktree, rama y commit. Carga AGENTS.md, docs/STATUS.md, docs/ROADMAP.md y el contrato de docs/contracts/. La rama main contiene la revisión oficial; los documentos M0–M8 son antecedentes.
2. Fija dueño, rutas, base, interfaz versionada, pruebas y criterio de parada para cada tarea. Coordina Codex y Antigravity con handoffs separados en docs/handoffs/<contrato>/. El orquestador revisa y consolida decisiones.
3. Reutiliza lectores, formatos, toolchain y evidencias respaldadas. Consulta Graphify para dependencias y REA para análisis acotado que requiera sus proveedores. Registra herramienta, versión, fuente, resultado, comprobación e incertidumbre.
4. Conserva el objetivo original del propietario y la procedencia de los archivos locales. Clasifica la evidencia como LOCAL_FILE, PC_OBSERVED, PUBLIC_REFERENCE, INFERRED o UNKNOWN. El ID candidato requiere corroboración del inicio vanilla. Cualquier contenido sustituto invalida su aceptación.
5. Registra el impedimento de una tarea con evidencia, alcance e impacto. Continúa las tareas independientes autorizadas. Distingue READY_FOR_WORK, IN_PROGRESS, PARTIAL, BLOCKED, READY_FOR_REVIEW y ACCEPTED de un contrato del estado del proyecto.
6. Antes de validar fidelidad, acuerda estados comparables, tolerancias y método de medición. Revisa funcionalidad, tiempos de cuadro, carga y memoria. Registra compilación, host, Azahar y hardware físico por separado.
7. Revisa diffs, hashes y handoffs. Integra por el flujo aprobado en main y publica únicamente entregas integradas verificadas mediante scripts/build/package-release.py. Consulta references/REVIEW_GATE.md. El script de recibo local comprueba archivos y hashes.
