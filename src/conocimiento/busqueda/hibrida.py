"""Fusión de rankings con RRF (Reciprocal Rank Fusion).

Problema: la búsqueda vectorial da puntajes de 0 a 1 (similitud coseno) y la
léxica da puntajes de BM25 o ts_rank (sin techo). No se pueden sumar: son
"monedas distintas".

Solución de RRF: no mirar el puntaje, solo el PUESTO. Cada lista le da a cada
fragmento 1 / (60 + puesto). Un fragmento que sale arriba en las dos listas
suma mucho; uno que sale en una sola, menos.
"""

from dataclasses import replace

from conocimiento.indice.base import Resultado

K_RRF = 60  # constante del paper original de RRF; suaviza la diferencia entre puestos


def fusionar_rrf(listas: list[list[Resultado]], k: int = K_RRF) -> list[Resultado]:
    puntajes: dict[str, float] = {}
    por_id: dict[str, Resultado] = {}
    for lista in listas:
        for puesto, resultado in enumerate(lista, start=1):
            # PRESTÁ ATENCIÓN ACÁ: solo importa el puesto, no el puntaje original
            puntajes[resultado.fragmento_id] = puntajes.get(resultado.fragmento_id, 0.0) + 1 / (
                k + puesto
            )
            por_id.setdefault(resultado.fragmento_id, resultado)
    ordenados = sorted(puntajes.items(), key=lambda par: par[1], reverse=True)
    return [replace(por_id[i], puntaje=round(p, 5), metodo="hibrida") for i, p in ordenados]
