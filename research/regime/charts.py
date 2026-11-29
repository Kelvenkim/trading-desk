"""자산 곡선 · 낙폭 곡선 그림 (전체 기간, 세 전략)"""
from pathlib import Path
import pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Noto Sans CJK KR", "axes.unicode_minus": False})
O = Path(__file__).parent; C = pd.read_csv(O / "curves.csv", index_col=0, parse_dates=True)
S = [("A. Buy&Hold", "바이앤홀드", "#257de0"), ("B. 20일 채널", "20일 채널", "#f47230"), ("C. 하이브리드", "하이브리드", "#00b894")]
INK, MUTE, GRID = "#191919", "#666666", "#ececec"
def base(ax, title, sub):
    ax.set_title(title, loc="left", fontsize=15, fontweight="bold", color=INK, pad=26)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=10.5, color=MUTE)
    ax.grid(True, axis="y", color=GRID, lw=.8); ax.set_axisbelow(True)
    for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc"); ax.tick_params(colors=MUTE, labelsize=9.5, length=0)
fig, ax = plt.subplots(figsize=(12, 5.4), dpi=150)
for k, lab, col in S:
    c = C[f"전체|{k}"].dropna(); ax.plot(c.index, c / 1e4, color=col, lw=2, label=lab)
    ax.annotate(f"{lab} {c.iloc[-1]/1e4:,.0f}만원", (c.index[-1], c.iloc[-1] / 1e4), xytext=(6, 0), textcoords="offset points", va="center", fontsize=10, color=INK)
ax.set_yscale("log"); ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}만"))
ax.axhline(200, color="#999999", lw=1, ls=(0, (3, 3))); ax.axvline(pd.Timestamp("2017-01-01"), color="#999999", lw=1, ls=(0, (3, 3)))
ax.text(pd.Timestamp("2017-02-01"), ax.get_ylim()[1] * .8, "← In-Sample | Out-of-Sample →", fontsize=9.5, color=MUTE, ha="center")
base(ax, "자산 곡선 (2005-01 ~ 2026-11, 시작 200만원)", "한국 시총 상위 30 · 로그 눈금 · 수수료·세금·슬리피지 반영 · 점선 = 시작 금액")
ax.legend(loc="upper left", frameon=False, fontsize=10); ax.set_xlim(C.index[0], C.index[-1] + pd.Timedelta(days=700))
fig.tight_layout(); fig.savefig(O / "equity.png", facecolor="white"); plt.close(fig)
fig, ax = plt.subplots(figsize=(12, 4.6), dpi=150)
for k, lab, col in S:
    c = C[f"전체|{k}"].dropna(); dd = (c / c.cummax() - 1) * 100; ax.plot(dd.index, dd, color=col, lw=1.6, label=f"{lab} (최대 {dd.min():.0f}%)")
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
base(ax, "낙폭 곡선 (고점 대비 하락)", "0% = 그때까지 최고 자산"); ax.legend(loc="lower left", frameon=False, fontsize=10)
fig.tight_layout(); fig.savefig(O / "drawdown.png", facecolor="white"); plt.close(fig)
