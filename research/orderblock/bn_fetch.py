"""바이낸스 공개 시세(data-api.binance.vision)에서 1분봉 받기 — 키 필요 없음
python research/orderblock/bn_fetch.py 2026-10-20"""
import sys, time, json, urllib.request
from pathlib import Path
import pandas as pd
OUT = Path(__file__).parent / "data/bn"; OUT.mkdir(parents=True, exist_ok=True)
start = int(pd.Timestamp(sys.argv[1], tz="UTC").timestamp() * 1000)
end = int(time.time() * 1000)
for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
    rows, t = [], start
    while t < end:
        u = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval=1m&startTime={t}&limit=1000"
        k = json.loads(urllib.request.urlopen(u, timeout=30).read())
        if not k: break
        rows += k; t = k[-1][0] + 60000
    d = pd.DataFrame(rows).iloc[:, :6]; d.columns = ["t", "open", "high", "low", "close", "volume"]
    d.index = pd.to_datetime(d.t, unit="ms", utc=True); d = d.drop(columns="t").astype(float)
    d = d[d.index + pd.Timedelta(minutes=1) <= pd.Timestamp.now(tz="UTC")]
    d.to_parquet(OUT / f"{sym}_1m.parquet"); print(sym, d.index.min(), d.index.max(), len(d))
