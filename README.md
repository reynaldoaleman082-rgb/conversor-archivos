# Conversor

Conversor de archivos **local** para Linux (KDE / Dolphin). Nada se sube a
internet: todo se procesa en tu equipo.

Arrastra archivos, suéltalos sobre un formato y listo. También puedes usar el
menú contextual de Dolphin.

## Formatos

| Familia | Entra | Sale |
|---|---|---|
| Imagen | JPG, PNG, WEBP, AVIF, HEIC, GIF, BMP, TIFF, ICO, SVG | PNG, JPG, WEBP, AVIF, GIF, BMP, TIFF, ICO, PDF, **Sin fondo (PNG)** |
| PDF | PDF | PNG, JPG, TXT |
| Documento | DOC, DOCX, ODT, RTF, TXT, HTML | PDF, DOCX, ODT, RTF, TXT, HTML |
| Hoja de cálculo | XLS, XLSX, ODS, CSV | PDF, XLSX, ODS, CSV |
| Presentación | PPT, PPTX, ODP | PDF, PPTX, ODP |
| Markdown | MD | HTML, PDF |
| Audio | MP3, WAV, FLAC, OGG, OPUS, M4A, AAC, WMA… | MP3, WAV, FLAC, OGG, OPUS, M4A, AAC |
| Vídeo | MP4, MKV, WEBM, AVI, MOV… | MP4, MKV, WEBM, MOV, AVI, GIF, MP3 (solo audio) |
| Comprimido | ZIP, TAR, TAR.GZ, BZ2, XZ, RAR, 7Z | ZIP, TAR.GZ, extraer |

Los archivos convertidos se guardan **junto al original**. Si ya existe ese
nombre, se añade ` (1)`, ` (2)`, etc.

## Instalación

```bash
./install.sh
```

Instala en tu usuario, sin `sudo`:

- `~/.local/bin/conversor` y `conversor-cli`
- Lanzador en el menú de aplicaciones
- Menús «Convertir con Conversor» en Dolphin

Para desinstalar: `./uninstall.sh`

## Uso

### Interfaz gráfica

```bash
conversor
```

1. Arrastra archivos a la zona de la izquierda, o pulsa «Añadir archivos».
2. Pulsa un formato de la cuadrícula de la derecha.
3. También puedes soltar los archivos **directamente sobre un formato**.

La calidad de imagen (1-100) se cambia con el botón de la foto en la cabecera.
Al terminar una conversión, «Abrir carpeta» lleva al último resultado.

### Quitar el fondo

Elige **Sin fondo (PNG)** para obtener una copia del archivo con transparencia.
Usa el modelo u2net de rembg: analiza la imagen en tu equipo y no la sube a
internet. La primera vez descarga el modelo (~176 MB); después funciona sin red.
El resultado se guarda como `nombre.png` junto al original.

### Dolphin

Clic derecho sobre uno o varios archivos → **Convertir con Conversor**.

El menú empieza con **Abrir Conversor…**, que abre la interfaz con esos archivos
ya cargados. Después aparecen solo los formatos válidos para la selección,
ordenados por categoría (`Imagen · PNG`, `Documento · PDF`, `Audio · MP3`…), y
al final están **Comprimido · ZIP**, **Comprimido · TAR.GZ** y **Extraer aquí**
cuando aplica.

Sigue siendo una sola entrada: KDE no permite submenús anidados en los menús de
servicio.

También funciona **arrastrando con el botón derecho** del ratón: al soltar
aparece el mismo menú.

### Terminal

```bash
conversor-cli --to png foto.jpg
conversor-cli --to sin_fondo foto.jpg
conversor-cli --to pdf informe.docx presentacion.pptx
conversor-cli --to mp3 video.mp4
conversor-cli --to zip carpeta/
conversor-cli --extraer paquete.tar.gz
conversor-cli --quality 95 --to webp imagen.png
conversor-cli --listar
```

## Dependencias

En CachyOS / Arch:

```bash
sudo pacman -S imagemagick ffmpeg libreoffice-fresh poppler ghostscript libarchive libnotify
```

`libarchive` aporta `bsdtar`, necesario para extraer RAR y 7Z.

Para «Sin fondo», `install.sh` crea `.venv/` en el proyecto e instala
`rembg[cpu]` con su modelo. No necesitas `sudo` ni paquetes del sistema
adicionales.

## Limitaciones conocidas

- **Ctrl + arrastrar con menú global**: no es posible en Wayland sin un plugin
  del compositor. En su lugar, usa el menú de Dolphin (clic derecho o arrastre
  con botón derecho).
- **Crear RAR o 7Z**: requiere `p7zip` y no está incluido. Sí se pueden
  **extraer**.
- **EPUB / MOBI**: requiere Calibre (`ebook-convert`), no instalado.
- La conversión de vídeo a WEBM (VP9) puede tardar bastante.
- «Sin fondo» funciona mejor con un único sujeto bien recortado; con fondos
  muy parecidos al sujeto puede dejar zonas imperfectas.

## Estructura

```
conversor-archivos/
├── bin/                  lanzadores
├── conversor/
│   ├── app.py            interfaz GTK4
│   ├── cli.py            línea de comandos
│   ├── engine.py         motores de conversión
│   ├── formats.py        catálogo de formatos
│   ├── quitar_fondo.py   proceso auxiliar de rembg
│   └── servicemenu.py    menús de Dolphin
├── .venv/                entorno de rembg (lo crea install.sh)
├── icono.svg
├── install.sh
└── uninstall.sh
```
