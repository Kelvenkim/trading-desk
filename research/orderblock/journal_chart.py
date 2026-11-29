"""오더블록 매매일지 차트 v2 (11/29 형: '사진이 대충 · 글씨 겹침 · 손절/익절 선 잘 보이게')
매매마다: ① OB 캔들(반대색) ② 다음 캔들 번호 표시 · 손절/1차 익절 구간 색칠(트레이딩뷰 포지션 도구처럼)
· 오른쪽 가격표는 겹치지 않게 자동으로 띄움 · FVG는 캔들 값으로 자동 계산(1번·3번 캔들 사이 빈 곳)
python research/orderblock/journal_chart.py <1시간봉 parquet 폴더> <그림 폴더>
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "Noto Sans CJK KR", "axes.unicode_minus": False})
UP, DN, INK, MUTE, GRID = "#089981", "#f23645", "#131722", "#787b86", "#eef0f3"
BLUE, GOLD, PUR = "#2962ff", "#f59e0b", "#7e57c2"
KST = "Asia/Seoul"
J = json.loads((ROOT / "data/us/ob_paper.json").read_text())["journal"]
D = {s: pd.read_parquet(DATA / f"{s}.parquet") for s in {j["sym"] for j in J}}


def idx(d, ts):
    return int(d.index.get_indexer([pd.Timestamp(ts)], method="nearest")[0])


def fmt(x):
    return f"{x:,.0f}" if x >= 1000 else (f"{x:,.1f}" if x >= 100 else f"{x:,.2f}")


def spread(ys, gap):
    """가격표 y 위치를 최소 gap만큼 떨어뜨림 (겹침 방지)"""
    order = np.argsort(ys); out = np.array(ys, float)
    for a, b in zip(order[:-1], order[1:]):
        if out[b] - out[a] < gap:
            out[b] = out[a] + gap
    return out


for j in J:
    sym = j["sym"]; d = D[sym]
    o, h, l, c = (d[x].values for x in ("open", "high", "low", "close"))
    s = 1 if j["side"] == "롱" else -1
    i = idx(d, j["ob"]["t"])                 # ② 반응 캔들 (라이브 코드의 i)
    k = int(j["feat"].get("k", 2))           # 2 또는 3캔들 블록
    ie = idx(d, j["in_at"]); ix = idx(d, j["out_at"]) if j.get("out_at") else len(c) - 1
    fill, stop, tgt = j["fill"], j["stop"], j.get("target")
    risk = abs(fill - stop)
    a = max(0, i - 14); b = min(len(c) - 1, max(ix + 3, ie + 6)); b = min(b, a + 60)
    x = np.arange(a, b + 1)

    fig, ax = plt.subplots(figsize=(13, 7), dpi=150)
    fig.patch.set_facecolor("white"); ax.set_facecolor("white")
    ax.grid(True, color=GRID, lw=.8); ax.set_axisbelow(True)

    # 포지션 구간 (진입~청산): 손절 쪽 빨강, 1차 익절 쪽 초록
    xe = ix if j.get("out_at") else b
    ax.add_patch(Rectangle((ie - .5, min(fill, stop)), xe - ie + 1, risk, color=DN, alpha=.10, lw=0, zorder=0))
    if tgt:
        ax.add_patch(Rectangle((ie - .5, min(fill, tgt)), xe - ie + 1, abs(tgt - fill), color=UP, alpha=.10, lw=0, zorder=0))

    # OB 구간 (블록 캔들들 범위, 진입가~손절가)
    ob0 = i - k + 1
    ax.add_patch(Rectangle((ob0 - .45, min(fill, stop)), ie - ob0 + .45, risk, fc=PUR, alpha=.18, ec=PUR, lw=1.2, zorder=1))

    # FVG 자동 계산 (1번·3번 캔들 사이 빈 곳) — 반응 캔들 주변만
    for m in (i, i + 1):
        if m + 1 > b: continue
        if s > 0 and h[m - 1] < l[m + 1]:
            lo_, hi_ = h[m - 1], l[m + 1]
        elif s < 0 and l[m - 1] > h[m + 1]:
            lo_, hi_ = h[m + 1], l[m - 1]
        else:
            continue
        ax.add_patch(Rectangle((m - 1 - .45, lo_), min(b, m + 8) - m + 1.9, hi_ - lo_, color=GOLD, alpha=.22, lw=0, zorder=1))
        ax.text(min(b, m + 8) + .5, (lo_ + hi_) / 2, "FVG", color="#b45309", fontsize=9, fontweight="bold", va="center", ha="left", zorder=7)

    # 캔들
    w = .62
    for m in x:
        col = UP if c[m] >= o[m] else DN
        ax.plot([m, m], [l[m], h[m]], color=col, lw=1.3, zorder=3)
        ax.add_patch(Rectangle((m - w / 2, min(o[m], c[m])), w, max(abs(c[m] - o[m]), 1e-9 * c[m]), fc=col, ec=col, lw=0, zorder=4))

    # ① ② 번호 (OB 캔들 = i-1, 반응 캔들 = i)
    yr = h[a:b + 1].max() - l[a:b + 1].min()
    for m, lab in ((i - 1, "①"), (i, "②")):
        y = (max(h[m], stop) + yr * .05) if s < 0 else (min(l[m], stop) - yr * .05)
        ax.text(m, y, lab, ha="center", va="center", fontsize=15, fontweight="bold", color=PUR, zorder=8)

    # 수평선: 손절 · 진입 · 1차 익절
    ax.hlines(stop, ob0 - .45, xe + .5, colors=DN, lw=1.8, zorder=5)
    ax.hlines(fill, ie - .5, xe + .5, colors=BLUE, lw=1.4, ls=(0, (4, 3)), zorder=5)
    if tgt:
        ax.hlines(tgt, ie - .5, xe + .5, colors=UP, lw=1.8, ls=(0, (6, 3)), zorder=5)

    # 진입 · 절반 익절 · 청산 표시
    ax.scatter([ie], [fill], marker="^" if s > 0 else "v", s=170, color=BLUE, edgecolor="white", lw=1.2, zorder=9)
    for p in j.get("partial") or []:
        pi = idx(d, p["at"])
        ax.scatter([pi], [p["px"]], marker="o", s=110, color=GOLD, edgecolor="white", lw=1.2, zorder=9)
    if j.get("exit"):
        R = j["R"]
        ax.scatter([ix], [j["exit"]], marker="X", s=170, color=UP if R > 0 else DN, edgecolor="white", lw=1.2, zorder=9)

    # 오른쪽 가격표 (겹치지 않게)
    tags = [(stop, f"손절  {fmt(stop)}", DN), (fill, f"진입  {fmt(fill)}", BLUE)]
    if tgt:
        tags.append((tgt, f"1차 익절  {fmt(tgt)}  (+{abs(tgt - fill) / risk:.2f}R)", UP))
    if j.get("exit"):
        tags.append((j["exit"], f"청산  {fmt(j['exit'])}  ({j['R']:+.2f}R)", UP if j["R"] > 0 else DN))
    lo_y = min(l[a:b + 1].min(), stop, fill, tgt or fill); hi_y = max(h[a:b + 1].max(), stop, fill, tgt or fill)
    pad = (hi_y - lo_y) * .08
    ax.set_ylim(lo_y - pad, hi_y + pad)
    ax.set_xlim(a - 1, b + 1)
    ys = spread([t[0] for t in tags], (hi_y - lo_y + 2 * pad) * .055)
    for (y0, txt, col), y1 in zip(tags, ys):
        ax.annotate(txt, xy=(1.0, y0), xycoords=("axes fraction", "data"), xytext=(1.015, y1), textcoords=("axes fraction", "data"),
                    ha="left", va="center", fontsize=10.5, fontweight="bold", color="white", annotation_clip=False,
                    bbox=dict(boxstyle="round,pad=.35", fc=col, ec="none"),
                    arrowprops=dict(arrowstyle="-", color=col, lw=1.2, shrinkA=0, shrinkB=0))

    # 제목 · 설명 한 줄
    tk = pd.Timestamp(j["in_at"]).tz_convert(KST)
    res = f"{j['R']:+.2f}R" if j.get("R") is not None else "보유 중"
    colr = INK if j.get("R") is None else (UP if j["R"] > 0 else DN)
    fig.text(.065, .965, f"#{j['id']}  {sym[:3]} {j['side']}  ·  {tk:%m/%d %H시} 진입  ·  {res}", fontsize=17, fontweight="bold", color=colr, va="top")
    ratio = j["ob"]["ratio"]
    pair = "양봉 → ② 음봉" if s < 0 else "음봉 → ② 양봉"
    verdict = "② 가 ① 보다 큼 → 책의 OB 모양" if ratio >= 1 else "② 가 ① 보다 작음 → 책 기준 OB 아님"
    fig.text(.065, .915, f"OB = ① {pair}   ·   ② 몸통이 ①의 {ratio:g}배   ·   {verdict}", fontsize=11.5, color=MUTE, va="top")

    # 범례 (아래)
    lg = [("▲" if s > 0 else "▼", BLUE, "진입"), ("●", GOLD, "절반 익절"), ("×", INK, "청산"), ("■", PUR, "OB 구간"), ("■", GOLD, "FVG"),
          ("■", DN, "손실 구간"), ("■", UP, "익절 구간")]
    xx = .065
    for sym_, col, lab in lg:
        fig.text(xx, .025, sym_, color=col, fontsize=11, fontweight="bold", va="bottom")
        fig.text(xx + .014, .025, lab, color=MUTE, fontsize=10, va="bottom"); xx += .105

    ticks = list(range(a, b + 1, 6))
    ax.set_xticks(ticks); ax.set_xticklabels([d.index[t].tz_convert(KST).strftime("%m/%d %H시") for t in ticks], fontsize=9, color=MUTE)
    ax.yaxis.tick_left(); ax.tick_params(axis="y", labelsize=9, colors=MUTE, pad=2, length=0); ax.tick_params(axis="x", length=0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: fmt(v)))
    for sp in ax.spines.values(): sp.set_visible(False)
    fig.subplots_adjust(left=.065, right=.80, top=.875, bottom=.085)
    fig.savefig(OUT / f"ob2_{j['id']:02d}.png", facecolor="white"); plt.close(fig)
print("done", len(J))
