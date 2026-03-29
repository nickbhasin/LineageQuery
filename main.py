from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import database
import models
import services

database.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="SQL Query Intelligence API (v2)", version="2.0.0")


@app.post("/api/v2/executions", response_model=models.ExecutionLogResponse, status_code=201)
def log_query_execution(payload: models.QueryExecutionCreate, db: Session = Depends(database.get_db)):
    # 1. Generate the deterministic hash
    query_hash = database.generate_query_hash(payload.raw_sql)

    # 2. Upsert the Unique Query & Lineage
    unique_query = db.query(database.UniqueQuery).filter_by(query_hash=query_hash).first()

    if not unique_query:
        # We have never seen this query before! Extract lineage and save it.
        unique_query = database.UniqueQuery(query_hash=query_hash, raw_sql=payload.raw_sql)
        db.add(unique_query)
        db.flush()  # Flush to assign the query_hash context

        lineage_data = services.extract_lineage(payload.raw_sql)

        # Normalize lineage into individual rows
        for table in lineage_data.get("tables", []):
            db.add(database.QueryLineage(query_hash=query_hash, table_name=table))
        # Note: sqlglot column mapping to tables is complex; for MVP we log known tables.

    # 3. Always log the execution event
    execution_log = database.ExecutionLog(
        query_hash=query_hash,
        user_id=payload.user_id,
        target_database=payload.target_database,
        execution_time_ms=payload.execution_time_ms,
        status=payload.status
    )
    db.add(execution_log)
    db.commit()
    db.refresh(execution_log)

    return execution_log


@app.get("/api/v2/queries/{query_hash}/lineage", response_model=List[models.LineageItem])
def get_query_lineage(query_hash: str, db: Session = Depends(database.get_db)):
    lineage = db.query(database.QueryLineage).filter_by(query_hash=query_hash).all()
    if not lineage:
        raise HTTPException(status_code=404, detail="Lineage not found for this hash")
    return lineage


@app.get("/api/v2/queries/{query_hash}/suggestions")
async def get_or_generate_suggestions(query_hash: str, db: Session = Depends(database.get_db)):
    unique_query = db.query(database.UniqueQuery).filter_by(query_hash=query_hash).first()
    if not unique_query:
        raise HTTPException(status_code=404, detail="Query not found")

    # CACHE HIT: Return immediately without hitting OpenAI API
    if unique_query.ai_suggestions:
        return {
            "query_hash": query_hash,
            "cached": True,
            "model": unique_query.llm_model_used,
            "suggestions": unique_query.ai_suggestions
        }

    # CACHE MISS: Call OpenAI, then save the response to the database
    try:
        suggestions = await services.get_ai_suggestions(unique_query.raw_sql)

        # Save to DB for the next time this hash is requested
        unique_query.ai_suggestions = suggestions
        unique_query.llm_model_used = "gpt-4-turbo-preview" if services.client.api_key != "mock_key" else "mock_model"
        db.commit()

        return {
            "query_hash": query_hash,
            "cached": False,
            "model": unique_query.llm_model_used,
            "suggestions": suggestions
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Service Error: {str(e)}")
