import os
import hashlib
import uuid
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, ForeignKey
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = "sqlite:///./queries_v2.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def generate_query_hash(sql: str) -> str:
    """Normalizes and hashes a SQL string for exact deduplication."""
    normalized_sql = " ".join(sql.strip().lower().split())
    return hashlib.sha256(normalized_sql.encode('utf-8')).hexdigest()


class UniqueQuery(Base):
    __tablename__ = "unique_queries"

    query_hash = Column(String, primary_key=True)
    raw_sql = Column(Text, nullable=False)
    ai_suggestions = Column(JSON, nullable=True)  # Cached LLM response
    llm_model_used = Column(String, nullable=True)

    # Relationships
    executions = relationship("ExecutionLog", back_populates="query", cascade="all, delete-orphan")
    lineage = relationship("QueryLineage", back_populates="query", cascade="all, delete-orphan")


class QueryLineage(Base):
    __tablename__ = "query_lineage"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    query_hash = Column(String, ForeignKey("unique_queries.query_hash", ondelete="CASCADE"), index=True)
    table_name = Column(String, index=True, nullable=False)
    column_name = Column(String, nullable=True)

    query = relationship("UniqueQuery", back_populates="lineage")


class ExecutionLog(Base):
    __tablename__ = "execution_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    query_hash = Column(String, ForeignKey("unique_queries.query_hash"), index=True)
    user_id = Column(String, index=True, nullable=False)
    target_database = Column(String, nullable=False)
    execution_time_ms = Column(Integer, nullable=True)
    status = Column(String, default="SUCCESS", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    query = relationship("UniqueQuery", back_populates="executions")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# execution logs
# postgres stores the metadata of the queries ran
# ran same query. lineage changed
# group by hash - optimize
# query hash - FK
# lineage - large amount
# which database/LLM in dbs