# What does a small stablecoin payment cost, per chain?

Median network fee for a plain USDC or USDT payment of $10 to $1,000, read from raw blocks of public nodes. Python standard library only, no API key. <!-- prijs8:ok -->

Measured 2026-12-22 18:44 UTC, 100 random blocks per chain from the last 24 hours:

| Chain | Payments | Median payment | Median fee | 95% pay less than | Fee as % of payment | Blocks read (missed) | <!-- prijs8:ok -->
|---|---|---|---|---|---|---|
| Optimism | 11 | $16.33 | $0.00001 | $0.0005 | 0.0000% | 96 (4) | <!-- prijs8:ok -->
| Base | 39 | $39.00 | $0.00049 | $0.0070 | 0.0015% | 100 (0) | <!-- prijs8:ok -->
| Polygon | 287 | $35.81 | $0.00101 | $0.0020 | 0.0036% | 100 (0) | <!-- prijs8:ok -->
| BNB Chain | 619 | $53.78 | $0.00131 | $0.0305 | 0.0023% | 100 (0) | <!-- prijs8:ok -->
| Arbitrum | 25 | $69.81 | $0.00201 | $0.0031 | 0.0035% | 100 (0) | <!-- prijs8:ok -->
| Avalanche | 10 | $299.91 | $0.00324 | $0.0281 | 0.0013% | 100 (0) | <!-- prijs8:ok -->
| Ethereum | 4,645 | $102.10 | $0.03103 | $0.1859 | 0.0330% | 100 (0) | <!-- prijs8:ok -->

## What I read in it

- Ethereum is no longer expensive for this: the median fee is about 3 cents, or 0.03% of the payment. <!-- prijs8:ok -->
- Polygon and BNB Chain are at about a tenth of a cent.
- The slow tail matters more than the median. On Ethereum 1 in 20 payments paid more than 18 cents. <!-- prijs8:ok -->

## Limits

- Optimism, Avalanche and Arbitrum have only 10 to 25 payments in this sample. Don't rank them on this run. Use `--blocks 1000` for that.
- Only direct calls to the token contract count. Payments through a wallet contract, a relayer or a payment app are left out.
- USDC and USDT are taken as exactly $1. Fees use one spot price for the whole day. <!-- prijs8:ok -->
- On Base only USDC is counted.

## Run it

```bash
python3 measure.py --selftest     # offline check of the decoding and the fee maths
python3 measure.py --blocks 100   # about a minute
```

A block that a node refuses to give is counted as missed, never as empty.
