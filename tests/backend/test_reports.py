"""
Tests for reports API endpoints.
"""
import pytest


class TestReportsEndpoints:
    """Test suite for quarterly and monthly-trend report endpoints."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        for q in data:
            for field in ["quarter", "total_orders", "total_revenue", "avg_order_value", "fulfillment_rate"]:
                assert field in q
            assert 0 <= q["fulfillment_rate"] <= 100

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        months = [m["month"] for m in data]
        assert months == sorted(months)

    def test_quarterly_totals_match_orders(self, client):
        """Test that quarterly totals cross-validate against /api/orders."""
        orders = client.get("/api/orders").json()
        quarters = client.get("/api/reports/quarterly").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)
        expected = sum(o["total_value"] for o in orders)
        assert abs(sum(q["total_revenue"] for q in quarters) - expected) < 0.1

    @pytest.mark.parametrize("query", [
        "warehouse=Tokyo",
        "category=Sensors",
        "status=Delivered",
        "month=2025-03",
        "month=Q2-2025",
        "warehouse=San Francisco&category=Power Supplies&status=Delivered",
    ])
    def test_monthly_trends_respect_filters(self, client, query):
        """Test that monthly trends match the filtered orders list."""
        orders = client.get(f"/api/orders?{query}").json()
        trends = client.get(f"/api/reports/monthly-trends?{query}").json()

        assert sum(m["order_count"] for m in trends) == len(orders)
        expected = sum(o["total_value"] for o in orders)
        assert abs(sum(m["revenue"] for m in trends) - expected) < 0.1

    @pytest.mark.parametrize("query", ["warehouse=London", "month=Q3-2025", "status=Shipped"])
    def test_quarterly_reports_respect_filters(self, client, query):
        """Test that quarterly reports match the filtered orders list."""
        orders = client.get(f"/api/orders?{query}").json()
        quarters = client.get(f"/api/reports/quarterly?{query}").json()

        assert sum(q["total_orders"] for q in quarters) == len(orders)

    def test_quarter_filter_returns_single_quarter(self, client):
        """Test that a quarter filter yields only that quarter."""
        data = client.get("/api/reports/quarterly?month=Q2-2025").json()
        assert [q["quarter"] for q in data] == ["Q2-2025"]

    def test_status_filter_fulfillment_rate(self, client):
        """Test that filtering to Delivered gives 100% fulfillment."""
        data = client.get("/api/reports/quarterly?status=Delivered").json()
        for q in data:
            assert q["fulfillment_rate"] == 100.0

    def test_reports_empty_filter_result(self, client):
        """Test that a filter matching nothing returns empty lists."""
        assert client.get("/api/reports/quarterly?warehouse=Nowhere").json() == []
        assert client.get("/api/reports/monthly-trends?warehouse=Nowhere").json() == []
