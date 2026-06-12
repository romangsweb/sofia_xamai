# Sofía — Soporte SAP Business One | XAMAI

Chatbot de soporte técnico SAP B1 via Telegram.  
RAG sobre 3,200+ Q&As verificadas con Qdrant + Ollama.

## Stack

- Python 3
- Qdrant (vector search)
- Ollama (`llama3.2:3b` + `nomic-embed-text`)
- Telegram Bot API

## Requisitos

- Ollama corriendo con modelos `llama3.2:3b` y `nomic-embed-text`
- Qdrant con colección `sap_support_qa` cargada
- Python 3.10+

## Instalación

```bash
git clone https://github.com/romangsweb/sofia_xamai
cd sofia_xamai
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edita .env con tus valores
```

## Correr manual

```bash
source venv/bin/activate
source .env
python3 sofia-bot.py
```

## Correr como servicio

```bash
sudo cp sofia-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sofia-bot
```

## Variables de entorno

| Variable | Descripción | Default |
|----------|-------------|---------|
| `TG_TOKEN` | Token del bot de Telegram | requerido |
| `QDRANT_URL` | URL de Qdrant | `http://localhost:6333` |
| `OLLAMA_URL` | URL de Ollama | `http://localhost:11434` |
| `QDRANT_COLLECTION` | Nombre de la colección | `sap_support_qa` |
| `OLLAMA_MODEL` | Modelo de generación | `llama3.2:3b` |
| `OLLAMA_EMBED_MODEL` | Modelo de embeddings | `nomic-embed-text` |
