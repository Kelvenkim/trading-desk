"""형 직접 매매 차트 (11/30 형: '내가 매수하는 것도 노션에 · 차트 UI 통일')
모든 형 매매 차트를 같은 모양으로 그림 — 바이낸스 현물 캔들 · OB/FVG 상자 · 유동성 점선 · 오른쪽 가격표(안 겹치게)
· 주문 구간(진입~손절 빨강, 진입~익절 초록) · 주요 순간 표시
python research/orderblock/manual_chart.py <그림 폴더>
"""
import json, sys, urllib.request
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

plt.rcParams.update({"font.family": "Noto Sans CJK KR", "axes.unicode_minus": False})
UP, DN, INK, MUTE, GRID = "#089981", "#f23645", "#131722", "#787b86", "#eef0f3"
GOLD, PUR, BLUE = "#f59e0b", "#7e57c2", "#2962ff"
KST = "Asia/Seoul"


CACHE = Path(__file__).parent / "manual_data"      # 빗썸은 최근 200봉만 주므로 받은 캔들을 쌓아 둠 (나중에 결과 다시 그릴 때)


def bithumb(iv):
    """빗썸 원화(BTC_KRW) 캔들 — 형이 보는 차트. iv: 1h, 30m, 10m, 5m, 1m"""
    f = CACHE / f"bithumb_{iv}.csv"
    old = pd.read_csv(f, index_col=0, parse_dates=True) if f.exists() else None
    try:
        raw = json.loads(urllib.request.urlopen(f"https://api.bithumb.com/public/candlestick/BTC_KRW/{iv}").read())["data"]
        d = pd.DataFrame(raw, columns=["t", "open", "close", "high", "low", "v"]).astype(float)
        d.index = pd.DatetimeIndex(pd.to_datetime(d.t, unit="ms", utc=True)).tz_convert(KST)
        d = d[["open", "high", "low", "close"]]
        if old is not None:
            old.index = pd.DatetimeIndex(old.index).tz_convert(KST)
            d = pd.concat([old[~old.index.isin(d.index)], d]).sort_index()
        CACHE.mkdir(exist_ok=True); d.to_csv(f)
        return d
    except Exception:
        if old is None: raise
        old.index = pd.DatetimeIndex(old.index).tz_convert(KST); return old


def klines(iv, start, end, src="binance"):
    if src == "bithumb":
        d = bithumb(iv); return d[(d.index >= pd.Timestamp(start, tz=KST)) & (d.index <= pd.Timestamp(end, tz=KST))]
    st = int(pd.Timestamp(start, tz=KST).timestamp() * 1000); en = int(pd.Timestamp(end, tz=KST).timestamp() * 1000)
    u = f"https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval={iv}&startTime={st}&endTime={en}&limit=1000"
    d = pd.DataFrame(json.loads(urllib.request.urlopen(u).read())).iloc[:, :5]
    d.columns = ["t", "open", "high", "low", "close"]; d = d.astype(float)
    d.index = pd.DatetimeIndex(pd.to_datetime(d.t, unit="ms", utc=True)).tz_convert(KST); return d.drop(columns="t")


def spread(ys, gap):
    order = np.argsort(ys); out = np.array(ys, float)
    for a, b in zip(order[:-1], order[1:]):
        if out[b] - out[a] < gap: out[b] = out[a] + gap
    return out


def chart(spec, out):
    d = klines(spec["iv"], spec["start"], spec["end"], spec.get("src", "binance"))
    o, h, l, c = (d[x].values for x in ("open", "high", "low", "close")); n = len(d)
    R = n + .6 + spec.get("future", 0)              # 앞으로의 빈칸 (계획 구간 그릴 자리)
    pos = lambda ts: int(d.index.get_indexer([pd.Timestamp(ts, tz=KST)], method="nearest")[0])
    fig, ax = plt.subplots(figsize=(13, 7.4), dpi=150); ax.grid(True, color=GRID, lw=.8); ax.set_axisbelow(True)
    tags, ys_all = [], [l.min(), h.max()]

    # 주문 구간 (트레이딩뷰 포지션 도구처럼)
    P = spec.get("pos")
    if P:
        x0 = pos(P["from"]); x1 = pos(P["to"]) if P.get("to") else R - .5
        e, st, tp = P["entry"], P["stop"], P["tp"]
        ax.add_patch(Rectangle((x0 - .5, min(e, st)), x1 - x0 + 1, abs(e - st), color=DN, alpha=.13, lw=0, zorder=0))
        ax.add_patch(Rectangle((x0 - .5, min(e, tp)), x1 - x0 + 1, abs(tp - e), color=UP, alpha=.11, lw=0, zorder=0))
        for y, col, ls, lab in ((st, DN, "-", f"손절  {st:,.0f}"), (e, BLUE, (0, (4, 3)), f"진입  {e:,.0f}"),
                                (tp, UP, (0, (6, 3)), f"익절  {tp:,.0f}  ({abs(tp - e) / abs(e - st):.1f}R)")):
            ax.hlines(y, x0 - .5, x1 + .5, colors=col, lw=1.7, ls=ls, zorder=5); tags.append((y, lab, col))
        ys_all += [e, st, tp]
    for z in spec.get("zones", []):
        x0 = pos(z["from"]); x1 = pos(z["to"]) + .45 if z.get("to") else R
        ax.add_patch(Rectangle((x0 - .45, z["lo"]), x1 - x0 + .45, z["hi"] - z["lo"], fc=z["col"], alpha=z.get("a", .16),
                               ec=z["col"], lw=1.1, ls=z.get("ls", "-"), zorder=1))
        left, top = z.get("left"), z.get("top", True)
        ax.text(x0 - .7 if left else x0 + .2, z["hi"] if top else z["lo"], z["name"], fontsize=9.5, fontweight="bold", color=z["col"],
                va=("top" if (left or z.get("inside")) else "bottom") if top else "top", ha="right" if left else "left", zorder=8,
                bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none", alpha=.85))
        ys_all += [z["lo"], z["hi"]]
    w = .62
    for m in range(n):
        col = UP if c[m] >= o[m] else DN
        ax.plot([m, m], [l[m], h[m]], color=col, lw=1.2, zorder=3)
        ax.add_patch(Rectangle((m - w / 2, min(o[m], c[m])), w, max(abs(c[m] - o[m]), 1e-6 * c[m]), fc=col, ec=col, lw=0, zorder=4))
    for L in spec.get("lines", []):
        x0 = pos(L["from"]) if L.get("from") else 0
        ax.hlines(L["y"], x0 - .4, R, colors=L["col"], lw=1.4, ls=(0, (5, 3)), zorder=5)
        tags.append((L["y"], L["tag"], L["col"]))
    for lab, ts in spec.get("nums", []):              # ① ② 번호
        m = pos(ts); ax.text(m, l[m] - (h.max() - l.min()) * .035, lab, ha="center", va="top", fontsize=14, fontweight="bold", color=PUR, zorder=8)
    for M in spec.get("marks", []):                   # 주요 순간
        m = pos(M["t"]); y = M["y"]
        ax.scatter([m], [y], marker=M.get("m", "o"), s=150, color=M["col"], edgecolor="white", lw=1.2, zorder=9)
        ax.annotate(M["text"], xy=(m, y), xytext=M.get("off", (10, -24)), textcoords="offset points", fontsize=9.5, fontweight="bold",
                    color=M["col"], ha=M.get("ha", "left"), zorder=10, bbox=dict(boxstyle="round,pad=.25", fc="white", ec=M["col"], lw=.8),
                    arrowprops=dict(arrowstyle="-", color=M["col"], lw=1))
    if spec.get("now", True):
        tags.append((c[-1], f"마지막 {c[-1]:,.0f}", INK)); ax.hlines(c[-1], n - 1, R, colors=INK, lw=1, ls=":", zorder=5)
    lo_y, hi_y = min(ys_all), max(ys_all); pad = (hi_y - lo_y) * .07
    ax.set_ylim(lo_y - pad, hi_y + pad); ax.set_xlim(-1, R + .4)
    ys = spread([t[0] for t in tags], (hi_y - lo_y + 2 * pad) * .05)
    for (y0, txt, col), y1 in zip(tags, ys):
        ax.annotate(txt, xy=(1.0, y0), xycoords=("axes fraction", "data"), xytext=(1.015, y1), textcoords=("axes fraction", "data"),
                    ha="left", va="center", fontsize=10, fontweight="bold", color="white", annotation_clip=False,
                    bbox=dict(boxstyle="round,pad=.3", fc=col, ec="none"), arrowprops=dict(arrowstyle="-", color=col, lw=1.1))
    te = spec.get("tick", 4); ticks = list(range(0, n, te)); ax.set_xticks(ticks)
    ax.set_xticklabels([d.index[t].strftime("%m/%d %H:%M") for t in ticks], fontsize=9, color=MUTE)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(axis="y", labelsize=9, colors=MUTE, length=0); ax.tick_params(axis="x", length=0)
    for sp in ax.spines.values(): sp.set_visible(False)
    fig.text(.06, .965, spec["title"], fontsize=16, fontweight="bold", color=spec.get("tcol", INK), va="top")
    fig.text(.06, .918, spec["sub"], fontsize=10.5, color=MUTE, va="top")
    lg = [("■", UP, "롱 OB · 익절 구간"), ("■", DN, "숏 OB · 손절 구간"), ("■", GOLD, "FVG"), ("- -", PUR, "유동성"), ("■", BLUE, "진입 계획")]
    xx = .06
    for s_, col, lab in lg:
        fig.text(xx, .02, s_, color=col, fontsize=11, fontweight="bold", va="bottom"); fig.text(xx + .02, .02, lab, color=MUTE, fontsize=10, va="bottom"); xx += .16
    fig.subplots_adjust(left=.06, right=.82, top=.88, bottom=.085)
    fig.savefig(out / spec["fn"], facecolor="white"); plt.close(fig)


NOTE = "차트 = 바이낸스 현물 · 주문가 = 선물(현물보다 10~20 낮음)"
SPECS = [
    # ── 매매 1 · 11/29 20:30 BTC 롱 지정가 (미체결)
    dict(iv="1h", start="2026-11-29 08:00", end="2026-11-30 10:00", fn="m01_1h.png", tick=4, now=False,
         title="#M1  BTC 롱 · 11/29 20:30 주문 · 미체결 (목표 먼저 도달)", tcol=MUTE,
         sub=f"1시간봉 · 급락 꼬리 58,237로 아래 유동성 쓸고 → ② 장대양봉(①의 4.4배) → 위 안 메워진 FVG가 목표   ·  {NOTE}",
         pos=dict(**{"from": "2026-11-29 20:00", "to": "2026-11-29 22:00"}, entry=58637, stop=58494, tp=59307),
         zones=[dict(name="하락 FVG 58,911~59,339 (17시 급락이 남김 = 목표)", lo=58911, hi=59339, col=GOLD, a=.30, **{"from": "2026-11-29 18:00", "to": "2026-11-29 22:00"}, left=True),
                dict(name="형이 그린 하락 OB 구역 59,339~59,647", lo=59339, hi=59647, col=DN, **{"from": "2026-11-29 16:00", "to": "2026-11-29 22:00"}, left=True),
                dict(name="롱 OB ① 19시 몸통 58,514~58,645", lo=58514, hi=58645, col=UP, a=.25, **{"from": "2026-11-29 19:00", "to": "2026-11-29 22:00"}, top=False, left=True)],
         lines=[dict(y=58237, tag="쓸린 저점 58,237", col=PUR, **{"from": "2026-11-29 19:00"})],
         nums=[("①", "2026-11-29 19:00"), ("②", "2026-11-29 20:00")],
         marks=[dict(t="2026-11-29 21:00", y=58700, text="21시 최저 58,700 · 진입가까지 약 0.1% 모자람", col=BLUE, off=(40, -62)),
                dict(t="2026-11-29 22:00", y=59307, text="22시 익절가 먼저 도달 → 주문 취소 자리", col=UP, off=(-14, 26), ha="right", m="*"),
                dict(t="2026-11-30 08:00", y=58764, text="다음날 08시도 58,764에서 반등 (또 안 닿음)", col=BLUE, off=(-14, -28), ha="right")]),
    dict(iv="15m", start="2026-11-29 16:30", end="2026-11-29 23:30", fn="m01_15m.png", tick=4, now=False,
         title="#M1  15분봉 확대 · 주문 뒤 2시간", tcol=MUTE,
         sub="19:15 꼬리로 58,237 쓸고 → 20:00~20:30 양봉 셋이 18:15 고점 58,911을 깸(CHoCH) → 21:30 되돌림은 58,700에서 멈춤 → 22:15 장대양봉이 FVG 다 메움",
         pos=dict(**{"from": "2026-11-29 20:30", "to": "2026-11-29 22:15"}, entry=58637, stop=58494, tp=59307),
         zones=[dict(name="하락 FVG 58,911~59,339 (목표)", lo=58911, hi=59339, col=GOLD, a=.28, **{"from": "2026-11-29 17:15", "to": "2026-11-29 22:15"}, inside=True),
                dict(name="상승 FVG 58,814~59,000 (20:30)", lo=58814, hi=59000, col=GOLD, a=.18, ls="--", **{"from": "2026-11-29 20:30", "to": "2026-11-29 21:15"}, top=False)],
         lines=[dict(y=58237, tag="쓸린 저점 58,237", col=PUR, **{"from": "2026-11-29 19:15"}),
                dict(y=58700, tag="되돌림 최저 58,700", col=BLUE, **{"from": "2026-11-29 21:30"})],
         marks=[dict(t="2026-11-29 20:30", y=58813.9, text="20:30 주문", col=BLUE, off=(-30, 46), ha="right", m="s"),
                dict(t="2026-11-29 22:15", y=59339, text="22:15 목표 통과", col=UP, off=(-14, 18), ha="right", m="*")]),
    # ── 매매 2 · 형 가설 (11/30 17:39 · 빗썸 원화 차트)
    dict(src="bithumb", iv="1h", start="2026-11-29 12:00", end="2026-11-30 17:00", fn="m02_1h.png", tick=4, future=8,
         title="#M2  형 가설 · BTC 롱 · 11/30 17:39 · 주문 전",
         sub="빗썸 원화 1시간봉 · 한 번도 안 닿은 11/29 19시 OB까지 내려와 같은 저점(79.78M) 쓸고 반등 → 같은 고점 82.0M 위가 목표",
         pos=dict(**{"from": "2026-11-30 17:00"}, entry=79704095, stop=79489343, tp=82042911),
         zones=[dict(name="11/29 19시 OB ① 몸통 79,532,000~79,699,000 (그 뒤 한 번도 안 닿음)", lo=79532000, hi=79699000, col=UP, a=.22,
                     **{"from": "2026-11-29 19:00"}, top=False),
                dict(name="FVG 남은 부분 79,738,000~79,776,000", lo=79738000, hi=79776000, col=GOLD, a=.45, **{"from": "2026-11-29 20:00"}, left=True)],
         lines=[dict(y=79776000, tag="같은 저점 79,776,000", col=PUR, **{"from": "2026-11-29 21:00"}),
                dict(y=79500000, tag="저점 79,500,000", col=PUR, **{"from": "2026-11-29 18:00"}),
                dict(y=82000000, tag="같은 고점 82,000,000", col=PUR, **{"from": "2026-11-30 11:00"}),
                dict(y=82549000, tag="03시 고점 82,549,000", col=PUR, **{"from": "2026-11-30 03:00"})],
         nums=[("①", "2026-11-29 19:00"), ("②", "2026-11-29 20:00")]),
    # ── 매매 2 결과 (12/1 12:55 · 빗썸 원화)
    dict(src="bithumb", iv="1h", start="2026-11-29 16:00", end="2026-12-01 12:00", fn="m02r_1h.png", tick=4, now=True,
         title="#M2  결과 · 체결 → 70분 뒤 손절 → 그 뒤 반등 (빗썸 기준)", tcol=DN,
         sub="23:15 진입가 체결 → 00:25 손절(−1R) → 05:25 78,444,000까지 더 빠짐(11/29 저점 79,250,000도 깸) → 11:35 81,341,000까지 반등",
         pos=dict(**{"from": "2026-11-30 23:00", "to": "2026-12-01 00:00"}, entry=79704095, stop=79489343, tp=82042911),
         zones=[dict(name="11/29 19시 OB 몸통 79,532,000~79,699,000", lo=79532000, hi=79699000, col=UP, a=.22, **{"from": "2026-11-29 19:00", "to": "2026-12-01 00:00"}, top=False)],
         lines=[dict(y=79250000, tag="11/29 저점 79,250,000", col=PUR, **{"from": "2026-11-29 19:00"}),
                dict(y=78444000, tag="12/1 최저 78,444,000", col=DN, **{"from": "2026-12-01 05:00"}),
                dict(y=81341000, tag="반등 고점 81,341,000", col=UP, **{"from": "2026-12-01 11:00"})],
         marks=[dict(t="2026-11-30 23:00", y=79704095, text="23:15 체결", col=BLUE, off=(-16, 30), ha="right", m="^"),
                dict(t="2026-12-01 00:00", y=79489343, text="00:25 손절", col=DN, off=(-16, -34), ha="right", m="X"),
                dict(t="2026-12-01 05:00", y=78444000, text="05:25 바닥 (손절가보다 1.3% 아래)", col=DN, off=(-16, 22), ha="right"),
                dict(t="2026-12-01 11:00", y=81341000, text="11:35 고점 (목표까지 0.9% 남음)", col=UP, off=(-16, 18), ha="right")]),
    # ── 매매 2 · Claude 읽기 (11/30 16시, 비교용)
    dict(iv="1h", start="2026-11-29 08:00", end="2026-11-30 16:00", fn="m02c_1h.png", tick=4,
         title="#M2  Claude 읽기 (비교용) · 11/30 16시",
         sub="첫 OB ⓒ는 유동성 목표일 뿐 → 저점 59,948·59,644 쓸고 두 번째 구역(FVG + OB ⓑ)에서 매수 반응 확인 뒤 진입  (형 노트 Pattern 1·2)",
         zones=[dict(name="롱 OB ⓐ 11/29 21시 · 58,700~59,174", lo=58700, hi=59174, col=UP, **{"from": "2026-11-29 21:00"}, top=False),
                dict(name="롱 OB ⓑ 07시 · 59,200~59,577 = 두 번째 구역", lo=59200, hi=59577, col=UP, **{"from": "2026-11-30 07:00"}, top=False),
                dict(name="FVG 59,577~59,644 (안 메워진 부분)", lo=59577, hi=59644, col=GOLD, a=.35, **{"from": "2026-11-30 08:00"}, left=True),
                dict(name="첫 OB ⓒ 10시 · 59,644~60,456 (여기선 안 들어감)", lo=59644, hi=60456, col=UP, a=.06, ls="--", **{"from": "2026-11-30 10:00"}),
                dict(name="15분봉 하락 FVG 60,186~60,337 = 1차 목표", lo=60186, hi=60337, col=GOLD, a=.22, ls="--", **{"from": "2026-11-30 14:00"}, left=True)],
         lines=[dict(y=60652, tag="같은 고점 60,652 (2차 목표)", col=PUR, **{"from": "2026-11-30 11:00"}),
                dict(y=59948, tag="저점 59,948 (쓸릴 자리)", col=PUR, **{"from": "2026-11-30 15:00"}),
                dict(y=59200, tag="59,200 아래 마감 = 틀림", col=DN, **{"from": "2026-11-30 06:00"})]),
    dict(iv="15m", start="2026-11-30 07:30", end="2026-11-30 16:00", fn="m02c_15m.png", tick=6,
         title="#M2  Claude 읽기 (비교용) · 15분봉",
         sub="고점이 60,652 → 60,639 → 60,206으로 낮아지는 중 · 위엔 숏 OB + 하락 FVG · 59,644 아래 FVG에 닿은 뒤 15분봉 진짜 OB + CHoCH가 나와야 진입",
         zones=[dict(name="숏 OB 14:00 · 60,338~60,639", lo=60338, hi=60639, col=DN, **{"from": "2026-11-30 14:00"}, left=True),
                dict(name="하락 FVG 60,186~60,337 (1차 목표)", lo=60186, hi=60337, col=GOLD, a=.35, **{"from": "2026-11-30 14:15"}, left=True),
                dict(name="상승 FVG 59,338~59,644 (진입 확인 구역)", lo=59338, hi=59644, col=BLUE, a=.14, **{"from": "2026-11-30 08:15"})],
         lines=[dict(y=60652, tag="같은 고점 60,614~60,652", col=PUR, **{"from": "2026-11-30 11:45"}),
                dict(y=59948, tag="저점 59,948", col=PUR, **{"from": "2026-11-30 15:15"})]),
]

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    only = sys.argv[2:]
    for s in SPECS:
        if not only or s["fn"] in only: chart(s, out)
    print("done")
