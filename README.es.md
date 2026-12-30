# TuxSize

[Português](README.pt-BR.md) · [English](README.md) · **Español**

Analizador de espacio en disco para Linux, inspirado en TreeSize. Escrito en Python 3 con tkinter, usando solo la biblioteca estándar.

![TuxSize — árbol de carpetas con gráfico de los elementos más grandes](assets/screenshots/tema-escuro.png)

## Capturas de pantalla

### Archivos más grandes y tipos de archivo

Descubre qué está ocupando espacio: los archivos más grandes (con filtro por nombre) y el consumo por extensión.

| Archivos más grandes | Tipos de archivo |
|---|---|
| ![Pestaña Archivos más grandes](assets/screenshots/maiores-arquivos.png) | ![Pestaña Tipos de archivo](assets/screenshots/tipos-de-arquivo.png) |

### Temas

Cinco temas, con vista previa al pasar el ratón sobre el nombre (Ctrl+T alterna entre ellos).

| Claro | Cyber |
|---|---|
| ![Tema Claro](assets/screenshots/tema-claro.png) | ![Tema Cyber](assets/screenshots/tema-cyber.png) |
| **Midnight** | **Garden** |
| ![Tema Midnight](assets/screenshots/tema-midnight.png) | ![Tema Garden](assets/screenshots/tema-garden.png) |

> Los ejemplos anteriores se generaron escaneando una carpeta de demostración (interfaz en portugués).

## Requisitos

- Python 3.8+
- tkinter: `sudo apt install python3-tk` (Debian/Ubuntu) · `sudo dnf install python3-tkinter` (Fedora) · `sudo pacman -S tk` (Arch)
- Opcional: `gio` (viene con GNOME/glib2) o `trash-cli`, para enviar a la Papelera elementos que están en otra partición

## Uso

```bash
python3 tuxsize.py                # abre con la última carpeta usada
python3 tuxsize.py /var/log       # escanea de inmediato la carpeta indicada
./install.sh                      # instala en ~/.local (menú de aplicaciones + comando `tuxsize`)
./install.sh --uninstall
```

## Características

- Árbol de carpetas ordenado por tamaño, con barra de %, nº de archivos/carpetas y fecha de última modificación (haz clic en los encabezados para ordenar)
- Panel lateral con un gráfico de los elementos más grandes de la carpeta seleccionada (clic localiza el elemento, doble clic entra en la carpeta)
- Pestañas **Archivos más grandes** (con filtro por nombre) y **Tipos de archivo** (por extensión)
- **5 temas**, elegidos en un selector de la barra (o en Ver → Tema). Pasar el ratón (o las flechas) sobre el nombre de un tema muestra una vista previa; hacer clic confirma y cerrar el selector sin hacer clic vuelve al tema anterior. Ctrl+T también alterna entre ellos:
  - **Oscuro** y **Claro**
  - **Cyber**: cyberpunk, neón cian/magenta/amarillo, fuente monoespaciada, rejilla synthwave, brillo, scanline animada y un título que parpadea como un letrero
  - **Midnight**: oscuro con rojo sangre, un brillo que palpita al ritmo de un corazón y gotas que resbalan por el panel
  - **Garden**: bosque, con fondo verde oscuro, follaje en verdes vivos y toques de madera
  - Las animaciones se pueden desactivar en Herramientas → Opciones
- **Idiomas**: portugués, inglés y español (Herramientas → Idioma). En la primera ejecución, el idioma sigue el del sistema
- **Barra de disco en el pie** con usado, libre y total del disco donde está la carpeta mostrada, con los colores del tema (se vuelve roja/alerta por encima del 90 %)
- Unidades Auto/B/KB/MB/GB/TB
- Modo **tamaño de los archivos** (como `du --apparent-size`) o **espacio ocupado en disco** (como `du`)
- Navegación: entrar en la carpeta (Enter), subir (Backspace), reescanear solo la selección (F5)
- Menú contextual (clic derecho): abrir, mostrar en el gestor de archivos, abrir terminal, **renombrar** (F2), **copiar nombre**, **copiar ruta**, **copiar directorio padre** y propiedades
- Renombrar comprueba que el nombre sea válido y que no exista otro elemento igual, y respeta las mismas protecciones que la eliminación (rutas del sistema, carpetas personales, puntos de montaje)
- Icono propio en la ventana, en el menú de aplicaciones y en "Acerca de" (archivos en `assets/`)
- **Eliminar**: mover a la Papelera (Del) o eliminar permanentemente (Shift+Del), siempre con confirmación. Los totales se actualizan sin volver a escanear
- Exporta las carpetas a CSV (ruta, bytes, archivos, carpetas, fecha de modificación)

## Seguridad y precisión

- No sigue enlaces simbólicos, y cada hardlink se cuenta una sola vez
- `/proc`, `/sys`, `/dev` y `/run` quedan fuera del escaneo (se puede cambiar en Herramientas → Opciones). La opción "no cruzar particiones" equivale a `du -x`
- La eliminación está bloqueada en rutas críticas (`/`, `/etc`, `/usr`, `/home`, `~`…), en carpetas personales (`/home/*`), en la carpeta mostrada arriba, en puntos de montaje y en carpetas que tienen otro disco montado dentro
- Al ejecutarse como root, cualquier cosa dentro de `/usr`, `/etc`, `/boot`, `/var/lib`, etc. también queda bloqueada
- Antes de eliminar, la aplicación comprueba que el elemento sigue siendo el mismo del escaneo (no desapareció, no se convirtió en enlace ni cambió de tipo)
- El CSV exportado protege contra la inyección de fórmulas en Excel/LibreOffice
- Las carpetas sin permiso de lectura aparecen en rojo, con el motivo

## Escanear todo el sistema

Sin root, las carpetas protegidas aparecen como "Permiso denegado". Para verlo todo:

```bash
xhost +si:localuser:root      # permite solo al root local abrir ventanas (Wayland/X11)
sudo python3 tuxsize.py /
xhost -si:localuser:root      # revoca después
```

Prefiere `sudo` sin `-E`: así la configuración y la Papelera del root quedan separadas de las tuyas. El título de la ventana muestra **[ROOT]** en este modo.

La configuración se guarda en `~/.config/tuxsize/config.json`.

## Enlace de GitHub en "Acerca de"

Edita la constante al inicio de `tuxsize.py`:

```python
GITHUB_URL = "https://github.com/tu-usuario/tuxsize"
```

Mientras esté vacía, "Acerca de" muestra "próximamente".

## Limitaciones conocidas

- Todo el árbol se mantiene en memoria: carpetas con millones de archivos pueden ocupar unos cientos de MB de RAM
- Las pestañas "Archivos más grandes" y "Tipos" se calculan en el hilo de la interfaz; con millones de archivos la ventana puede congelarse unos segundos

## Licencia y marcas

Código bajo licencia MIT (archivo `LICENSE`). "TreeSize" es una marca de JAM Software GmbH; este proyecto no tiene relación con ella.
