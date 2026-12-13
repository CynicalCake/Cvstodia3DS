# REA en Cvstodia3DS

Instalación local en Windows x64. Se usó el paquete oficial `rea-agents@7.1.0`. El alcance comprobado es análisis local de artefactos permitidos y el proveedor nativo Ghidra. Para investigación de Unity y .NET siguen disponibles AssetRipper e ILSpy. Graphify se consulta para relacionar componentes, contratos y evidencia.

## Versiones y rutas

Las rutas siguientes son relativas a `E:\Proyectos\3ds-ports\cvstodia3ds`.

| Componente | Versión | Ruta |
| --- | --- | --- |
| Node.js portátil | 24.24.0 x64 | `tools/node/node-v24.24.0-win-x64/` |
| npm portátil | 11.21.3 | En la misma distribución de Node |
| rea-agents | 7.1.0 | `tools/rea/node_modules/rea-agents/` |
| Lanzador del proyecto | Windows cmd | `tools/rea/run-rea.cmd` |
| Ghidra | 12.2 PUBLIC x64 | `tools/ghidra/ghidra_12.2_PUBLIC/` |
| Temurin JDK | 25.0.5.1+2 x64 | `tools/jdk/jdk-25.0.5.1+2/` |

Node global `22.22.2`, npm global `10.8.3` y Java 17 se conservaron. El paquete exige `^22.23.4 || ^24.22.1 || >=26.12.1`; Ghidra 12.2 declara JDK 25 como mínimo. Los downloads se verificaron contra las sumas oficiales. El caché npm está en `tools/.cache/npm/`; los archivos de distribución están en `tools/.cache/rea/`.

| Distribución | Integridad |
| --- | --- |
| Node | SHA-256 `97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc` |
| Ghidra | SHA-256 `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` |
| Temurin | SHA-256 `849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b` |
| rea-agents | SRI `sha512-hUVnKHWF5V2E6S8qFzNsCb80Zy4agVynuv1+4ZzHV0Wt8vVZx2M3OESjrOKORLi5fPYysCnWhAoz4mh+obBkFg==` |

## Instalación y registro

El npm portátil ejecutó `npm install --global --prefix <raíz>\tools\rea --cache <raíz>\tools\.cache\npm --no-fund --no-audit rea-agents@7.1.0`. El prefijo y el entorno se limitaron al proyecto. La configuración usa el ejecutable Node portátil, `scripts/rea.mjs mcp`, y las variables `GHIDRA_INSTALL_DIR` y `JAVA_HOME` en ambos servidores.

| Cliente | Configuración relativa al perfil Windows | Skill y referencias relativas al perfil Windows | Respaldo |
| --- | --- | --- | --- |
| Codex | `.codex/config.toml` | `.agents/skills/reverse-engineer-anything/` | `.codex/config.toml.rea.backup` |
| Antigravity | `.gemini/config/mcp_config.json` | `.gemini/config/skills/reverse-engineer-anything/` | `.gemini/config/mcp_config.json.rea.backup` |

Desde `tools/`, el dry-run y su aplicación usaron los siguientes comandos. No se escribieron reglas de seguridad ni se instaló la instrumentación opcional de Frida. Los respaldos del setup permanecen junto a cada configuración de usuario.

```powershell
.\rea\run-rea.cmd setup --client codex --client antigravity --dry-run --json
.\rea\run-rea.cmd setup --client codex --client antigravity --yes --json
.\rea\run-rea.cmd doctor --provider ghidra --client codex --client antigravity --skill --json
```

## Verificación y uso

- El setup devolvió `ready`. Doctor acotado devolvió `healthy: true` y validó ambos registros, la identidad de la skill, Node, Ghidra, JDK y las protecciones nativas del proveedor. El diagnóstico global también enumera integraciones opcionales ajenas al alcance.
- Las configuraciones reales de ambos clientes pasaron `initialize`, `ping` y `tools/list` por stdio. Cada servidor informó REA 7.1.0 y 285 herramientas. Esto verifica transporte y catálogo. Cada proveedor y formato tiene sus propios requisitos.
- Ghidra ejecutó una prueba funcional de lectura estática del punto de entrada del PE x64 `java.exe` de Temurin. REA devolvió evidencia `procedure_pseudo_code` con proveedor `ghidra` 12.2 y confianza `observed`. El registro privado es `ghidra-pe-probe.json`, SHA-256 `532e4d5aee5484d6cd28d2ef90082d0dcd59859209781bb22f1735ef70cdbf12`.
- Después de guardar trabajo activo, cierra y vuelve a abrir Codex y la aplicación o sesión local de Antigravity que usará REA. En Codex comprueba `codex mcp get rea --json`. En Antigravity, filtra el listado a `agy mcp list | Select-String '^\s*rea\s'`. En una sesión nueva comprueba que aparecen las herramientas de REA y pide una consulta de disponibilidad de Ghidra sin abrir un objetivo. Los clientes ya abiertos pueden retener su configuración anterior.
- El proveedor nativo Windows 12.2 admite familias y formatos acotados, incluyendo PE x64. El ELF ARM de 3DS queda cubierto por devkitARM y sus verificadores en el flujo actual. El CLI puede inspeccionar contenedores sin un proveedor nativo. Guarda nuevas salidas en `artifacts/rea/<contrato>/` y registra alcance, comando, procedencia e incertidumbre en el handoff.
- Logs privados de instalación: `artifacts/rea/setup-7.1.0/`. Mantén la salida completa y la configuración en el equipo. Los respaldos de perfil pueden contener configuración de otros servidores.

[Instalación oficial de REA](https://github.com/morluto/rea/blob/main/docs/getting-started/installation.md) · [Ghidra 12.2](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build) · [Temurin 25](https://adoptium.net/temurin/releases/?version=25)
