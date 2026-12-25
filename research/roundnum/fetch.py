import json, time, urllib.request, pandas as pd, sys
from concurrent.futures import ThreadPoolExecutor
end=int(time.time()*1000); start=end-730*86400_000
starts=list(range(start,end,1000*60_000))
def get(s):
    for _ in range(5):
        try:
            return json.load(urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?symbol=ETHUSDT&interval=1m&startTime={s}&limit=1000",timeout=30))
        except Exception as e: time.sleep(2)
    return []
with ThreadPoolExecutor(8) as ex: res=list(ex.map(get,starts))
out=[k for r in res for k in r]
df=pd.DataFrame(out).iloc[:,:6]; df.columns=list("tohlcv")
df[list("ohlcv")]=df[list("ohlcv")].astype(float); df["t"]=pd.to_datetime(df.t,unit="ms")
df=df.drop_duplicates("t").sort_values("t").reset_index(drop=True)
df.to_pickle("data/ETHUSDT_1m.pkl"); print(len(df), df.t.min(), df.t.max())
