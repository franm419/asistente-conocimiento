"""Tubería de ingesta: de la carpeta de documentos al índice, de forma incremental.

Para cada documento del catálogo:
1. Calcula su "huella" (hash) con el contenido del archivo y sus permisos.
2. Si la huella es igual a la guardada, no hace nada (ahorra embeddings = plata).
3. Si cambió o es nuevo: lo lee, lo fragmenta, calcula los embeddings y lo guarda.
Al final borra del índice los documentos que ya no están en el catálogo.

Se puede correr todas las veces que quieras: el resultado es el mismo
("idempotente"). Eso permite programarla para que corra sola cada noche.
"""

import hashlib
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.embeddings import Embeddings

from conocimiento.indice.base import DocumentoIndexado, Indice, texto_para_indexar
from conocimiento.ingesta.catalogo import EntradaCatalogo, archivos_sin_catalogar, cargar_catalogo
from conocimiento.ingesta.fragmentador import fragmentar
from conocimiento.ingesta.lectores import leer_documento

log = logging.getLogger(__name__)
LOTE_EMBEDDINGS = 64  # cuántos textos mandamos por llamada a la API de embeddings


@dataclass
class ReporteIngesta:
    nuevos: list[str] = field(default_factory=list)
    actualizados: list[str] = field(default_factory=list)
    sin_cambios: list[str] = field(default_factory=list)
    eliminados: list[str] = field(default_factory=list)
    sin_catalogar: list[str] = field(default_factory=list)
    errores: dict[str, str] = field(default_factory=dict)
    fragmentos_nuevos: int = 0

    def resumen(self) -> str:
        return (
            f"nuevos={len(self.nuevos)} actualizados={len(self.actualizados)} "
            f"sin_cambios={len(self.sin_cambios)} eliminados={len(self.eliminados)} "
            f"sin_catalogar={len(self.sin_catalogar)} errores={len(self.errores)} "
            f"fragmentos_nuevos={self.fragmentos_nuevos}"
        )


def calcular_hash(archivo: Path, entrada: EntradaCatalogo) -> str:
    # PRESTÁ ATENCIÓN ACÁ: la huella incluye los permisos. Si alguien cambia los
    # grupos en el catálogo sin tocar el archivo, igual hay que actualizar el índice.
    huella = hashlib.sha256(archivo.read_bytes())
    huella.update(json.dumps(entrada.model_dump(), sort_keys=True).encode())
    return huella.hexdigest()


def _vectorizar(embeddings: Embeddings, textos: list[str]) -> list[list[float]]:
    vectores: list[list[float]] = []
    for inicio in range(0, len(textos), LOTE_EMBEDDINGS):
        vectores.extend(embeddings.embed_documents(textos[inicio : inicio + LOTE_EMBEDDINGS]))
    return vectores


def ingestar(carpeta: Path, indice: Indice, embeddings: Embeddings) -> ReporteIngesta:
    reporte = ReporteIngesta()
    catalogo = cargar_catalogo(carpeta)
    reporte.sin_catalogar = archivos_sin_catalogar(carpeta, catalogo)

    for entrada in catalogo.documentos:
        archivo = carpeta / entrada.ruta
        try:
            if not archivo.exists():
                raise FileNotFoundError(f"está en el catálogo pero no existe {archivo}")
            huella = calcular_hash(archivo, entrada)
            anterior = indice.hash_guardado(entrada.ruta)
            if anterior == huella:
                reporte.sin_cambios.append(entrada.ruta)
                continue

            leido = leer_documento(archivo)
            fragmentos = fragmentar(entrada.ruta, leido)
            documento = DocumentoIndexado(
                ruta=entrada.ruta,
                titulo=leido.titulo,
                area=entrada.area,
                grupos=entrada.grupos,
                vigente=entrada.vigente,
                hash=huella,
                fragmentos=fragmentos,
            )
            textos = [texto_para_indexar(leido.titulo, f) for f in fragmentos]
            indice.guardar(documento, _vectorizar(embeddings, textos))
            reporte.fragmentos_nuevos += len(fragmentos)
            (reporte.actualizados if anterior else reporte.nuevos).append(entrada.ruta)
        except Exception as error:  # un documento roto no frena a los demás
            log.exception("No se pudo ingestar %s", entrada.ruta)
            reporte.errores[entrada.ruta] = str(error)

    catalogados = {e.ruta for e in catalogo.documentos}
    for ruta in indice.rutas():
        if ruta not in catalogados:
            indice.eliminar(ruta)
            reporte.eliminados.append(ruta)

    log.info("Ingesta terminada: %s", reporte.resumen())
    return reporte
