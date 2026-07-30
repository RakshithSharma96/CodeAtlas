<div align="center">
  <img src="./frontend/public/logo.png" alt="CodeAtlas Logo" width="120" />
  <h1>CodeAtlas</h1>
  <p>An intelligent, AI-powered repository explorer and semantic codebase assistant.</p>

  [![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=for-the-badge&logo=typescript&logoColor=white)]()
  [![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)]()
  [![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)]()
  [![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)]()
  [![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)]()
</div>

---

## Overview

**CodeAtlas** transforms static repositories into an interactive, conversational intelligence engine. By combining Retrieval-Augmented Generation (RAG), Abstract Syntax Tree (AST) parsing, and a Multi-Agent architecture, CodeAtlas allows developers to instantly understand complex architectures, trace logic, and ask natural-language questions about massive codebases.

---

## Features

- 🔍 **Semantic Code Search & RAG**: Ask questions in natural language and get precise answers grounded in your source code, complete with file citations.
- 🤖 **Multi-Agent Architecture**: A specialized intent router dynamically dispatches queries to expert agents (Tutor, Code Generator, Repository Expert).
- 🌳 **Intelligent AST Parsing**: Uses `tree-sitter` to chunk code logically by functions, classes, and interfaces rather than arbitrary text limits.
- 🔐 **GitHub OAuth Integration**: Securely connect and import your public GitHub repositories with a single click.
- 🚀 **High-Performance Indexing**: An asynchronous pipeline powered by local ONNX embeddings (`BAAI/bge-small-en-v1.5`) and Qdrant Cloud for ultra-fast, private vector search.
- 💻 **Immersive IDE Interface**: A dark-mode-first developer UI featuring a Monaco code editor, repository file tree explorer, and rich Markdown/Mermaid.js rendering.

---

## Tech Stack

### Frontend
* **Framework:** React 18 (TypeScript), Vite
* **Styling:** Tailwind CSS, Framer Motion
* **Components:** shadcn/ui, Monaco Editor, Lucide React
* **Data Fetching:** TanStack Query, Axios

### Backend
* **Framework:** Python 3, FastAPI
* **Database:** PostgreSQL (Neon), SQLAlchemy, Alembic
* **Auth:** JWT, Passlib, GitHub OAuth 2.0

### AI / Search Infrastructure
* **Vector Database:** Qdrant Cloud
* **Embeddings:** FastEmbed (ONNX Runtime)
* **LLM Orchestration:** Groq API (`qwen/qwen3.6-27b`)
* **Parsing:** Tree-sitter

---

## Architecture

```mermaid
graph TD
    User([User]) --> Frontend[React / Vite Frontend]
    Frontend --> Auth[GitHub OAuth / JWT]
    Frontend --> ChatAPI[FastAPI Chat Endpoint]
    
    subgraph Backend [FastAPI Backend]
        ChatAPI --> IntentRouter[Agent Intent Router]
        IntentRouter --> Agents[Specialized Agents]
        Agents --> RAG[RAG Pipeline]
        RAG --> Reranker[Chunk Reranker]
    end
    
    subgraph Infrastructure [Data Layer]
        Reranker --> Qdrant[(Qdrant Vector DB)]
        Backend --> Postgres[(PostgreSQL Metadata)]
    end
```

---

## Project Structure

```
CodeAtlas/
├── backend/                  # FastAPI Application
│   ├── alembic/              # Database Migrations
│   ├── app/
│   │   ├── api/              # Route Handlers
│   │   ├── core/             # Configuration & Security
│   │   ├── models/           # SQLAlchemy Models
│   │   ├── schemas/          # Pydantic Schemas
│   │   ├── services/         # Business Logic & Agents
│   │   └── main.py           # Application Entrypoint
│   └── requirements.txt
├── frontend/                 # React SPA
│   ├── src/
│   │   ├── api/              # Axios Clients
│   │   ├── components/       # UI Components & Chat
│   │   ├── hooks/            # Custom React Hooks
│   │   ├── pages/            # Application Views
│   │   └── App.tsx           # Router Config
│   ├── package.json
│   └── tailwind.config.js
└── ARCHITECTURE.md           # Detailed Architecture Specs
```

---

## Installation

### 1. Clone the repository
```bash
git clone https://github.com/RakshithSharma96/CodeAtlas.git
cd CodeAtlas
```

### 2. Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Or `venv\Scripts\activate` on Windows
pip install -r requirements.txt
```

### 3. Frontend Setup
```bash
cd ../frontend
npm install
```

---

## Environment Variables

Create a `.env` file in the `backend/` directory with the following keys. Do not expose your secrets in public commits.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Your PostgreSQL connection string |
| `QDRANT_URL` | Your Qdrant Cloud cluster URL |
| `QDRANT_API_KEY` | Your Qdrant API key |
| `GROQ_API_KEY` | Your Groq API key for LLM access |
| `JWT_SECRET_KEY` | A long, random string for signing JWT tokens |
| `GITHUB_CLIENT_ID` | Your GitHub OAuth App Client ID |
| `GITHUB_CLIENT_SECRET` | Your GitHub OAuth App Client Secret |

---

## Running Locally

1. **Start the backend server:**
```bash
cd backend
uvicorn app.main:app --reload
```

2. **Start the frontend development server:**
```bash
cd frontend
npm run dev
```

Visit `http://localhost:5173` in your browser.

---

## Usage

1. **Sign In**: Log in or connect your GitHub account.
2. **Import Repository**: Click "Import Repository" and paste a public GitHub URL or upload a ZIP file.
3. **Wait for Indexing**: CodeAtlas will clone, parse, chunk, and embed your codebase in seconds.
4. **Chat**: Once the repository status reads "Ready", open the workspace and start asking questions!

---

## Screenshots

*(Placeholders for UI Screenshots)*

- **Dashboard View**: `![Dashboard](./path/to/screenshot1.png)`
- **Repository Explorer**: `![Explorer](./path/to/screenshot2.png)`
- **Chat Interface**: `![Chat](./path/to/screenshot3.png)`

---

## Roadmap

- [ ] Add support for private GitHub repositories.
- [ ] Implement cross-repository codebase search.
- [ ] Add streaming response token highlights in the Monaco Editor.
- [ ] Expand Tree-sitter language support (currently Python, JS/TS, Go, Rust).

---

## Author

**Rakshith Sharma**
- GitHub: [@RakshithSharma96](https://github.com/RakshithSharma96)
