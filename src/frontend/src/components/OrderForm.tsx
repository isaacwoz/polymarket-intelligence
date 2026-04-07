import { useMemo, useState } from 'react'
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
    const tokenIds: string[] = useMemo(() => {
        try {
            return market.clob_token_ids ? JSON.parse(market.clob_token_ids) : []
        } catch {
            return []
        }
    }, [market.clob_token_ids])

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
                    // YES/NO toggle selects which outcome token to buy; direction is always BUY.
                    // SELL support can be added by adding a separate BUY/SELL toggle.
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
        } catch {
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
                            onClick={() => { setOutcome(o); setStatus('idle'); setMessage('') }}
                            aria-label={`Select ${o} outcome`}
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
