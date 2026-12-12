# Entorno M0 de Cvstodia3DS

Verificado el 12 de diciembre de 2026 en Windows 11 x64, build `26300.10251`, con WSL `2.7.8.0`. El worktree de motor está en `E:\Proyectos\3ds-ports\cvstodia3ds\codex-workspace`, rama `engine`. La referencia de solo lectura en `references/HK3DS` corresponde a `2425ca1c789df591b65e468b56dc8c8b1b96cd5d`.

## Diagnóstico en Ubuntu 22.04

La distribución `Ubuntu` es WSL2, utiliza `E:\WSL\Ubuntu\ext4.vhdx` y ve el proyecto bajo `/mnt/e`. `getconf GNU_LIBC_VERSION` mostró `glibc 2.35` y `dpkg-query` mostró `libc6:amd64 2.35-0ubuntu3.19`. El SDK instalado es devkitARM `r68-1` con `devkitarm-gcc 16.1.0-1`.

```powershell
wsl.exe -d Ubuntu -u carlos --exec getconf GNU_LIBC_VERSION
wsl.exe -d Ubuntu -u carlos --exec readelf --version-info /opt/devkitpro/devkitARM/bin/arm-none-eabi-gcc
wsl.exe -d Ubuntu -u carlos --exec /opt/devkitpro/devkitARM/bin/arm-none-eabi-gcc --version
```

`readelf` confirmó `GLIBC_2.36` en los requisitos ELF. El tercer comando falló al cargar el propio compilador de Linux.

```text
/opt/devkitpro/devkitARM/bin/arm-none-eabi-gcc: /lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.36' not found (required by /opt/devkitpro/devkitARM/bin/arm-none-eabi-gcc)
```

Ubuntu 24.04 aporta glibc 2.39 a los binarios anfitrión de devkitARM. El ejecutable ARM final se enlaza con el SDK de 3DS mediante `3dsx.specs`. [glibc de Ubuntu 22.04](https://packages.ubuntu.com/jammy/libc6) · [glibc de Ubuntu 24.04](https://packages.ubuntu.com/noble/libc6)

## Instalación separada autorizada

- Distribución WSL2 `Cvstodia-M0`, Ubuntu 24.04.5 LTS x86-64. Se comprobó `glibc 2.39` (`libc6:amd64 2.39-0ubuntu8.8`) y `/mnt/e` en modo `rw`.
- VHDX verificado en `E:\WSL\Cvstodia-M0\distro\ext4.vhdx`. La imagen original de Canonical y sus sumas están en `E:\WSL\Cvstodia-M0\image`.
- El SHA-256 de `ubuntu-24.04.5-wsl-amd64.wsl` coincidió con `bb415d824822c4b878125729af451a5d18fb13d1cf5cbed9a7393ad64ac6039e` en `SHA256SUMS`. `gpgv` confirmó la firma de las sumas con la clave de imágenes de Ubuntu `843938DF228D22F7B3742BC0D94AA3F0EFE21092`. [Imagen oficial](https://releases.ubuntu.com/noble/) · [Sumas oficiales](https://releases.ubuntu.com/noble/SHA256SUMS)
- Se importó como distribución nueva. `wsl -l -v` siguió mostrando `Ubuntu` como predeterminada. Las descargas de apt y pacman se almacenaron dentro del VHDX nuevo. [Comandos oficiales de WSL](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)

```powershell
wsl.exe --import Cvstodia-M0 E:\WSL\Cvstodia-M0\distro E:\WSL\Cvstodia-M0\image\ubuntu-24.04.5-wsl-amd64.wsl --version 2
Get-Item -LiteralPath E:\WSL\Cvstodia-M0\distro\ext4.vhdx
wsl.exe -l -v
wsl.exe -d Cvstodia-M0 -u root --exec getconf GNU_LIBC_VERSION
```

Se revisó el instalador oficial de devkitPro y se aplicaron los pasos necesarios en Noble con apt, que soporta HTTPS. La clave descargada coincidió byte por byte con la de la instalación previa (`534ce02efac65851a80e542b915d1650047c3c6df43c7e20be1375dfa9ab247f`). El repositorio apt quedó con `signed-by` y pacman usó su verificación de firmas. `/etc/mtab` ya apuntaba a `/proc/self/mounts`. [Distribución de devkitPro pacman](https://github.com/devkitPro/pacman/releases)

```bash
# Estos comandos corresponden a Cvstodia-M0, con usuario root.
install -Dm644 /mnt/e/WSL/Cvstodia-M0/image/devkitpro-pub.gpg /usr/share/keyring/devkitpro-pub.gpg
printf '%s\n' 'deb [signed-by=/usr/share/keyring/devkitpro-pub.gpg] https://apt.devkitpro.org stable main' \
  > /etc/apt/sources.list.d/devkitpro.list
apt-get -o APT::Update::Error-Mode=any update
apt-get install -y --no-install-recommends make devkitpro-pacman
dkp-pacman -Sy --needed --noconfirm devkitARM libctru citro2d citro3d 3dstools
useradd --create-home --shell /bin/bash cvstodia
```

| Herramienta | Paquete |
| --- | --- |
| devkitPro pacman / GNU Make | `6.0.1-2` / `4.3-4.1build2` |
| devkitARM / GCC / binutils | `r68-1` / `16.1.0-1` / `2.46.0-1` |
| libctru / Citro2D / Citro3D | `2.7.1-1` / `1.7.0-1` / `1.7.1-2` |
| 3dstools / reglas devkitARM | `1.3.1-3` / `1.6.0-4` |
| Python del sistema | `3.12.3`, usado para verificar el paquete |

El Makefile sigue la estructura de la plantilla `templates/application` de `3ds-examples` y carga las reglas oficiales de la instalación nueva. Se consultó la plantilla del paquete `20240917-1` instalado en Jammy. El script de compilación configura el SDK por proceso y usa el usuario `cvstodia` en los comandos de reproducción. [Plantilla de devkitPro](https://github.com/devkitPro/3ds-examples/blob/master/templates/application/Makefile)

`readelf -A` reporta ARMv6K, Thumb-1 y VFPv2 en `main.o`. El ELF final conserva un atributo agregado ARMv7/Thumb-2 procedente de `_sync_dmb.o` en el `libgcc.a` ARMv6K del SDK. El mapa de enlace muestra su sección `.text` de 8 bytes entre las secciones descartadas y `nm` no lista la rutina. La etiqueta del ELF motivó esta comprobación estática. La ejecución en ARM11 queda por verificar en la consola. [Implementación de barreras de GCC](https://gcc.gnu.org/pipermail/gcc-cvs/2023-November/393872.html)
