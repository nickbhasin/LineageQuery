from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
from datetime import datetime


# Input Schema
class QueryExecutionCreate(BaseModel):
    user_id: str = Field(..., description="The ID of the user executing the query")
    raw_sql: str = Field(..., description="The SQL query text")
    target_database: str = Field(..., description="The database being queried (e.g., prod-postgres)")
    execution_time_ms: Optional[int] = Field(None, description="Time taken to run the query")
    status: str = Field("SUCCESS", description="Execution status")


# Output Schema for an Execution Log
class ExecutionLogResponse(BaseModel):
    id: str
    query_hash: str
    user_id: str
    target_database: str
    execution_time_ms: Optional[int]
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Output Schema for Lineage
class LineageItem(BaseModel):
    table_name: str
    column_name: Optional[str]

    model_config = ConfigDict(from_attributes=True)