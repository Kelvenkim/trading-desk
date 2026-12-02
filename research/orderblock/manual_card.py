"""형 매매 노트 카드 차트 v3 (12/2 형: '캡처 말고 새로 만들어서 · 예쁘고 보기 편하게')
한 장에 매매 하나: 위 = 제목·결과 배지·숫자 칩 / 가운데 = 빗썸 원화 1시간봉 + 구역 + 주문선 + 번호 표시 / 아래 = 번호별 흐름 설명
휴대폰에서 보기 좋게 세로가 긴 비율, 글씨 크게, 차트 안 글씨는 최소(설명은 아래 목록으로)
python research/orderblock/manual_card.py <그림 폴더> [파일 이름 ...]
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


def card(S, out):
    d = klines("1h", S["start"], S["end"], "bithumb")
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
        tags += [(tp, f"익절 {man(tp)}", UP), (e, f"진입 {man(e)}", BLUE), (st, f"손절 {man(st)}", DN)]
        ys += [e, st, tp]
    for L in S.get("levels", []):
        x0 = pos(L["from"]) - .4 if L.get("from") else -.5
        ax.hlines(L["y"], x0, R, colors=L["col"], lw=1.3, ls=(0, (2, 2.5)), zorder=4)
        tags.append((L["y"], L["tag"], L["col"])); ys.append(L["y"])
    wd = .64
    for m in range(n):
        col = UP if c[m] >= o[m] else DN
        ax.plot([m, m], [l[m], h[m]], color=col, lw=1.3, zorder=6, solid_capstyle="round")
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
        tags.append((c[-1], f"마지막 {man(c[-1])}", INK))
    yy = spread([t[0] for t in tags], (hi_y - lo_y + 2 * pad) * .062)
    for (y0, txt, col), y1 in zip(tags, yy):
        ax.annotate(txt, xy=(1.0, y0), xycoords=("axes fraction", "data"), xytext=(1.02, y1), textcoords=("axes fraction", "data"),
                    ha="left", va="center", fontsize=10.5, fontweight="bold", color="white", annotation_clip=False,
                    bbox=dict(boxstyle="round,pad=.28", fc=col, ec="none"), arrowprops=dict(arrowstyle="-", color=col, lw=1))
    ticks = [i for i in range(n) if d.index[i].hour % S.get("tick", 6) == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([d.index[i].strftime("%-m/%-d\n%H시") if d.index[i].hour == 0 or i == ticks[0] else d.index[i].strftime("%H시") for i in ticks],
                       fontsize=10, color=MUTE)
    ax.yaxis.tick_left(); ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: man(v)))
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


E1, S1, T1 = 79700751, 79539182, 80654526
E2, S2, T2 = 79704095, 79489343, 82042911
NOW3 = float(klines("1h", "2026-12-02 00:00", "2026-12-31 00:00", "bithumb").close.iloc[-1])
CARDS = [
    dict(fn="m1_card.png", start="2026-11-29 13:00", end="2026-11-30 10:00", tick=6, decision="2026-11-29 20:00", decision_label="주문 20:30",
         title="#M1  BTC 롱 · 유동성 쓸고 FVG 메우러", sub="11/29 20:30 지정가 · 1시간봉 OB + 위의 안 메워진 FVG를 목표로",
         badge=("미체결 · 목표 먼저", "miss"),
         chips=[("진입", won(E1), BLUE), ("손절", won(S1), DN), ("익절", won(T1), UP), ("손익비", "5.9 : 1", INK)],
         plan=dict(**{"from": "2026-11-29 20:00", "to": "2026-11-29 22:00"}, entry=E1, stop=S1, tp=T1),
         zones=[dict(name="FVG 목표", lo=80160000, hi=80642000, col=GOLD, a=.18, **{"from": "2026-11-29 17:00", "to": "2026-11-29 22:00"}),
                dict(name="OB ①", lo=79532000, hi=79699000, col=UP, a=.25, **{"from": "2026-11-29 19:00", "to": "2026-11-29 22:00"}, below=True, lx=1.2)],
         levels=[dict(y=79250000, tag=f"저점 {man(79250000)}", col=PUR, **{"from": "2026-11-29 19:00"})],
         events=[(1, "2026-11-29 19:00", 79250000, PUR, "19시  꼬리로 79,250,000까지 — 아래 손절 물량을 쓸음"),
                 (2, "2026-11-29 20:00", 80489000, UP, "20시  장대양봉(①의 4.6배)으로 방향 전환 → 20:30 지정가 주문"),
                 (3, "2026-11-29 21:00", 79788000, BLUE, "21시  되돌림이 79,788,000에서 멈춤 — 진입가까지 0.11% 모자람"),
                 (4, "2026-11-29 22:00", 81528000, UP, "22시  장대양봉이 목표(FVG 꼭대기)를 먼저 통과 → 주문 취소 자리"),
                 (5, "2026-11-30 08:00", 79776000, BLUE, "다음날 08시  79,776,000까지 와서 또 반등 — 또 안 닿음")],
         flip={1: True, 3: True, 5: True},
         foot="빗썸 BTC/KRW 1시간봉 · 형은 같은 자리를 바이낸스 선물(58,637 USDT)로 주문 · 결과 0R"),
    dict(fn="m2_card.png", start="2026-11-29 16:00", end="2026-12-01 13:00", tick=6, decision="2026-11-30 17:00", decision_label="가설 17:39",
         title="#M2  BTC 롱 · 안 닿은 OB 재도전", sub="#M1에서 못 잡은 11/29 19시 OB까지 내려오면 반등 → 같은 고점 82M 위가 목표",
         badge=("손절 −1R", "loss"),
         chips=[("진입", won(E2), BLUE), ("손절", won(S2), DN), ("익절", won(T2), UP), ("손익비", "10.9 : 1", INK)],
         plan=dict(**{"from": "2026-11-30 17:00", "to": "2026-12-01 00:00"}, entry=E2, stop=S2, tp=T2),
         zones=[dict(name="11/29 OB ①", lo=79532000, hi=79699000, col=UP, a=.22, **{"from": "2026-11-29 19:00", "to": "2026-12-01 00:00"}, below=True)],
         levels=[dict(y=79250000, tag=f"저점 {man(79250000)}", col=PUR, **{"from": "2026-11-29 19:00"}),
                 dict(y=82000000, tag=f"고점 {man(82000000)}", col=PUR, **{"from": "2026-11-30 11:00"})],
         events=[(1, "2026-11-30 21:00", 79720000, BLUE, "21:05  79,720,000까지 — 진입가 0.02% 위에서 한 번 되튐"),
                 (2, "2026-11-30 23:00", E2, BLUE, "23:15  다시 내려와 진입가 체결"),
                 (3, "2026-12-01 00:00", S2, DN, "00:25  손절 (체결 70분 뒤) — 손절 바로 위 저점 79,500,000이 쓸림"),
                 (4, "2026-12-01 05:00", 78444000, DN, "05:25  78,444,000 바닥 — 11/29 큰 저점까지 쓸고 나서야 돌아섬"),
                 (5, "2026-12-01 11:00", 81341000, UP, "11:35  81,341,000까지 반등 — 방향은 맞았지만 손절 뒤")],
         flip={1: True, 2: True},
         foot="빗썸 BTC/KRW 1시간봉 · 빗썸 가격 기준 결과(형의 바이비트 데모 체결과는 다를 수 있음)"),
    dict(fn="m3_card.png", start="2026-12-01 03:00", end="2026-12-02 23:00", tick=6, now=True,
         title="#M3  BTC 롱 가설 · 저점 쓸고 생긴 OB·FVG", sub="#M2 회고 그대로: 큰 저점(78.44M)을 쓸고 되찾은 뒤 생긴 OB·FVG로 되돌림이 오면 반등",
         badge=("진행 중", "live"),
         chips=[("FVG", "8,020~8,085만", GOLD), ("OB ①", "8,000~8,020만", UP), ("② / ①", "7.0배", INK), ("지금", won(NOW3), INK)],
         zones=[dict(name="FVG", lo=80200000, hi=80853000, col=GOLD, a=.16, **{"from": "2026-12-01 10:00"}),
                dict(name="OB ①", lo=80003000, hi=80200000, col=UP, a=.28, **{"from": "2026-12-01 10:00"}, below=True)],
         levels=[dict(y=78444000, tag=f"저점 {man(78444000)}", col=PUR, **{"from": "2026-12-01 05:00"}),
                 dict(y=82499000, tag=f"고점 {man(82499000)}", col=PUR, **{"from": "2026-12-01 20:00"})],
         events=[(1, "2026-12-01 05:00", 78444000, PUR, "12/1 05:25  78,444,000 — 11/29 큰 저점 아래 손절 물량을 쓸음 (#M2 손절)"),
                 (2, "2026-12-01 11:00", 81341000, UP, "11시  장대양봉(①의 7배)이 08시 고점을 깸(CHoCH) → OB·FVG 생김"),
                 (3, "2026-12-01 20:00", 82499000, UP, "20시  되돌림 없이 82,499,000까지 먼저 올라감"),
                 (4, "2026-12-02 11:00", 80110000, BLUE, "12/2 11~12시  80,110,000 — FVG 다 메우고 OB ① 안까지 들어옴"),
                 (5, "2026-12-02 13:00", 80978000, UP, "13시  80,978,000까지 반등 — ① 몸통 아래끝(80,003,000)은 지킴")],
         flip={1: True, 4: True},
         foot="빗썸 BTC/KRW 1시간봉 · 형이 그린 상자를 캔들 값으로 다시 잡음(FVG = 10시 고가~12시 저가, OB = ① 몸통 아래끝~고가) · 주문 여부 미확인"),
]

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for S in CARDS:
        if len(sys.argv) < 3 or S["fn"] in sys.argv[2:]: card(S, out)
    print("done")
