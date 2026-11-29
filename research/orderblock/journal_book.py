"""오더블록 계좌 매매일지 × '차트를 읽는 눈' 책 기준 점검 (11/29 형 요청)
매매마다: 차트(OB·FVG·BOS/CHoCH·진입/청산) + 책 기준 체크 → 집계
python research/orderblock/journal_book.py <1시간봉 parquet 폴더> <그림 저장 폴더>
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/structure"))
import bos_test as B                                    # structure(): 스윙·BOS·CHoCH·디스플레이스먼트 (미래 정보 없음)

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = "Noto Sans CJK KR"
UP, DN, INK, MUTE, GOLD, PUR, BLUE = "#16a34a", "#dc2626", "#1f2937", "#6b7280", "#d97706", "#7c3aed", "#2563eb"
KST = "Asia/Seoul"
J = json.loads((ROOT / "data/us/ob_paper.json").read_text())["journal"]
D = {s: pd.read_parquet(DATA / f"{s}.parquet") for s in {j["sym"] for j in J}}
S = {s: B.structure(d[["open", "high", "low", "close"]]) for s, d in D.items()}


def idx(d, ts):
    return int(d.index.get_indexer([pd.Timestamp(ts)], method="nearest")[0])


rows = []
for j in J:
    sym = j["sym"]; d = D[sym]; st = S[sym]
    o, h, l, c, ev = st["o"], st["h"], st["l"], st["c"], st["ev"]
    s = 1 if j["side"] == "롱" else -1
    i = idx(d, j["ob"]["t"])                            # 임펄스 캔들(오더블록 끝 봉), i-1 = 책의 OB(마지막 반대색 캔들)
    k = int(j["feat"].get("k", 2))
    ie = idx(d, j["in_at"]); ix = idx(d, j["out_at"]) if j.get("out_at") else len(c) - 1
    body = np.abs(c - o); avgb = pd.Series(body).shift(1).rolling(20).mean().values
    big = bool(body[i] >= 1.5 * avgb[i] and body[i] >= 0.6 * (h[i] - l[i] + 1e-12))
    brk = [m for m in range(i, min(i + 3, len(c))) if np.sign(ev[m]) == s]
    disp9 = big and bool(brk)                           # 9장: 직후 디스플레이스먼트 = 큰 몸통 + 구조를 깸
    fvgs = []
    for m in (i, i + 1):                                # 8장: 임펄스 앞뒤 캔들 범위가 안 겹치는 빈 구간
        if m + 1 >= len(c): continue
        if s > 0 and h[m - 1] < l[m + 1]: fvgs.append((m - 1, h[m - 1], l[m + 1]))
        if s < 0 and l[m - 1] > h[m + 1]: fvgs.append((m - 1, h[m + 1], l[m - 1]))
    tr = pd.Series(np.sign(ev).astype(float)).replace(0, np.nan).ffill().fillna(0).values
    trend7 = bool(tr[ie - 1] == s)                      # 7장: 진입 직전 구조 추세(마지막 BOS/CHoCH 방향)가 매매 방향과 같나
    rows.append(dict(id=j["id"], sym=sym[:3], side=j["side"], s=s, in_at=j["in_at"], out_at=j.get("out_at"), R=j.get("R"), why_out=j.get("why_out"),
                     fill=j["fill"], stop=j["stop"], target=j.get("target"), exit=j.get("exit"), partial=j.get("partial") or [],
                     feedback=j.get("feedback") or [], why_in=j["why_in"],
                     disp9=disp9, big=big, brk=bool(brk), fvg8=bool(fvgs), trend7=trend7, htf=bool(j["feat"].get("htf")), mtf=bool(j.get("mtf")),
                     gap=bool(j["feat"].get("gap")), k=k, i=i, ie=ie, ix=ix, fvgs=fvgs))

    # ── 그림 ──
    a, b = max(0, i - 28), min(len(c) - 1, max(ix + 6, ie + 10))
    if b - a > 95: b = a + 95
    fig, ax = plt.subplots(figsize=(12, 5.6), dpi=130)
    for m in range(a, b + 1):
        col = UP if c[m] >= o[m] else DN
        ax.plot([m, m], [l[m], h[m]], color=col, lw=1.1, zorder=2)
        ax.add_patch(Rectangle((m - .33, min(o[m], c[m])), .66, max(abs(c[m] - o[m]), 1e-9), color=col, zorder=3,
                               ec=INK if m == i - 1 else col, lw=1.8 if m == i - 1 else 0))
    lo, hi = sorted([j["stop"], j["fill"]])
    ax.add_patch(Rectangle((i - 1 - .45, min(l[i - 1], j["stop"]) if s > 0 else l[i - 1]), (b - i + 1.9),
                           (h[i - 1] - min(l[i - 1], j["stop"])) if s > 0 else (max(h[i - 1], j["stop"]) - l[i - 1]), color=PUR, alpha=.13, zorder=0))
    ax.text(i - 1, (max(h[i - 1], j["stop"]) if s < 0 else min(l[i - 1], j["stop"])), " OB", color=PUR, fontsize=11, fontweight="bold",
            va="bottom" if s < 0 else "top")
    for (m0, flo, fhi) in fvgs:
        ax.add_patch(Rectangle((m0 - .4, flo), b - m0 + .4, fhi - flo, color=GOLD, alpha=.22, zorder=0))
        ax.text(b + .5, (flo + fhi) / 2, "FVG", color=GOLD, fontsize=10.5, fontweight="bold", va="center")
    for m in range(a, b + 1):                          # 구조 이벤트
        if ev[m] != 0 and not np.isnan(st["lvl"][m]):
            up = ev[m] > 0; col = UP if up else DN
            ax.hlines(st["lvl"][m], max(a, m - 6), m, colors=col, lw=1.1, ls="-" if abs(ev[m]) == 1 else "--")
            ax.text(m - 3, st["lvl"][m], "BOS" if abs(ev[m]) == 1 else "CHoCH", color=col, fontsize=8.5, fontweight="bold",
                    ha="center", va="bottom" if up else "top")
    ax.hlines(j["stop"], ie, b, colors=DN, lw=1.2); ax.text(b + .5, j["stop"], "손절", color=DN, fontsize=9.5, va="center")
    if j.get("target"):
        ax.hlines(j["target"], ie, b, colors=UP, lw=1, ls="-."); ax.text(b + .5, j["target"], "목표", color=UP, fontsize=9.5, va="center")
    ax.plot(ie, j["fill"], marker="^" if s > 0 else "v", ms=13, color=BLUE, zorder=6, mec="white")
    ax.annotate("진입", (ie, j["fill"]), xytext=(0, -22 if s > 0 else 14), textcoords="offset points", ha="center", fontsize=10, color=BLUE, fontweight="bold")
    for p in j.get("partial") or []:
        pi = idx(d, p["at"]); ax.plot(pi, p["px"], marker="o", ms=8, color=GOLD, zorder=6, mec="white")
    if j.get("exit"):
        r = j["R"]; ax.plot(ix, j["exit"], marker="X", ms=12, color=UP if r > 0 else DN, zorder=6, mec="white")
        ax.annotate(f"청산 {r:+.2f}R", (ix, j["exit"]), xytext=(8, 8), textcoords="offset points", fontsize=10, color=UP if r > 0 else DN, fontweight="bold")
    tk = pd.Timestamp(j["in_at"]).tz_convert(KST)
    res = f"{j['R']:+.2f}R" if j.get("R") is not None else "보유 중"
    ax.set_title(f"#{j['id']} {sym[:3]} {j['side']} · {tk:%m/%d %H}시 진입 · {res}", loc="left", fontsize=14, fontweight="bold",
                 color=INK if j.get("R") is None else (UP if j["R"] > 0 else DN))
    chk = lambda x: "○" if x else "×"
    ax.text(.995, .98, f"책 점검  9장 직후 디스플레이스먼트 {chk(disp9)} · 8장 FVG {chk(bool(fvgs))} · 7장 추세 방향 {chk(trend7)} · 큰 추세 {chk(rows[-1]['htf'])} · 4h 겹침 {chk(rows[-1]['mtf'])}",
            transform=ax.transAxes, ha="right", va="top", fontsize=9.5, color=INK, bbox=dict(boxstyle="round,pad=.35", fc="#f3f4f6", ec="none"))
    ticks = list(range(a, b + 1, 12))
    ax.set_xticks(ticks); ax.set_xticklabels([d.index[t].tz_convert(KST).strftime("%m/%d %H시") for t in ticks], fontsize=8.5, color=MUTE)
    ax.yaxis.tick_right(); ax.tick_params(axis="y", labelsize=8.5, colors=MUTE)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.set_xlim(a - 1, b + 4)
    fig.tight_layout(); fig.savefig(OUT / f"ob_{j['id']:02d}.png", facecolor="white"); plt.close(fig)

R = pd.DataFrame(rows)
R.drop(columns=["fvgs", "partial", "feedback", "why_in"]).to_csv(OUT / "ob_journal_book.csv", index=False)
C = R[R.R.notna()]
print("끝난 거래", len(C), "합계", round(C.R.sum(), 2), "평균", round(C.R.mean(), 3), "승률", f"{(C.R > 0).mean():.0%}")
out = []
for col, nm in [("disp9", "9장 직후 디스플레이스먼트"), ("big", "  └ 큰 몸통만"), ("brk", "  └ 구조 깸만"), ("fvg8", "8장 FVG"), ("trend7", "7장 추세 방향 일치"),
                ("htf", "큰 추세 같은 방향"), ("mtf", "4h OB 겹침"), ("gap", "갭(몸통 2배)")]:
    for v in (True, False):
        g = C[C[col] == v]
        out.append(dict(조건=nm, 충족="○" if v else "×", 거래=len(g), 합계R=round(g.R.sum(), 2), 평균R=round(g.R.mean(), 2) if len(g) else None,
                        승률=f"{(g.R > 0).mean():.0%}" if len(g) else "-"))
T = pd.DataFrame(out); print(T.to_string(index=False))
T.to_csv(OUT / "ob_book_summary.csv", index=False)
for n in (1, 2, 3):
    m = C.disp9.astype(int) + C.fvg8.astype(int) + C.trend7.astype(int)
    g = C[m >= n]; print(f"책 조건 3개 중 {n}개 이상: {len(g)}번 평균 {g.R.mean():+.2f}R 합계 {g.R.sum():+.2f}")
R.to_json(OUT / "ob_rows.json", orient="records", force_ascii=False)
