# SQL Query Service with Lineage & AI

A robust, FastAPI-based backend service designed to store SQL queries, extract their data lineage (tables and columns), and provide AI-driven optimization suggestions.

## 🚀 Features
* **Query Vault:** Persists SQL queries and metadata using SQLAlchemy (SQLite default).
* **Lineage Extraction:** Leverages `sqlglot` to build an Abstract Syntax Tree (AST) for highly accurate, dialect-agnostic parsing of SQL dependencies.
* **AI Automated DBA:** Integrates with OpenAI's GPT models (with a built-in mock fallback) to analyze queries and suggest performance and readability improvements.
* **Resilient:** Uses `tenacity` for exponential backoff during LLM API calls.
* **Interactive Docs:** Auto-generated Swagger UI for easy endpoint testing.

## 📁 Project Structure
```text
.
├── main.py             # FastAPI application and route definitions
├── models.py           # Pydantic validation schemas & API contracts
├── services.py         # Core business logic (Lineage parsing & AI integration)
├── database.py         # SQLAlchemy engine and session management
├── requirements.txt    # Project dependencies
├── DESIGN_JOURNAL.md   # Detailed architectural decisions and evolution
└── README.md           # This file