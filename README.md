# AI Cup Assistant

AI Cup Assistant is a small RAG-powered commerce assistant for a reusable cup printshop.
It includes:
- A FastAPI backend for chat and product APIs
- A Streamlit frontend with conversation and cart UI
- A Chroma vector database for store knowledge retrieval
- Ollama-based LLM + embedding models

## Quickstart

From the project root:

```bash
python3 -m pip install -r requirements.txt
ollama pull llama3 && ollama pull nomic-embed-text
python3 ingest.py
```

Run backend and frontend in separate terminals:

```bash
uvicorn main:app --reload --port 8001
streamlit run app.py
```

## Project Structure

- `main.py`: FastAPI app (chat, products, health)
- `app.py`: Streamlit UI client
- `ingest.py`: Builds/rebuilds Chroma vector store from `data/`
- `rag.py`: Loads persisted Chroma vector DB
- `products.json`: Product catalog used for recommendations
- `data/`: Knowledge files (`.txt`, `.pdf`) for RAG
- `chroma_db/`: Persisted vector store
- `requirements.txt`: Python dependencies

## Requirements

- Python 3.10+
- Ollama installed and running
- PostgreSQL running (local or remote)

Install Python dependencies:

```bash
python3 -m pip install -r requirements.txt
```

## SQL Database Setup

Set the database URL (PostgreSQL):

```bash
export DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/ai_cup"
```

Create the database if it does not exist, then seed it from `products.json`:

```bash
python3 seed_db.py
```

## Ollama Models

This app expects:
- Chat model: `llama3`
- Embedding model: `nomic-embed-text`

Pull them with:

```bash
ollama pull llama3
ollama pull nomic-embed-text
```

## Build the Vector Store

Run ingestion after adding/updating files in `data/`:

```bash
python ingest.py
```

This reads `.txt` and `.pdf` files, chunks them, and stores embeddings in `chroma_db/`.

## Run the Backend API

Start FastAPI on port `8001`:

```bash
uvicorn main:app --reload --port 8001
```

Health check:

```bash
curl http://localhost:8001/health
```

## Run the Frontend

In another terminal:

```bash
streamlit run app.py
```

The UI calls the backend at `http://localhost:8001/chat`.

## API Endpoints

- `GET /health`
- `GET /products`
- `GET /store`
- `POST /chat`

Locale variants are also available:
- `/{locale}/health`
- `/{locale}/products`
- `/{locale}/store`
- `/{locale}/chat`

### Chat Request Example

```bash
curl -X POST http://localhost:8001/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "I have a wedding for 120 guests",
    "history": []
  }'
```

## Notes

- The backend loads `products.json` at startup.
- Conversation history is passed by the frontend and used as short-term memory.
- If you change product data or knowledge files, rerun `python ingest.py`.

## Troubleshooting

- Backend connection error in Streamlit:
  - Make sure FastAPI is running on port `8001`.
- Model not found:
  - Ensure `ollama pull llama3` and `ollama pull nomic-embed-text` were executed.
- Empty or poor RAG responses:
  - Add better source files in `data/` and rerun ingestion.
- Dependency install conflict (FastAPI/Chroma):
  - Use the versions pinned in `requirements.txt`.
  - This project expects `fastapi==0.115.9`, `langchain-chroma==1.1.0`, and `chromadb==1.5.8`.
  - Re-run: `python3 -m pip install -r requirements.txt`.
- `ModuleNotFoundError: No module named 'langchain_chroma'`:
  - This means dependencies are incomplete or stale.
  - Re-run: `python3 -m pip install -r requirements.txt`.
