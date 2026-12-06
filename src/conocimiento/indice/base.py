"""Las piezas que se guardan en el índice y el "contrato" que cumple cada índice.

Hay dos índices con la misma interfaz:
- ``IndiceMemoria``: todo en listas de Python. Para tests, notebooks y demos.
- ``IndicePostgres``: Postgres + pgvector + búsqueda de texto completo. Para producción.

El resto del sistema (ingesta, búsqueda, agente) solo conoce este contrato, así
que cambiar de índice es cambiar una línea en la fábrica.
"""

import uuid
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Fragmento:
    documento_ruta: str
    orden: int  # posición dentro del documento (0, 1, 2...)
    seccion: str  # "Política de vacaciones › Cómo se piden" o "pág. 2"
    texto: str

    @property
    def id(self) -> str:
        # Id estable: el mismo documento y la misma posición dan siempre el mismo id
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{self.documento_ruta}#{self.orden}"))


@dataclass
class DocumentoIndexado:
    ruta: str
    titulo: str
    area: str
    grupos: list[str]
    vigente: bool
    hash: str  # huella del contenido + permisos: si no cambió, no se reindexa
    fragmentos: list[Fragmento] = field(default_factory=list)


@dataclass
class Resultado:
    """Un fragmento encontrado por una búsqueda, con su puntaje."""

    fragmento_id: str
    documento_ruta: str
    titulo: str
    area: str
    seccion: str
    texto: str
    puntaje: float
    metodo: str  # "vectorial", "lexica", "hibrida", "reordenado"


@dataclass
class InfoDocumento:
    ruta: str
    titulo: str
    area: str
    vigente: bool
    fragmentos: int


def texto_para_indexar(titulo: str, fragmento: Fragmento) -> str:
    """Lo que se convierte en embedding y se indexa para la búsqueda léxica.

    Anteponer título y sección ("encabezado contextual") ayuda mucho: un fragmento
    que dice solo "Son 10 días corridos" no sirve si no sabe que habla de licencias.
    """
    seccion = fragmento.seccion
    # Si la sección ya empieza con el título ("Política de vacaciones › ..."), no lo repetimos
    encabezado = seccion if seccion.startswith(titulo) else f"{titulo} — {seccion}"
    return f"{encabezado}\n{fragmento.texto}"


class Indice(Protocol):
    def hash_guardado(self, ruta: str) -> str | None: ...

    def guardar(self, documento: DocumentoIndexado, vectores: list[list[float]]) -> None: ...

    def eliminar(self, ruta: str) -> None: ...

    def rutas(self) -> list[str]: ...

    def buscar_vectorial(
        self, vector: list[float], grupos: list[str], k: int
    ) -> list[Resultado]: ...

    def buscar_lexica(self, consulta: str, grupos: list[str], k: int) -> list[Resultado]: ...

    def documentos_visibles(self, grupos: list[str]) -> list[InfoDocumento]: ...
