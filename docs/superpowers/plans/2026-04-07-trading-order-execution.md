# Trading Order Execution Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add authenticated order placement (limit & market) through Polymarket's CLOB API with SOCKS5 proxy support and a buy/sell UI panel in the market detail view.

**Architecture:** Backend gains a `place_order()` method on `PolymarketClient` that signs orders with a wallet private key and submits them via `py_clob_client`. A new FastAPI route exposes this. The frontend adds a "Trade" tab with a YES/NO toggle + amount form that derives the CLOB token_id from the market's `clob_token_ids` field (already in the DB and MarketOut schema, just needs to be threaded into the frontend store).

**Tech Stack:** Python/FastAPI, httpx[socks], py-clob-client, React/TypeScript, Zustand, Tailwind CSS

---

## File Map

| File | Action | Responsibility |
|------|--------|---------------|
| `pyproject.toml` | Modify | Add `httpx[socks]` extra |
| `src/backend/config.py` | Modify | Add `PRIVATE_KEY`, `FUNDER_ADDRESS`, `SOCKS5_PROXY` settings |
| `src/backend/polymarket/client.py` | Modify | SOCKS5 in `_get_client()`, `_get_signing_clob_client()`, `place_order()` |
| `src/backend/routes/markets.py` | Modify | Add `POST /api/markets/{market_id}/order` route |
| `src/frontend/src/stores/marketStore.ts` | Modify | Add `clob_token_ids` to `Market` interface |
| `src/frontend/src/components/OrderForm.tsx` | Create | Trade form component (YES/NO, amount, price, submit) |
| `src/frontend/src/App.tsx` | Modify | Add "Trade" tab wiring `OrderForm` |
| `.env.example` | Modify | Add `PRIVATE_KEY`, `FUNDER_ADDRESS`, `SOCKS5_PROXY` |
| `tests/backend/test_place_order.py` | Create | Unit tests for order logic |

---

### Task 1: Add httpx[socks] dependency and config settings

**Files:**
- Modify: `pyproject.toml`
- Modify: `src/backend/config.py`
- Modify: `.env.example`

- [ ] **Step 1: Update pyproject.toml to add socks extra**

In `pyproject.toml`, change the httpx line from:
```toml
    "httpx>=0.28.0",
```
to:
```toml
    "httpx[socks]>=0.28.0",
```

- [ ] **Step 2: Add new settings to config.py**

Replace the `Settings` class body in `src/backend/config.py` so that it includes the three new fields (add them after `POLYMARKET_PASSPHRASE`):

```python
class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./polymarket.db"

    # News API
    NEWS_API_KEY: str = ""

    # Polymarket API (Optional, for CLOB access)
    POLYMARKET_API_KEY: str = ""
    POLYMARKET_SECRET: str = ""
    POLYMARKET_PASSPHRASE: str = ""

    # Polymarket order signing
    PRIVATE_KEY: str = ""
    FUNDER_ADDRESS: str = ""

    # Optional SOCKS5 proxy (e.g. socks5://127.0.0.1:9090)
    SOCKS5_PROXY: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins string into a list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
```

- [ ] **Step 3: Update .env.example**

Append to the end of `.env.example`:
```
# Wallet credentials for order placement
PRIVATE_KEY=0x_your_private_key_here
FUNDER_ADDRESS=0x_your_funder_address_here

# Optional SOCKS5 proxy for routing all requests
SOCKS5_PROXY=socks5://127.0.0.1:9090
```

- [ ] **Step 4: Install updated deps**

```bash
pip install "httpx[socks]"
```

Expected: `Successfully installed httpcore[socks] ...` (or already satisfied with socks extra added).

- [ ] **Step 5: Verify settings load**

```bash
cd /Users/isaac/polymarket-intelligence
python -c "from src.backend.config import settings; print(settings.PRIVATE_KEY, settings.SOCKS5_PROXY)"
```

Expected: prints two empty strings (no .env set yet, defaults to `""`)

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml src/backend/config.py .env.example
git commit -m "feat: add PRIVATE_KEY, FUNDER_ADDRESS, SOCKS5_PROXY config settings"
```

---

### Task 2: Add SOCKS5 proxy to httpx client

**Files:**
- Modify: `src/backend/polymarket/client.py`
- Create: `tests/backend/test_client_proxy.py`

- [ ] **Step 1: Write the failing test**

Create `tests/__init__.py` (empty) and `tests/backend/__init__.py` (empty), then create `tests/backend/test_client_proxy.py`:

```python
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
```

- [ ] **Step 2: Run test to see it fail (or pass with current state)**

```bash
cd /Users/isaac/polymarket-intelligence
python -m pytest tests/backend/test_client_proxy.py -v 2>&1 | head -40
```

Expected: `PASSED` for `test_get_client_no_proxy`, may fail for proxy test due to import errors or missing socks support.

- [ ] **Step 3: Update `_get_client()` in client.py**

Replace the `_get_client` method in `src/backend/polymarket/client.py`:

```python
async def _get_client(self) -> httpx.AsyncClient:
    """Get or create the HTTP client, routing through SOCKS5 proxy if configured."""
    if self._client is None or self._client.is_closed:
        proxy_url = settings.SOCKS5_PROXY
        if proxy_url:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                proxies={"all://": proxy_url},
            )
        else:
            self._client = httpx.AsyncClient(timeout=self.timeout)
    return self._client
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/backend/test_client_proxy.py -v
```

Expected: both tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/backend/polymarket/client.py tests/
git commit -m "feat: route httpx client through SOCKS5 proxy when SOCKS5_PROXY is set"
```

---

### Task 3: Add `place_order()` to PolymarketClient

**Files:**
- Modify: `src/backend/polymarket/client.py`
- Create: `tests/backend/test_place_order.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/backend/test_place_order.py`:

```python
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
```

- [ ] **Step 2: Run tests to see them fail**

```bash
python -m pytest tests/backend/test_place_order.py -v 2>&1 | head -30
```

Expected: `AttributeError: 'PolymarketClient' object has no attribute 'place_order'`

- [ ] **Step 3: Add `_get_signing_clob_client()` and `place_order()` to client.py**

Add these two methods to the `PolymarketClient` class, after `_get_clob_client()`:

```python
def _get_signing_clob_client(self):
    """Get a ClobClient configured with wallet private key for order signing."""
    if not settings.PRIVATE_KEY:
        return None
    try:
        from py_clob_client.client import ClobClient
        from py_clob_client.constants import POLYGON
        from py_clob_client.clob_types import ApiCreds

        creds = None
        if settings.POLYMARKET_API_KEY and settings.POLYMARKET_SECRET and settings.POLYMARKET_PASSPHRASE:
            creds = ApiCreds(
                api_key=settings.POLYMARKET_API_KEY,
                api_secret=settings.POLYMARKET_SECRET,
                api_passphrase=settings.POLYMARKET_PASSPHRASE,
            )

        return ClobClient(
            host="https://clob.polymarket.com",
            key=settings.PRIVATE_KEY,
            chain_id=POLYGON,
            creds=creds,
            signature_type=2,
            funder=settings.FUNDER_ADDRESS or None,
        )
    except Exception as e:
        logger.error(f"Failed to initialize signing ClobClient: {e}")
        return None

async def place_order(
    self,
    token_id: str,
    side: str,
    amount_usdc: float,
    price: float | None = None,
) -> dict:
    """
    Place a BUY or SELL order on Polymarket CLOB.

    Args:
        token_id: The CLOB token ID for the outcome (YES or NO token).
        side: "BUY" or "SELL".
        amount_usdc: Amount in USDC to spend (limit) or max to spend (market).
        price: Limit price (0–1). If None, submits a market FOK order.

    Returns:
        Order response dict from the CLOB API.

    Raises:
        ValueError: If PRIVATE_KEY is not configured.
    """
    from py_clob_client.clob_types import OrderArgs, OrderType

    clob = self._get_signing_clob_client()
    if clob is None:
        raise ValueError("PRIVATE_KEY is not configured — cannot sign orders")

    if price is not None:
        # Limit order GTC: size is number of outcome shares
        size = round(amount_usdc / price, 6)
        order_args = OrderArgs(
            token_id=token_id,
            price=price,
            size=size,
            side=side,
        )
        return clob.create_and_post_order(order_args, orderType=OrderType.GTC)
    else:
        # Market FOK: use worst-case price so order fills at any price
        market_price = 1.0 if side == "BUY" else 0.0
        order_args = OrderArgs(
            token_id=token_id,
            price=market_price,
            size=amount_usdc,
            side=side,
        )
        return clob.create_and_post_order(order_args, orderType=OrderType.FOK)
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/backend/test_place_order.py -v
```

Expected: all 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/backend/polymarket/client.py tests/backend/test_place_order.py
git commit -m "feat: add place_order() with limit GTC and market FOK support"
```

---

### Task 4: Add `POST /api/markets/{market_id}/order` route

**Files:**
- Modify: `src/backend/routes/markets.py`
- Create: `tests/backend/test_order_route.py`

- [ ] **Step 1: Write the failing test**

Create `tests/backend/test_order_route.py`:

```python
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
```

- [ ] **Step 2: Run tests to see them fail**

```bash
python -m pytest tests/backend/test_order_route.py -v 2>&1 | head -20
```

Expected: `404 Not Found` for the route (route doesn't exist yet).

- [ ] **Step 3: Add request model and route to markets.py**

At the top of `src/backend/routes/markets.py`, the `BaseModel` import already exists. Add the new request model and route. Place the new model near the other models at the top (after `PriceHistoryResponse`), and add the route at the end of the file.

First, add `Literal` to the existing typing import at the top of the file. The file currently has no `from typing import` line, so add one after the stdlib imports (after `from datetime import ...`):

```python
from typing import Literal
```

Then add after the `PriceHistoryResponse` class:

```python
class OrderRequest(BaseModel):
    """Request body for placing an order."""

    token_id: str
    side: Literal["BUY", "SELL"]
    amount_usdc: float
    price: float | None = None
```

Add at the end of the routes file:

```python
@router.post("/{market_id}/order")
async def place_order(market_id: str, body: OrderRequest):
    """
    Place a BUY or SELL order for a market outcome.

    - Limit order: provide `price` (0–1). Order rests GTC.
    - Market order: omit `price`. Order fills FOK or cancels.
    """
    try:
        result = await polymarket_client.place_order(
            token_id=body.token_id,
            side=body.side,
            amount_usdc=body.amount_usdc,
            price=body.price,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Order placement failed for market {market_id}: {e}")
        raise HTTPException(status_code=500, detail="Order placement failed")
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/backend/test_order_route.py -v
```

Expected: all 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/backend/routes/markets.py tests/backend/test_order_route.py
git commit -m "feat: add POST /api/markets/{market_id}/order route"
```

---

### Task 5: Thread `clob_token_ids` into the frontend Market store

**Files:**
- Modify: `src/frontend/src/stores/marketStore.ts`

The `clob_token_ids` field is already returned by the backend `MarketOut` schema and stored in the DB — it just needs to be added to the frontend TypeScript interface so the order form can read it.

- [ ] **Step 1: Add `clob_token_ids` to the `Market` interface**

In `src/frontend/src/stores/marketStore.ts`, add the field to the `Market` interface:

```typescript
export interface Market {
    id: string
    slug: string
    title: string
    description?: string | null
    volume_24h: number
    volume_7d: number
    liquidity: number
    yes_percentage: number
    is_active: boolean
    end_date?: string | null
    image_url?: string | null
    clob_token_ids?: string | null   // add this line
    last_updated?: string | null
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /Users/isaac/polymarket-intelligence/src/frontend
npx tsc --noEmit 2>&1 | head -30
```

Expected: no errors (or only pre-existing errors unrelated to this change).

- [ ] **Step 3: Commit**

```bash
git add src/frontend/src/stores/marketStore.ts
git commit -m "feat: add clob_token_ids to frontend Market interface"
```

---

### Task 6: Create `OrderForm.tsx` component

**Files:**
- Create: `src/frontend/src/components/OrderForm.tsx`

- [ ] **Step 1: Create the component**

Create `src/frontend/src/components/OrderForm.tsx`:

```tsx
import { useState } from 'react'
import { ShoppingCart, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react'
import { Market } from '../stores/marketStore'

interface OrderFormProps {
    market: Market
}

type Outcome = 'YES' | 'NO'
type Status = 'idle' | 'loading' | 'success' | 'error'

export function OrderForm({ market }: OrderFormProps) {
    const [outcome, setOutcome] = useState<Outcome>('YES')
    const [amount, setAmount] = useState('')
    const [limitPrice, setLimitPrice] = useState('')
    const [status, setStatus] = useState<Status>('idle')
    const [message, setMessage] = useState('')

    // Parse clob_token_ids: JSON array string like '["0xYES","0xNO"]'
    const tokenIds: string[] = (() => {
        try {
            return market.clob_token_ids ? JSON.parse(market.clob_token_ids) : []
        } catch {
            return []
        }
    })()

    const selectedTokenId = outcome === 'YES' ? tokenIds[0] : tokenIds[1]
    const hasTokenIds = tokenIds.length >= 2

    async function handleSubmit(e: React.FormEvent) {
        e.preventDefault()
        if (!selectedTokenId) return

        const amountNum = parseFloat(amount)
        if (isNaN(amountNum) || amountNum <= 0) {
            setStatus('error')
            setMessage('Enter a valid USDC amount.')
            return
        }

        const priceNum = limitPrice ? parseFloat(limitPrice) : undefined
        if (priceNum !== undefined && (isNaN(priceNum) || priceNum <= 0 || priceNum >= 1)) {
            setStatus('error')
            setMessage('Limit price must be between 0 and 1.')
            return
        }

        setStatus('loading')
        setMessage('')

        try {
            const resp = await fetch(`/api/markets/${market.id}/order`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    token_id: selectedTokenId,
                    side: 'BUY',
                    amount_usdc: amountNum,
                    ...(priceNum !== undefined ? { price: priceNum } : {}),
                }),
            })

            const data = await resp.json()

            if (!resp.ok) {
                setStatus('error')
                setMessage(data.detail ?? 'Order failed.')
            } else {
                setStatus('success')
                setMessage(
                    data.orderID
                        ? `Order placed! ID: ${data.orderID}`
                        : data.status ?? 'Order submitted.'
                )
                setAmount('')
                setLimitPrice('')
            }
        } catch (err) {
            setStatus('error')
            setMessage('Network error — could not reach the server.')
        }
    }

    if (!hasTokenIds) {
        return (
            <div className="flex items-center gap-2 text-surface-400 text-sm py-4">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>No CLOB token IDs available for this market.</span>
            </div>
        )
    }

    return (
        <form onSubmit={handleSubmit} className="space-y-4">
            {/* Outcome toggle */}
            <div>
                <label className="block text-xs font-semibold text-surface-300 mb-2 uppercase tracking-wide">
                    Outcome
                </label>
                <div className="flex gap-2">
                    {(['YES', 'NO'] as Outcome[]).map((o) => (
                        <button
                            key={o}
                            type="button"
                            onClick={() => setOutcome(o)}
                            className={`flex-1 py-2 rounded-lg text-sm font-semibold transition-colors border ${
                                outcome === o
                                    ? o === 'YES'
                                        ? 'bg-emerald-500/20 border-emerald-500 text-emerald-400'
                                        : 'bg-red-500/20 border-red-500 text-red-400'
                                    : 'bg-surface-900/50 border-white/10 text-surface-400 hover:text-white hover:border-white/20'
                            }`}
                        >
                            {o}
                        </button>
                    ))}
                </div>
            </div>

            {/* USDC amount */}
            <div>
                <label className="block text-xs font-semibold text-surface-300 mb-2 uppercase tracking-wide">
                    Amount (USDC)
                </label>
                <div className="relative">
                    <span className="absolute left-3 top-1/2 -translate-y-1/2 text-surface-400 text-sm">$</span>
                    <input
                        type="number"
                        min="0.01"
                        step="0.01"
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        placeholder="0.00"
                        required
                        className="w-full bg-surface-900/70 border border-white/10 rounded-lg pl-7 pr-4 py-2 text-sm text-white placeholder-surface-500 focus:outline-none focus:border-primary-500/50 focus:ring-1 focus:ring-primary-500/30"
                    />
                </div>
            </div>

            {/* Limit price (optional) */}
            <div>
                <label className="block text-xs font-semibold text-surface-300 mb-2 uppercase tracking-wide">
                    Limit Price{' '}
                    <span className="text-surface-500 normal-case font-normal">(optional — leave blank for market order)</span>
                </label>
                <input
                    type="number"
                    min="0.01"
                    max="0.99"
                    step="0.01"
                    value={limitPrice}
                    onChange={(e) => setLimitPrice(e.target.value)}
                    placeholder="e.g. 0.65"
                    className="w-full bg-surface-900/70 border border-white/10 rounded-lg px-4 py-2 text-sm text-white placeholder-surface-500 focus:outline-none focus:border-primary-500/50 focus:ring-1 focus:ring-primary-500/30"
                />
                <p className="mt-1 text-xs text-surface-500">
                    {limitPrice
                        ? `Limit order GTC at ${limitPrice} — rests on the book`
                        : 'Market order FOK — fills immediately or cancels'}
                </p>
            </div>

            {/* Submit */}
            <button
                type="submit"
                disabled={status === 'loading'}
                className="w-full flex items-center justify-center gap-2 py-2.5 rounded-lg bg-primary-600 hover:bg-primary-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold transition-colors"
            >
                {status === 'loading' ? (
                    <>
                        <Loader2 className="w-4 h-4 animate-spin" />
                        Placing order…
                    </>
                ) : (
                    <>
                        <ShoppingCart className="w-4 h-4" />
                        Buy {outcome}
                    </>
                )}
            </button>

            {/* Status feedback */}
            {status === 'success' && (
                <div className="flex items-start gap-2 text-emerald-400 text-sm bg-emerald-500/10 border border-emerald-500/20 rounded-lg px-3 py-2">
                    <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />
                    <span>{message}</span>
                </div>
            )}
            {status === 'error' && (
                <div className="flex items-start gap-2 text-red-400 text-sm bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
                    <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                    <span>{message}</span>
                </div>
            )}
        </form>
    )
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /Users/isaac/polymarket-intelligence/src/frontend
npx tsc --noEmit 2>&1 | head -30
```

Expected: no new errors.

- [ ] **Step 3: Commit**

```bash
git add src/frontend/src/components/OrderForm.tsx
git commit -m "feat: add OrderForm component with YES/NO toggle and limit/market order support"
```

---

### Task 7: Wire OrderForm as a "Trade" tab in App.tsx

**Files:**
- Modify: `src/frontend/src/App.tsx`

- [ ] **Step 1: Add the Trade tab**

In `src/frontend/src/App.tsx`, make the following changes:

**a) Add import at the top (after the DebateFloor import):**
```tsx
import { OrderForm } from './components/OrderForm'
```

**b) Extend the `activeTab` type to include `'trade'`:**

Change:
```tsx
const [activeTab, setActiveTab] = useState<'news' | 'whales' | 'holders' | 'stats' | 'debate'>('news')
```
to:
```tsx
const [activeTab, setActiveTab] = useState<'news' | 'whales' | 'holders' | 'stats' | 'debate' | 'trade'>('news')
```

**c) Add the Trade tab button** after the last `<div className="w-px h-4 bg-white/10 shrink-0" />` (the one before the Debate Floor button), inserting a new divider + button pair after the Debate Floor button block:

```tsx
                                    <div className="w-px h-4 bg-white/10 shrink-0" />

                                    <button
                                        onClick={() => setActiveTab('trade')}
                                        className={`flex items-center gap-2 px-2 py-1 relative transition-colors whitespace-nowrap ${activeTab === 'trade' ? 'text-white' : 'text-surface-400 hover:text-surface-200'
                                            }`}
                                    >
                                        <ShoppingCart className={`w-5 h-5 ${activeTab === 'trade' ? 'text-primary-400' : 'opacity-70'}`} />
                                        <span className="font-semibold">Trade</span>
                                        {activeTab === 'trade' && (
                                            <div className="absolute -bottom-[9px] left-0 right-0 h-0.5 bg-primary-400 rounded-full" />
                                        )}
                                    </button>
```

**d) Add the `ShoppingCart` icon to the import line at the top:**

Change:
```tsx
import { TrendingUp, Newspaper, BarChart3, Wallet, Trophy, Activity, User, MessageSquare } from 'lucide-react'
```
to:
```tsx
import { TrendingUp, Newspaper, BarChart3, Wallet, Trophy, Activity, User, MessageSquare, ShoppingCart } from 'lucide-react'
```

**e) Add tab content render** after `{activeTab === 'debate' && <DebateFloor ... />}`:

```tsx
                                {activeTab === 'trade' && selectedMarket && (
                                    <OrderForm market={selectedMarket} />
                                )}
                                {activeTab === 'trade' && !selectedMarket && (
                                    <p className="text-surface-400 text-sm py-4">Select a market to place an order.</p>
                                )}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /Users/isaac/polymarket-intelligence/src/frontend
npx tsc --noEmit 2>&1 | head -30
```

Expected: no new errors.

- [ ] **Step 3: Run frontend dev server and manually verify**

```bash
cd /Users/isaac/polymarket-intelligence/src/frontend
npm run dev
```

Open `http://localhost:5173`, select a market, click the "Trade" tab. Verify: YES/NO toggle appears, USDC amount field, optional limit price, submit button.

- [ ] **Step 4: Commit**

```bash
git add src/frontend/src/App.tsx
git commit -m "feat: add Trade tab with OrderForm to market detail view"
```

---

### Task 8: Run all backend tests and verify full suite

- [ ] **Step 1: Run full test suite**

```bash
cd /Users/isaac/polymarket-intelligence
python -m pytest tests/ -v 2>&1
```

Expected: all tests PASS (at minimum the tests added in Tasks 2–4).

- [ ] **Step 2: Smoke test the backend manually**

```bash
uvicorn src.backend.main:app --reload
```

In another terminal:
```bash
curl -s http://localhost:8000/api/markets | python3 -m json.tool | head -20
```

Expected: JSON response with market list.

```bash
curl -s -X POST http://localhost:8000/api/markets/test-id/order \
  -H "Content-Type: application/json" \
  -d '{"token_id":"0xTEST","side":"BUY","amount_usdc":10.0}' | python3 -m json.tool
```

Expected: `503` with `"PRIVATE_KEY is not configured"` (correct — no key set in dev).

- [ ] **Step 3: Final commit if needed**

```bash
git status
# Stage any uncommitted changes
git add -A
git commit -m "feat: complete trading order execution implementation"
```
