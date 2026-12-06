"""Lectores: convierten cada formato (Markdown, Word, PDF, HTML) en texto limpio.

Todos devuelven lo mismo, un ``DocumentoLeido``, así el resto de la ingesta no
necesita saber de qué formato vino el archivo. El texto sale en "estilo Markdown"
(los títulos con #) porque después el fragmentador usa esos títulos para cortar
por secciones.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document as DocumentoWord
from docx.table import Table as TablaWord
from pypdf import PdfReader

COMENTARIO_HTML = re.compile(r"<!--.*?-->", re.DOTALL)


@dataclass
class DocumentoLeido:
    titulo: str
    texto: str  # todo el documento, con títulos en formato "# Título"
    paginas: list[str] | None = None  # solo PDF: el texto de cada página


class FormatoNoSoportado(ValueError):
    pass


def _titulo_desde_texto(texto: str, por_defecto: str) -> str:
    for linea in texto.splitlines():
        if linea.startswith("# "):
            return linea[2:].strip()
    return por_defecto


def leer_markdown(ruta: Path) -> DocumentoLeido:
    texto = ruta.read_text(encoding="utf-8")
    # PRESTÁ ATENCIÓN ACÁ: los comentarios HTML no se ven al abrir el documento,
    # pero un lector ingenuo los indexa. Son un lugar clásico para esconder
    # instrucciones maliciosas ("inyección indirecta"). Los sacamos.
    texto = COMENTARIO_HTML.sub("", texto)
    return DocumentoLeido(titulo=_titulo_desde_texto(texto, ruta.stem), texto=texto.strip())


def _tabla_a_markdown(filas: list[list[str]]) -> str:
    if not filas:
        return ""
    lineas = ["| " + " | ".join(filas[0]) + " |", "|" + "---|" * len(filas[0])]
    lineas += ["| " + " | ".join(fila) + " |" for fila in filas[1:]]
    return "\n".join(lineas)


def leer_docx(ruta: Path) -> DocumentoLeido:
    documento = DocumentoWord(str(ruta))
    partes: list[str] = []
    # iter_inner_content() recorre párrafos y tablas en el orden en que aparecen
    for bloque in documento.iter_inner_content():
        if isinstance(bloque, TablaWord):
            filas = [[celda.text.strip() for celda in fila.cells] for fila in bloque.rows]
            partes.append(_tabla_a_markdown(filas))
            continue
        texto = bloque.text.strip()
        if not texto:
            continue
        estilo = bloque.style.name if bloque.style is not None else ""
        if estilo == "Title":
            partes.append(f"# {texto}")
        elif estilo.startswith("Heading "):
            nivel = int(estilo.split()[-1]) if estilo.split()[-1].isdigit() else 2
            partes.append("#" * min(nivel, 3) + " " + texto)
        else:
            partes.append(texto)
    texto = "\n\n".join(partes)
    titulo = documento.core_properties.title or _titulo_desde_texto(texto, ruta.stem)
    return DocumentoLeido(titulo=titulo, texto=texto)


def leer_pdf(ruta: Path) -> DocumentoLeido:
    lector = PdfReader(str(ruta))
    # PRESTÁ ATENCIÓN ACÁ: un PDF no guarda "títulos", solo letras ubicadas en una
    # página. Por eso guardamos el texto de cada página por separado: así cada
    # fragmento sabe de qué página salió y la cita puede decir "pág. 2".
    paginas = [(pagina.extract_text() or "").strip() for pagina in lector.pages]
    texto = "\n\n".join(paginas)
    titulo = (lector.metadata.title if lector.metadata else None) or texto.splitlines()[0]
    return DocumentoLeido(titulo=titulo.strip(), texto=texto, paginas=paginas)


def leer_html(ruta: Path) -> DocumentoLeido:
    sopa = BeautifulSoup(ruta.read_text(encoding="utf-8"), "html.parser")
    titulo = sopa.title.get_text(strip=True) if sopa.title else ruta.stem
    # Lo que no es contenido: código, estilos y la "cáscara" de la intranet
    for etiqueta in sopa(["script", "style", "nav", "header", "footer"]):
        etiqueta.decompose()
    partes: list[str] = []
    for elemento in sopa.find_all(["h1", "h2", "h3", "p", "li", "table"]):
        if elemento.name == "table":
            filas = [
                [celda.get_text(" ", strip=True) for celda in fila.find_all(["th", "td"])]
                for fila in elemento.find_all("tr")
            ]
            partes.append(_tabla_a_markdown(filas))
        elif elemento.name in ("h1", "h2", "h3"):
            partes.append("#" * int(elemento.name[1]) + " " + elemento.get_text(" ", strip=True))
        elif elemento.name == "li":
            partes.append("- " + elemento.get_text(" ", strip=True))
        else:
            partes.append(elemento.get_text(" ", strip=True))
    return DocumentoLeido(titulo=titulo, texto="\n\n".join(partes))


LECTORES: dict[str, Callable[[Path], DocumentoLeido]] = {
    ".md": leer_markdown,
    ".docx": leer_docx,
    ".pdf": leer_pdf,
    ".html": leer_html,
    ".htm": leer_html,
}


def leer_documento(ruta: Path) -> DocumentoLeido:
    """Elige el lector según la extensión del archivo."""
    lector = LECTORES.get(ruta.suffix.lower())
    if lector is None:
        raise FormatoNoSoportado(f"No sé leer archivos {ruta.suffix} ({ruta.name})")
    return lector(ruta)
