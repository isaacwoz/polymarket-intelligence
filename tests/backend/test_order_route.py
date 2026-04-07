"""Tests for POST /api/markets/{market_id}/order route."""
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from src.backend.main import app


client = TestClient(app)


def test_place_order_success():
    """POST order returns the CLOB response on success."""
    mock_response = {"status": "matched", "orderID": "xyz789"}

    with patch(
        "src.backend.routes.markets.polymarket_client.place_order",
        new=AsyncMock(return_value=mock_response),
    ):
        resp = client.post(
            "/api/markets/0xMARKET/order",
            json={
                "token_id": "0xTOKEN",
                "side": "BUY",
                "amount_usdc": 50.0,
                "price": 0.65,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == mock_response


def test_place_order_market_order():
    """POST order without price submits market order."""
    mock_response = {"status": "filled"}

    with patch(
        "src.backend.routes.markets.polymarket_client.place_order",
        new=AsyncMock(return_value=mock_response),
    ):
        resp = client.post(
            "/api/markets/0xMARKET/order",
            json={
                "token_id": "0xTOKEN",
                "side": "BUY",
                "amount_usdc": 25.0,
            },
        )

    assert resp.status_code == 200
    assert resp.json()["status"] == "filled"


def test_place_order_unconfigured_key():
    """POST order returns 503 when PRIVATE_KEY is not set."""
    with patch(
        "src.backend.routes.markets.polymarket_client.place_order",
        new=AsyncMock(side_effect=ValueError("PRIVATE_KEY is not configured")),
    ):
        resp = client.post(
            "/api/markets/0xMARKET/order",
            json={
                "token_id": "0xTOKEN",
                "side": "BUY",
                "amount_usdc": 50.0,
            },
        )

    assert resp.status_code == 503
    assert "PRIVATE_KEY" in resp.json()["detail"]


def test_place_order_invalid_side():
    """POST order with invalid side returns 422."""
    resp = client.post(
        "/api/markets/0xMARKET/order",
        json={
            "token_id": "0xTOKEN",
            "side": "HOLD",
            "amount_usdc": 50.0,
        },
    )
    assert resp.status_code == 422


def test_place_order_unexpected_error():
    """POST order returns 500 on unexpected exceptions."""
    with patch(
        "src.backend.routes.markets.polymarket_client.place_order",
        new=AsyncMock(side_effect=RuntimeError("connection reset")),
    ):
        resp = client.post(
            "/api/markets/0xMARKET/order",
            json={"token_id": "0xTOKEN", "side": "BUY", "amount_usdc": 50.0},
        )
    assert resp.status_code == 500
    assert resp.json()["detail"] == "Order placement failed"


def test_place_order_zero_amount():
    """POST order with amount_usdc=0 returns 422."""
    resp = client.post(
        "/api/markets/0xMARKET/order",
        json={"token_id": "0xTOKEN", "side": "BUY", "amount_usdc": 0.0},
    )
    assert resp.status_code == 422


def test_place_order_zero_price():
    """POST order with price=0.0 returns 422 (would cause ZeroDivisionError)."""
    resp = client.post(
        "/api/markets/0xMARKET/order",
        json={"token_id": "0xTOKEN", "side": "BUY", "amount_usdc": 50.0, "price": 0.0},
    )
    assert resp.status_code == 422
