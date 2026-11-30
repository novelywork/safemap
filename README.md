# 우리동네 어린이집 안전지도

교육부가 공표한 **법 위반 어린이집·보육교직원** 목록을 지도와 목록으로 보여주는 정적 웹사이트입니다. 서버 없이 GitHub Pages 같은 무료 정적 호스팅에서 동작합니다.

## 현재 상태 (2026-12-01)

| 기능 | 상태 |
|---|---|
| 공표 178건(시설 56 + 교직원 122) 수집 → 어린이집 157곳으로 묶어 표시 | 완료 |
| **처분(자격취소·자격정지 기간·시설 폐쇄·운영정지 등)과 위반 유형(아동학대·보조금 부정수급 등) 표시** | 완료 (아래 정확도 참고) |
| 시·군·구별 건수 지도(원 크기·색), 클릭 시 해당 지역 목록 | 완료 |
| 검색, 종류(시설/교직원)·시·도·기간 필터 | 완료 |
| 내 주변 보기(반경 10~50km, 시·군·구 중심 기준 거리) | 완료 |
| 항목별 교육부 원문 링크, 출처·비공식 서비스 고지 | 완료 |
| 쿠팡 파트너스 추천 영역 + 배너 영역 (정보 열람을 막지 않음) | 완료 (링크는 직접 입력) |
| 매일 자동 갱신(GitHub Actions) | 작성됨, **실제 서버에서 첫 실행 확인 필요** |
| 어린이집별 정확한 위치 마커 | 준비됨 — 카카오 REST API 키를 넣으면 자동으로 켜짐 |

## 개인정보 처리 방식

- 공표 문서(PDF)에는 교직원·대표자 **성명**이 들어 있습니다. 수집 스크립트는 문서 글자를 읽어 **정해진 키워드로 분류한 결과만** 저장합니다(처분 표현, 위반 유형, 직위, 대상 인원 *수*, 시설 주소).
- 성명은 저장도 게시도 하지 않습니다. 공개 데이터(`docs/data/facilities.json`)에는 허용된 단어 목록 밖의 값이 들어가지 못하도록 `build_data.py`가 걸러냅니다.
- 시설 주소는 좌표 변환에만 쓰고(`data/addresses.json`) 화면에는 표시하지 않습니다.

## 알아둘 한계

1. **처분·위반 유형은 PDF 글자를 자동으로 읽어 분류한 값**이라 누락·오류가 있을 수 있습니다. 예: 자격정지 기간이 비어 있는 건, 위반 유형이 비어 있는 건(교직원 문서 일부). 화면에는 "교육부 원문으로 확인하세요" 안내와 원문 링크가 함께 나옵니다. 중요한 오류는 `data/details.json`에서 직접 고칠 수 있습니다(다음 자동 갱신은 이미 있는 건을 다시 읽지 않습니다).
2. **지도는 지금 시·군·구 단위 원입니다.** 개별 마커는 카카오 REST API 키를 넣으면 켜집니다(아래). 주소의 약 8%(13곳)는 오래된 문서 형식 때문에 읽지 못해 마커가 생기지 않습니다.
3. `scripts/fetch_list.py`, `scripts/fetch_details.py`는 교육부 화면 구조를 실제로 확인해 작성했지만, 개발 환경에서는 교육부 서버에 직접 접속할 수 없어 **Python 버전의 실서버 첫 실행은 확인하지 못했습니다.** (같은 로직을 브라우저에서 돌려 178건 전체를 읽은 결과가 `data/details.json`입니다.) GitHub Actions에서 "Run workflow"로 한 번 돌려 로그를 확인하세요. 수집 건수가 크게 줄면 파일을 덮어쓰지 않고 실패하도록 해 두었습니다.
4. 지도 타일은 OpenStreetMap 기본 서버를 씁니다. 방문자가 많아지면 사용 정책상 별도 타일 제공자(브이월드, 카카오맵 등)로 바꿔야 합니다.

## 폴더 구성

```
docs/                 배포되는 사이트 (GitHub Pages 소스 폴더)
  index.html style.css app.js
  config.js           ← 사이트 이름·쿠팡 링크·배너 설정
  data/facilities.json  자동 생성 (공개 데이터)
  vendor/leaflet.css
data/
  raw_list.json       수집한 원본 목록(제목·등록일·번호만)
  details.json        처분·위반 유형·직위·인원 수·주소 (성명 없음)
  addresses.json      좌표 변환용 시설 주소 (비공개용, 화면에 안 나옴)
  geocode_cache.json  좌표 변환 결과 (키를 넣으면 생성)
  centroids.json      시·군·구 중심 좌표(근사값)
scripts/
  fetch_list.py       교육부 목록 수집
  fetch_details.py    새 공표 문서에서 처분·위반 유형·주소 추출
  geocode.py          주소 → 좌표 (카카오, 키가 있을 때만)
  build_data.py       위 데이터를 합쳐 docs/data/facilities.json 생성
  normalize.py        지역·이름·주소 정규화
.github/workflows/update.yml   매일 자동 갱신
```

## 배포 (GitHub Pages, 무료)

1. GitHub에서 새 저장소를 만들고 이 폴더 전체를 올립니다.
2. 저장소 **Settings → Pages → Build and deployment**: Source = `Deploy from a branch`, Branch = `main`, Folder = `/docs`.
3. **Actions** 탭에서 "데이터 갱신" 워크플로를 한 번 수동 실행해 정상 동작을 확인합니다.
4. 도메인을 쓰려면 Pages 설정의 Custom domain에 연결합니다.

로컬에서 확인하려면:

```
python3 scripts/build_data.py
cd docs && python3 -m http.server 8000   # http://localhost:8000
```

## 개별 마커 켜기 (선택)

1. [카카오 개발자](https://developers.kakao.com)에서 앱을 만들고 **REST API 키**를 받습니다.
2. 저장소 **Settings → Secrets and variables → Actions**에 `KAKAO_REST_API_KEY`로 등록합니다.
3. "데이터 갱신"을 수동 실행하면 `data/geocode_cache.json`이 생기고, 좌표가 있는 어린이집은 지도에 개별 점으로 표시됩니다(없는 곳은 지역 원 유지).

## 공개 전에 꼭 할 일

- [ ] **공공누리 유형 확인**: 교육부 게시물의 이용 조건을 담당 부서에 문의하세요. 쿠팡 파트너스·배너로 수익을 내는 사이트라서 *상업적 이용 금지(2·4유형)* 이면 문제가 됩니다. 마크가 없으면 교육부 공공저작물 담당자(교육부 저작권정책 페이지에 안내)와 협의하세요.
- [ ] **쿠팡 파트너스 현행 운영정책** 확인 후 `docs/config.js`의 `coupang.items` / `banner`에 본인 링크 입력. 위반 정보 바로 옆에는 광고를 두지 않고(지금은 목록 아래·이용 안내 위), 대가성 문구를 유지하세요. 정보 열람을 쿠팡 방문 조건으로 거는 방식은 쓰지 않았습니다.
- [ ] 개인정보·명예훼손 관련 법률 검토(가능하면 전문가). 현재는 교직원 성명을 수집·게시하지 않습니다.
- [ ] 정정·삭제 요청 창구는 현재 두지 않았습니다. 잘못된 정보 신고가 들어올 수 있는 만큼, 나중에 연락 방법(양식 링크 등)을 추가하는 것을 권합니다.
- [ ] 공표 기간이 끝난 건이 원본에서 내려가면 다음 자동 갱신에서 함께 사라지는지 확인
- [ ] 사업자 등록·세금 등 수익 활동에 따른 의무 확인

## 설정 방법 (docs/config.js)

```js
coupang: { items: [ { title: "어린이집 가방", note: "입소 준비물", url: "https://link.coupang.com/a/xxxx" } ] },
banner: { iframeSrc: "https://ads-partners.coupang.com/widgets.html?...", height: 140 }
// 또는 이미지 배너: banner: { imageUrl: "https://.../banner.png", linkUrl: "https://link.coupang.com/a/xxxx" }
```
`items`가 비어 있으면 추천 영역이, `banner`가 비어 있으면 배너 영역이 화면에 나타나지 않습니다.
