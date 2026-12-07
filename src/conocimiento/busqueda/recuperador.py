"""Recuperador: la tubería completa de búsqueda, de la pregunta a los 5 mejores fragmentos.

    pregunta ──► vectorial (20) ─┐
             └─► léxica    (20) ─┴─► RRF ─► 10 candidatos ─► reordenador ─► umbral ─► 5

El modo ("vectorial", "lexica" o "hibrida") y si se reordena o no se pueden
cambiar: las evals comparan las combinaciones y nos dicen cuál conviene.
"""

from dataclasses import dataclass
from typing import Literal

from langchain_core.embeddings import Embeddings

from conocimiento.busqueda.hibrida import fusionar_rrf
from conocimiento.busqueda.reordenador import Reordenador
from conocimiento.indice.base import Indice, Resultado

Modo = Literal["vectorial", "lexica", "hibrida"]


@dataclass
class ConfigBusqueda:
    modo: Modo = "hibrida"
    candidatos_por_metodo: int = 20
    candidatos_a_reordenar: int = 10
    fragmentos_en_contexto: int = 5
    puntaje_minimo: int = 1


class Recuperador:
    def __init__(
        self,
        indice: Indice,
        embeddings: Embeddings,
        reordenador: Reordenador | None,
        config: ConfigBusqueda | None = None,
    ):
        self.indice = indice
        self.embeddings = embeddings
        self.reordenador = reordenador
        self.config = config or ConfigBusqueda()

    def buscar(self, consulta: str, grupos: list[str]) -> list[Resultado]:
        """Solo la búsqueda (sin reordenar): la usan las evals de recuperación."""
        c = self.config
        listas: list[list[Resultado]] = []
        if c.modo in ("vectorial", "hibrida"):
            vector = self.embeddings.embed_query(consulta)
            listas.append(self.indice.buscar_vectorial(vector, grupos, c.candidatos_por_metodo))
        if c.modo in ("lexica", "hibrida"):
            listas.append(self.indice.buscar_lexica(consulta, grupos, c.candidatos_por_metodo))
        return fusionar_rrf(listas) if len(listas) > 1 else listas[0]

    def recuperar(self, consulta: str, grupos: list[str]) -> list[Resultado]:
        # PRESTÁ ATENCIÓN ACÁ: los grupos SIEMPRE vienen de quien pregunta (el token
        # de login), nunca del texto de la pregunta ni de lo que diga el LLM.
        c = self.config
        candidatos = self.buscar(consulta, grupos)[: c.candidatos_a_reordenar]
        if self.reordenador is None:
            return candidatos[: c.fragmentos_en_contexto]
        reordenados = self.reordenador.reordenar(consulta, candidatos)
        utiles = [r for r in reordenados if r.puntaje >= c.puntaje_minimo]
        return utiles[: c.fragmentos_en_contexto]
