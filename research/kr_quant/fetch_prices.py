# -*- coding: utf-8 -*-
"""야후에서 코스피·코스닥 종목 일봉(분할 반영 종가, 거래량, 분할 기록) 받기.
결과는 research/kr_quant/data/ (gitignore) 에 parquet로 저장."""
import os, sys, time
import pandas as pd, yfinance as yf

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data"); os.makedirs(DATA, exist_ok=True)
comp = pd.read_csv(os.path.join(HERE, "dart", "companies.csv"), dtype=str)
comp = comp[comp.corp_cls.isin(["Y", "K"])]
tick = [s + (".KS" if c == "Y" else ".KQ") for s, c in zip(comp.stock_code, comp.corp_cls)]
START = "2022-11-01"

closes, vols, splits = [], [], []
for k in range(0, len(tick), 150):
    chunk = tick[k:k + 150]
    for attempt in range(3):
        try:
            d = yf.download(chunk, start=START, auto_adjust=False, actions=True, group_by="column", progress=False, threads=True)
            break
        except Exception as e:
            print("retry", e); time.sleep(10)
    closes.append(d["Close"]); vols.append(d["Volume"])
    if "Stock Splits" in d:
        splits.append(d["Stock Splits"])
    print(k + len(chunk), "/", len(tick), flush=True)
    time.sleep(2)

C = pd.concat(closes, axis=1); V = pd.concat(vols, axis=1)
S = pd.concat(splits, axis=1) if splits else pd.DataFrame(index=C.index)
C.to_parquet(os.path.join(DATA, "close.parquet")); V.to_parquet(os.path.join(DATA, "volume.parquet")); S.to_parquet(os.path.join(DATA, "splits.parquet"))
idx = yf.download(["^KQ11", "^KS11"], start=START, auto_adjust=False, progress=False)["Close"]
idx.to_parquet(os.path.join(DATA, "index.parquet"))
print("종목 수(가격 있음):", int(C.notna().any().sum()), "/", len(tick))
