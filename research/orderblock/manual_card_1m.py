"""형 매매 노트 카드 — 1분봉판 (12/6 형: '사진이랑 다 넣어줘, 지금까지 만든 것처럼 그림 그려서')
manual_card.py 카드 모양 그대로, 데이터만 1분봉(어제 = 바이낸스 BTCUSDT, 형 차트 그대로 / 오늘 = 빗썸 BTC/KRW)
python research/orderblock/manual_card_1m.py <그림 폴더>
"""

import sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
sys.path.insert(0, str(Path(__file__).parent))
from manual_chart import klines, spread, KST

plt.rcParams.update({"font.family": "Noto Sans CJK KR", "axes.unicode_minus": False})
UP, DN, INK, MUTE, LINE = "#0a9b7d", "#e5484d", "#16181d", "#6b7280", "#eceef2"
GOLD, PUR, BLUE, CHIP = "#e8a317", "#7c5cd6", "#2f6fec", "#f4f5f8"
BADGE = {"win": UP, "loss": DN, "miss": "#b7791f", "live": BLUE, "plan": "#6b7280"}


def man(v):
    """원 → '7,970만' (축·짧은 표기)"""
    return f"{v / 1e4:,.0f}만"


def won(v):
    return f"{v:,.0f}"



import json, urllib.request
def usd(v): return f"{v:,.0f}"
def binance1m(a, b):
    s = int(pd.Timestamp(a, tz=KST).timestamp() * 1000); e = int(pd.Timestamp(b, tz=KST).timestamp() * 1000); out = []
    while s < e:
        k = json.load(urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1m&startTime={s}&endTime={e}&limit=1000"))
        if not k: break
        out += k; s = k[-1][0] + 60000
    return pd.DataFrame([[float(x) for x in r[1:5]] for r in out], columns=["open", "high", "low", "close"],
                        index=pd.to_datetime([r[0] for r in out], unit="ms", utc=True).tz_convert(KST))
def bithumb1m():
    raw = json.loads(urllib.request.urlopen("https://api.bithumb.com/public/candlestick/BTC_KRW/1m").read())["data"]
    return pd.DataFrame([[float(r[1]), float(r[3]), float(r[4]), float(r[2])] for r in raw], columns=["open", "high", "low", "close"],
                        index=pd.to_datetime([r[0] for r in raw], unit="ms", utc=True).tz_convert(KST))

def card(S, out):
    d = S["data"].loc[S["start"]:S["end"]]
    o, h, l, c = (d[x].values for x in ("open", "high", "low", "close")); n = len(d)
    pos = lambda ts: int(d.index.get_indexer([pd.Timestamp(ts, tz=KST)], method="nearest")[0])
    R = n - 1 + S.get("future", 0) + .6

    fig = plt.figure(figsize=(9, 10.6), dpi=170); fig.patch.set_facecolor("white")
    # ── 머리: 제목 · 배지 · 한 줄 설명
    fig.text(.055, .962, S["title"], fontsize=21, fontweight="bold", color=INK, va="top")
    fig.text(.055, .922, S["sub"], fontsize=12.5, color=MUTE, va="top")
    bt, bk = S["badge"]
    fig.text(.945, .958, f"  {bt}  ", fontsize=14.5, fontweight="bold", color="white", va="top", ha="right",
             bbox=dict(boxstyle="round,pad=.45,rounding_size=.8", fc=BADGE[bk], ec="none"))
    # ── 숫자 칩
    chips = S["chips"]; w = .89 / len(chips)
    for k, (lab, val, col) in enumerate(chips):
        x0 = .055 + k * w
        fig.patches.append(FancyBboxPatch((x0, .815), w - .012, .075, boxstyle="round,pad=0,rounding_size=.012",
                                          transform=fig.transFigure, fc=CHIP, ec="none", zorder=0))
        fig.text(x0 + .016, .876, lab, fontsize=10.5, color=MUTE, va="top")
        fig.text(x0 + .016, .84, val, fontsize=14, fontweight="bold", color=col, va="center")

    # ── 차트
    ax = fig.add_axes([.075, .30, .755, .49]); ax.set_facecolor("white")
    ax.grid(True, axis="y", color=LINE, lw=1); ax.set_axisbelow(True)
    ys = [l.min(), h.max()]
    if S.get("decision"):                                   # 가설 시점 뒤를 옅게
        xd = pos(S["decision"]) - .5
        ax.axvspan(xd, R, color="#f7f8fb", zorder=0, lw=0)
        ax.axvline(xd, color="#9aa1ad", lw=1.2, ls=(0, (4, 3)), zorder=1)
        ax.text(xd + .3, 1.0, S.get("decision_label", "가설"), transform=ax.get_xaxis_transform(), fontsize=11, color="#6b7280",
                va="bottom", ha="left", fontweight="bold")
    for z in S.get("zones", []):
        x0 = pos(z["from"]) - .45; x1 = (pos(z["to"]) + .45) if z.get("to") else R
        ax.add_patch(Rectangle((x0, z["lo"]), x1 - x0, z["hi"] - z["lo"], fc=z["col"], alpha=z.get("a", .13), ec=z["col"], lw=1.3, zorder=1))
        ax.text(x0 + .25 + z.get("lx", 0), z["hi"] if not z.get("below") else z["lo"], " " + z["name"] + " ", fontsize=10.5, fontweight="bold", color=z["col"],
                va="bottom" if not z.get("below") else "top", ha="left", zorder=8,
                bbox=dict(boxstyle="round,pad=.12", fc="white", ec="none", alpha=.9))
        ys += [z["lo"], z["hi"]]
    tags = []
    P = S.get("plan")
    if P:
        x0 = pos(P["from"]) - .5; x1 = (pos(P["to"]) + .5) if P.get("to") else R
        e, st, tp = P["entry"], P["stop"], P["tp"]
        ax.add_patch(Rectangle((x0, min(e, st)), x1 - x0, abs(e - st), color=DN, alpha=.16, lw=0, zorder=2))
        ax.add_patch(Rectangle((x0, min(e, tp)), x1 - x0, abs(tp - e), color=UP, alpha=.10, lw=0, zorder=2))
        for y, col, ls in ((st, DN, "-"), (e, BLUE, (0, (5, 3))), (tp, UP, (0, (7, 3)))):
            ax.hlines(y, x0, x1, colors=col, lw=1.8, ls=ls, zorder=5)
        tags += [(tp, f"{P.get('tp_label', '익절')} {S['fmt'](tp)}", UP), (e, f"진입 {S['fmt'](e)}", BLUE), (st, f"손절 {S['fmt'](st)}", DN)]
        ys += [e, st, tp]
    for L in S.get("levels", []):
        x0 = pos(L["from"]) - .4 if L.get("from") else -.5
        ax.hlines(L["y"], x0, R, colors=L["col"], lw=1.3, ls=(0, (2, 2.5)), zorder=4)
        tags.append((L["y"], L["tag"], L["col"])); ys.append(L["y"])
    for (t1, y1, t2, y2, col, te) in S.get("lines", []):       # 추세선 (두 점 → te까지 연장)
        x1_, x2_ = pos(t1), pos(t2); sl = (y2 - y1) / (x2_ - x1_); xe = pos(te)
        ax.plot([x1_, xe], [y1, y1 + sl * (xe - x1_)], color=col, lw=2, zorder=5, solid_capstyle="round")
    wd = .62
    for m in range(n):
        col = UP if c[m] >= o[m] else DN
        ax.plot([m, m], [l[m], h[m]], color=col, lw=.9, zorder=6, solid_capstyle="round")
        ax.add_patch(Rectangle((m - wd / 2, min(o[m], c[m])), wd, max(abs(c[m] - o[m]), 1e-6 * c[m]), fc=col, ec=col, lw=0, zorder=7))
    lo_y, hi_y = min(ys), max(ys); pad = (hi_y - lo_y) * .09
    ax.set_ylim(lo_y - pad, hi_y + pad); ax.set_xlim(-1, R + .4)
    for (num, t, y, col) in [(e[0], e[1], e[2], e[3]) for e in S.get("events", [])]:
        m = pos(t); dy = (hi_y - lo_y) * .055 * (1 if col != DN else -1) * (-1 if S.get("flip", {}).get(num) else 1)
        ax.annotate("", xy=(m, y), xytext=(m, y + dy), arrowprops=dict(arrowstyle="-", color=col, lw=1.2), zorder=9)
        ax.scatter([m], [y + dy], s=330, color=col, edgecolor="white", lw=1.6, zorder=10)
        ax.text(m, y + dy, str(num), color="white", fontsize=11.5, fontweight="bold", ha="center", va="center", zorder=11)
    # 오른쪽 가격표
    if S.get("now", False):
        tags.append((c[-1], f"마지막 {S['fmt'](c[-1])}", INK))
    yy = spread([t[0] for t in tags], (hi_y - lo_y + 2 * pad) * .062)
    for (y0, txt, col), y1 in zip(tags, yy):
        ax.annotate(txt, xy=(1.0, y0), xycoords=("axes fraction", "data"), xytext=(1.02, y1), textcoords=("axes fraction", "data"),
                    ha="left", va="center", fontsize=10.5, fontweight="bold", color="white", annotation_clip=False,
                    bbox=dict(boxstyle="round,pad=.28", fc=col, ec="none"), arrowprops=dict(arrowstyle="-", color=col, lw=1))
    ticks = [i for i in range(n) if d.index[i].minute % S.get("tick", 15) == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([d.index[i].strftime("%-m/%-d\n%H:%M") if i == ticks[0] else d.index[i].strftime("%H:%M") for i in ticks],
                       fontsize=10, color=MUTE)
    ax.yaxis.tick_left(); ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: S['fmt'](v)))
    ax.tick_params(axis="y", labelsize=10, colors=MUTE, length=0); ax.tick_params(axis="x", length=0)
    for sp in ax.spines.values(): sp.set_visible(False)

    # ── 아래: 번호별 흐름
    fig.text(.055, .245, "흐름", fontsize=13.5, fontweight="bold", color=INK, va="top")
    yv = .208
    for (num, t, y, col, txt) in S.get("events", []):
        fig.text(.07, yv, str(num), fontsize=11, fontweight="bold", color="white", va="center", ha="center",
                 bbox=dict(boxstyle="circle,pad=.25", fc=col, ec="none"))
        fig.text(.098, yv, txt, fontsize=12, color=INK, va="center")
        yv -= .036
    if S.get("foot"):
        fig.text(.055, .022, S["foot"], fontsize=10, color=MUTE, va="bottom")
    fig.savefig(out / S["fn"], facecolor="white"); plt.close(fig)



UP_KST = "Asia/Seoul"
BN = binance1m("2026-12-05 19:30", "2026-12-05 21:45")
BT = pd.read_pickle("/home/claude/scratch/bt1m.pkl") if Path("/home/claude/scratch/bt1m.pkl").exists() else bithumb1m()
lo4 = BN.loc["2026-12-05 21:00":].low; LO4, LO4T = lo4.min(), lo4.idxmin().strftime("%H:%M")
E4, S4, T4 = 43769.78, 44216.53, 42876.27
E5, S5, T5a, T5b = 58954116, 58889338, 59494845, 59811500
CARDS = [
    dict(fn="m4_card.png", data=BN, fmt=usd, start="2026-12-05 19:30", end="2026-12-05 21:45", tick=15, decision="2026-12-05 20:20", decision_label="숏 20:20",
         title="#M4  BTC 숏 · 하락선 아래 저항 + 단기선 이탈", sub="형 가설 C · 바이낸스 BTCUSDT 1분봉 · 손절 1.02% / 익절 2.04%",
         badge=("손절 −1R", "loss"),
         chips=[("진입", usd(E4), BLUE), ("손절", usd(S4), DN), ("익절", usd(T4), UP), ("손익비", "2 : 1", INK)],
         plan=dict(**{"from": "2026-12-05 20:20", "to": "2026-12-05 21:10"}, entry=E4, stop=S4, tp=T4),
         zones=[dict(name="OB (형)", lo=44452, hi=44569, col=PUR, a=.15, **{"from": "2026-12-05 20:00"}),
                dict(name="지지 (형)", lo=44134, hi=44328, col=GOLD, a=.16, **{"from": "2026-12-05 20:13"}, lx=40)],
         lines=[("2026-12-05 19:37", 44909.43, "2026-12-05 20:13", 44328.0, BLUE, "2026-12-05 21:00"),
                ("2026-12-05 19:53", 42892.0, "2026-12-05 20:05", 43620.29, "#5b8def", "2026-12-05 20:24")],
         events=[(1, "2026-12-05 20:13", 44328, PUR, "20:13  하락선 아래, 지지 구역 위끝(44,328)에서 막힘"),
                 (2, "2026-12-05 20:20", 43688, BLUE, "20:20  단기 상승선 이탈 → 숏 43,770"),
                 (3, "2026-12-05 20:33", 44314, DN, "20:33  위로 꼬리 44,314 → 손절(44,217) 터치  −1R"),
                 (4, "2026-12-05 21:07", T4, UP, "21:07  익절가 도달 — 손절 34분 뒤, 방향은 맞음"),
                 (5, LO4.__class__ and "2026-12-05 " + LO4T, LO4, UP, f"{LO4T}  {usd(LO4)}까지 하락 · OB 위(44,600) 손절이었으면 2R 익절")],
         flip={2: True, 3: False},
         foot="바이낸스 BTCUSDT 1분봉 · 구역·추세선은 형 그림에서 읽은 값(근사) · 그려보기 연습"),
    dict(fn="m5_card.png", data=BT, fmt=man, start="2026-12-06 07:25", end="2026-12-06 10:05", tick=20, decision="2026-12-06 08:40", decision_label="롱 08:40",
         title="#M5  BTC 롱 · 가파른 하락선 돌파", sub="형 가설 B(전환) · 빗썸 BTC/KRW 1분봉 · 1차 절반 + 2차 나머지",
         badge=("익절 +9.9R", "win"),
         chips=[("진입", won(E5), BLUE), ("손절", won(S5), DN), ("1차", won(T5a), UP), ("2차", won(T5b), UP)],
         plan=dict(**{"from": "2026-12-06 08:40", "to": "2026-12-06 09:05"}, entry=E5, stop=S5, tp=T5b, tp_label="2차"),
         levels=[dict(y=T5a, tag=f"1차 {man(T5a)}", col=UP, **{"from": "2026-12-06 08:40"})],
         zones=[dict(name="형 상자", lo=59050000, hi=59100000, col=BLUE, a=.18, **{"from": "2026-12-06 08:45", "to": "2026-12-06 09:10"}, below=True, lx=27)],
         lines=[("2026-12-06 07:43", 60049000, "2026-12-06 08:10", 59508000, BLUE, "2026-12-06 08:50")],
         events=[(1, "2026-12-06 08:27", 58550000, PUR, "08:27  58,550,000 바닥 — 가파른 하락선 아래"),
                 (2, "2026-12-06 08:40", 58949000, BLUE, "08:40  하락선 위로 마감 → 롱 58,954,116 (손절 0.11%)"),
                 (3, "2026-12-06 09:02", T5a, UP, "09:02  1차 59,494,845 절반 익절 (+8.3R)"),
                 (4, "2026-12-06 09:03", T5b, UP, "09:03  2차 59,811,500 나머지 익절 (+13.2R)"),
                 (5, "2026-12-06 09:28", 59982000, UP, "09:28  59,982,000 고점 → 10시 59.5M대로 되돌림")],
         flip={1: True, 2: True},
         foot="빗썸 BTC/KRW 1분봉 · 평균 10.8R − 수수료 약 0.9R = +9.9R · 하락선은 07:43·08:10 고점 연결 · 그려보기 연습"),
]

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for S in CARDS: card(S, out)
    print("done")
