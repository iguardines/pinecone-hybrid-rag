import time

from langchain_openai import OpenAIEmbeddings
from pinecone import Pinecone, ServerlessSpec

from rag.config import DIMENSION, MODEL, Settings


def embeddings(config: Settings):
    return OpenAIEmbeddings(model=MODEL, dimensions=DIMENSION, api_key=config.openai_key)


def connect(config: Settings, *, create: bool = False):
    pc = Pinecone(api_key=config.pinecone_key)
    if config.index_name not in pc.list_indexes().names():
        if not create:
            raise ValueError("El índice no existe; ejecutar setup_index.py")
        pc.create_index(
            name=config.index_name,
            dimension=DIMENSION,
            metric="cosine",
            spec=ServerlessSpec(cloud=config.cloud, region=config.region),
        )
    deadline = time.monotonic() + 180
    while True:
        description = pc.describe_index(config.index_name)
        if description.dimension != DIMENSION or description.metric != "cosine":
            raise ValueError("El índice debe tener dimensión 1536 y métrica cosine")
        if not description.to_dict()["spec"].get("serverless"):
            raise ValueError("Se requiere un índice Serverless")
        if description.status["ready"]:
            return pc.Index(host=description.host)
        if time.monotonic() >= deadline:
            raise TimeoutError("El índice no estuvo listo en 180 segundos")
        time.sleep(2)
