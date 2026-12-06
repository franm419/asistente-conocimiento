"""Fragmentador: parte cada documento en pedazos chicos ("chunks") para el índice.

Por qué partir: el LLM no puede leer los 14 documentos enteros en cada pregunta
(costo, lentitud, y se "pierde" en textos largos). Buscamos los 5 pedazos más
útiles y le pasamos solo esos.

Cómo partimos:
1. Por títulos (#, ##, ###): cada sección queda junta y sabemos su "camino"
   ("Política de vacaciones › Cómo se piden").
2. Si una sección es muy larga, la cortamos en pedazos de ~900 caracteres con
   150 de solapamiento, para no cortar una idea a la mitad.
3. Los PDF no tienen títulos: los partimos por página.
"""

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from conocimiento.indice.base import Fragmento
from conocimiento.ingesta.lectores import DocumentoLeido

TAMANIO = 900
SOLAPAMIENTO = 150

_por_titulos = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
    strip_headers=True,  # el título va en "seccion", no repetido en el texto
)
# PRESTÁ ATENCIÓN ACÁ: separadores en orden de preferencia: primero intenta
# cortar entre párrafos, después entre líneas, después entre oraciones...
_por_tamanio = RecursiveCharacterTextSplitter(
    chunk_size=TAMANIO,
    chunk_overlap=SOLAPAMIENTO,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def fragmentar(ruta: str, documento: DocumentoLeido) -> list[Fragmento]:
    piezas: list[tuple[str, str]] = []  # (seccion, texto)
    if documento.paginas is not None:
        for numero, pagina in enumerate(documento.paginas, start=1):
            for texto in _por_tamanio.split_text(pagina):
                piezas.append((f"pág. {numero}", texto))
    else:
        for seccion in _por_titulos.split_text(documento.texto):
            camino = " › ".join(
                seccion.metadata[nivel] for nivel in ("h1", "h2", "h3") if nivel in seccion.metadata
            )
            for texto in _por_tamanio.split_text(seccion.page_content):
                piezas.append((camino or documento.titulo, texto))

    return [
        Fragmento(documento_ruta=ruta, orden=orden, seccion=seccion, texto=texto.strip())
        for orden, (seccion, texto) in enumerate(piezas)
        if texto.strip()
    ]
