# -*- coding: utf-8 -*-
"""DART에서 한국 상장사 재무·주식수 받아오기 (퀀트 책 재현용, 2023~2026 백테스트).

- 키는 환경변수 DART_API_KEY (깃허브 시크릿)에서만 읽음. 출력·파일에 키를 남기지 않음.
- 결과: research/kr_quant/dart/
    companies.csv : 종목코드, 회사명, 시장(Y=코스피, K=코스닥), 업종코드
    fin.csv       : 사업보고서 기준 연간 재무 (당기순이익, 자산총계, 매출액, 영업이익, 공시일)
    shares.csv    : 사업보고서 기준 보통주 발행주식수, 자기주식수, 공시일
- 이미 받은 파일이 있으면 이어서 받음 (하루 호출 한도 2만 회 대비). 12/17: 주식수 이어받기 실행.
"""
import os, io, sys, time, json, zipfile, csv, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

KEY = os.environ.get("DART_API_KEY", "")
if not KEY:
    sys.exit("DART_API_KEY 없음")
BASE = "https://opendart.fss.or.kr/api/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dart")
os.makedirs(OUT, exist_ok=True)
YEARS = list(range(2015, 2026))  # 12/17: 2015년부터로 확장
MAX_CALLS = int(os.environ.get("MAX_CALLS", "16000"))  # 하루 한도 2만 회 안쪽에서 끊고 다음 날 이어받기
CALLS = 0


def get(path, **params):
    global CALLS
    params["crtfc_key"] = KEY
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            CALLS += 1
            with urllib.request.urlopen(url, timeout=60) as r:
                raw = r.read()
            time.sleep(0.07)
            return raw
        except Exception as e:  # 네트워크 오류는 잠깐 쉬고 재시도 (키가 섞인 URL은 출력 안 함)
            print("  재시도", path, type(e).__name__, flush=True)
            time.sleep(3 * (attempt + 1))
    return None


def getj(path, **params):
    raw = get(path, **params)
    if raw is None:
        return {}
    d = json.loads(raw)
    if d.get("status") == "020":
        sys.exit("DART 호출 한도 초과 — 내일 이어서")
    return d


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except Exception:
        return None


def read_csv(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(name, rows, fields):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


# 1) 회사 목록 (종목코드 있는 회사)
z = zipfile.ZipFile(io.BytesIO(get("corpCode.xml")))
root = ET.fromstring(z.read(z.namelist()[0]))
corps = []
for c in root.iter("list"):
    sc = (c.findtext("stock_code") or "").strip()
    if sc:
        corps.append({"corp_code": c.findtext("corp_code").strip(), "corp_name": c.findtext("corp_name").strip(), "stock_code": sc})
print("종목코드 있는 회사:", len(corps), flush=True)

# 2) 시장 구분·업종 (company.json) — 이어받기
comp = {r["corp_code"]: r for r in read_csv("companies.csv")}
for i, c in enumerate(corps):
    if c["corp_code"] in comp:
        continue
    d = getj("company.json", corp_code=c["corp_code"])
    comp[c["corp_code"]] = {**c, "corp_cls": d.get("corp_cls", ""), "induty_code": d.get("induty_code", ""), "est_dt": d.get("est_dt", "")}
    if i % 200 == 0:
        print("  회사정보", i, "/", len(corps), flush=True)
        write_csv("companies.csv", list(comp.values()), ["corp_code", "corp_name", "stock_code", "corp_cls", "induty_code", "est_dt"])
write_csv("companies.csv", list(comp.values()), ["corp_code", "corp_name", "stock_code", "corp_cls", "induty_code", "est_dt"])
listed = [r for r in comp.values() if r.get("corp_cls") in ("Y", "K")]
print("코스피+코스닥:", len(listed), flush=True)

# 3) 연간 재무 (다중회사 주요계정, 100개씩)
want = {"당기순이익": "net_income", "자산총계": "total_assets", "매출액": "revenue", "영업이익": "op_income", "자본총계": "equity", "부채총계": "liabilities"}
fin = {(r["corp_code"], r["year"], r["fs_div"]): r for r in read_csv("fin.csv")}
done_years = {r["year"] for r in fin.values() if r.get("net_income") not in (None, "")}  # 12/17: 순이익 계정명이 '당기순이익(손실)'이라 빠졌던 것 다시 받기
codes = [r["corp_code"] for r in listed]
for y in YEARS:
    if str(y) in done_years:
        continue
    if CALLS >= MAX_CALLS:
        break
    for k in range(0, len(codes), 100):
        d = getj("fnlttMultiAcnt.json", corp_code=",".join(codes[k:k + 100]), bsns_year=y, reprt_code="11011")
        for it in d.get("list", []) or []:
            key = (it["corp_code"], str(y), it.get("fs_div", ""))
            row = fin.setdefault(key, {"corp_code": it["corp_code"], "stock_code": it.get("stock_code", ""), "year": str(y), "fs_div": it.get("fs_div", ""), "rcept_date": it.get("rcept_no", "")[:8]})
            nm = it.get("account_nm", "").replace(" ", "").strip()
            col = want.get(nm) or ("net_income" if nm.startswith("당기순이익") else None)
            if col and row.get(col) in (None, ""):
                row[col] = num(it.get("thstrm_amount"))
    print("  재무", y, "완료 · 누적 행", len(fin), flush=True)
    write_csv("fin.csv", list(fin.values()), ["corp_code", "stock_code", "year", "fs_div", "rcept_date"] + list(want.values()))

# 4) 보통주 발행주식수 (회사·연도별)
sh = {(r["corp_code"], r["year"]): r for r in read_csv("shares.csv")}
has_fin = {(r["corp_code"], r["year"]) for r in fin.values()}
todo = [(c, str(y)) for c in codes for y in YEARS if (c, str(y)) in has_fin and (c, str(y)) not in sh]
print("주식수 받을 건수:", len(todo), flush=True)
for i, (c, y) in enumerate(todo):
    if CALLS >= MAX_CALLS:
        print("오늘 호출 한도에서 멈춤 · 남은 건수", len(todo) - i, flush=True)
        break
    d = getj("stockTotqySttus.json", corp_code=c, bsns_year=y, reprt_code="11011")
    row = {"corp_code": c, "year": y, "common": "", "treasury": "", "rcept_date": ""}
    for it in d.get("list", []) or []:
        if it.get("se", "").strip().startswith("보통"):
            row.update(common=num(it.get("istc_totqy")), treasury=num(it.get("tesstk_co")), rcept_date=it.get("rcept_no", "")[:8])
    sh[(c, y)] = row
    if i % 500 == 0:
        print("  주식수", i, "/", len(todo), "호출", CALLS, flush=True)
        write_csv("shares.csv", list(sh.values()), ["corp_code", "year", "common", "treasury", "rcept_date"])
write_csv("shares.csv", list(sh.values()), ["corp_code", "year", "common", "treasury", "rcept_date"])
print("끝 · 총 호출", CALLS, flush=True)
