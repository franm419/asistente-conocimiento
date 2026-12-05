"""Utilidades de texto para la búsqueda léxica (por palabras)."""

import re
import unicodedata

# Palabras muy comunes que no ayudan a encontrar nada ("de", "la", "que"...)
PALABRAS_VACIAS = frozenset(
    """
    a al algo ante antes como con contra cual cuales cuando de del desde donde dos el
    ella ellos en entre era es esa ese eso esta este esto estos fue ha hay la las le les
    lo los mas me mi mis muy ni no nos o otra otro para pero poco por que quien se ser si
    sin sobre son su sus te tiene tienen tu tus un una uno unos y ya yo vos
    puedo hago tengo cuanto cuantos cuanta cuantas cual sabes decime necesito quiero
    """.split()
)


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes: "Vacaciones Días" -> "vacaciones dias"."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower()


def palabras_clave(texto: str) -> list[str]:
    """Las palabras que sirven para buscar: normalizadas, sin vacías y de 3+ letras."""
    return [
        palabra
        for palabra in re.findall(r"[a-z0-9]+", normalizar(texto))
        if len(palabra) >= 3 and palabra not in PALABRAS_VACIAS
    ]


def raiz(palabra: str) -> str:
    """Una "raíz" muy simple: las primeras 5 letras ("vacaciones" -> "vacac").

    Así "licencia" y "licencias" coinciden. Postgres usa un algoritmo de verdad
    (Snowball, para español); este alcanza para el índice en memoria.
    """
    return palabra[:5]
