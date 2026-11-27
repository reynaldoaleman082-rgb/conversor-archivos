"""Interfaz gráfica GTK4.

Diseño de dos paneles: a la izquierda la zona de arrastre y la lista de
archivos; a la derecha las tarjetas de formato agrupadas por categoría.
Se puede soltar un archivo en la zona de arrastre o directamente sobre la
tarjeta del formato al que se quiere convertir.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")

from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import formats  # noqa: E402
from .engine import ConversionError, comprimir, convertir  # noqa: E402

CSS = """
/* Paleta propia: el tema Breeze no define los nombres de color de Adwaita */
@define-color conv_azul #3b82f6;
@define-color conv_morado #8b5cf6;
@define-color conv_naranja #f08c00;
@define-color conv_verde #2f9e44;
@define-color conv_ambar #e8a20c;

/* --- Base ------------------------------------------------------------- */
window {
    background: @theme_bg_color;
}

headerbar.barra-superior {
    border-bottom: 1px solid alpha(@borders, 0.55);
    box-shadow: none;
}

.titulo-app {
    font-weight: 800;
    font-size: 1.02em;
    letter-spacing: 0.02em;
}

.subtitulo-app {
    font-size: 0.76em;
    opacity: 0.68;
}

headerbar.barra-superior button {
    border-radius: 10px;
}

headerbar.barra-superior button.sugerido-app {
    padding: 0 14px;
    min-height: 34px;
    font-weight: 600;
}

/* --- Zona de arrastre -------------------------------------------------- */
.zona-soltar {
    background: linear-gradient(135deg, alpha(@conv_azul, 0.20), alpha(@conv_morado, 0.14));
    border: 2px dashed alpha(@theme_selected_bg_color, 0.55);
    border-radius: 18px;
    padding: 20px 14px;
    transition: background 160ms ease, border-color 160ms ease;
}

.zona-soltar.activa {
    background: linear-gradient(135deg, alpha(@conv_azul, 0.36), alpha(@conv_morado, 0.28));
    border: 2px solid @theme_selected_bg_color;
}

.circulo-zona {
    background: alpha(@theme_selected_bg_color, 0.22);
    border-radius: 999px;
    padding: 12px;
}

.titulo-zona {
    font-weight: 700;
    font-size: 1.05em;
}

.pista-zona {
    font-size: 0.84em;
    opacity: 0.70;
}

/* --- Paneles ----------------------------------------------------------- */
.panel {
    background: alpha(@theme_fg_color, 0.035);
    border: 1px solid alpha(@borders, 0.65);
    border-radius: 16px;
}

.titulo-panel {
    font-weight: 700;
    font-size: 1.02em;
}

.contador-panel {
    font-size: 0.78em;
    font-weight: 700;
    padding: 1px 9px;
    border-radius: 999px;
    background: alpha(@theme_selected_bg_color, 0.28);
    color: @theme_fg_color;
}

.pista-panel {
    font-size: 0.8em;
    opacity: 0.65;
}

/* --- Lista de archivos ------------------------------------------------- */
.fila-archivo {
    border-radius: 10px;
}

.fila-archivo:hover {
    background: alpha(@theme_fg_color, 0.06);
}

.nombre-archivo {
    font-weight: 600;
    font-size: 0.94em;
}

.ruta-archivo {
    font-size: 0.78em;
    opacity: 0.62;
}

.boton-quitar {
    opacity: 0.45;
    min-width: 28px;
    min-height: 28px;
}

.boton-quitar:hover {
    opacity: 1;
}

.vacio {
    opacity: 0.55;
    font-size: 0.9em;
}

/* --- Secciones y tarjetas --------------------------------------------- */
.seccion-cat {
    font-size: 0.78em;
    font-weight: 700;
    letter-spacing: 0.10em;
    text-transform: uppercase;
    opacity: 0.82;
}

.linea-cat {
    background: alpha(@borders, 0.7);
    min-height: 1px;
}

.cuerpo-paned > separator {
    background: transparent;
    min-width: 12px;
    border: none;
}

.punto {
    min-width: 9px;
    min-height: 9px;
    border-radius: 999px;
}

.punto-imagen { background: @conv_azul; }
.punto-documento { background: @conv_naranja; }
.punto-audio { background: @conv_verde; }
.punto-video { background: @conv_morado; }
.punto-comprimido { background: @conv_ambar; }
.punto-otro { background: @theme_selected_bg_color; }

.chip {
    padding: 9px;
    border-radius: 14px;
}

.chip-imagen { background: alpha(@conv_azul, 0.18); }
.chip-documento { background: alpha(@conv_naranja, 0.18); }
.chip-audio { background: alpha(@conv_verde, 0.18); }
.chip-video { background: alpha(@conv_morado, 0.18); }
.chip-comprimido { background: alpha(@conv_ambar, 0.18); }
.chip-otro { background: alpha(@theme_selected_bg_color, 0.18); }

.tarjeta {
    background: alpha(@theme_fg_color, 0.045);
    border: 1px solid alpha(@borders, 0.65);
    border-radius: 14px;
    padding: 12px 8px;
    min-width: 88px;
    box-shadow: none;
    transition: background 140ms ease, border-color 140ms ease;
}

.tarjeta:hover {
    background: alpha(@theme_selected_bg_color, 0.18);
    border-color: alpha(@theme_selected_bg_color, 0.65);
}

.tarjeta:active {
    background: alpha(@theme_selected_bg_color, 0.28);
}

.tarjeta.resaltada {
    background: alpha(@theme_selected_bg_color, 0.32);
    border: 1px solid @theme_selected_bg_color;
}

.tarjeta label {
    font-weight: 600;
    font-size: 0.94em;
}

/* --- Avisos ------------------------------------------------------------ */
.aviso-panel {
    border: 1px dashed alpha(@borders, 0.9);
    border-radius: 14px;
    padding: 28px 18px;
    opacity: 0.7;
}

/* --- Pie de estado ----------------------------------------------------- */
.pie {
    border-top: 1px solid alpha(@borders, 0.55);
    background: alpha(@theme_fg_color, 0.025);
}

.estado {
    font-size: 0.9em;
    opacity: 0.78;
}

.barra trough {
    min-height: 6px;
    border-radius: 999px;
    background: alpha(@theme_fg_color, 0.12);
}

.barra progress {
    min-height: 6px;
    border-radius: 999px;
    background: @theme_selected_bg_color;
}

/* --- Detalles ---------------------------------------------------------- */
.detalles {
    border-radius: 12px;
}

.detalles textview {
    background: transparent;
}

.detalles textview text {
    background: alpha(@theme_fg_color, 0.05);
    border-radius: 10px;
    padding: 8px;
}
"""


def _slug_categoria(categoria: str) -> str:
    """Convierte el nombre visible de la categoría en un sufijo de CSS."""
    return {
        "Imagen": "imagen",
        "Documento": "documento",
        "Audio": "audio",
        "Vídeo": "video",
        "Comprimido": "comprimido",
    }.get(categoria, "otro")


def _instalar_css() -> None:
    pantalla = Gdk.Display.get_default()
    if pantalla is None:
        return
    proveedor = Gtk.CssProvider()
    proveedor.load_from_data(CSS.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_display(
        pantalla, proveedor, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )


class VentanaConversor(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application):
        super().__init__(application=app, title="Conversor")
        self.set_default_size(1080, 780)
        self._archivos: list[Path] = []
        self._ocupado = False
        self._calidad = 90
        self._ultima_salida: Path | None = None

        self._construir_cabecera()
        self._construir_contenido()
        self._actualizar_todo()

    # --- Construcción de la interfaz -------------------------------------

    def _construir_cabecera(self) -> None:
        cabecera = Gtk.HeaderBar()
        cabecera.add_css_class("barra-superior")
        self.set_titlebar(cabecera)

        # Título con subtítulo descriptivo
        titulo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        titulo.set_valign(Gtk.Align.CENTER)
        nombre = Gtk.Label(label="Conversor")
        nombre.add_css_class("titulo-app")
        subtitulo = Gtk.Label(label="Imágenes · documentos · audio · vídeo")
        subtitulo.add_css_class("subtitulo-app")
        titulo.append(nombre)
        titulo.append(subtitulo)
        cabecera.set_title_widget(titulo)

        # Acción principal: añadir archivos
        boton_archivos = Gtk.Button()
        boton_archivos.add_css_class("sugerido-app")
        boton_archivos.add_css_class("suggested-action")
        contenido = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        contenido.append(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        contenido.append(Gtk.Label(label="Añadir archivos"))
        boton_archivos.set_child(contenido)
        boton_archivos.set_tooltip_text("Añadir archivos")
        boton_archivos.connect("clicked", self._elegir_archivos)
        cabecera.pack_start(boton_archivos)

        boton_carpeta = Gtk.Button(icon_name="folder-open-symbolic")
        boton_carpeta.add_css_class("flat")
        boton_carpeta.set_tooltip_text("Añadir una carpeta (para comprimir)")
        boton_carpeta.connect("clicked", self._elegir_carpeta)
        cabecera.pack_start(boton_carpeta)

        boton_limpiar = Gtk.Button(icon_name="edit-clear-all-symbolic")
        boton_limpiar.add_css_class("flat")
        boton_limpiar.set_tooltip_text("Quitar todos los archivos")
        boton_limpiar.connect("clicked", self._limpiar)
        cabecera.pack_end(boton_limpiar)

        boton_calidad = Gtk.MenuButton(icon_name="emblem-photos-symbolic")
        boton_calidad.add_css_class("flat")
        boton_calidad.set_tooltip_text("Calidad de imagen")
        popover = Gtk.Popover()
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caja.set_margin_top(14)
        caja.set_margin_bottom(14)
        caja.set_margin_start(14)
        caja.set_margin_end(14)
        encabezado = Gtk.Label(label="Calidad de imagen", xalign=0)
        encabezado.add_css_class("titulo-panel")
        ayuda = Gtk.Label(
            label="Solo afecta a JPG, WEBP, AVIF y TIFF.",
            xalign=0,
            wrap=True,
        )
        ayuda.add_css_class("pista-panel")
        ayuda.set_max_width_chars(26)
        selector = Gtk.SpinButton.new_with_range(1, 100, 1)
        selector.set_value(90)
        selector.set_size_request(130, -1)
        selector.connect("value-changed", self._cambiar_calidad)
        self._etiqueta_calidad = Gtk.Label(label="Calidad de imagen: 90")
        self._etiqueta_calidad.add_css_class("pista-panel")
        caja.append(encabezado)
        caja.append(ayuda)
        caja.append(selector)
        caja.append(self._etiqueta_calidad)
        popover.set_child(caja)
        boton_calidad.set_popover(popover)
        cabecera.pack_end(boton_calidad)

    def _construir_contenido(self) -> None:
        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(raiz)

        # Panel divisible: el usuario puede ensanchar la lista si lo necesita
        cuerpo = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        cuerpo.add_css_class("cuerpo-paned")
        cuerpo.set_position(340)
        cuerpo.set_wide_handle(False)
        cuerpo.set_shrink_start_child(False)
        cuerpo.set_resize_start_child(False)
        cuerpo.set_shrink_end_child(False)
        cuerpo.set_resize_end_child(True)
        cuerpo.set_margin_top(18)
        cuerpo.set_margin_bottom(14)
        cuerpo.set_margin_start(18)
        cuerpo.set_margin_end(18)
        cuerpo.set_vexpand(True)
        raiz.append(cuerpo)

        cuerpo.set_start_child(self._construir_panel_izquierdo())
        cuerpo.set_end_child(self._construir_panel_derecho())
        self._construir_pie(raiz)

        # Soltar en cualquier punto de la ventana también funciona
        self._hacer_zona_destino(raiz, self._soltar_en_zona)

    def _construir_panel_izquierdo(self) -> Gtk.Box:
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        panel.set_size_request(300, -1)
        panel.set_vexpand(True)

        # Zona de arrastre
        self._zona = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._zona.set_valign(Gtk.Align.CENTER)
        self._zona.set_size_request(-1, 176)
        self._zona.add_css_class("zona-soltar")

        circulo = Gtk.Box()
        circulo.add_css_class("circulo-zona")
        circulo.set_halign(Gtk.Align.CENTER)
        icono = Gtk.Image.new_from_icon_name("document-send-symbolic")
        icono.set_pixel_size(38)
        circulo.append(icono)

        titulo = Gtk.Label(label="Arrastra tus archivos")
        titulo.add_css_class("titulo-zona")
        ayuda = Gtk.Label(label="o suéltalos sobre un formato")
        ayuda.add_css_class("pista-zona")
        ayuda.set_wrap(True)
        ayuda.set_justify(Gtk.Justification.CENTER)
        self._zona.append(circulo)
        self._zona.append(titulo)
        self._zona.append(ayuda)
        panel.append(self._zona)

        destino_zona = self._hacer_zona_destino(self._zona, self._soltar_en_zona)
        destino_zona.connect("enter", self._entrar_zona)
        destino_zona.connect("leave", self._salir_zona)

        # Cabecera de la lista de archivos
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        etiqueta = Gtk.Label(label="Archivos")
        etiqueta.add_css_class("titulo-panel")
        etiqueta.set_xalign(0)
        etiqueta.set_hexpand(True)
        self._etiqueta_archivos = Gtk.Label(label="0")
        self._etiqueta_archivos.add_css_class("contador-panel")
        self._etiqueta_archivos.set_valign(Gtk.Align.CENTER)
        fila.append(etiqueta)
        fila.append(self._etiqueta_archivos)
        panel.append(fila)

        # Marco con la lista
        marco = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        marco.add_css_class("panel")
        marco.set_vexpand(True)

        self._lista = Gtk.ListBox()
        self._lista.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll_lista = Gtk.ScrolledWindow()
        scroll_lista.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll_lista.set_child(self._lista)
        scroll_lista.set_vexpand(True)
        scroll_lista.set_margin_top(4)
        scroll_lista.set_margin_bottom(4)
        scroll_lista.set_margin_start(4)
        scroll_lista.set_margin_end(4)
        marco.append(scroll_lista)
        panel.append(marco)

        pista = Gtk.Label(
            label="Los resultados se guardan junto al archivo original.",
            xalign=0,
            wrap=True,
        )
        pista.add_css_class("pista-panel")
        panel.append(pista)
        return panel

    def _construir_panel_derecho(self) -> Gtk.Box:
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.set_hexpand(True)

        cabecera = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._titulo_formatos = Gtk.Label(label="Formatos disponibles")
        self._titulo_formatos.add_css_class("titulo-panel")
        self._titulo_formatos.set_xalign(0)
        self._titulo_formatos.set_hexpand(True)
        self._etiqueta_formatos = Gtk.Label(label="")
        self._etiqueta_formatos.add_css_class("pista-panel")
        self._etiqueta_formatos.set_valign(Gtk.Align.CENTER)
        cabecera.append(self._titulo_formatos)
        cabecera.append(self._etiqueta_formatos)
        panel.append(cabecera)

        self._cuadricula = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self._cuadricula.set_margin_top(2)
        self._cuadricula.set_margin_end(6)
        scroll_formatos = Gtk.ScrolledWindow()
        scroll_formatos.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll_formatos.set_child(self._cuadricula)
        scroll_formatos.set_vexpand(True)
        panel.append(scroll_formatos)
        return panel

    def _construir_pie(self, raiz: Gtk.Box) -> None:
        # Detalles de errores (oculto hasta que haga falta)
        self._detalles = Gtk.Expander(label="Detalles")
        self._detalles.add_css_class("detalles")
        self._detalles.set_margin_top(4)
        self._detalles.set_margin_bottom(4)
        self._detalles.set_margin_start(18)
        self._detalles.set_margin_end(18)
        self._texto = Gtk.TextView()
        self._texto.set_editable(False)
        self._texto.set_cursor_visible(False)
        self._texto.set_monospace(True)
        self._texto.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._texto.set_top_margin(6)
        self._texto.set_bottom_margin(6)
        self._texto.set_left_margin(8)
        self._texto.set_right_margin(8)
        self._buffer = self._texto.get_buffer()
        scroll_detalles = Gtk.ScrolledWindow()
        scroll_detalles.set_child(self._texto)
        scroll_detalles.set_size_request(-1, 110)
        self._detalles.set_child(scroll_detalles)
        self._detalles.set_visible(False)
        raiz.append(self._detalles)

        # Pie de estado
        pie = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        pie.add_css_class("pie")
        pie.set_margin_top(10)
        pie.set_margin_bottom(12)
        pie.set_margin_start(18)
        pie.set_margin_end(18)
        raiz.append(pie)

        self._spinner = Gtk.Spinner()
        self._spinner.set_valign(Gtk.Align.CENTER)
        self._spinner.set_visible(False)
        pie.append(self._spinner)

        self._estado = Gtk.Label(label="Listo")
        self._estado.add_css_class("estado")
        self._estado.set_xalign(0)
        self._estado.set_hexpand(True)
        self._estado.set_ellipsize(Pango.EllipsizeMode.END)
        pie.append(self._estado)

        self._barra = Gtk.ProgressBar()
        self._barra.add_css_class("barra")
        self._barra.set_size_request(190, -1)
        self._barra.set_valign(Gtk.Align.CENTER)
        self._barra.set_visible(False)
        pie.append(self._barra)

        self._boton_abrir = Gtk.Button()
        contenido = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        contenido.append(Gtk.Image.new_from_icon_name("folder-open-symbolic"))
        contenido.append(Gtk.Label(label="Abrir carpeta"))
        self._boton_abrir.set_child(contenido)
        self._boton_abrir.add_css_class("flat")
        self._boton_abrir.set_tooltip_text("Abrir la carpeta del último resultado")
        self._boton_abrir.set_valign(Gtk.Align.CENTER)
        self._boton_abrir.set_visible(False)
        self._boton_abrir.connect("clicked", self._abrir_carpeta)
        pie.append(self._boton_abrir)

    # --- Arrastrar y soltar ----------------------------------------------

    def _hacer_zona_destino(self, widget: Gtk.Widget, callback) -> Gtk.DropTarget:
        destino = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        destino.connect("drop", callback)
        widget.add_controller(destino)
        return destino

    @staticmethod
    def _rutas_de_valor(valor) -> list[Path]:
        rutas: list[Path] = []
        try:
            archivos = valor.get_files()
        except AttributeError:
            return rutas
        for archivo in archivos:
            ruta = archivo.get_path()
            if ruta:
                rutas.append(Path(ruta))
        return rutas

    def _resaltar(self, activa: bool) -> None:
        if activa:
            self._zona.add_css_class("activa")
        else:
            self._zona.remove_css_class("activa")

    @staticmethod
    def _entrar_tarjeta(boton: Gtk.Button):
        boton.add_css_class("resaltada")
        return Gdk.DragAction.COPY

    @staticmethod
    def _salir_tarjeta(boton: Gtk.Button) -> None:
        boton.remove_css_class("resaltada")

    def _entrar_zona(self, _destino, _x, _y):
        self._resaltar(True)
        return Gdk.DragAction.COPY

    def _salir_zona(self, _destino):
        self._resaltar(False)

    def _soltar_en_zona(self, _destino, valor, _x, _y) -> bool:
        self._resaltar(False)
        self.anadir_rutas(self._rutas_de_valor(valor))
        return True

    def _soltar_en_formato(self, target: formats.Target, _destino, valor, _x, _y) -> bool:
        rutas = self._rutas_de_valor(valor)
        if not rutas:
            return False
        self.anadir_rutas(rutas)
        validos = {t.ext for t in formats.compatible_targets(self._archivos)}
        if target.ext not in validos:
            self._mensaje(f"«{target.label}» no sirve para todos los archivos seleccionados")
            return True
        self._convertir(target)
        return True

    # --- Gestión de archivos ---------------------------------------------

    def anadir_rutas(self, rutas: list[Path]) -> None:
        añadidos = 0
        for ruta in rutas:
            ruta = ruta.expanduser()
            if not ruta.exists():
                continue
            if ruta in self._archivos:
                continue
            self._archivos.append(ruta)
            añadidos += 1
        if añadidos:
            self._actualizar_todo()
            self._mensaje(f"{añadidos} añadido(s)")

    def _quitar(self, ruta: Path) -> None:
        if ruta in self._archivos:
            self._archivos.remove(ruta)
            self._actualizar_todo()

    def _limpiar(self, _boton=None) -> None:
        if self._ocupado:
            return
        self._archivos.clear()
        self._actualizar_todo()
        self._mensaje("Listo")

    def _elegir_archivos(self, _boton) -> None:
        dialogo = Gtk.FileDialog(title="Añadir archivos")
        dialogo.open_multiple(self, None, self._al_elegir_archivos)

    def _al_elegir_archivos(self, dialogo, resultado) -> None:
        try:
            modelo = dialogo.open_multiple_finish(resultado)
        except GLib.Error:
            return
        rutas: list[Path] = []
        for indice in range(modelo.get_n_items()):
            archivo = modelo.get_item(indice)
            ruta = archivo.get_path() if archivo else None
            if ruta:
                rutas.append(Path(ruta))
        self.anadir_rutas(rutas)

    def _elegir_carpeta(self, _boton) -> None:
        dialogo = Gtk.FileDialog(title="Añadir carpeta")
        dialogo.select_folder(self, None, self._al_elegir_carpeta)

    def _al_elegir_carpeta(self, dialogo, resultado) -> None:
        try:
            archivo = dialogo.select_folder_finish(resultado)
        except GLib.Error:
            return
        ruta = archivo.get_path() if archivo else None
        if ruta:
            self.anadir_rutas([Path(ruta)])

    def _cambiar_calidad(self, selector) -> None:
        self._calidad = int(selector.get_value())
        self._etiqueta_calidad.set_text(f"Calidad de imagen: {self._calidad}")

    def _abrir_carpeta(self, _boton=None) -> None:
        if self._ultima_salida is None:
            return
        try:
            Gio.AppInfo.launch_default_for_uri(self._ultima_salida.resolve().as_uri(), None)
        except GLib.Error as exc:
            self._mensaje(f"No se pudo abrir la carpeta: {exc.message}")

    # --- Refresco de la interfaz -----------------------------------------

    def _actualizar_todo(self) -> None:
        self._actualizar_lista()
        self._actualizar_formatos()

    def _icono_de(self, ruta: Path) -> str:
        if ruta.is_dir():
            return "folder-symbolic"
        try:
            familia = formats.family_of(ruta)
        except ValueError:
            return "text-x-generic"
        return {
            "imagen": "image-x-generic",
            "pdf": "x-office-document",
            "md": "text-x-generic",
            "writer": "x-office-document",
            "calc": "x-office-spreadsheet",
            "impress": "x-office-presentation",
            "audio": "audio-x-generic",
            "video": "video-x-generic",
            "comprimido": "package-x-generic",
            "carpeta": "folder-symbolic",
        }.get(familia, "text-x-generic")

    @staticmethod
    def _icono_simbolico(nombre: str) -> str:
        """Prefiere la variante simbólica del icono si el tema la tiene."""
        if nombre.endswith("-symbolic"):
            return nombre
        pantalla = Gdk.Display.get_default()
        if pantalla is not None:
            tema = Gtk.IconTheme.get_for_display(pantalla)
            if tema.has_icon(nombre + "-symbolic"):
                return nombre + "-symbolic"
        return nombre

    def _actualizar_lista(self) -> None:
        hijo = self._lista.get_first_child()
        while hijo is not None:
            siguiente = hijo.get_next_sibling()
            self._lista.remove(hijo)
            hijo = siguiente

        total = len(self._archivos)
        self._etiqueta_archivos.set_text(str(total))
        self._etiqueta_archivos.set_tooltip_text(f"{total} archivo(s) en la lista")

        # Estado vacío
        if not self._archivos:
            fila = Gtk.ListBoxRow()
            fila.set_activatable(False)
            fila.set_selectable(False)
            caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            caja.set_valign(Gtk.Align.CENTER)
            caja.set_margin_top(28)
            caja.set_margin_bottom(28)
            icono = Gtk.Image.new_from_icon_name("folder-drag-accept-symbolic")
            icono.set_pixel_size(34)
            icono.add_css_class("vacio")
            texto = Gtk.Label(label="Aún no hay archivos")
            texto.add_css_class("vacio")
            caja.append(icono)
            caja.append(texto)
            fila.set_child(caja)
            self._lista.append(fila)
            return

        for ruta in self._archivos:
            fila = Gtk.ListBoxRow()
            fila.add_css_class("fila-archivo")
            caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            caja.set_margin_top(6)
            caja.set_margin_bottom(6)
            caja.set_margin_start(10)
            caja.set_margin_end(4)

            icono = Gtk.Image.new_from_icon_name(
                self._icono_simbolico(self._icono_de(ruta))
            )
            icono.set_pixel_size(20)
            icono.set_valign(Gtk.Align.CENTER)
            caja.append(icono)

            textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            textos.set_hexpand(True)
            textos.set_valign(Gtk.Align.CENTER)

            nombre = Gtk.Label(label=ruta.name, xalign=0)
            nombre.add_css_class("nombre-archivo")
            nombre.set_ellipsize(Pango.EllipsizeMode.END)

            if ruta.is_dir():
                tipo = "Carpeta"
            else:
                tipo = ruta.suffix.lstrip(".").upper() or "Archivo"
            ubicacion = Gtk.Label(label=f"{tipo} · {ruta.parent}", xalign=0)
            ubicacion.add_css_class("ruta-archivo")
            ubicacion.set_ellipsize(Pango.EllipsizeMode.MIDDLE)

            textos.append(nombre)
            textos.append(ubicacion)
            caja.append(textos)

            quitar = Gtk.Button(icon_name="window-close-symbolic")
            quitar.add_css_class("flat")
            quitar.add_css_class("circular")
            quitar.add_css_class("boton-quitar")
            quitar.set_valign(Gtk.Align.CENTER)
            quitar.set_tooltip_text("Quitar de la lista")
            quitar.connect("clicked", lambda _b, r=ruta: self._quitar(r))
            caja.append(quitar)

            fila.set_child(caja)
            self._lista.append(fila)

    def _actualizar_formatos(self) -> None:
        hijo = self._cuadricula.get_first_child()
        while hijo is not None:
            siguiente = hijo.get_next_sibling()
            self._cuadricula.remove(hijo)
            hijo = siguiente

        con_archivos = bool(self._archivos)
        if con_archivos:
            objetivos = formats.compatible_targets(self._archivos)
        else:
            objetivos = formats.all_targets()

        self._titulo_formatos.set_text(
            "Convertir a" if con_archivos else "Formatos disponibles"
        )
        cantidad = len(objetivos)
        self._etiqueta_formatos.set_text(
            f"{cantidad} formato" if cantidad == 1 else f"{cantidad} formatos"
        )

        if not objetivos:
            aviso = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            aviso.add_css_class("aviso-panel")
            aviso.set_valign(Gtk.Align.START)
            icono = Gtk.Image.new_from_icon_name("dialog-error-symbolic")
            icono.set_pixel_size(34)
            icono.set_halign(Gtk.Align.CENTER)
            texto = Gtk.Label(
                label="No hay un formato común para esta mezcla de archivos.\n"
                      "Prueba a comprimirlos en ZIP o conviértelos por separado."
            )
            texto.set_justify(Gtk.Justification.CENTER)
            texto.set_wrap(True)
            aviso.append(icono)
            aviso.append(texto)
            self._cuadricula.append(aviso)
            return

        categorias: dict[str, list[formats.Target]] = {}
        for target in objetivos:
            categorias.setdefault(target.category, []).append(target)

        for categoria, lista in categorias.items():
            slug = _slug_categoria(categoria)

            encabezado = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            punto = Gtk.Box()
            punto.add_css_class("punto")
            punto.add_css_class(f"punto-{slug}")
            punto.set_size_request(9, 9)
            punto.set_valign(Gtk.Align.CENTER)
            etiqueta = Gtk.Label(label=categoria)
            etiqueta.add_css_class("seccion-cat")
            etiqueta.set_xalign(0)
            linea = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            linea.add_css_class("linea-cat")
            linea.set_hexpand(True)
            linea.set_valign(Gtk.Align.CENTER)
            contador = Gtk.Label(label=str(len(lista)))
            contador.add_css_class("pista-panel")
            contador.set_valign(Gtk.Align.CENTER)
            encabezado.append(punto)
            encabezado.append(etiqueta)
            encabezado.append(linea)
            encabezado.append(contador)
            self._cuadricula.append(encabezado)

            flujo = Gtk.FlowBox()
            flujo.set_selection_mode(Gtk.SelectionMode.NONE)
            flujo.set_max_children_per_line(8)
            flujo.set_min_children_per_line(3)
            flujo.set_row_spacing(10)
            flujo.set_column_spacing(10)
            flujo.set_homogeneous(True)
            for target in lista:
                flujo.append(self._crear_boton_formato(target))
            self._cuadricula.append(flujo)

    def _crear_boton_formato(self, target: formats.Target) -> Gtk.Widget:
        slug = _slug_categoria(target.category)

        boton = Gtk.Button()
        boton.add_css_class("tarjeta")
        boton.set_tooltip_text(target.description or f"Convertir a {target.label}")

        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        chip = Gtk.Box()
        chip.add_css_class("chip")
        chip.add_css_class(f"chip-{slug}")
        chip.set_halign(Gtk.Align.CENTER)
        icono = Gtk.Image.new_from_icon_name(target.icon)
        icono.set_pixel_size(30)
        chip.append(icono)
        texto = Gtk.Label(label=target.label)
        caja.append(chip)
        caja.append(texto)
        boton.set_child(caja)
        boton.connect("clicked", lambda _b, t=target: self._convertir(t))

        destino = self._hacer_zona_destino(
            boton,
            lambda d, valor, x, y, t=target: self._soltar_en_formato(t, d, valor, x, y),
        )
        destino.connect(
            "enter", lambda _d, _x, _y, b=boton: self._entrar_tarjeta(b)
        )
        destino.connect("leave", lambda _d, b=boton: self._salir_tarjeta(b))
        return boton

    # --- Conversión -------------------------------------------------------

    def _mensaje(self, texto: str) -> None:
        self._estado.set_text(texto)
        self._estado.set_tooltip_text(texto)
        self._barra.set_fraction(0)
        self._barra.set_visible(False)
        self._detalles.set_visible(False)

    def _convertir(self, target: formats.Target) -> None:
        if self._ocupado:
            return
        if not self._archivos:
            self._mensaje("Primero añade archivos")
            return
        validos = {t.ext for t in formats.compatible_targets(self._archivos)}
        if target.ext not in validos:
            self._mensaje(f"«{target.label}» no sirve para estos archivos")
            return

        self._ocupado = True
        texto = f"Convirtiendo a {target.label}…"
        self._estado.set_text(texto)
        self._estado.set_tooltip_text(texto)
        self._barra.set_fraction(0)
        self._barra.set_visible(True)
        self._spinner.set_visible(True)
        self._spinner.start()
        self._boton_abrir.set_visible(False)
        self._buffer.set_text("")
        self._detalles.set_visible(False)

        archivos = list(self._archivos)
        hilo = threading.Thread(
            target=self._trabajo, args=(archivos, target), daemon=True
        )
        hilo.start()

    def _trabajo(self, archivos: list[Path], target: formats.Target) -> None:
        resultados: list[Path] = []
        errores: list[str] = []

        if target.ext in {"zip", "tar.gz"}:
            try:
                resultados = comprimir(archivos, target)
                GLib.idle_add(self._registrar, f"✓ {resultados[0].name}")
            except (ConversionError, OSError, ValueError) as exc:
                errores.append(str(exc))
                GLib.idle_add(self._registrar, f"✗ {exc}")
            GLib.idle_add(self._progreso, 1, 1)
        else:
            total = len(archivos)
            for indice, ruta in enumerate(archivos, start=1):
                try:
                    generados = convertir(ruta, target, self._calidad)
                    resultados.extend(generados)
                    nombres = ", ".join(p.name for p in generados)
                    GLib.idle_add(self._registrar, f"✓ {ruta.name} → {nombres}")
                except (ConversionError, OSError, ValueError) as exc:
                    errores.append(f"{ruta.name}: {exc}")
                    GLib.idle_add(self._registrar, f"✗ {ruta.name}: {exc}")
                GLib.idle_add(self._progreso, indice, total)

        GLib.idle_add(self._terminar, resultados, errores)

    def _registrar(self, texto: str) -> bool:
        final = self._buffer.get_end_iter()
        self._buffer.insert(final, texto + "\n")
        return False

    def _progreso(self, hecho: int, total: int) -> bool:
        self._barra.set_fraction(hecho / total if total else 0)
        return False

    def _terminar(self, resultados: list[Path], errores: list[str]) -> bool:
        self._ocupado = False
        self._spinner.stop()
        self._spinner.set_visible(False)
        self._barra.set_fraction(1)

        if resultados:
            primero = resultados[0]
            self._ultima_salida = primero if primero.is_dir() else primero.parent
            self._boton_abrir.set_visible(True)

        if errores:
            self._estado.set_text(
                f"{len(resultados)} creado(s) · {len(errores)} error(es)"
            )
            self._detalles.set_visible(True)
            self._detalles.set_expanded(True)
        elif len(resultados) == 1:
            self._estado.set_text(f"Creado: {resultados[0].name}")
        else:
            self._estado.set_text(f"{len(resultados)} archivos creados")
        self._estado.set_tooltip_text(self._estado.get_text())
        return False


class Aplicacion(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="io.github.rey.Conversor",
            flags=Gio.ApplicationFlags.HANDLES_OPEN,
        )
        self._ventana: VentanaConversor | None = None

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        _instalar_css()
        Gtk.Window.set_default_icon_name("converter")

    def _mostrar(self, rutas: list[Path]) -> None:
        if self._ventana is None:
            self._ventana = VentanaConversor(self)
        self._ventana.present()
        if rutas:
            self._ventana.anadir_rutas(rutas)

    def do_activate(self) -> None:
        self._mostrar([])

    def do_open(self, archivos, _numero, _pista) -> None:
        rutas: list[Path] = []
        for archivo in archivos:
            ruta = archivo.get_path()
            if ruta:
                rutas.append(Path(ruta))
        self._mostrar(rutas)


def main(argv: list[str] | None = None) -> int:
    aplicacion = Aplicacion()
    return aplicacion.run(argv if argv is not None else sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
