# %% [markdown]
# # RAG mínimo (Cuaderno 1)
#
# Antes de armar el sistema completo, vemos la idea entera en un solo archivo:
# 1. documentos → 2. embeddings → 3. buscar los más parecidos → 4. armar el prompt → 5. responder.
#
# Corre sin API keys (modelos falsos). Para usar los reales, poné USAR_MODELOS_REALES = True
# y completá OPENAI_API_KEY en el .env.

# %%
import math

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()
USAR_MODELOS_REALES = False

# %% [markdown]
# ## Paso 2: los documentos (versión mini)

# %%
documentos = [
    "Vacaciones: con menos de 5 años de antigüedad corresponden 14 días corridos; "
    "de 5 a 10 años, 21 días.",
    "Vacaciones: se piden en el portal Ceibo Personas con 30 días de anticipación.",
    "VPN: se necesita para entrar al WMS y al ERP desde fuera de la oficina.",
    "Viáticos 2026: el uso de auto particular se paga $380 por kilómetro.",
    "Tóner: se pide a la mesa de ayuda indicando el nombre de la impresora.",
]


# %% [markdown]
# ## Paso 3: embeddings (texto → vector de números)

# %%
if USAR_MODELOS_REALES:
    from langchain.embeddings import init_embeddings

    embeddings = init_embeddings("openai:text-embedding-3-small")
else:
    from conocimiento.llm import EmbeddingsLexicos

    embeddings = EmbeddingsLexicos()

# PRESTÁ ATENCIÓN ACÁ: los documentos se vectorizan UNA vez (al indexar)
vectores = embeddings.embed_documents(documentos)
print(f"{len(vectores)} vectores de {len(vectores[0])} números cada uno")
print("Primeros 8 números del primero:", [round(x, 3) for x in vectores[0][:8]])


# %% [markdown]
# ## Paso 4: buscar los más parecidos a la pregunta (similitud coseno)


# %%
def similitud_coseno(a: list[float], b: list[float]) -> float:
    producto = sum(x * y for x, y in zip(a, b, strict=True))
    normas = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return producto / normas if normas else 0.0


pregunta = "¿Cuántos días de vacaciones tengo con 7 años de antigüedad?"
vector_pregunta = embeddings.embed_query(pregunta)  # la pregunta se vectoriza en cada consulta
puntajes = [
    (similitud_coseno(vector_pregunta, v), d) for v, d in zip(vectores, documentos, strict=True)
]
puntajes.sort(reverse=True)
for puntaje, documento in puntajes:
    print(f"{puntaje:.3f}  {documento[:70]}")
mejores = [d for _, d in puntajes[:2]]


# %% [markdown]
# ## Paso 5: armar el prompt con las fuentes numeradas

# %%
fuentes = "\n".join(
    f'<fuente id="{i}" titulo="Mini corpus">\n{texto}\n</fuente>'
    for i, texto in enumerate(mejores, start=1)
)
sistema = (
    "Respondé SOLO con la información de las fuentes y citá cada dato con [n]. "
    "Si no alcanza, decí que no encontraste la información.\n\n"
    f"<fuentes>\n{fuentes}\n</fuentes>"
)
print(sistema)


# %% [markdown]
# ## Paso 6: el LLM responde (con citas)

# %%
if USAR_MODELOS_REALES:
    from langchain.chat_models import init_chat_model

    modelo = init_chat_model("openai:gpt-6-luna", max_tokens=600)
else:
    from conocimiento.llm import ModeloReglas

    modelo = ModeloReglas()

respuesta = modelo.invoke([SystemMessage(sistema), HumanMessage(pregunta)])
print(respuesta.text)
