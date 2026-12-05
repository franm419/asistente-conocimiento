"""Configuración: variables de entorno (Settings) + datos de la empresa (empresa.yaml).

- ``Settings`` lee el archivo ``.env`` y las variables de entorno. Los secretos se
  guardan como ``SecretStr`` para que no aparezcan en logs ni en errores.
- ``Empresa`` valida ``config/empresa.yaml``: si falta un campo, falla al arrancar
  y no a mitad de una conversación.
"""

import logging
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]  # carpeta del repo


class Settings(BaseSettings):
    # env_ignore_empty: "DATABASE_URL=" (vacío) en el .env cuenta como "no configurado"
    model_config = SettingsConfigDict(
        env_file=RAIZ / ".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True
    )

    # --- Modelos ---
    # PRESTÁ ATENCIÓN ACÁ: todo con OpenAI = una sola API key (OPENAI_API_KEY).
    modelo_chat: str = "openai:gpt-6-luna"
    modelo_rapido: str = "openai:gpt-6-luna"  # tareas chicas: reformular y reordenar
    modelo_embeddings: str = "openai:text-embedding-3-small"
    dimensiones_embeddings: int = 1536
    # Con true no se llama a ninguna API (tests, demos y CI sin costo)
    usar_modelo_falso: bool = False

    # --- Datos ---
    database_url: str | None = None  # None = todo en memoria
    # true = al arrancar la API, indexa lo que cambió (cómodo para docker compose y demos)
    ingestar_al_iniciar: bool = False
    carpeta_corpus: Path = RAIZ / "corpus"
    archivo_empresa: Path = RAIZ / "config" / "empresa.yaml"
    archivo_usuarios_demo: Path = RAIZ / "config" / "usuarios_demo.yaml"

    # --- Búsqueda (los "perillas" que se ajustan con las evals) ---
    candidatos_por_metodo: int = 20  # cuántos trae cada búsqueda (vectorial y léxica)
    candidatos_a_reordenar: int = 10  # cuántos de la fusión pasan al reordenador
    fragmentos_en_contexto: int = 5  # cuántos llegan al LLM
    puntaje_minimo: int = 1  # del reordenador (0 a 3): debajo de esto se descarta
    max_caracteres_contexto: int = 9000  # presupuesto de contexto (~2.250 tokens)

    # --- Seguridad ---
    # PRESTÁ ATENCIÓN ACÁ: SecretStr evita que la clave se imprima por accidente
    jwt_secreto: SecretStr = SecretStr("solo-para-desarrollo-cambiame-0123456789abcdef")
    entorno: str = "desarrollo"
    mcp_grupos: str = "todos"  # separados por coma

    # --- Costos (USD por millón de tokens) para la auditoría: gpt-6-luna ---
    precio_entrada_mtok: float = 0.10
    precio_salida_mtok: float = 0.50

    @model_validator(mode="after")
    def _clave_segura_en_produccion(self) -> "Settings":
        # En producción no se arranca con la clave de ejemplo ni con una clave corta
        clave = self.jwt_secreto.get_secret_value()
        if self.entorno == "produccion" and ("cambiame" in clave or len(clave) < 32):
            raise ValueError("En producción, JWT_SECRETO tiene que ser una clave propia de 32+")
        return self

    @property
    def es_produccion(self) -> bool:
        return self.entorno == "produccion"


class Empresa(BaseModel):
    nombre: str
    descripcion: str
    nombre_asistente: str


class ConfigEmpresa(BaseModel):
    empresa: Empresa
    grupos: dict[str, str]
    contactos: dict[str, str]

    def contacto(self, area: str | None) -> str:
        return self.contactos.get(area or "general", self.contactos["general"])


def cargar_empresa(ruta: Path) -> ConfigEmpresa:
    with open(ruta, encoding="utf-8") as archivo:
        return ConfigEmpresa.model_validate(yaml.safe_load(archivo))


def cargar_env() -> None:
    """Pasa el .env a las variables de entorno del proceso.

    Settings lee el .env para SUS campos, pero las librerías (OpenAI, Anthropic,
    LangSmith) buscan SUS claves en las variables de entorno: sin esto,
    OPENAI_API_KEY del .env no les llegaría. Una variable ya definida gana.
    Lo llaman los puntos de entrada (API, scripts, MCP), nunca los tests.
    """
    load_dotenv(RAIZ / ".env", override=False)


@lru_cache
def obtener_settings() -> Settings:
    cargar_env()
    return Settings()


def configurar_logging(nivel: str = "INFO") -> None:
    logging.basicConfig(
        level=nivel, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True
    )
    # httpx loguea cada request con la URL completa: lo bajamos a WARNING
    logging.getLogger("httpx").setLevel(logging.WARNING)
