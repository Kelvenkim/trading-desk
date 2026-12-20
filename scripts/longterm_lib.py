"""
장기 투자 리서치 공통 틀 — 모든 산업(장기 테마 16개)이 같은 7단계로 만들어져요.
1 매크로 → 2 산업 내러티브 → 3 공급망 병목 → 4 상장 공급사 → 5 회사 검증 8항목 → 6 시나리오 → 7 분류
각 문장: (내용, 구분, 출처) — 구분: 사실 / 추정 / 모름. 규칙 원문: 프로젝트 문서 '장기-리서치-규칙.md'
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data/us/longterm"
F, E, U = "사실", "추정", "모름"

# 사이트 장기 테마 16개 ↔ 리서치 키 (같은 key 사용)
THEMES = ["industrial", "consumer", "software", "cyber", "defense", "bio", "banks", "crypto", "robot", "energy",
          "ai_infra", "nuclear", "ai_chip", "clean_ev", "materials", "quantum"]

# ---- 1단계 공통 매크로 (모든 산업이 같이 쓰는 사실, 산업별로 good/bad를 더 붙여요) ----
MS = {
    "pce": "https://247wallst.com/investing/2026/11/27/the-feds-preferred-inflation-gauge-just-hit-a-level-not-seen-since-2023-and-its-bad-news-for-wall-street/",
    "wsr1119": "https://thewallstreetrepublic.substack.com/p/anthropic-closes-at-9717-s-and-p",
    "jobs1204": "https://unusualwhales.com/news/november-jobs-report-payrolls-fall-below-forecast-2026-12-04",
    "mort1203": "https://www.mpamag.com/us/mortgage-industry/market-updates/mortgage-rates-hold-at-721-as-fed-decision-looms-next-week/599836",
    "fed1209": "https://stockanalysis.com/news/fed-raises-rates-december-2026/",
    "cpi1210": "https://stockanalysis.com/news/cpi-inflation-november-2026/",
    "ust1210": "https://www.briefs.co/news/bond-yields-barely-moved-after-fed-hike-as-traders-watch-inf/",
    "mkt1210": "https://kiplinger.com/investing/stocks/dow-drops-1-586-points-as-rate-hike-ai-questions-abound-stock-market-today",
    "mkt1218": "https://ceoeconomy.com/article/nyse-market-close-2026-12-18",
    "fed1218": "https://closinglook.substack.com/p/friday-december-18-2026",
    "nscale": "https://stockanalysis.com/news/nscale-pauses-anthropic-data-center-west-virginia/",
}
# 12/20 갱신: 12/18 마감(S&P 반등·VIX 17·10년물 4.98%)·1월 인상 확률 반영
MACRO_BASE = {
    "rates": [
        ("12/9 연준 0.25%p 인상 → 기준금리 4.00~4.25%(만장일치 12:0, 9월 이후 두 번째 인상). 점도표 2027년 말 중간값 4.6% — 내년에 두 번 더 인상을 시사(18명 중 17명이 더 높게 봄). 다음 회의 2027-01-27", F, MS["fed1209"]),
        ("11월 CPI(12/10): 전년비 3.7%, 전월비 −0.1%(휘발유 −8.6%). 근원 CPI 전년비 2.9%(9월 2.6%), 전월비 +0.2% — 헤드라인은 유가 덕에 꺾였지만 근원은 다시 올라감. 10월 근원 PCE 3.3%(11/25)", F, MS["cpi1210"]),
        ("11월 고용 −6천 명, 실업률 4.0% — 고용은 식는데 물가 때문에 인상하는 조합(경기 둔화 + 긴축)", F, MS["jobs1204"]),
        ("10년 국채 4.98%·2년 4.81%·30년 5.37%(12/18) — 10년물이 다시 5% 문턱, 장단기 차이 0.17%p로 평평. 30년 모기지 7.21%(12/3)", F, MS["mkt1218"]),
        ("선물 시장이 보는 2027-01-27 추가 인상 확률 약 84%(12/18). 12/18 일본은행도 1.5%로 인상 — 긴축이 미국만의 일이 아님", F, MS["fed1218"]),
    ],
    "liquidity": [
        ("12/18 S&P500 7,301(주간 +3.3%, 3일 연속 +1% 이상)·VIX 17.4 — 12/15 저점(6,893) 뒤 빠른 반등. 고점(10/6 7,819) 대비로는 아직 −6.6%. 금리 조건은 그대로라 반등이 곧 환경 개선은 아님(해석은 추정)", F, MS["mkt1218"]),
        ("12/10 S&P500 −2.9%(7,047)·다우 −3.1%: 인상 속도 + AI 설비 투자 의문(엔스케일이 자금 조달 지연으로 웨스트버지니아 데이터센터 공사 중단 — 이 센터의 고객은 앤트로픽. 작성자 Claude는 앤트로픽이 만든 AI라 이해관계 있음, 사실만 기록)", F, MS["mkt1210"]),
        ("대형 공모가 자금을 흡수: 앤트로픽 약 $813억(11/19, 위와 같은 이해관계), 스페이스X 상장 등", F, MS["wsr1119"]),
        ("금리 인상기 — 이익이 먼 성장주일수록 더 크게 할인되는 국면", E, ""),
    ],
}


def co(t, name, exch, layer, products, customers, growth, pos, sub, grade, grade_why, capa, fin, dil, mgmt, geo, val,
       best, base, worst, cls, good_if, break_if, ev, src):
    """4~7단계 회사 한 곳. ev = {g: 최고 배수, l: 최악 배수, pg: 잘 풀릴 확률 %} (추정)"""
    return {"t": t, "name": name, "exch": exch, "layer": layer, "products": products, "customers": customers, "growth": growth,
            "v": {"pos": pos, "sub": sub, "grade": grade, "grade_why": grade_why, "capa": capa, "fin": fin, "dil": dil, "mgmt": mgmt, "geo": geo, "val": val},
            "sc": {"best": best, "base": base, "worst": worst}, "cls": cls, "good_if": good_if, "break_if": break_if, "ev": ev, "src": src}


def macro(verdict, why, good, bad, extra_liq=(), geo=()):
    return {"verdict": verdict, "verdict_why": why, "good": list(good), "bad": list(bad) + MACRO_BASE["rates"],
            "liquidity": MACRO_BASE["liquidity"] + list(extra_liq), "geo": list(geo)}


def save(R, S):
    """R 저장 + index.json 갱신. S = 출처 dict"""
    srcs = set(v for v in S.values() if v) | set(v for v in MS.values())
    R["sources"] = sorted(srcs)
    D.mkdir(parents=True, exist_ok=True)
    p = D / f"{R['key']}.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    for c in R["companies"]:  # 숫자(m)는 longterm_metrics가 채움 — 다시 만들 때 기존 숫자 유지
        oc = next((x for x in old.get("companies", []) if x["t"] == c["t"]), None)
        if oc and oc.get("m"):
            c["m"] = oc["m"]
    if old.get("metrics_at"):
        R["metrics_at"] = old["metrics_at"]
    p.write_text(json.dumps(R, ensure_ascii=False, indent=1))
    idx = D / "index.json"
    I = json.loads(idx.read_text()) if idx.exists() else {"industries": []}
    I["industries"] = [x for x in I["industries"] if x["key"] != R["key"]] + [
        {"key": R["key"], "name": R["name"], "asof": R["asof"], "verdict": R["macro"]["verdict"], "n": len(R["companies"])}]
    I["industries"].sort(key=lambda x: THEMES.index(x["key"]) if x["key"] in THEMES else 99)
    idx.write_text(json.dumps(I, ensure_ascii=False, indent=1))
    print("장기 리서치 저장:", R["key"], len(R["companies"]), "개 회사")
