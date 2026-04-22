"""
Run once to build (or rebuild) the ChromaDB vector store from files in data/.
Usage:
    python ingest.py
Supported file types: .txt, .pdf
"""
import os
from langchain_community.document_loaders import DirectoryLoader, TextLoader, PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

DATA_DIR = "./data"
CHROMA_DIR = "./chroma_db"
EMBED_MODEL = "nomic-embed-text"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


def load_documents():
    docs = []

    txt_loader = DirectoryLoader(DATA_DIR, glob="**/*.txt", loader_cls=TextLoader,
                                 loader_kwargs={"encoding": "utf-8"}, silent_errors=True)
    docs.extend(txt_loader.load())

    pdf_loader = DirectoryLoader(DATA_DIR, glob="**/*.pdf", loader_cls=PyPDFLoader,
                                 silent_errors=True)
    docs.extend(pdf_loader.load())

    return docs


def ingest():
    print(f"Loading documents from '{DATA_DIR}'...")
    docs = load_documents()
    if not docs:
        print("No documents found. Add .txt or .pdf files to the data/ folder.")
        return

    print(f"Loaded {len(docs)} document(s). Splitting into chunks...")
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = splitter.split_documents(docs)
    print(f"Created {len(chunks)} chunks.")

    print(f"Embedding with '{EMBED_MODEL}' and saving to '{CHROMA_DIR}'...")
    embeddings = OllamaEmbeddings(model=EMBED_MODEL)
    db = Chroma.from_documents(chunks, embeddings, persist_directory=CHROMA_DIR)
    print(f"Vector store ready. {db._collection.count()} vectors stored.")


if __name__ == "__main__":
    ingest()
