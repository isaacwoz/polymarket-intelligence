"""Tests for PolymarketClient proxy and client creation."""
import httpx
import pytest
from unittest.mock import MagicMock, patch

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
    client = PolymarketClient()
    with patch("src.backend.polymarket.client.settings") as mock_settings:
        mock_settings.SOCKS5_PROXY = "socks5://127.0.0.1:9090"
        with patch("httpx.AsyncClient") as mock_async_client:
            mock_instance = MagicMock()
            mock_async_client.return_value = mock_instance
            client._client = None  # ensure fresh creation
            await client._get_client()
            # Verify AsyncClient was called with proxy kwarg
            call_kwargs = mock_async_client.call_args[1]
            assert "proxy" in call_kwargs
            assert call_kwargs["proxy"] == "socks5://127.0.0.1:9090"
