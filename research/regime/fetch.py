"""한국 시가총액 상위 30 (보통주, 지금 기준) 일봉 받기 — 네이버 증권 공개 API
※ 지금 시총 기준으로 고름 → 생존 편향 있음(과거에 사라진 종목 빠짐). 결과 볼 때 감안"""
import json, re, time
from pathlib import Path
import requests
H = Path(__file__).parent / "data"; H.mkdir(exist_ok=True)
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
def get(u):
    for k in range(3):
        try:
            r = S.get(u, timeout=20)
            if r.status_code == 200: return r.json()
        except Exception: pass
        time.sleep(1 + k)
out = []
for mk in ("KOSPI", "KOSDAQ"):
    d = get(f"https://m.stock.naver.com/api/stocks/marketValue/{mk}?page=1&pageSize=100")
    for s in d["stocks"]:
        out.append(dict(code=s["itemCode"], name=s["stockName"], mk=mk, end=s.get("stockEndType"),
                        cap=float(str(s.get("marketValue")).replace(",", ""))))
U = [s for s in out if s["end"] == "stock" and "스팩" not in s["name"] and not re.search(r"(우|우B|우C|\(전환\))$", s["name"])]
U = sorted(U, key=lambda s: -s["cap"])[:30]
(H / "top30.json").write_text(json.dumps(U, ensure_ascii=False, indent=0))
for s in U:
    d = get(f"https://api.stock.naver.com/chart/domestic/item/{s['code']}/day?startDateTime=200501010000&endDateTime=202612310000")
    (H / f"{s['code']}.json").write_text(json.dumps([[x["localDate"], x["openPrice"], x["highPrice"], x["lowPrice"], x["closePrice"], x["accumulatedTradingVolume"]] for x in d]))
    print(s["code"], s["name"], s["mk"], s["cap"], len(d), d[0]["localDate"], d[-1]["localDate"])
