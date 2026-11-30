"""시설 주소 -> 좌표 (카카오 로컬 API). data/geocode_cache.json 에 시설 id 별로 저장한다.

- 환경변수 KAKAO_REST_API_KEY 가 없으면 아무것도 하지 않고 종료한다(사이트는 지역 집계 원으로 표시).
- 이미 좌표가 있는 시설은 다시 조회하지 않는다.
- 주소 검색이 실패하면 '시·군·구 + 어린이집 이름' 키워드 검색으로 한 번 더 시도한다.
  키워드 검색 결과가 해당 시·군·구 안에 있을 때만 사용한다.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from normalize import geocode_query  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("KAKAO_REST_API_KEY", "").strip()
API = "https://dapi.kakao.com/v2/local/search/"


def call(kind, query):
    url = API + kind + ".json?" + urllib.parse.urlencode({"query": query, "size": 3})
    req = urllib.request.Request(url, headers={"Authorization": "KakaoAK " + KEY})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8")).get("documents", [])


def main():
    if not KEY:
        print("KAKAO_REST_API_KEY 가 없어 좌표 변환을 건너뜁니다.")
        return
    data = json.loads((ROOT / "docs/data/facilities.json").read_text(encoding="utf-8"))
    addrs = json.loads((ROOT / "data/addresses.json").read_text(encoding="utf-8"))
    for f in data["facilities"]:
        f["addr"] = addrs.get(f["id"], "")
    cpath = ROOT / "data/geocode_cache.json"
    cache = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else {}
    todo = [f for f in data["facilities"] if f["id"] not in cache and f.get("addr")]
    print("좌표 변환 대상:", len(todo))
    ok = fail = 0
    for f in todo:
        pos = None
        try:
            docs = call("address", geocode_query(f["addr"]))
            if docs:
                pos = (float(docs[0]["y"]), float(docs[0]["x"]))
            else:
                docs = call("keyword", "%s %s %s" % (f["sido"], f["sigungu"], f["name"]))
                for d in docs:
                    if f["sigungu"][:2] in (d.get("address_name", "") + d.get("road_address_name", "")):
                        pos = (float(d["y"]), float(d["x"]))
                        break
        except Exception as e:
            print("실패", f["id"], str(e)[:60])
        if pos:
            cache[f["id"]] = {"lat": round(pos[0], 6), "lng": round(pos[1], 6)}
            ok += 1
        else:
            fail += 1
        time.sleep(0.15)
    cpath.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8")
    print("성공:", ok, "실패:", fail)


if __name__ == "__main__":
    main()
