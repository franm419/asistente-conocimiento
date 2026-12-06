"""Catálogo de fuentes: qué documentos se indexan y quién puede leer cada uno."""

import logging
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

log = logging.getLogger(__name__)


class EntradaCatalogo(BaseModel):
    ruta: str
    area: str
    grupos: list[str] = Field(min_length=1)
    vigente: bool = True


class Catalogo(BaseModel):
    documentos: list[EntradaCatalogo]

    def por_ruta(self) -> dict[str, EntradaCatalogo]:
        return {entrada.ruta: entrada for entrada in self.documentos}


def cargar_catalogo(carpeta_corpus: Path) -> Catalogo:
    with open(carpeta_corpus / "catalogo.yaml", encoding="utf-8") as archivo:
        return Catalogo.model_validate(yaml.safe_load(archivo))


def archivos_del_corpus(carpeta_corpus: Path) -> list[str]:
    """Rutas relativas de todos los archivos de documentos de la carpeta (menos el catálogo)."""
    return sorted(
        ruta.relative_to(carpeta_corpus).as_posix()
        for ruta in carpeta_corpus.rglob("*")
        if ruta.is_file() and ruta.name != "catalogo.yaml" and not ruta.name.startswith(".")
    )


def archivos_sin_catalogar(carpeta_corpus: Path, catalogo: Catalogo) -> list[str]:
    # PRESTÁ ATENCIÓN ACÁ: "denegar por defecto". Un archivo que no está en el
    # catálogo no tiene permisos definidos, así que NO se indexa: solo avisamos.
    catalogados = catalogo.por_ruta()
    faltantes = [ruta for ruta in archivos_del_corpus(carpeta_corpus) if ruta not in catalogados]
    for ruta in faltantes:
        log.warning("Archivo sin catalogar (no se indexa): %s", ruta)
    return faltantes
