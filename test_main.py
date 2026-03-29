# test_main.py
from fastapi.testclient import TestClient
from main import app
from database import Base, engine

# Create a clean test database
Base.metadata.create_all(bind=engine)

client = TestClient(app)

def test_create_query_and_extract_lineage():
    # 1. Arrange: Define the test payload
    payload = {
        "user_id": "test_user_1",
        "raw_sql": "SELECT name FROM employees WHERE department = 'Sales';"
    }

    # 2. Act: Send the POST request
    response = client.post("/api/v1/queries", json=payload)

    # 3. Assert: Verify the response
    assert response.status_code == 201
    data = response.json()
    assert data["user_id"] == "test_user_1"

    # Verify the lineage parser worked during creation
    assert "employees" in data["lineage"]["tables"]
    assert "name" in data["lineage"]["columns"]

def test_get_queries_by_user():
    # 1. Act: Fetch queries for the user we just created
    response = client.get("/api/v1/queries?user_id=test_user_1")

    # 2. Assert
    assert response.status_code == 200
    data = response.json()
    assert len(data) > 0
    assert data[0]["user_id"] == "test_user_1"