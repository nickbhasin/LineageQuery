# Design Journal: SQL Query Service with Lineage & AI

## 1. Interpretation & Assumptions
The goal is to build a "Query Management and Intelligence API." This service acts as a repository for SQL queries, a parser to extract data dependencies (lineage), and an automated DBA that leverages AI to suggest optimizations.

**Key Assumptions Made:**
* **Authentication/Users:** I assumed this service operates behind an API Gateway. Therefore, it does not manage user registration or authentication. The `user_id` is assumed to be a UUID extracted from a verified JWT and is simply stored as metadata alongside the query. No local `users` table is maintained to ensure loose coupling.
* **Database Dialect:** SQL syntax varies wildly. For the MVP, I am assuming standard ANSI SQL/PostgreSQL dialects for lineage parsing.
* **Eventual Consistency for AI:** AI inference is slow. I assumed that users do not need AI suggestions synchronously on the very first read, paving the way for asynchronous processing as the system scales.

---

## 2. Incremental Development Strategy

### Phase 0: The Walking Skeleton (Minimal Viable Product)
* **Goal:** Establish the API contract and prove end-to-end connectivity.
* **Tech Stack:** FastAPI, SQLite (in-memory), standard Python libraries.
* **Decisions:** 
  * Used simplistic Regex string parsing to find words after `FROM` and `JOIN` for lineage.
  * Stubbed the AI endpoint to return a hardcoded string `{"suggestion": "Mock: Add an index."}`.
* **Outcome:** Allowed me to quickly write unit tests against the API endpoints before getting bogged down in external API integrations.

### Phase 1: Robust MVP (Production Ready)
* **Goal:** Handle real-world SQL and integrate the actual LLM.
* **Tech Stack:** FastAPI, PostgreSQL, SQLAlchemy ORM, `sqlglot` (for parsing), OpenAI API.
* **Decisions:** 
  * **Lineage Parsing:** Regex completely failed on nested Common Table Expressions (CTEs). I swapped it for `sqlglot` to generate an Abstract Syntax Tree (AST), making table/column extraction deterministic and reliable.
  * **AI Integration:** Integrated the LLM with a strict system prompt to return JSON. Implemented basic `try/except` blocks for HTTP timeouts.

### Phase 2: Scalability & Observability (Target Architecture)
* **Goal:** Support 10M+ queries/day without API timeouts.
* **Decisions:**
  * **Async AI Processing:** LLM calls take 2-10 seconds. In this phase, the `/suggestions` endpoint pushes a job to a Redis/Celery queue and returns a `task_id` (HTTP 202 Accepted). The client polls for completion.
  * **Caching:** Multiple users might submit the same query (e.g., a popular Metabase dashboard query). I introduced Redis to cache lineage and AI suggestions using a SHA-256 hash of the normalized `raw_sql` as the key.
  * **Infrastructure as Code:** Automated the provisioning of the application servers, Redis cache, and PostgreSQL database using Ansible playbooks to ensure reproducible environments across staging and production.

---

## 3. Data Modeling

**Table: `queries`**
* `id` (UUID, Primary Key)
* `user_id` (String/UUID, Indexed for fast retrieval by user)
* `raw_sql` (Text)
* `query_hash` (String, Indexed, SHA-256 of the query for caching)
* `created_at` (Timestamp, Indexed for time-series filtering)

*Trade-off:* For lineage, I initially considered a highly normalized `query_lineage` table (with foreign keys to `queries`). However, to optimize for read-heavy workloads where lineage is usually fetched alongside the query, I decided to store the extracted tables and columns as a `JSONB` column directly in the `queries` table for Phase 1. If we later need to query "Which queries use Table X?", we can index the JSONB column (using GIN indexes in Postgres) or migrate to a relational structure.

---

## 4. AI Integration Strategy & Challenges
* **Prompt Engineering:** The LLM is instructed to act as a Senior Database Administrator. It is strictly prompted to return responses in a specific JSON schema (e.g., `{"optimizations": [...], "security_warnings": [...]}`) to allow the frontend to render it cleanly.
* **Resilience:** Implemented the `tenacity` Python library to handle exponential backoff for LLM API rate limits (HTTP 429) and temporary server errors (HTTP 500s). 
* **Long-term Vision:** Eventually, the AI could be fine-tuned on the company's specific database schema. By feeding the LLM the actual DDL (table structures) alongside the query, the suggestions would change from generic ("add an index") to highly specific ("Add a composite index on `users.org_id` and `users.created_at`").

---

## 5. Debugging & Observability
To ensure future engineers can troubleshoot effectively:
1. **Correlation IDs:** Every incoming API request gets an `X-Request-ID`. This ID is injected into all logs and passed down to the AI workers.
2. **Structured Logging:** Switched from standard text logs to JSON logs. This allows log aggregators to easily filter errors by `user_id` or `endpoint`.
3. **Metrics:** Exposing a `/metrics` endpoint for Prometheus to track:
   * P99 latency of the `/suggestions` endpoint.
   * LLM API failure rates.
   * Cache hit/miss ratio for parsed queries.

---

## 6. Use of AI Tools
Throughout the development of this project, I utilized AI tools to accelerate implementation:
* **Claude 3.5 Sonnet:** I used Claude heavily during Phase 0 to generate the boilerplate FastAPI scaffolding, Pydantic models, and SQLAlchemy configurations. It saved about an hour of typing standard boilerplate.
* **ChatGPT (GPT-4o):** I used ChatGPT as a sounding board for the lineage parsing. I initially asked it to generate a regex for extracting SQL tables. It provided a complex regex that failed on my edge-case tests (subqueries). This failure highlighted the limitations of regex for SQL parsing and directly led to my architectural decision to use the `sqlglot` AST library.
* **Cursor:** Used as my primary IDE. Cursor's inline autocomplete was excellent for generating boilerplate `pytest` fixtures for the mock database and mocking the external LLM responses, allowing me to focus on the core business logic.