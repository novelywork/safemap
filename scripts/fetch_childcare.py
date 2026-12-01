"""어린이집정보공개포털 OpenAPI(cpmsapi030, 어린이집별 기본정보 조회)에서 시설 좌표를 가져온다.

- 환경변수 CHILDCARE_API_KEY(운영키)가 없으면 아무것도 하지 않고 종료한다.
- 좌표가 아직 없는 시설이 있는 시·군·구만 조회한다 (data/arcodes.json 의 시군구코드 사용).
- 시설 이름과 시·군·구가 일치하는 곳만 연결한다. 같은 이름이 여럿이면 주소(비공개 data/addresses.json)로 가리고,
  그래도 하나로 정해지지 않으면 연결하지 않는다 (틀린 위치에 찍는 것보다 낫다).
- 결과는 data/geocode_cache.json 에 {시설id: {lat, lng}} 로만 저장한다.
  이름·주소·대표자명 등은 저장하거나 공개하지 않는다. 대표자명은 아예 읽지도 않는다.
- 개발키는 값이 01, 02… 처럼 가려져서 오므로 좌표가 숫자가 아니면 건너뛴다.
출처: 교육부·한국사회보장정보원 어린이집정보공개포털 (출처 표시 필요)
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("CHILDCARE_API_KEY", "").strip()
API = "http://api.childcare.go.kr/mediate/rest/cpmsapi030/cpmsapi030/request"


def norm(s):
    s = re.sub(r"\(.*?\)", "", s or "")
    s = re.sub(r"\s+", "", s)
    return s


def relaxed(s):
    s = norm(s)
    for suf in ("어린이집", "어린이"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return s


def road_tokens(addr):
    """주소에서 '○○로/길' 와 번호를 뽑아 비교용 토큰으로 쓴다."""
    return set(re.findall(r"[가-힣0-9]+(?:로|길|대로)\d*(?:번?길)?\s*\d*", addr or ""))


def fetch_region(arcode):
    url = API + "?" + urllib.parse.urlencode({"key": KEY, "arcode": arcode, "stcode": ""})
    req = urllib.request.Request(url, headers={"User-Agent": "safemap-data-bot"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    root = ET.fromstring(raw)
    rows = []
    for it in root.iter("item"):
        d = {c.tag.lower(): (c.text or "").strip() for c in it}
        rows.append({k: d.get(k, "") for k in ("sigunguname", "stcode", "crname", "craddr", "la", "lo", "crstatusname")})
    return rows, raw[:200]


def to_pos(r):
    try:
        la, lo = float(r["la"]), float(r["lo"])
    except ValueError:
        return None
    if not (33.0 <= la <= 39.0 and 124.0 <= lo <= 132.0):
        return None
    return round(la, 6), round(lo, 6)


def main():
    if not KEY:
        print("CHILDCARE_API_KEY 가 없어 어린이집 좌표 조회를 건너뜁니다.")
        return
    data = json.loads((ROOT / "docs/data/facilities.json").read_text(encoding="utf-8"))
    addrs_p = ROOT / "data/addresses.json"
    addrs = json.loads(addrs_p.read_text(encoding="utf-8")) if addrs_p.exists() else {}
    arcodes = json.loads((ROOT / "data/arcodes.json").read_text(encoding="utf-8"))
    cpath = ROOT / "data/geocode_cache.json"
    cache = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else {}
    mpath = ROOT / "data/geocode_miss.json"
    miss = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    month = time.strftime("%Y-%m")

    todo = [f for f in data["facilities"] if f["id"] not in cache and miss.get(f["id"]) != month]
    by_region = {}
    for f in todo:
        by_region.setdefault(f["region"], []).append(f)
    print("좌표가 필요한 시설:", len(todo), "/ 지역:", len(by_region))

    ok = 0
    for region, facs in sorted(by_region.items()):
        codes = arcodes.get(region)
        if not codes:
            print("시군구코드 없음(건너뜀):", region)
            continue
        rows = []
        for code in codes:
            try:
                got, head = fetch_region(code)
            except Exception as e:  # 네트워크·형식 오류
                print("조회 실패", region, code, str(e)[:80])
                continue
            if not got:
                print("결과 없음", region, code, head.decode("utf-8", "replace")[:120].replace("\n", " "))
            rows.extend(got)
            time.sleep(0.3)
        if not rows:  # 조회 자체가 안 된 지역은 실패로 기록하지 않고 다음 실행에서 다시 시도
            continue
        idx_exact, idx_rel = {}, {}
        for r in rows:
            idx_exact.setdefault(norm(r["crname"]), []).append(r)
            idx_rel.setdefault(relaxed(r["crname"]), []).append(r)
        for f in facs:
            nm = f["name"]
            cands = idx_exact.get(norm(nm)) or idx_rel.get(relaxed(nm)) or []
            live = [c for c in cands if c["crstatusname"] != "폐지"] or cands
            # 이름이 여럿이거나, 위반 당시의 이전 이름(前)이라 지금 이름과 다를 수 있으면 주소로 확인한다
            if len(live) > 1 or (live and f.get("former")):
                toks = road_tokens(addrs.get(f["id"], ""))
                live = [c for c in live if toks and toks & road_tokens(c["craddr"])]
            pos = to_pos(live[0]) if len(live) == 1 else None
            if pos:
                cache[f["id"]] = {"lat": pos[0], "lng": pos[1]}
                ok += 1
            else:
                miss[f["id"]] = month
    cpath.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    mpath.write_text(json.dumps(miss, ensure_ascii=False, indent=0), encoding="utf-8")
    print("좌표 연결:", ok, "/ 연결하지 못함:", len(todo) - ok)


if __name__ == "__main__":
    main()
