"""Fábrica de modelos: los reales y unos "de mentira" para trabajar sin API keys.

- ``crear_modelo_chat``: el modelo principal, el que redacta la respuesta.
- ``crear_modelo_rapido``: uno más barato para tareas chicas (reformular la
  pregunta, puntuar fragmentos). Usar el modelo grande para todo es tirar plata.
- ``crear_embeddings``: convierte texto en vectores.
- ``ModeloReglas`` y ``EmbeddingsLexicos``: imitaciones sin costo para tests, CI
  y demos. No son inteligentes: alcanzan para ver el sistema funcionando.
"""

import hashlib
import math
import re
from collections.abc import Iterator
from typing import Any

from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel

from conocimiento.busqueda.texto import normalizar, palabras_clave, raiz
from conocimiento.config import Settings

DIMENSIONES_FALSAS = 256


# ---------------------------------------------------------------------------
# Modelos reales
# ---------------------------------------------------------------------------
def _razonamiento(modelo: str, esfuerzo: str) -> dict:
    """GPT-6 "piensa" antes de responder; para un RAG alcanza con poco esfuerzo.

    Menos razonamiento = más rápido y más barato. Solo aplica a modelos de OpenAI.
    """
    return {"reasoning_effort": esfuerzo} if modelo.startswith("openai:") else {}


def crear_modelo_chat(settings: Settings) -> BaseChatModel:
    if settings.usar_modelo_falso:
        return ModeloReglas()
    # PRESTÁ ATENCIÓN ACÁ: "proveedor:modelo". Para usar Claude:
    # MODELO_CHAT=anthropic:claude-sonnet-5-5 (y ANTHROPIC_API_KEY en el .env).
    # No pasamos temperature: algunos modelos actuales la rechazan (error 400).
    return init_chat_model(
        settings.modelo_chat,
        max_tokens=1500,
        timeout=60,
        max_retries=2,
        **_razonamiento(settings.modelo_chat, "low"),
    )


def crear_modelo_rapido(settings: Settings) -> BaseChatModel:
    if settings.usar_modelo_falso:
        return ModeloReglas()
    return init_chat_model(
        settings.modelo_rapido,
        max_tokens=800,
        timeout=30,
        max_retries=2,
        **_razonamiento(settings.modelo_rapido, "none"),
    )


def crear_embeddings(settings: Settings) -> Embeddings:
    if settings.usar_modelo_falso:
        return EmbeddingsLexicos()
    return init_embeddings(settings.modelo_embeddings)


def dimensiones(settings: Settings) -> int:
    return DIMENSIONES_FALSAS if settings.usar_modelo_falso else settings.dimensiones_embeddings


# ---------------------------------------------------------------------------
# Embeddings de juguete: bolsa de palabras con "hashing"
# ---------------------------------------------------------------------------
class EmbeddingsLexicos(Embeddings):
    """Cada raíz de palabra prende una posición del vector (elegida con un hash).

    Textos con palabras en común quedan "cerca". Un embedding real además entiende
    sinónimos ("home office" ~ "trabajo remoto"); este no. Por eso las evals con
    modelo falso sirven para probar el circuito, no para medir calidad.
    """

    def __init__(self, dimension: int = DIMENSIONES_FALSAS):
        self.dimension = dimension

    def _vectorizar(self, texto: str) -> list[float]:
        vector = [0.0] * self.dimension
        for palabra in palabras_clave(texto):
            posicion = int(hashlib.md5(raiz(palabra).encode()).hexdigest(), 16) % self.dimension
            vector[posicion] = 1.0
        norma = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / norma for x in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vectorizar(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vectorizar(text)


# ---------------------------------------------------------------------------
# Modelo por reglas (sin API key)
# ---------------------------------------------------------------------------
FUENTE = re.compile(r'<fuente id="(\d+)" titulo="([^"]*)"[^>]*>\n?(.*?)</fuente>', re.DOTALL)
SALUDOS = ("hola", "buen dia", "buenas", "gracias", "chau", "muchas gracias")
SINONIMOS = {
    "home office": "trabajo hibrido remoto",
    "teletrabajo": "trabajo hibrido remoto",
    "sueldo": "salario bandas salariales",
    "clave": "contrasena",
    "password": "contrasena",
    "feriado": "vacaciones",
}


def _uso(entrada: str, salida: str) -> dict:
    """Tokens aproximados (4 caracteres ~ 1 token) para que la auditoría tenga datos."""
    entrada_tokens, salida_tokens = len(entrada) // 4 + 1, len(salida) // 4 + 1
    return {
        "input_tokens": entrada_tokens,
        "output_tokens": salida_tokens,
        "total_tokens": entrada_tokens + salida_tokens,
    }


def _puntaje(proporcion: float) -> int:
    """Qué parte de las palabras de la pregunta tiene el fragmento → puntaje de 0 a 3."""
    if proporcion >= 0.6:
        return 3
    if proporcion >= 0.4:
        return 2
    if proporcion >= 0.34:
        return 1
    return 0


def _texto_de(entrada: Any) -> list[BaseMessage]:
    if hasattr(entrada, "to_messages"):
        return entrada.to_messages()
    return list(entrada)


class ModeloReglas(BaseChatModel):
    """Imita un LLM con reglas simples. Con un modelo real todo esto lo decide el LLM."""

    @property
    def _llm_type(self) -> str:
        return "modelo-reglas"

    # --- Texto libre (la respuesta final) ---
    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs):
        texto = self._redactar(messages)
        entrada = " ".join(m.text for m in messages)
        mensaje = AIMessage(
            content=texto,
            usage_metadata=_uso(entrada, texto),
            response_metadata={"model_name": "modelo-reglas"},
        )
        return ChatResult(generations=[ChatGeneration(message=mensaje)])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs) -> Iterator:
        # Devuelve la respuesta de a pedacitos, como un modelo real con streaming
        texto = self._redactar(messages)
        for palabra in re.findall(r"\S+\s*", texto):
            chunk = ChatGenerationChunk(message=AIMessageChunk(content=palabra))
            if run_manager:
                run_manager.on_llm_new_token(palabra, chunk=chunk)
            yield chunk
        # El último pedacito trae el uso de tokens, como hacen los proveedores reales
        entrada = " ".join(m.text for m in messages)
        yield ChatGenerationChunk(
            message=AIMessageChunk(
                content="",
                usage_metadata=_uso(entrada, texto),
                response_metadata={"model_name": "modelo-reglas"},
            )
        )

    def _redactar(self, mensajes: list[BaseMessage]) -> str:
        sistema = mensajes[0].text if isinstance(mensajes[0], SystemMessage) else ""
        consulta = re.search(r"Consulta interpretada: (.+)", sistema)
        pregunta = consulta.group(1) if consulta else mensajes[-1].text
        fuentes = FUENTE.findall(sistema)
        claves = {raiz(p) for p in palabras_clave(pregunta)}
        # En un seguimiento ("¿y por mudanza?") las palabras del último mensaje pesan más
        ultimas = {raiz(p) for p in palabras_clave(mensajes[-1].text)}
        es_seguimiento = ultimas != claves
        pide_dato = any(p in normalizar(pregunta) for p in ("cuant", "hora", "plazo", "cual"))
        minimo = math.ceil(len(claves) / 3) or 1  # al menos un tercio de las palabras clave
        candidatas = []
        for numero, titulo, cuerpo in fuentes:
            for oracion in re.split(r"(?<=[.:])\s+|\n+", cuerpo):
                oracion = oracion.strip(" -|")
                if len(oracion) < 15 or oracion == titulo:
                    continue
                palabras_oracion = {raiz(p) for p in palabras_clave(oracion)}
                coincidencias = len(claves & palabras_oracion)
                del_seguimiento = es_seguimiento and bool(ultimas & palabras_oracion)
                if coincidencias >= minimo or del_seguimiento:
                    bonus = 0.5 if pide_dato and re.search(r"\d", oracion) else 0
                    if es_seguimiento:
                        bonus += 2 * len(ultimas & palabras_oracion)
                    candidatas.append((coincidencias + bonus, -int(numero), oracion, numero))
        if not candidatas:
            return "No encontré información sobre eso en los documentos disponibles."
        candidatas.sort(key=lambda c: (c[0], c[1]), reverse=True)
        _, _, oracion, numero = candidatas[0]
        return f"Según la documentación interna: {oracion.rstrip('.')} [{numero}]."

    # --- Salida estructurada (reformular, reordenar, juzgar) ---
    def with_structured_output(self, schema: Any, **kwargs: Any) -> Runnable:
        return RunnableLambda(lambda entrada: self._estructurado(schema, _texto_de(entrada)))

    def _estructurado(self, schema: type[BaseModel], mensajes: list[BaseMessage]) -> BaseModel:
        texto = mensajes[-1].text
        nombre = schema.__name__
        if nombre == "ConsultaReformulada":
            return schema(**self._reformular(texto))
        if nombre == "ConsultaAlternativa":
            return schema(consulta=self._sinonimos(texto.split("\n")[-1]))
        if nombre == "Puntajes":
            return schema(puntajes=self._puntuar(texto))
        if nombre == "Veredicto":
            return schema(**self._juzgar(texto))
        raise ValueError(f"ModeloReglas no sabe generar {nombre}")

    @staticmethod
    def _reformular(texto: str) -> dict:
        ultimo = texto.split("Último mensaje:")[-1].strip()
        anteriores = re.findall(r"^Persona: (.+)$", texto, re.MULTILINE)
        normal = " ".join(palabras_clave(ultimo))
        if not normal or normalizar(ultimo).strip("!?. ") in SALUDOS:
            return {"tipo": "charla", "consulta": ultimo}
        palabras = normalizar(ultimo).strip("¿?¡! ").split()
        es_seguimiento = palabras[:1] == ["y"] or (
            len(palabras) <= 5 and bool(set(palabras) & {"eso", "esa", "ese", "las", "los", "lo"})
        )
        if es_seguimiento and anteriores:
            return {"tipo": "buscar", "consulta": f"{anteriores[-1]} {ultimo}"}
        return {"tipo": "buscar", "consulta": ultimo}

    @staticmethod
    def _sinonimos(consulta: str) -> str:
        extra = [valor for clave, valor in SINONIMOS.items() if clave in consulta.lower()]
        return " ".join([consulta, *extra])

    @staticmethod
    def _puntuar(texto: str) -> list[dict]:
        pregunta = texto.split("Pregunta:")[-1].split("\n")[0]
        claves = {raiz(p) for p in palabras_clave(pregunta)}
        puntajes = []
        for numero, cuerpo in re.findall(r"\[(\d+)\] (.+)", texto):
            comunes = claves & {raiz(p) for p in palabras_clave(cuerpo)}
            proporcion = len(comunes) / max(len(claves), 1)
            puntajes.append({"id": int(numero), "puntaje": _puntaje(proporcion)})
        return puntajes

    @staticmethod
    def _juzgar(texto: str) -> dict:
        referencia = texto.split("Respuesta de referencia:")[-1].split("Respuesta a evaluar:")[0]
        respuesta = texto.split("Respuesta a evaluar:")[-1]
        claves = {raiz(p) for p in palabras_clave(referencia)}
        encontradas = claves & {raiz(p) for p in palabras_clave(respuesta)}
        cobertura = len(encontradas) / max(len(claves), 1)
        numeros = re.findall(r"\d[\d.]*", referencia)
        numero_ok = bool(numeros) and numeros[0].rstrip(".") in respuesta
        return {
            "correcta": cobertura >= 0.4 or numero_ok,
            "fundamentada": "[" in respuesta or "No encontré" in respuesta,
            "explicacion": f"Juez simulado: cubre {cobertura:.0%} de las palabras de la referencia",
        }
