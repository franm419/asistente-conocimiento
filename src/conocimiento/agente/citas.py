"""Contexto numerado y verificación de citas.

``armar_contexto`` convierte los fragmentos recuperados en el bloque <fuentes> que
lee el LLM, numerados [1], [2]... ``verificar_citas`` revisa la respuesta: que cada
[n] exista, saca los que no, y arma la lista de fuentes realmente citadas.
"""

import html
import re
from dataclasses import dataclass

from conocimiento.agente.guardrails import limpiar_fragmento

CITA = re.compile(r"\[(\d+)\]")
FRASE_SIN_RESPUESTA = "No encontré información"


@dataclass
class Verificacion:
    texto: str  # la respuesta, sin citas inválidas
    citadas: list[int]  # números de fuente usados (válidos)
    invalidas: list[int]  # números que el LLM inventó
    sin_respuesta: bool  # el LLM dijo que no sabe o no citó nada


def armar_contexto(fragmentos: list[dict], max_caracteres: int) -> tuple[str, list[dict]]:
    """Devuelve el texto <fuente ...> para el prompt y los fragmentos que entraron."""
    bloques, usados, total = [], [], 0
    for fragmento in fragmentos:
        texto = limpiar_fragmento(fragmento["texto"], fragmento["documento_ruta"])
        # PRESTÁ ATENCIÓN ACÁ: presupuesto de contexto. Si no entra, no se agrega:
        # más texto no es mejor (más costo, más lento y el LLM se distrae).
        if usados and total + len(texto) > max_caracteres:
            break
        numero = len(usados) + 1
        # html.escape: un título con comillas no puede "romper" la etiqueta
        titulo = html.escape(fragmento["titulo"], quote=True)
        seccion = html.escape(fragmento["seccion"], quote=True)
        bloques.append(
            f'<fuente id="{numero}" titulo="{titulo}" seccion="{seccion}">\n{texto}\n</fuente>'
        )
        usados.append({**fragmento, "numero": numero})
        total += len(texto)
    return "\n\n".join(bloques), usados


def verificar_citas(respuesta: str, cantidad_fuentes: int) -> Verificacion:
    numeros = [int(n) for n in CITA.findall(respuesta)]
    validas = sorted({n for n in numeros if 1 <= n <= cantidad_fuentes})
    invalidas = sorted({n for n in numeros if not 1 <= n <= cantidad_fuentes})
    texto = respuesta
    for numero in invalidas:
        texto = texto.replace(f"[{numero}]", "")
    # Sin citas = no está fundamentada: la tratamos como "no sé"
    sin_respuesta = FRASE_SIN_RESPUESTA in respuesta or not validas
    return Verificacion(texto.strip(), validas, invalidas, sin_respuesta)
