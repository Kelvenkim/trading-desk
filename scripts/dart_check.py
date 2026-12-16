# DART 키 작동 확인 (키 값은 출력하지 않음)
import os, json, urllib.request
key = os.environ.get("DART_API_KEY", "")
print("키 등록 여부:", "있음" if key else "없음", "/ 길이:", len(key))
if key:
    url = f"https://opendart.fss.or.kr/api/company.json?crtfc_key={key}&corp_code=00126380"
    d = json.load(urllib.request.urlopen(url, timeout=30))
    print("DART 응답 status:", d.get("status"), "/", d.get("message"), "/ 회사:", d.get("corp_name"))
