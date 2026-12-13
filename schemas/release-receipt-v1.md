# Recibo de publicación local v1

El documento es un objeto JSON UTF-8. El empaquetador añade `zip_sha256` y `changelog_sha256` al publicarlo.

| Campo | Valor |
| --- | --- |
| `schema` | Entero `1` |
| `milestone` | Identificador de hasta 40 caracteres (letras ASCII, números y guiones) |
| `build` | Entero de 1 a 999999 |
| `scope` | Alcance integrado aprobado para la prueba |
| `entrypoint` | Ruta al ejecutable dentro de `3ds/<app>/`, por ejemplo `3ds/cvstodia3ds/boot.3dsx` |
| `files` | Objeto de rutas POSIX de todos los archivos del staging a SHA-256 en 64 caracteres hexadecimales minúsculos |
| `commits` | Objeto `main`, `engine`, `research`, con SHA Git completo de 40 caracteres hexadecimales minúsculos |
| `versions` | Objeto de nombre de herramienta o formato a su versión concreta |
| `validation` | Objeto con `build`, `azahar` y `hardware`. Cada uno registra `status` y `evidence` |

`build` y `azahar` requieren `passed`. `hardware` admite `pending` o `passed`. `evidence` es una referencia al registro existente o, para la validación física pendiente, el caso a ejecutar en consola. Los hashes describen los bytes ya aprobados. Usa el mismo changelog y recibo para reproducir un build publicado.
