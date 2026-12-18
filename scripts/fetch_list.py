"""교육부 공표 게시판 목록을 수집해 data/raw_list.json 을 갱신한다.

- 수집 대상: 법 위반 어린이집(boardID=72792), 법 위반 보육교직원(boardID=72803)
- 목록 화면의 제목·등록일·게시글 번호만 가져온다.
- 첨부 PDF(교직원 성명 포함)는 열지 않는다.
- 표준 라이브러리만 사용한다.
- 일시적인 서버 오류 발생 시 자동 재시도한다.
- 수집 결과가 직전보다 크게 줄면 기존 파일을 유지한다.
"""
import json
import re
import sys
import time
import urllib.request
import urllib.error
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
DELAY = 1.5

# 요청 및 재시도 설정
TIMEOUT = 120
MAX_RETRIES = 3
RETRY_DELAY = 10

# 기존 데이터 대비 최소 유지 비율
MIN_RATIO = 0.7

ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
VIEW_RE = re.compile(r"goView\(\s*'(\d+)'\s*,\s*'(\d+)'")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
TAG_RE = re.compile(r"<[^>]+>")
ANCHOR_RE = re.compile(r"<a[^>]*goView[^>]*>(.*?)</a>", re.S)


def get(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA}
    )

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(
                req, timeout=TIMEOUT
            ) as r:
                return r.read().decode("utf-8", "replace")

        except urllib.error.HTTPError as e:
            # 일시적인 서버 오류만 재시도
            if e.code not in (408, 429, 500, 502, 503, 504):
                raise

            print(
                f"[HTTP 오류] {e.code} "
                f"({attempt}/{MAX_RETRIES})",
                flush=True
            )

            if attempt == MAX_RETRIES:
                raise

        except (urllib.error.URLError, TimeoutError) as e:
            print(
                f"[연결 오류] {e} "
                f"({attempt}/{MAX_RETRIES})",
                flush=True
            )

            if attempt == MAX_RETRIES:
                raise

        wait = RETRY_DELAY * attempt

        print(f"[재시도] {wait}초 후 다시 요청", flush=True)
        time.sleep(wait)


def parse_rows(html):
    rows = []

    for tr in ROW_RE.findall(html):
        m = VIEW_RE.search(tr)

        if not m:
            continue

        a = ANCHOR_RE.search(tr)

        title = re.sub(
            r"\s+",
            " ",
            TAG_RE.sub("", a.group(1) if a else "")
        ).strip()

        d = DATE_RE.search(TAG_RE.sub(" ", tr))

        if not title or not d:
            continue

        rows.append((m.group(2), d.group(1), title))

    return rows


def fetch_board(kind):
    board = BOARDS[kind]
    seen, out = set(), []

    for page in range(1, MAX_PAGES + 1):

        print(
            f"[수집 중] 게시판={kind}, 페이지={page}",
            flush=True
        )

        url = LIST_URL % (page, board, board)
        rows = parse_rows(get(url))

        new = [r for r in rows if r[0] not in seen]

        if not new:
            break

        for seq, d, title in new:
            if seq in seen:
                continue

            seen.add(seq)
            name, region = parse_title(title)

            out.append([kind, seq, d, name, region])

        time.sleep(DELAY)

    return out


def main():
    dst = ROOT / "data/raw_list.json"

    old = (
        json.loads(dst.read_text(encoding="utf-8"))
        if dst.exists()
        else []
    )

    new = []

    for kind in BOARDS:
        got = fetch_board(kind)

        old_count = sum(1 for r in old if r[0] == kind)
        new_count = len(got)

        print(
            f"[수집 완료] {kind}: "
            f"기존 {old_count}건 → 신규 {new_count}건",
            flush=True
        )

        # 게시판별 데이터 감소 검증
        if old_count and new_count < old_count * MIN_RATIO:
            sys.exit(
                f"[수집 중단] 게시판 {kind}의 데이터가 "
                f"{old_count}건에서 {new_count}건으로 "
                "크게 감소했습니다. 기존 파일을 유지합니다."
            )

        new += got

    # 전체 데이터 검증
    if not new:
        sys.exit(
            "수집 결과가 비었습니다. "
            "기존 파일을 유지합니다."
        )

    if old and len(new) < len(old) * MIN_RATIO:
        sys.exit(
            f"수집 건수가 직전({len(old)}건)보다 "
            f"크게 줄었습니다({len(new)}건). "
            "덮어쓰지 않습니다."
        )

    # 시설 → 교직원, 최신순으로 정렬
    new.sort(key=lambda r: (r[2], r[1]), reverse=True)
    new.sort(key=lambda r: r[0] != "F")

    # 임시 파일에 먼저 저장한 후 교체
    dst.parent.mkdir(parents=True, exist_ok=True)

    tmp = dst.with_suffix(".json.tmp")

    tmp.write_text(
        "[" + ",\n".join(
            json.dumps(r, ensure_ascii=False)
            for r in new
        ) + "]\n",
        encoding="utf-8"
    )

    tmp.replace(dst)

    print(f"[저장 완료] 총 {len(new)}건", flush=True)


if __name__ == "__main__":
    main()
