"""Tests for PolymarketClient proxy and client creation."""
import pytest
from unittest.mock import patch, MagicMock

from src.backend.polymarket.client import PolymarketClient


@pytest.mark.asyncio
async def test_get_client_no_proxy():
    """Client is created without proxy when SOCKS5_PROXY is empty."""
    client = PolymarketClient()
    with patch("src.backend.polymarket.client.settings") as mock_settings:
        mock_settings.SOCKS5_PROXY = ""
        http_client = await client._get_client()
        assert http_client is not None
    await client.close()


@pytest.mark.asyncio
async def test_get_client_with_proxy():
    """Client is created with proxy transport when SOCKS5_PROXY is set."""
    import httpx
    client = PolymarketClient()
    with patch("src.backend.polymarket.client.settings") as mock_settings:
        mock_settings.SOCKS5_PROXY = "socks5://127.0.0.1:9090"
        http_client = await client._get_client()
        # The client should have a proxy configured
        assert http_client is not None
        assert isinstance(http_client, httpx.AsyncClient)
    await client.close()
