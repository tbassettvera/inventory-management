"""
Tests for task API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_tasks():
    """Start and end each test with an empty task list."""
    main.tasks.clear()
    yield
    main.tasks.clear()


def _create(client, **overrides):
    payload = {"title": "Check stock", "priority": "high", "dueDate": "2025-10-08", **overrides}
    return client.post("/api/tasks", json=payload)


class TestTasksEndpoints:
    """Test suite for task endpoints."""

    def test_get_tasks_empty(self, client):
        """Test that the task list starts empty."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task returns it as pending."""
        response = _create(client)
        assert response.status_code == 201

        task = response.json()
        assert task["id"].startswith("task-")
        assert task["title"] == "Check stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2025-10-08"
        assert task["status"] == "pending"

    def test_create_task_trims_title(self, client):
        """Test that surrounding whitespace is stripped from the title."""
        assert _create(client, title="  Approve order  ").json()["title"] == "Approve order"

    def test_get_tasks_newest_first(self, client):
        """Test that tasks are listed newest first."""
        first = _create(client, title="First").json()
        second = _create(client, title="Second").json()
        ids = [t["id"] for t in client.get("/api/tasks").json()]
        assert ids == [second["id"], first["id"]]

    def test_task_ids_unique_after_delete(self, client):
        """Test that ids are not reused after a delete."""
        first = _create(client).json()
        client.delete(f"/api/tasks/{first['id']}")
        second = _create(client).json()
        assert second["id"] != first["id"]

    @pytest.mark.parametrize("payload", [
        {"title": "", "dueDate": "2025-10-08"},
        {"title": "   ", "dueDate": "2025-10-08"},
        {"title": "x", "dueDate": "not-a-date"},
        {"title": "x", "priority": "urgent", "dueDate": "2025-10-08"},
        {"title": "x"},
    ])
    def test_create_task_invalid(self, client, payload):
        """Test that invalid task payloads are rejected."""
        response = client.post("/api/tasks", json=payload)
        assert response.status_code in (400, 422)
        assert client.get("/api/tasks").json() == []

    def test_toggle_task(self, client):
        """Test toggling a task to completed and back."""
        task_id = _create(client).json()["id"]

        response = client.patch(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        assert client.patch(f"/api/tasks/{task_id}").json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task removes it."""
        task_id = _create(client).json()["id"]

        response = client.delete(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert client.get("/api/tasks").json() == []

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
