"""
Tests for restocking order API endpoints.
"""
from datetime import date, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def reset_restock_orders():
    """Restock orders live in a module-level list, so clear it around every
    test to keep tests independent of each other and of run order."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


class TestRestockOrderEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_restock_orders_empty(self, client):
        """Test that no restock orders exist before any are submitted."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client):
        """Test submitting a valid restock order."""
        response = client.post("/api/restock-orders", json={
            "budget": 5000,
            "lines": [{"item_sku": "FLT-405", "quantity": 10}]
        })
        assert response.status_code == 201

        order = response.json()
        assert order["id"] == "1"
        assert order["order_number"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert order["budget"] == 5000
        assert len(order["lines"]) == 1

        line = order["lines"][0]
        assert line["item_sku"] == "FLT-405"
        assert line["item_name"] == "Oil Filter Cartridge"
        assert line["quantity"] == 10

    def test_restock_order_uses_server_unit_cost(self, client):
        """Test that unit cost comes from forecast data, not the client."""
        response = client.post("/api/restock-orders", json={
            "lines": [{"item_sku": "FLT-405", "quantity": 10, "unit_cost": 0.01}]
        })
        assert response.status_code == 201

        line = response.json()["lines"][0]
        assert line["unit_cost"] == 42.0
        assert abs(line["line_total"] - 420.0) < 0.01

    def test_restock_order_total_calculation(self, client):
        """Test line totals and order totals."""
        response = client.post("/api/restock-orders", json={
            "lines": [
                {"item_sku": "FLT-405", "quantity": 10},
                {"item_sku": "WDG-001", "quantity": 5}
            ]
        })
        assert response.status_code == 201

        order = response.json()
        assert abs(order["total_cost"] - 1320.0) < 0.01
        assert order["total_quantity"] == 15
        calculated = sum(l["quantity"] * l["unit_cost"] for l in order["lines"])
        assert abs(order["total_cost"] - calculated) < 0.01

    def test_restock_order_lead_time_calculation(self, client):
        """Test that lead time is the slowest line and sets expected delivery."""
        response = client.post("/api/restock-orders", json={
            "lines": [
                {"item_sku": "FLT-405", "quantity": 1},
                {"item_sku": "WDG-001", "quantity": 1}
            ]
        })
        order = response.json()

        assert order["lead_time_days"] == 14
        expected = (date.today() + timedelta(days=14)).isoformat()
        assert order["expected_delivery"] == expected

    def test_restock_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        response = client.post("/api/restock-orders", json={
            "lines": [{"item_sku": "NOPE-999", "quantity": 1}]
        })
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_restock_order_duplicate_sku(self, client):
        """Test that the same SKU twice in one order is rejected."""
        response = client.post("/api/restock-orders", json={
            "lines": [
                {"item_sku": "FLT-405", "quantity": 1},
                {"item_sku": "FLT-405", "quantity": 2}
            ]
        })
        assert response.status_code == 400
        assert "duplicate" in response.json()["detail"].lower()

    def test_restock_order_over_budget(self, client):
        """Test that an order over the stated budget is rejected."""
        response = client.post("/api/restock-orders", json={
            "budget": 100,
            "lines": [{"item_sku": "WDG-001", "quantity": 1}]
        })
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()

    def test_restock_order_over_budget_message_is_two_decimals(self, client):
        """Budget error shows amounts formatted to cents."""
        response = client.post("/api/restock-orders", json={
            "budget": 100,
            "lines": [{"item_sku": "WDG-001", "quantity": 1}]
        })
        assert "exceeds budget 100.00" in response.json()["detail"]

    def test_restock_order_quantity_upper_bound(self, client):
        """Quantity above the per-line maximum is rejected."""
        response = client.post("/api/restock-orders", json={
            "lines": [{"item_sku": "WDG-001", "quantity": main.MAX_RESTOCK_QUANTITY + 1}]
        })
        assert response.status_code == 422

    def test_restock_order_rejects_non_finite_budget(self, client):
        """Infinity/NaN budgets (accepted by some JSON parsers) are rejected."""
        for literal in ("Infinity", "NaN"):
            response = client.post(
                "/api/restock-orders",
                content='{"budget": %s, "lines": [{"item_sku": "WDG-001", "quantity": 1}]}' % literal,
                headers={"Content-Type": "application/json"},
            )
            assert response.status_code == 422

    def test_restock_order_ids_unique_under_concurrency(self, client):
        """Concurrent submissions get distinct ids and order numbers."""
        from concurrent.futures import ThreadPoolExecutor

        def submit(_):
            return client.post("/api/restock-orders", json={
                "lines": [{"item_sku": "WDG-001", "quantity": 1}]
            }).json()["id"]

        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(submit, range(24)))
        assert len(set(ids)) == 24

    def test_restock_order_exactly_at_budget(self, client):
        """Test that an order equal to the budget is accepted."""
        response = client.post("/api/restock-orders", json={
            "budget": 180,
            "lines": [{"item_sku": "WDG-001", "quantity": 1}]
        })
        assert response.status_code == 201

    @pytest.mark.parametrize("quantity", [0, -1])
    def test_restock_order_invalid_quantity(self, client, quantity):
        """Test that zero or negative quantities fail validation."""
        response = client.post("/api/restock-orders", json={
            "lines": [{"item_sku": "FLT-405", "quantity": quantity}]
        })
        assert response.status_code == 422

    def test_restock_order_empty_lines(self, client):
        """Test that an order with no lines fails validation."""
        response = client.post("/api/restock-orders", json={"lines": []})
        assert response.status_code == 422

    def test_rejected_order_is_not_stored(self, client):
        """Test that a failed submission leaves no order behind."""
        client.post("/api/restock-orders", json={
            "lines": [{"item_sku": "NOPE-999", "quantity": 1}]
        })
        assert client.get("/api/restock-orders").json() == []

    def test_get_restock_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        for sku in ["FLT-405", "GSK-203"]:
            client.post("/api/restock-orders", json={
                "lines": [{"item_sku": sku, "quantity": 1}]
            })

        data = client.get("/api/restock-orders").json()
        assert [o["order_number"] for o in data] == ["RST-0002", "RST-0001"]

    def test_restock_orders_do_not_affect_customer_orders(self, client):
        """Test that restock orders stay out of customer order and revenue totals."""
        orders_before = len(client.get("/api/orders").json())
        revenue_before = client.get("/api/dashboard/summary").json()["total_orders_value"]

        client.post("/api/restock-orders", json={
            "lines": [{"item_sku": "WDG-001", "quantity": 100}]
        })

        assert len(client.get("/api/orders").json()) == orders_before
        revenue_after = client.get("/api/dashboard/summary").json()["total_orders_value"]
        assert abs(revenue_after - revenue_before) < 0.01
