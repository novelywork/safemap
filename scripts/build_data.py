"""data/raw_list.json -> docs/data/facilities.json

- 같은 어린이집(이름+시도+시군구)의 시설 공표/교직원 공표를 하나로 묶는다.
- 교직원 개인정보(성명 등)는 수집·저장하지 않는다. 날짜와 원문 링크만 보관한다.
- data/geocode_cache.json 이 있으면 (시설 id -> {lat,lng}) 개별 마커용 좌표를 합친다.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from normalize import clean_name, pretty_addr, split_region, valid_addr_start  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BOARD = {"F": "72792", "S": "72803"}
TYPE_LABEL = {"F": "어린이집(시설) 위반 공표", "S": "보육교직원 위반 공표"}


def view_url(t, seq):
    return (
        "https://www.moe.go.kr/boardCnts/viewRenew.do?boardID=%s&boardSeq=%s"
        "&lev=0&statusYN=W&s=moe&m=020302&opType=N" % (BOARD[t], seq)
    )


import re

DISP_OK = re.compile(
    r"^(자격취소|자격정지( \d+년)?( \d+개월)?|시설 폐쇄|운영정지( \d+년)?( \d+개월)?|"
    r"보조금 환수|보조금 교부결정 취소|과태료|시정명령)$"
)
VIOL_OK = {"아동학대", "아동학대 관련 범죄", "보조금 부정수급", "운영비 목적 외 사용", "횡령"}
ROLE_OK = {"원장", "보육교사", "보조교사", "연장보육전담", "취사부", "간호", "치료사", "운전"}
ADDR_OK = re.compile(r"^[가-힣]{2,}[가-힣0-9\- ]{4,60}$")


def clean_details(d):
    """details.json 값 중 허용된 표현만 통과시킨다(자유 텍스트·개인 이름 유입 방지)."""
    out = {
        "disp": [x for x in d.get("disp", []) if DISP_OK.match(x)],
        "viol": [x for x in d.get("viol", []) if x in VIOL_OK],
        "roles": [x for x in d.get("roles", []) if x in ROLE_OK],
    }
    p = d.get("people")
    if isinstance(p, int) and 1 <= p <= 20:
        out["people"] = p
    raw = d.get("addr", "")
    if valid_addr_start(raw):
        a = pretty_addr(raw)
        if ADDR_OK.match(a):
            out["addr"] = a
    # '운영정지'와 '운영정지 6개월'이 함께 있으면 기간이 있는 쪽만 남긴다
    for base in ("자격정지", "운영정지"):
        if any(x.startswith(base + " ") for x in out["disp"]):
            out["disp"] = [x for x in out["disp"] if x != base]
    return out


def canonical_region(sido, sigungu):
    """표기가 섞인 지역을 하나의 키로 통일."""
    sigungu = sigungu.split()[0] if sigungu.startswith("포항시") else sigungu
    if sido == "전남광주":
        # 2026년부터 쓰인 '전남광주' 표기: 광주 북구만 광주, 나머지는 전남 시·군
        sido = "광주" if sigungu == "북구" else "전남"
    return sido, sigungu


def main():
    raw = json.loads((ROOT / "data/raw_list.json").read_text(encoding="utf-8"))
    centroids = json.loads((ROOT / "data/centroids.json").read_text(encoding="utf-8"))
    cache_path = ROOT / "data/geocode_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    dpath = ROOT / "data/details.json"
    details = json.loads(dpath.read_text(encoding="utf-8")) if dpath.exists() else {}

    facilities = {}
    missing = set()
    for t, seq, d, name, region in raw:
        name, former = clean_name(name)
        sido, sigungu = split_region(region.split(",")[-1].strip())
        sido, sigungu = canonical_region(sido, sigungu)
        key = "%s %s" % (sido, sigungu)
        if key not in centroids:
            missing.add(key)  # 지도 원은 못 그리지만 목록에는 그대로 보여준다
        fid = hashlib.sha1(("%s|%s" % (name, key)).encode("utf-8")).hexdigest()[:8]
        f = facilities.setdefault(
            fid,
            {"id": fid, "name": name, "former": former, "sido": sido,
             "sigungu": sigungu, "region": key, "entries": []},
        )
        f["former"] = f["former"] and former
        entry = {"type": t, "date": d, "url": view_url(t, seq)}
        det = clean_details(details.get(seq, {}))
        if det.get("disp"):
            entry["disp"] = det["disp"]
        if det.get("viol"):
            entry["viol"] = det["viol"]
        if t == "S":
            if det.get("roles"):
                entry["roles"] = det["roles"]
            if det.get("people"):
                entry["people"] = det["people"]
        f["entries"].append(entry)
        if det.get("addr") and (t == "F" or not f.get("addr")):
            f["addr"] = det["addr"]
        if fid in cache:
            f["lat"], f["lng"] = cache[fid]["lat"], cache[fid]["lng"]

    for f in facilities.values():
        f["entries"].sort(key=lambda e: e["date"], reverse=True)
        f["latest"] = f["entries"][0]["date"]
        f["types"] = sorted({e["type"] for e in f["entries"]})
    items = sorted(facilities.values(), key=lambda f: f["latest"], reverse=True)

    used = sorted({f["region"] for f in items if f["region"] in centroids})
    regions = [{"key": k, "lat": centroids[k][0], "lng": centroids[k][1]} for k in used]

    out = {
        "generated": date.today().isoformat(),
        "source": "교육부 위반사실의 공표(영유아보육법 제49조의3)",
        "sourceUrl": "https://www.moe.go.kr/boardCnts/listRenew.do?boardID=72792&renew=72792&m=020302&s=moe",
        "typeLabel": TYPE_LABEL,
        "counts": {
            "entries": sum(len(f["entries"]) for f in items),
            "facilities": len(items),
            "facilityViolations": sum(1 for f in items for e in f["entries"] if e["type"] == "F"),
            "staffViolations": sum(1 for f in items for e in f["entries"] if e["type"] == "S"),
        },
        "regions": regions,
        "facilities": items,
    }
    # 주소는 좌표 변환에만 쓰고 공개 데이터에는 넣지 않는다(PDF에서 자동 추출한 값이라 오류 가능성이 있음).
    addrs = {f["id"]: f.pop("addr") for f in items if f.get("addr")}
    (ROOT / "data/addresses.json").write_text(
        json.dumps(addrs, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8")
    dst = ROOT / "docs/data/facilities.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("facilities:", len(items), "entries:", out["counts"]["entries"], "regions:", len(regions))
    if missing:
        # 새 지역이 생겨도 갱신 전체가 멈추지 않게 경고만 남긴다 (해당 시설은 목록에는 나오고 지도 원은 생기지 않음)
        print("::warning::좌표가 없는 지역(data/centroids.json 에 추가 필요): %s" % sorted(missing))


if __name__ == "__main__":
    main()
