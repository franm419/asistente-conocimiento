# %% [markdown]
# # Explorar la búsqueda (Cuadernos 5 y 6)
#
# Indexa el corpus en memoria y compara, para una misma pregunta, qué trae la
# búsqueda vectorial, la léxica, la híbrida (RRF) y la híbrida + reordenador.
# También muestra el efecto de los permisos.

# %%
import logging
from dataclasses import replace

from conocimiento.busqueda.recuperador import ConfigBusqueda, Recuperador
from conocimiento.busqueda.reordenador import ReordenadorLLM
from conocimiento.config import RAIZ
from conocimiento.indice.memoria import IndiceMemoria
from conocimiento.ingesta.pipeline import ingestar
from conocimiento.llm import EmbeddingsLexicos, ModeloReglas

logging.basicConfig(level=logging.ERROR)

indice = IndiceMemoria()
embeddings = EmbeddingsLexicos()
reporte = ingestar(RAIZ / "corpus", indice, embeddings)
print(reporte.resumen())

# %% [markdown]
# ## Las cuatro búsquedas lado a lado

# %%
base = ConfigBusqueda(fragmentos_en_contexto=3)
buscadores = {
    "vectorial": Recuperador(indice, embeddings, None, replace(base, modo="vectorial")),
    "léxica": Recuperador(indice, embeddings, None, replace(base, modo="lexica")),
    "híbrida": Recuperador(indice, embeddings, None, base),
    "híbrida + reordenador": Recuperador(indice, embeddings, ReordenadorLLM(ModeloReglas()), base),
}


def comparar(pregunta: str, grupos: list[str]) -> None:
    print(f"\nPregunta: {pregunta}   (grupos: {grupos})")
    for nombre, buscador in buscadores.items():
        print(f"  {nombre}:")
        for r in buscador.recuperar(pregunta, grupos):
            print(f"    {r.puntaje:7.3f}  {r.documento_ruta:42} {r.seccion[-40:]}")


comparar("¿A qué hora sale el camión para otras provincias?", ["todos", "operaciones"])
comparar("¿Cuánto me pagan por kilómetro con mi auto?", ["todos"])

# %% [markdown]
# ## Permisos: la misma pregunta, dos personas

# %%
comparar("¿Cuál es el mínimo de la banda N2?", ["todos", "operaciones"])  # Bruno
comparar("¿Cuál es el mínimo de la banda N2?", ["todos", "rrhh"])  # Ana
