"""교육부 공표 게시판 목록을 수집해 data/raw_list.json 을 갱신한다.

- 수집 대상: 법 위반 어린이집(boardID=72792), 법 위반 보육교직원(boardID=72803)
- 목록 화면의 제목·등록일·게시글 번호만 가져온다. 첨부 PDF(교직원 성명 포함)는 열지 않는다.
- 표준 라이브러리만 사용한다.
- 수집 결과가 직전보다 눈에 띄게 줄면(사이트 구조 변경 등) 파일을 덮어쓰지 않고 실패한다.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from normalize import parse_title  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BOARDS = {"F": "72792", "S": "72803"}
LIST_URL = (
    "https://www.moe.go.kr/boardCnts/listRenew.do?type=default&page=%d"
    "&m=020302&renew=%s&s=moe&boardID=%s"
)
UA = "Mozilla/5.0 (compatible; AnjeonJidoBot/1.0; +contact-in-site-footer)"
MAX_PAGES = 60
DELAY = 1.5  # 서버 부담을 줄이기 위한 요청 간격(초)

ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
VIEW_RE = re.compile(r"goView\(\s*'(\d+)'\s*,\s*'(\d+)'")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
TAG_RE = re.compile(r"<[^>]+>")
ANCHOR_RE = re.compile(r"<a[^>]*goView[^>]*>(.*?)</a>", re.S)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read().decode("utf-8", "replace")


def parse_rows(html):
    rows = []
    for tr in ROW_RE.findall(html):
        m = VIEW_RE.search(tr)
        if not m:
            continue
        a = ANCHOR_RE.search(tr)
        title = re.sub(r"\s+", " ", TAG_RE.sub("", a.group(1) if a else "")).strip()
        d = DATE_RE.search(TAG_RE.sub(" ", tr))
        if not title or not d:
            continue
        rows.append((m.group(2), d.group(1), title))
    return rows


def fetch_board(kind):
    board = BOARDS[kind]
    seen, out = set(), []
    for page in range(1, MAX_PAGES + 1):
        rows = parse_rows(get(LIST_URL % (page, board, board)))
        new = [r for r in rows if r[0] not in seen]
        if not new:
            break
        for seq, d, title in new:
            seen.add(seq)
            name, region = parse_title(title)
            out.append([kind, seq, d, name, region])
        time.sleep(DELAY)
    return out


def main():
    dst = ROOT / "data/raw_list.json"
    old = json.loads(dst.read_text(encoding="utf-8")) if dst.exists() else []
    new = []
    for kind in BOARDS:
        got = fetch_board(kind)
        print(kind, "수집:", len(got))
        new += got
    if not new:
        sys.exit("수집 결과가 비었습니다. 사이트 구조가 바뀌었는지 확인하세요.")
    if old and len(new) < len(old) * 0.7:
        sys.exit("수집 건수가 직전(%d건)보다 크게 줄었습니다(%d건). 덮어쓰지 않습니다." % (len(old), len(new)))
    # 시설 → 교직원, 최신순으로 저장
    new.sort(key=lambda r: (r[2], r[1]), reverse=True)  # 최신순
    new.sort(key=lambda r: r[0] != "F")  # 시설(F) 먼저 (정렬은 안정적)
    dst.write_text("[" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in new) + "]\n", encoding="utf-8")
    print("저장:", len(new), "건")


if __name__ == "__main__":
    main()
