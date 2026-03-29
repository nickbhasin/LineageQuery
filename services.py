import sqlglot
from sqlglot.expressions import Table, Column
import os
import json
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

# Initialize OpenAI client. If no key is found, we will use a mock mode.
api_key = os.getenv("OPENAI_API_KEY", "mock_key")
client = AsyncOpenAI(api_key=api_key)


def extract_lineage(sql_query: str) -> dict:
    """Parses SQL and extracts referenced tables and columns."""
    tables = set()
    columns = set()

    try:
        # sqlglot builds an Abstract Syntax Tree (AST)
        parsed = sqlglot.parse(sql_query)
        for expression in parsed:
            if not expression:
                continue
            for table in expression.find_all(Table):
                tables.add(table.name)
            for column in expression.find_all(Column):
                columns.add(column.name)
    except Exception as e:
        print(f"Failed to parse SQL: {e}")
        # In a real app, log this to Datadog/Sentry

    return {
        "tables": list(tables),
        "columns": list(columns)
    }


# Exponential backoff for rate limits and temporary API failures
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def get_ai_suggestions(sql_query: str) -> dict:
    """Calls an LLM to get performance and optimization suggestions."""

    if client.api_key == "mock_key":
        return {
            "optimizations": ["[MOCK] Consider adding an index to frequently joined columns."],
            "clarity": ["[MOCK] Use explicit JOIN syntax instead of comma-separated tables."],
            "status": "Using mock AI since OPENAI_API_KEY is not set."
        }

    system_prompt = """
    You are an expert Database Administrator. Analyze the provided SQL query.
    Return a JSON object with two keys: 'optimizations' (list of strings detailing performance improvements) 
    and 'clarity' (list of strings detailing readability improvements).
    """

    response = await client.chat.completions.create(
        model="gpt-4-turbo-preview",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": sql_query}
        ]
    )

    return json.loads(response.choices[0].message.content)