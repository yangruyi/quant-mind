# Runbooks

User-facing entry scripts that glue quantmind to external services.
Per the architecture principles there is **no CLI framework** — each
runbook is a small Python script configured via environment variables.

## `paper_trading/` — simplest complete paper-trading loop

One decision cycle per run, for a single symbol (default `SPY`):

```
daily bars  ->  MA5/MA20 crossover signal  ->  paper market order
                                            ->  Thesis journal card
```

- **Strategy**: dual moving-average crossover (golden cross buys a
  fixed notional, death cross flattens the position). Pure functions in
  `strategy.py`.
- **Execution**: the `Broker` Protocol (`broker.py`) with two
  implementations — `SimBroker` (local, deterministic, zero signup)
  and `AlpacaBroker` (Alpaca's free paper-trading API, always
  `paper=True`, never live).
- **Journal**: every decision becomes a `quantmind.knowledge.Thesis`
  card appended to `journal.jsonl` — ready for the mind/store layers
  (PR6/PR7) to index later.

### Run it today, no account needed

```bash
source .venv/bin/activate
python -m runbooks.paper_trading.run
```

Without Alpaca keys the runbook automatically uses `SimBroker`:
deterministic synthetic prices, JSON account state under
`.qm_paper_trading/`. Run it daily and the simulated account evolves.

### Upgrade to Alpaca paper trading (free)

1. **Register**: go to <https://app.alpaca.markets/signup>, sign up
   with email (non-US residents are fine for paper trading — no
   funding, no broker onboarding needed).
2. **Open the paper dashboard**: after login, use the account switcher
   (top-left) and pick **Paper Trading**. You get a simulated account
   with $100k virtual cash.
3. **Generate keys**: on the paper dashboard's right side ("API Keys"
   panel) click **Generate New Keys**. Copy the *API Key ID* and
   *Secret Key* immediately (the secret is shown only once).
4. **Install the SDK and export the keys**:

   ```bash
   uv pip install -e ".[alpaca]"
   export ALPACA_API_KEY="PK..."        # paper keys start with PK
   export ALPACA_SECRET_KEY="..."
   ```

5. **Run the same runbook**:

   ```bash
   python -m runbooks.paper_trading.run
   ```

   With keys present the broker switches to `alpaca-paper`
   automatically. Orders go to `https://paper-api.alpaca.markets`
   (hard-coded `paper=True`); market data uses Alpaca's free IEX feed.

### Configuration (env vars)

| Variable | Default | Meaning |
|----------|---------|---------|
| `QM_SYMBOL` | `SPY` | symbol to trade |
| `QM_NOTIONAL` | `10000` | dollars per entry |
| `QM_FAST` / `QM_SLOW` | `5` / `20` | MA windows |
| `QM_STATE_DIR` | `.qm_paper_trading` | sim state + journal dir |
| `ALPACA_API_KEY` / `ALPACA_SECRET_KEY` | – | enables Alpaca paper broker |

### Schedule it

US market closes 16:00 ET; a cron entry a few minutes after close
completes the daily loop (SimBroker works any time of day):

```cron
5 16 * * 1-5  cd /path/to/quant-mind && .venv/bin/python -m runbooks.paper_trading.run >> paper_trading.log 2>&1
```

### Notes

- `AlpacaBroker` is pinned to the paper endpoint; this runbook can
  never place live orders.
- Market orders submitted outside market hours rest until the next
  open (Alpaca `time_in_force=DAY`).
- All output is simulated and for research only — not investment
  advice.
