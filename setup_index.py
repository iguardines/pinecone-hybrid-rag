from rag.cloud import connect
from rag.config import settings

if __name__ == "__main__":
    config = settings(embeddings=False)
    connect(config, create=True)
    print(f"Índice Serverless listo: {config.index_name}; dimensión=1536; métrica=cosine")
