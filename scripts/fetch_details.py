"""공표 문서(PDF 미리보기)에서 처분·위반 유형·주소만 뽑아 data/details.json 에 저장한다.

개인정보 보호 원칙
- 보육교직원 성명·대표자 성명 등 개인 이름은 어디에도 저장하지 않는다.
- 저장하는 것: 처분 표현(자격취소 등), 위반 유형 분류, 직위, 대상 인원 '수', 시설 주소.
- 자유 텍스트는 저장하지 않고, 정해진 키워드로 분류한 결과만 남긴다.

동작
- data/raw_list.json 중 details.json 에 아직 없는 게시글만 처리한다(이미 처리한 건은 다시 열지 않는다).
- 교육부 문서 뷰어가 제공하는 글자 위치 XML(.files/<파일>_<쪽>.xml)을 읽는다.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.moe.go.kr"
BOARD = {"F": "72792", "S": "72803"}
UA = "Mozilla/5.0 (compatible; AnjeonJidoBot/1.0)"
DELAY = 0.4
MAX_NEW = 400  # 한 번에 처리할 최대 건수


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def view_files(kind, seq):
    url = (BASE + "/boardCnts/viewRenew.do?boardID=%s&boardSeq=%s&lev=0&statusYN=W&s=moe&m=020302&opType=N"
           % (BOARD[kind], seq))
    html = get(url)
    seen = []
    for m in re.finditer(r"fncFilePreView\('([0-9a-f]{32})'\)", html):
        if m.group(1) not in seen:
            seen.append(m.group(1))
    return seen


def pages(file_seq):
    body = get(BASE + "/boardCnts/filePreView.do?seq=" + file_seq)
    fn = re.search(r'docFileNm\s*=\s*"([^"]+)"', body)
    ds = re.search(r'dateString\s*=\s*"([^"]+)"', body)
    if not fn or not ds:
        return []
    base = "%s/upload/synap/%s/%s" % (BASE, ds.group(1), fn.group(1))
    out = []
    for p in range(1, 7):
        try:
            xml = get("%s.files/%s_%d.xml" % (base, fn.group(1), p))
        except urllib.error.HTTPError:
            break
        root = ET.fromstring(xml.encode("utf-8"))
        out.append([{"l": float(t.get("l")), "t": float(t.get("t")), "c": t.text or ""}
                    for t in root.iter("text")])
    return out


def derive(pgs, kind):
    allc = [c for pg in pgs for c in pg]
    nz = sorted((c for c in allc if c["c"].strip()), key=lambda c: (c["t"], c["l"]))
    txt = "".join(c["c"] for c in nz)

    def seq_idx(w):
        for i in range(len(nz) - len(w) + 1):
            ok = True
            for j, ch in enumerate(w):
                if nz[i + j]["c"] != ch or (j > 0 and abs(nz[i + j]["t"] - nz[i]["t"]) > 8):
                    ok = False
                    break
            if ok:
                return i
        return -1

    # 행정처분 칸(가장 오른쪽 열)
    st = txt
    ih = seq_idx("행정처분")
    if ih >= 0:
        h = nz[ih]
        left = h["l"] - 28
        col = sorted((c for c in nz if c["t"] > h["t"] + 6 and c["l"] >= left),
                     key=lambda c: (c["t"], c["l"]))
        st = "".join(c["c"] for c in col)

    def dur(s):
        s = re.sub(r"(정지)(\d)", r"\1 \2", s)
        return re.sub(r"(\d+년)(\d+개월)", r"\1 \2", s)

    disp = []
    if "자격취소" in st:
        disp.append("자격취소")
    disp += [dur(m.group(0)) for m in re.finditer(r"자격정지(\d+년)?(\d+개월)?", st)]
    if re.search(r"시설폐쇄|폐쇄명령", st):
        disp.append("시설 폐쇄")
    disp += [dur(m.group(0)) for m in re.finditer(r"운영정지(\d+년)?(\d+개월)?", st)]
    if "보조금환수" in st:
        disp.append("보조금 환수")
    if "교부결정취소" in st:
        disp.append("보조금 교부결정 취소")
    if "과태료" in st:
        disp.append("과태료")
    if "시정명령" in st:
        disp.append("시정명령")

    viol = []
    if "아동학대" in txt:
        viol.append("아동학대 관련 범죄" if re.search(r"관련범죄|아동학대관련", txt) else "아동학대")
    if "보조금" in txt and re.search(r"부정한|거짓|부정수급", txt):
        viol.append("보조금 부정수급")
    if "목적외" in txt:
        viol.append("운영비 목적 외 사용")
    if "횡령" in txt:
        viol.append("횡령")
    if not any(v.startswith("아동학대") for v in viol) and re.search(r"학대행위|아동복지법제17조|학대", txt):
        viol.append("아동학대 관련 범죄" if "관련범죄" in txt else "아동학대")

    roles = [r for r in ["원장", "보육교사", "보조교사", "연장보육전담", "취사부", "간호", "치료사", "운전"] if r in txt]

    addr = ""
    ia = seq_idx("주소")
    if ia >= 0:
        h = nz[ia]
        c = (h["l"] + nz[ia + 1]["l"]) / 2
        col = sorted((x for x in nz if x["t"] > h["t"] + 8 and c - 55 <= x["l"] <= c + 45),
                     key=lambda x: (x["t"], x["l"]))
        addr = "".join(x["c"] for x in col)
        if len(addr) > 6:  # 대상자가 여러 명이면 같은 주소가 반복된다
            i = addr.find(addr[:5], 5)
            if i > 0:
                addr = addr[:i]
        addr = re.sub(r"\(.*$", "", addr)

    people = None
    isn = seq_idx("성명")
    if kind == "S" and isn >= 0:
        h = nz[isn]
        c = (h["l"] + nz[isn + 1]["l"]) / 2
        col = sorted((x for x in nz if x["t"] > h["t"] + 8 and c - 30 <= x["l"] <= c + 30), key=lambda x: x["t"])
        groups = []
        for x in col:  # 줄 단위로 묶어 줄 수만 센다(이름 내용은 읽지 않는다)
            if groups and x["t"] - groups[-1]["t"] < 9:
                groups[-1]["n"] += 1
            else:
                groups.append({"t": x["t"], "n": 1})
        people = sum(1 for g in groups if 2 <= g["n"] <= 5)

    return {"disp": list(dict.fromkeys(disp)), "viol": viol, "roles": roles, "addr": addr, "people": people}


def main():
    raw = json.loads((ROOT / "data/raw_list.json").read_text(encoding="utf-8"))
    path = ROOT / "data/details.json"
    details = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    todo = [(r[0], r[1]) for r in raw if r[1] not in details][:MAX_NEW]
    print("새로 처리할 건수:", len(todo))
    for kind, seq in todo:
        try:
            merged = None
            for fs in view_files(kind, seq)[:2]:
                pg = pages(fs)
                if not pg:
                    continue
                r = derive(pg, kind)
                if merged is None:
                    merged = r
                else:
                    for k in ("disp", "viol", "roles"):
                        merged[k] = list(dict.fromkeys(merged[k] + r[k]))
                    merged["addr"] = merged["addr"] or r["addr"]
                    merged["people"] = merged["people"] or r["people"]
            details[seq] = merged or {"err": "nofile"}
        except Exception as e:  # 한 건 실패가 전체를 막지 않게 한다
            print("실패", seq, str(e)[:80])
        time.sleep(DELAY)
    path.write_text(json.dumps(details, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8")
    print("저장:", len(details))


if __name__ == "__main__":
    sys.exit(main())
