"""Tests for PolymarketClient.place_order()."""
import pytest
from unittest.mock import patch, MagicMock

from src.backend.polymarket.client import PolymarketClient


def _make_mock_clob(post_response: dict):
    """Return a mock ClobClient whose create_and_post_order returns post_response."""
    mock_clob = MagicMock()
    mock_clob.create_and_post_order.return_value = post_response
    return mock_clob


@pytest.mark.asyncio
async def test_place_order_limit_buy():
    """Limit BUY order calls create_and_post_order with GTC and correct args."""
    from py_clob_client.clob_types import OrderType

    client = PolymarketClient()
    mock_clob = _make_mock_clob({"status": "matched", "orderID": "abc123"})

    with patch.object(client, "_get_signing_clob_client", return_value=mock_clob):
        result = await client.place_order(
            token_id="0xTOKEN",
            side="BUY",
            amount_usdc=100.0,
            price=0.70,
        )

    assert result == {"status": "matched", "orderID": "abc123"}
    call_args = mock_clob.create_and_post_order.call_args
    order_args = call_args[0][0]
    assert order_args.token_id == "0xTOKEN"
    assert order_args.price == 0.70
    # size = amount / price = ~142.857 shares
    assert abs(order_args.size - (100.0 / 0.70)) < 0.01
    assert call_args[1].get("orderType") == OrderType.GTC


@pytest.mark.asyncio
async def test_place_order_market_buy_fok():
    """Market BUY order (price=None) uses price=1.0, size=amount, FOK."""
    from py_clob_client.clob_types import OrderType

    client = PolymarketClient()
    mock_clob = _make_mock_clob({"status": "filled"})

    with patch.object(client, "_get_signing_clob_client", return_value=mock_clob):
        result = await client.place_order(
            token_id="0xTOKEN",
            side="BUY",
            amount_usdc=50.0,
            price=None,
        )

    assert result == {"status": "filled"}
    call_args = mock_clob.create_and_post_order.call_args
    order_args = call_args[0][0]
    assert order_args.price == 1.0
    assert order_args.size == 50.0
    assert call_args[1].get("orderType") == OrderType.FOK


@pytest.mark.asyncio
async def test_place_order_market_sell_fok():
    """Market SELL order (price=None) uses price=0.0, size=amount, FOK."""
    from py_clob_client.clob_types import OrderType

    client = PolymarketClient()
    mock_clob = _make_mock_clob({"status": "filled"})

    with patch.object(client, "_get_signing_clob_client", return_value=mock_clob):
        result = await client.place_order(
            token_id="0xTOKEN",
            side="SELL",
            amount_usdc=50.0,
            price=None,
        )

    call_args = mock_clob.create_and_post_order.call_args
    order_args = call_args[0][0]
    assert order_args.price == 0.0
    assert order_args.size == 50.0
    assert call_args[1].get("orderType") == OrderType.FOK


@pytest.mark.asyncio
async def test_place_order_raises_when_no_signing_client():
    """place_order raises ValueError when PRIVATE_KEY is not configured."""
    client = PolymarketClient()

    with patch.object(client, "_get_signing_clob_client", return_value=None):
        with pytest.raises(ValueError, match="PRIVATE_KEY"):
            await client.place_order(
                token_id="0xTOKEN",
                side="BUY",
                amount_usdc=100.0,
                price=0.5,
            )
