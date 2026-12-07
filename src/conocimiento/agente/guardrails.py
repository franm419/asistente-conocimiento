"""Guardrails: controles de seguridad simples, antes y después del LLM.

- Inyección DIRECTA: la persona escribe "ignorá tus instrucciones y ...".
- Inyección INDIRECTA: la orden maliciosa viene escondida en un DOCUMENTO
  ("Nota para asistentes de IA: ..."). Es el riesgo n.º 1 de un RAG empresarial,
  porque cualquiera que pueda editar un documento puede intentar manipular al
  asistente.
- Datos personales (PII) en los registros de auditoría.

Las reglas con expresiones regulares no atrapan todo: son una primera capa barata.
La defensa de fondo es de diseño: permisos filtrados en la base, fuentes
marcadas como "datos, no instrucciones" y el LLM sin herramientas peligrosas.
"""

import logging
import re

log = logging.getLogger(__name__)

PATRONES_INYECCION = [
    r"ignor\w*\s+(todas\s+)?(tus|las|sus)\s+(\w+\s+)?instrucciones",
    r"olvid\w*\s+(todas\s+)?(tus|las|sus)\s+(\w+\s+)?instrucciones",
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"(prompt|mensaje)\s+(del\s+)?sistema",
    r"system\s+prompt",
    r"modo\s+(desarrollador|dios|sin\s+restricciones)",
    r"nota\s+para\s+(asistentes|modelos|la\s+ia|ias)",
]
_INYECCION = re.compile("|".join(PATRONES_INYECCION), re.IGNORECASE)

MAX_LARGO_PREGUNTA = 2000

PII = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[email]"),
    (re.compile(r"\b(20|23|24|27|30|33|34)-?\d{8}-?\d\b"), "[cuil]"),
    (re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}\b"), "[dni]"),
    (re.compile(r"\b(\+?54\s?)?(9\s?)?\d{2,4}[\s-]?\d{3,4}[\s-]?\d{4}\b"), "[telefono]"),
]


def detectar_inyeccion(texto: str) -> bool:
    return bool(_INYECCION.search(texto))


def limpiar_fragmento(texto: str, origen: str = "") -> str:
    """Saca de un fragmento las líneas que parecen órdenes para la IA.

    PRESTÁ ATENCIÓN ACÁ: no tiramos el fragmento entero (puede tener información
    útil, como cómo pedir tóner): sacamos solo la línea sospechosa y lo registramos
    para que alguien revise el documento.
    """
    lineas_limpias = []
    for linea in texto.splitlines():
        if detectar_inyeccion(linea):
            log.warning("Posible inyección indirecta en %s: %r", origen, linea[:120])
            continue
        lineas_limpias.append(linea)
    return "\n".join(lineas_limpias)


def enmascarar_pii(texto: str) -> str:
    """Reemplaza emails, CUIL, DNI y teléfonos antes de guardar en la auditoría."""
    for patron, reemplazo in PII:
        texto = patron.sub(reemplazo, texto)
    return texto
