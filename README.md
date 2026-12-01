# Pre-entrega 4 — Sistema RAG escalable con Pinecone

Módulo de recuperación en Python: ingesta en Pinecone Serverless, búsqueda híbrida
BM25 + vectores mediante `EnsembleRetriever`, y evaluación de cinco preguntas.
No genera respuestas con un LLM: devuelve evidencia documental, como pide esta entrega.

## Requisitos y reproducción

- Python 3.11–3.13 y [uv](https://docs.astral.sh/uv/).
- Cuentas de Pinecone y OpenAI con acceso a embeddings y crédito disponible.
- Una API key de cada proveedor. No se incluyen claves reales en el repositorio.

```bash
uv sync --locked
cp .env.example .env
# Editar .env y completar PINECONE_API_KEY y OPENAI_API_KEY.
uv run setup_index.py
uv run ingest.py
uv run query.py '¿Cómo evitar inyección SQL en sqlite3?'
uv run evaluate.py
uv run pytest -q
```

`.env` debe contener:

```dotenv
PINECONE_API_KEY=tu-clave-pinecone
OPENAI_API_KEY=tu-clave-openai
INDEX_NAME=preentrega4-rag
PINECONE_NAMESPACE=python-docs-v1
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1
```

El script de setup crea el índice si no existe y espera hasta 180 segundos a que
esté listo. Usa **Serverless, AWS us-east-1, cosine y 1536 dimensiones**. Si el índice
existente tiene otro tipo, dimensión o métrica, falla sin modificarlo. La región debe
estar habilitada en tu plan. El namespace se crea al insertar los primeros vectores;
se usa tanto en upsert como en fetch y query. Cada inquilino debe tener su propio
namespace y snapshot; esto no reemplaza la autenticación de una aplicación.

Se fija `pinecone>=7,<8` para usar la API `create_index`/`ServerlessSpec` de esa generación.
`uv.lock` registra las versiones exactas verificadas. No actualizar el SDK a otra versión
mayor sin adaptar y probar su API.

## Organización

| Archivo | Responsabilidad |
| --- | --- |
| `setup_index.py` | Crear/verificar infraestructura |
| `ingest.py` | Cargar, dividir, embeber y subir por lotes de 64 |
| `rag/documents.py` | Cargadores PDF, Markdown y JSON; chunking e IDs |
| `rag/system.py` | Clase `RAGSystem`, BM25, Pinecone y EnsembleRetriever |
| `query.py` | Consultar top-5 desde consola |
| `evaluate.py` | Precision@5 y Recall@5; reporte en consola y JSON |
| `data/documents/` | Diez notas técnicas originales sobre Python |
| `data/golden_set.json` | Cinco preguntas, respuestas y fuentes relevantes |
| `tests/` | Pruebas sin APIs de métricas, corpus y recuperación |

## Ingesta y metadatos

El dataset consiste en notas didácticas originales en español sobre módulos de la
biblioteca estándar de Python. `data/build_dataset.py` permite regenerarlas. No son
una copia ni un espejo exhaustivo de la documentación oficial. Hay diez fuentes para
que un top-5 no incluya automáticamente todo el corpus.

Para otro corpus: `uv run ingest.py --documents /ruta/al/corpus`. Se aceptan `.md`,
PDF con capa de texto (sin OCR) y JSON con un objeto o una lista de objetos:

```json
[{"text": "Contenido técnico", "page": 1, "categories": ["python", "api"]}]
```

`RecursiveCharacterTextSplitter` cuenta tokens con `cl100k_base`: máximo de 650 y
solapamiento de 100. Las notas cortas quedan en un solo chunk; el máximo no obliga a
rellenar textos. Cada vector guarda `text`, `source`, `document_id`, `chunk_id`, `page`,
`categories` y `revision` en metadata. `page` empieza en 1 para PDF y vale 0 cuando no
aplica. El texto se recupera desde Pinecone sin consultar una base relacional.

Los IDs incluyen un hash de versión y de chunk: repetir la misma ingesta hace upsert
sobre los mismos registros. Se verifica la visibilidad de todos los IDs con un plazo
de 120 segundos antes de publicar atómicamente el snapshot BM25 local. Un error de red
o proveedor deja el proceso con salida no exitosa; se puede repetir la ingesta.
La visibilidad en fetch no garantiza disponibilidad inmediata en query: si la primera
evaluación es incompleta, esperar unos segundos y repetir por consistencia eventual.

La consulta filtra por `revision` para usar el mismo corpus que BM25. Versiones anteriores
permanecen almacenadas: no se borran datos automáticamente y pueden sumar almacenamiento.
Para liberar espacio, eliminar únicamente versiones obsoletas de un namespace controlado
usando la consola de Pinecone. Evitar ingestas concurrentes sobre el mismo snapshot local.

## Recuperación híbrida

`RAGSystem` carga BM25 del snapshot de la ingesta, obtiene hasta 30 candidatos de cada
recuperador y combina sus rankings con Reciprocal Rank Fusion mediante
`EnsembleRetriever`, pesos 0.5/0.5 y deduplicación por `chunk_id`. BM25 normaliza mayúsculas
y tokeniza palabras, incluyendo nombres técnicos. No suma directamente scores BM25 y
cosine porque tienen escalas diferentes.

El resultado final conserva el mejor chunk de cada **documento fuente distinto** y
retorna hasta cinco documentos. Con menos de cinco fuentes candidatas devuelve menos;
no inventa resultados. El límite de 30 candidatos puede reducir diversidad en corpus
con muchos chunks de una misma fuente y debe ajustarse mediante evaluación.

Pinecone escala la parte vectorial; BM25 se mantiene en memoria y se reconstruye al
iniciar. Para millones de documentos o múltiples réplicas se necesita un motor léxico
distribuido y compartir el snapshot/versionado de forma consistente. Este proyecto
es un módulo reproducible, no un servicio HTTP ni un sistema de autenticación multiusuario.

## Evaluación y reporte

```bash
uv run evaluate.py --golden data/golden_set.json --output artifacts/evaluation.json
```

El script imprime las fuentes recuperadas, métricas por pregunta y promedio macro:

- **Precision@5 = fuentes relevantes recuperadas / 5**.
- **Recall@5 = fuentes relevantes recuperadas / total de fuentes relevantes**.

Los IDs de evaluación son rutas relativas, por ejemplo `sqlite3.md`. Se deduplican las
fuentes para no premiar varios chunks del mismo documento. El golden set permite
`documentos_relevantes` con varias fuentes; incluye `documento_id_esperado` y una respuesta
de referencia. Las respuestas no se usan como entrada a los recuperadores.

En este benchmark hay **una fuente relevante por pregunta**: un resultado perfecto
implica Recall@5=1.000 y Precision@5=0.200, no Precision@5=1.000. La relevancia se juzga
según las etiquetas del golden set, no automáticamente por la presencia de palabras.

**Estado del reporte:** evaluación real en Pinecone pendiente de claves y ejecución.
No se presentan métricas simuladas como resultados de nube. Las pruebas de evaluación
usan resultados controlados para verificar las fórmulas; no miden calidad del recuperador.
Después de ejecutar el comando, resumir aquí los promedios de `artifacts/evaluation.json`:

| Ejecución | Precision@5 | Recall@5 |
| --- | --- | --- |
| Pinecone + OpenAI | Pendiente | Pendiente |

## Validación local y publicación

```bash
uv run pytest -q
uv run ruff check .
```

Validación local realizada: **6 pruebas aprobadas** y `ruff check` sin errores.
La primera ejecución del chunker descarga el vocabulario público de tiktoken; luego
puede usar su caché. LangChain emite una advertencia de deprecación de community;
se conserva `BM25Retriever` para cumplir la consigna con dependencias bloqueadas.

`.env`, snapshots y resultados locales quedan fuera de Git. Para publicar, crear un
repositorio vacío en GitHub y configurar su URL (reemplazar USUARIO):

```bash
git remote add origin git@github.com:USUARIO/pinecone-hybrid-rag.git
git push -u origin main
```

La creación del índice y los embeddings pueden consumir cuota de las cuentas.

## Referencias

- [Documentación oficial de Python](https://docs.python.org/3/library/)
- [Pinecone Python SDK v7.3.0](https://github.com/pinecone-io/pinecone-python-client/tree/v7.3.0)
- [LangChain EnsembleRetriever y RRF](https://reference.langchain.com/python/langchain-classic/retrievers/ensemble/EnsembleRetriever)
