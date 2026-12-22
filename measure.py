#!/usr/bin/env python3
"""What does a small stablecoin payment cost, per chain?

Reads raw blocks from public RPC nodes. No API key, no dependencies.

  python3 measure.py                 200 random blocks per chain from the last 24 hours
  python3 measure.py --blocks 50     smaller and faster
  python3 measure.py --selftest      checks the decoding and fee maths on fixed receipts, offline

A payment counts when all of this is true:
  - the transaction succeeded and calls the USDC or USDT contract directly (so no swaps, bridges or batch payouts)
  - it emits exactly one Transfer event from that contract
  - the amount is between $10 and $1,000 (USDC and USDT are taken as $1)
Fee = gasUsed x effectiveGasPrice, plus the L1 data fee on Optimism and Base.
"""
import argparse, concurrent.futures as cf, json, random, statistics as st, sys, time, urllib.request

TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
# chain: (rpc, price symbol, {token contract: (name, decimals)})
CHAINS = {
    "Ethereum": ("https://ethereum-rpc.publicnode.com", "ETH", {
        "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": ("USDC", 6), "0xdac17f958d2ee523a2206206994597c13d831ec7": ("USDT", 6)}),
    "Polygon": ("https://polygon-bor-rpc.publicnode.com", "POL", {
        "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359": ("USDC", 6), "0xc2132d05d31c914a87c6611c10748aeb04b58e8f": ("USDT", 6)}),
    "Arbitrum": ("https://arbitrum-one-rpc.publicnode.com", "ETH", {
        "0xaf88d065e77c8cc2239327c5edb3a432268e5831": ("USDC", 6), "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9": ("USDT", 6)}),
    "Optimism": ("https://optimism-rpc.publicnode.com", "ETH", {
        "0x0b2c639c533813f4aa9d7837caf62653d097ff85": ("USDC", 6), "0x94b008aa00579c1307b0ef2c499ad98a8ce58e58": ("USDT", 6)}),
    "Base": ("https://base-rpc.publicnode.com", "ETH", {
        "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": ("USDC", 6)}),
    "BNB Chain": ("https://bsc-dataseed.bnbchain.org", "BNB", {
        "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d": ("USDC", 18), "0x55d398326f99059ff775485246999027b3197955": ("USDT", 18)}),
    "Avalanche": ("https://avalanche-c-chain-rpc.publicnode.com", "AVAX", {
        "0xb97ef9ef8734c71904d8002f8b6bc66dd9c48a6e": ("USDC", 6), "0x9702230a8ea53601f5cd2dc00fdbc13d4df4a8c7": ("USDT", 6)}),
}


def http(url, body=None, timeout=20):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json", "User-Agent": "stablecoin-payment-cost/1.0"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def rpc(url, method, params, tries=5):
    for n in range(tries):
        try:
            d = http(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            if d.get("result") is not None:
                return d["result"]
        except (OSError, ValueError):
            pass
        time.sleep(0.5 * 2 ** n)
    return None  # the caller counts this block as missed, it is never treated as empty


def payments(receipts, tokens):
    """Yields (amount in dollars, fee in native token) for every plain payment in a block."""
    for r in receipts:
        token = tokens.get((r.get("to") or "").lower())
        if not token or r.get("status") != "0x1":
            continue
        logs = [l for l in r["logs"] if l["topics"] and l["topics"][0] == TRANSFER and len(l["topics"]) == 3]
        if len(logs) != 1 or logs[0]["address"].lower() != r["to"].lower():
            continue
        amount = int(logs[0]["data"], 16) / 10 ** token[1]
        if 10 <= amount <= 1000:
            wei = int(r["gasUsed"], 16) * int(r["effectiveGasPrice"], 16) + int(r.get("l1Fee") or "0x0", 16)
            yield amount, wei / 1e18


def price(symbol):
    return float(http(f"https://api.coinbase.com/v2/prices/{symbol}-USD/spot")["data"]["amount"])


def measure(name, n_blocks, seed):
    url, symbol, tokens = CHAINS[name]
    head = int(rpc(url, "eth_blockNumber", []), 16) - 30  # nodes behind a load balancer may lag a few blocks
    now, old = (int(rpc(url, "eth_getBlockByNumber", [hex(b), False])["timestamp"], 16) for b in (head, head - 5000))
    per_day = int(86400 / ((now - old) / 5000))
    blocks = random.Random(seed).sample(range(head - per_day, head), n_blocks)
    with cf.ThreadPoolExecutor(6) as ex:
        got = list(ex.map(lambda b: rpc(url, "eth_getBlockReceipts", [hex(b)]), blocks))
    usd = price(symbol)
    rows = [(a, f * usd) for rs in got if rs is not None for a, f in payments(rs, tokens)]
    print(name, "done", file=sys.stderr, flush=True)
    return dict(chain=name, blocks=sum(r is not None for r in got), missed=sum(r is None for r in got), payments=len(rows),
                median_payment=st.median(a for a, _ in rows) if rows else None,
                median_fee=st.median(f for _, f in rows) if rows else None,
                p95_fee=sorted(f for _, f in rows)[int(len(rows) * .95)] if rows else None,
                median_pct=st.median(100 * f / a for a, f in rows) if rows else None)


def selftest():
    usdc = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
    t = CHAINS["Ethereum"][2]
    log = dict(address=usdc, topics=[TRANSFER, "0x1", "0x2"], data=hex(200 * 10 ** 6))
    ok = dict(to=usdc, status="0x1", logs=[log], gasUsed=hex(50_000), effectiveGasPrice=hex(2 * 10 ** 9))
    assert list(payments([ok], t)) == [(200.0, 0.0001)]
    assert list(payments([dict(ok, l1Fee=hex(10 ** 14))], t)) == [(200.0, 0.0002)]        # L1 data fee is added
    assert not list(payments([dict(ok, status="0x0")], t))                                  # failed transaction
    assert not list(payments([dict(ok, logs=[log, log])], t))                               # batch payout
    assert not list(payments([dict(ok, to="0x" + "1" * 40)], t))                            # swap through a router
    assert not list(payments([dict(ok, logs=[dict(log, data=hex(5 * 10 ** 6))])], t))       # $5, below the range
    print("selftest ok (6 cases)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", type=int, default=200)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    with cf.ThreadPoolExecutor(len(CHAINS)) as ex:
        out = list(ex.map(lambda c: measure(c, a.blocks, a.seed), CHAINS))
    out.sort(key=lambda r: r["median_fee"] if r["median_fee"] is not None else 9e9)
    json.dump(dict(measured=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), blocks=a.blocks, seed=a.seed, rows=out), open("result.json", "w"), indent=1)
    print("| Chain | Payments | Median payment | Median fee | 95% pay less than | Fee as % of payment | Blocks read (missed) |\n|---|---|---|---|---|---|---|")
    for r in out:
        if r["payments"]:
            print(f"| {r['chain']} | {r['payments']:,} | ${r['median_payment']:.2f} | ${r['median_fee']:.5f} | ${r['p95_fee']:.4f} | {r['median_pct']:.4f}% | {r['blocks']} ({r['missed']}) |")
        else:
            print(f"| {r['chain']} | 0 | - | - | - | - | {r['blocks']} ({r['missed']}) |")
