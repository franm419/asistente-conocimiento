"""Índice en memoria: la misma interfaz que el de Postgres, hecho con listas de Python.

Sirve para entender qué hace por dentro una base vectorial y una búsqueda por
palabras, y para correr tests y demos sin instalar nada. Se pierde al cerrar.
"""

import math
from collections import Counter

from conocimiento.busqueda.texto import palabras_clave, raiz
from conocimiento.indice.base import (
    DocumentoIndexado,
    InfoDocumento,
    Resultado,
    texto_para_indexar,
)

K1 = 1.5  # parámetros clásicos de BM25
B = 0.75


def similitud_coseno(a: list[float], b: list[float]) -> float:
    producto = sum(x * y for x, y in zip(a, b, strict=True))
    normas = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return producto / normas if normas else 0.0


def puede_ver(grupos_documento: list[str], grupos_usuario: list[str]) -> bool:
    """¿Hay al menos un grupo en común entre el documento y la persona?"""
    return bool(set(grupos_documento) & set(grupos_usuario))


class IndiceMemoria:
    def __init__(self) -> None:
        self._documentos: dict[str, DocumentoIndexado] = {}
        self._vectores: dict[str, list[float]] = {}  # id de fragmento -> embedding
        self._terminos: dict[str, Counter] = {}  # id de fragmento -> raíces y cantidad

    # --- Escritura ---
    def hash_guardado(self, ruta: str) -> str | None:
        documento = self._documentos.get(ruta)
        return documento.hash if documento else None

    def guardar(self, documento: DocumentoIndexado, vectores: list[list[float]]) -> None:
        self.eliminar(documento.ruta)  # reemplazo completo del documento
        self._documentos[documento.ruta] = documento
        for fragmento, vector in zip(documento.fragmentos, vectores, strict=True):
            self._vectores[fragmento.id] = vector
            texto = texto_para_indexar(documento.titulo, fragmento)
            self._terminos[fragmento.id] = Counter(raiz(p) for p in palabras_clave(texto))

    def eliminar(self, ruta: str) -> None:
        documento = self._documentos.pop(ruta, None)
        if documento:
            for fragmento in documento.fragmentos:
                self._vectores.pop(fragmento.id, None)
                self._terminos.pop(fragmento.id, None)

    def rutas(self) -> list[str]:
        return sorted(self._documentos)

    # --- Lectura ---
    def _visibles(self, grupos: list[str]):
        # PRESTÁ ATENCIÓN ACÁ: el filtro de permisos se aplica ANTES de buscar.
        # Lo que la persona no puede ver nunca entra en la lista de candidatos.
        for documento in self._documentos.values():
            if documento.vigente and puede_ver(documento.grupos, grupos):
                for fragmento in documento.fragmentos:
                    yield documento, fragmento

    @staticmethod
    def _resultado(documento, fragmento, puntaje: float, metodo: str) -> Resultado:
        return Resultado(
            fragmento_id=fragmento.id,
            documento_ruta=documento.ruta,
            titulo=documento.titulo,
            area=documento.area,
            seccion=fragmento.seccion,
            texto=fragmento.texto,
            puntaje=puntaje,
            metodo=metodo,
        )

    def buscar_vectorial(self, vector: list[float], grupos: list[str], k: int) -> list[Resultado]:
        resultados = [
            self._resultado(d, f, similitud_coseno(vector, self._vectores[f.id]), "vectorial")
            for d, f in self._visibles(grupos)
        ]
        return sorted(resultados, key=lambda r: r.puntaje, reverse=True)[:k]

    def buscar_lexica(self, consulta: str, grupos: list[str], k: int) -> list[Resultado]:
        """BM25: más puntaje si el fragmento tiene palabras raras de la consulta."""
        terminos_consulta = {raiz(p) for p in palabras_clave(consulta)}
        if not terminos_consulta:
            return []
        todos = list(self._terminos.values())
        total = len(todos)
        largo_promedio = sum(sum(c.values()) for c in todos) / max(total, 1)
        resultados = []
        for documento, fragmento in self._visibles(grupos):
            terminos = self._terminos[fragmento.id]
            largo = sum(terminos.values())
            puntaje = 0.0
            for termino in terminos_consulta:
                frecuencia = terminos.get(termino, 0)
                if not frecuencia:
                    continue
                con_termino = sum(1 for c in todos if termino in c)
                # idf: una palabra que aparece en pocos fragmentos vale más
                idf = math.log(1 + (total - con_termino + 0.5) / (con_termino + 0.5))
                puntaje += (
                    idf
                    * frecuencia
                    * (K1 + 1)
                    / (frecuencia + K1 * (1 - B + B * largo / largo_promedio))
                )
            if puntaje > 0:
                resultados.append(self._resultado(documento, fragmento, puntaje, "lexica"))
        return sorted(resultados, key=lambda r: r.puntaje, reverse=True)[:k]

    def documentos_visibles(self, grupos: list[str]) -> list[InfoDocumento]:
        return [
            InfoDocumento(d.ruta, d.titulo, d.area, d.vigente, len(d.fragmentos))
            for d in sorted(self._documentos.values(), key=lambda d: d.ruta)
            if puede_ver(d.grupos, grupos)
        ]
