"""지역 문자열·시설명 정규화 (수집 스크립트와 데이터 빌드가 함께 사용)."""
import re

SIDO_ALIASES = {
    "서울": "서울", "서울시": "서울", "서울특별시": "서울",
    "부산": "부산", "부산시": "부산", "부산광역시": "부산",
    "대구": "대구", "대구시": "대구", "대구광역시": "대구",
    "인천": "인천", "인천시": "인천", "인천광역시": "인천",
    "광주": "광주", "광주광역시": "광주",
    "대전": "대전", "대전시": "대전", "대전광역시": "대전",
    "울산": "울산", "울산시": "울산", "울산광역시": "울산",
    "세종": "세종", "세종시": "세종", "세종특별자치시": "세종",
    "경기": "경기", "경기도": "경기",
    "강원": "강원", "강원도": "강원", "강원특별자치도": "강원",
    "충북": "충북", "충청북도": "충북",
    "충남": "충남", "충청남도": "충남",
    "전북": "전북", "전라북도": "전북", "전북특별자치도": "전북",
    "전남": "전남", "전라남도": "전남",
    "전남광주": "전남광주",
    "경북": "경북", "경상북도": "경북",
    "경남": "경남", "경상남도": "경남",
    "제주": "제주", "제주도": "제주", "제주특별자치도": "제주",
}

# 시·도 표기가 빠진 경우 시·군 이름으로 보충
CITY_TO_SIDO = {"포항시": "경북"}


def split_region(text):
    """'경기도 화성시' -> ('경기', '화성시'). '세종특별자치시' -> ('세종', '세종시')."""
    text = (text or "").strip()
    if text in SIDO_ALIASES and SIDO_ALIASES[text] == "세종":
        return "세종", "세종시"
    parts = text.split()
    if len(parts) >= 2 and parts[0] in SIDO_ALIASES:
        return SIDO_ALIASES[parts[0]], " ".join(parts[1:])
    if len(parts) >= 1 and parts[0] in CITY_TO_SIDO:
        return CITY_TO_SIDO[parts[0]], " ".join(parts)
    return "", text


def clean_name(name):
    """시설명 앞의 '前'(이전 명칭) 표기를 분리. -> (이름, 이전명칭여부)"""
    name = (name or "").strip()
    former = False
    m = re.match(r"^前\)?\s*", name)
    if m:
        former = True
        name = name[m.end():]
    name = re.sub(r"^구립\s+", "구립", name)
    name = re.sub(r"\s+어린이집$", "어린이집", name)
    return name.strip(), former


def parse_title(title):
    """게시글 제목 -> (어린이집명, 지역 문자열). 제목 형식:
    '[법 위반 보육교직원 공표] 어린이집명(시·도 시·군·구)' (끝에 숫자가 붙는 경우 있음)"""
    t = re.sub(r"^\[[^\]]*\]\s*", "", title.strip())
    m = re.match(r"^(.+?)\(([^()]+)\)\s*\d*\s*$", t)
    if not m:
        return t, ""
    name, region = m.group(1).strip(), m.group(2).strip()
    # '前꿈누리, 충남 아산시' 같은 경우 지역만 추출
    if "," in region:
        region = region.split(",")[-1].strip()
    return name, region


SIDO_RE = r"^([가-힣]+?(?:특별자치시|특별자치도|통합특별시|특별시|광역시|도))(?=[가-힣])"


SHORT_METRO = "서울|부산|대구|인천|광주|대전|울산|세종"
SHORT_ALL = SHORT_METRO + "|경기|경북|경남|전남|전북|충남|충북|제주|강원"
ADDR_START = re.compile(
    r"^(서울특별시|서울시|부산광역시|부산시|대구광역시|인천광역시|광주광역시|대전광역시|울산광역시|"
    r"세종특별자치시|경기도|강원특별자치도|강원도|충청북도|충청남도|전북특별자치도|전라북도|전라남도|"
    r"경상북도|경상남도|제주특별자치도|전남광주통합특별시|(?:%s|경기|경북|경남|전남|전북|충남|충북|제주|강원)[가-힣]{1,4}[시군구]|포항시)" % SHORT_METRO
)


def valid_addr_start(a):
    return bool(ADDR_START.match((a or "").strip()))


def pretty_addr(a):
    """PDF에서 뽑은 띄어쓰기 없는 주소를 읽기 좋게 정리."""
    a = (a or "").strip().replace("전남광주통합특별시", "전남광주 ")
    a = re.sub(r"^경기경기도", "경기도", a)
    if a.startswith("전남광주 "):
        head, rest = "전남광주 ", a[len("전남광주 "):]
    else:
        m = re.match(SIDO_RE, a)
        if m:
            head, rest = m.group(1) + " ", a[m.end():]
        else:
            m = re.match(r"^(%s)시?(?=[가-힣]{1,4}[시군구])" % SHORT_METRO, a) or re.match(
                r"^(경기|경북|경남|전남|전북|충남|충북|제주|강원)(?=[가-힣]{1,4}[시군구])", a)
            head, rest = (m.group(1) + " ", a[m.end():]) if m else ("", a)
    parts = []
    for _ in range(2):  # 시·군, 구
        m = re.match(r"([가-힣]{1,5}?[시군구])(?=[가-힣0-9])", rest)
        if not m:
            break
        parts.append(m.group(1))
        rest = rest[m.end():]
        if parts[-1].endswith("구"):
            break
    rest = rest.split(",")[0]
    rest = re.sub(r"^([가-힣]{1,4}[읍면])(?=[가-힣])", r"\1 ", rest)
    rest = re.sub(r"([로길])(?=\d+(?:[^\d길]|$))", r"\1 ", rest)
    return (head + " ".join(parts) + " " + rest).strip()


def geocode_query(a):
    """카카오 주소 검색용: 새 행정명칭 '전남광주'를 기존 명칭으로 되돌림."""
    a = pretty_addr(a)
    if a.startswith("전남광주 북구"):
        return "광주광역시 " + a[len("전남광주 "):]
    if a.startswith("전남광주 "):
        return "전라남도 " + a[len("전남광주 "):]
    return a
