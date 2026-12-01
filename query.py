import argparse

from rag.system import RAGSystem

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    args = parser.parse_args()
    for rank, doc in enumerate(RAGSystem().retrieve(args.query), 1):
        print(f"\n{rank}. {doc.metadata['source']} (página {doc.metadata['page']})")
        print(doc.page_content)
