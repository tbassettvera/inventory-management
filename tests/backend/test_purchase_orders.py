"""
Tests for purchase order API endpoints.
"""
from datetime import date, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def reset_purchase_orders():
    """Purchase orders live in a module-level list; clear it around each test."""
    main.purchase_orders.clear()
    yield
    main.purchase_orders.clear()


def _future(days=14):
    return (date.today() + timedelta(days=days)).isoformat()


def _payload(**overrides):
    return {
        "backlog_item_id": "1",
        "supplier_name": "Acme Supply",
        "quantity": 350,
        "unit_cost": 12.5,
        "expected_delivery_date": _future(),
        "notes": "Rush",
        **overrides,
    }


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        """Test creating a purchase order for a backlog item."""
        response = client.post("/api/purchase-orders", json=_payload())
        assert response.status_code == 201

        po = response.json()
        assert po["id"] == "PO-0001"
        assert po["backlog_item_id"] == "1"
        assert po["supplier_name"] == "Acme Supply"
        assert po["quantity"] == 350
        assert po["unit_cost"] == 12.5
        assert po["status"] == "Pending"
        assert po["expected_delivery_date"] == _future()

    def test_get_purchase_order_by_backlog_item(self, client):
        """Test fetching the purchase order raised for a backlog item."""
        created = client.post("/api/purchase-orders", json=_payload()).json()

        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 200
        assert response.json() == created

    def test_get_nonexistent_purchase_order(self, client):
        """Test fetching a purchase order for an item without one."""
        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_backlog_reflects_purchase_order(self, client):
        """Test that the backlog list exposes the purchase order id."""
        before = {b["id"]: b for b in client.get("/api/backlog").json()}
        assert before["1"]["purchase_order_id"] is None
        assert before["1"]["has_purchase_order"] is False

        po = client.post("/api/purchase-orders", json=_payload()).json()

        after = {b["id"]: b for b in client.get("/api/backlog").json()}
        assert after["1"]["purchase_order_id"] == po["id"]
        assert after["1"]["has_purchase_order"] is True
        assert after["2"]["purchase_order_id"] is None

    def test_duplicate_purchase_order_rejected(self, client):
        """Test that a second PO for the same backlog item is rejected."""
        client.post("/api/purchase-orders", json=_payload())
        response = client.post("/api/purchase-orders", json=_payload(supplier_name="Other"))
        assert response.status_code == 409
        assert len(main.purchase_orders) == 1

    def test_unknown_backlog_item_rejected(self, client):
        """Test that a PO for a nonexistent backlog item is rejected."""
        response = client.post("/api/purchase-orders", json=_payload(backlog_item_id="999"))
        assert response.status_code == 404

    @pytest.mark.parametrize("overrides", [
        {"supplier_name": ""},
        {"supplier_name": "   "},
        {"quantity": 0},
        {"quantity": -5},
        {"quantity": 2_000_000},
        {"unit_cost": 0},
        {"unit_cost": -1},
        {"expected_delivery_date": "not-a-date"},
        {"expected_delivery_date": (date.today() - timedelta(days=1)).isoformat()},
    ])
    def test_invalid_purchase_order_rejected(self, client, overrides):
        """Test that invalid purchase order payloads are rejected."""
        response = client.post("/api/purchase-orders", json=_payload(**overrides))
        assert response.status_code in (400, 422)
        assert main.purchase_orders == []

    def test_non_finite_unit_cost_rejected(self, client):
        """Test that Infinity/NaN unit costs are rejected without a 500."""
        body = '{"backlog_item_id":"1","supplier_name":"A","quantity":1,"unit_cost":Infinity,"expected_delivery_date":"%s"}' % _future()
        response = client.post("/api/purchase-orders", content=body, headers={"Content-Type": "application/json"})
        assert response.status_code == 422

    def test_blank_notes_stored_as_none(self, client):
        """Test that whitespace-only notes are stored as null."""
        po = client.post("/api/purchase-orders", json=_payload(notes="   ")).json()
        assert po["notes"] is None
