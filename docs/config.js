// 사이트 설정 파일 — 배포 전에 아래 값을 본인 것으로 바꾸세요.
window.SITE_CONFIG = {
  siteName: "우리동네 어린이집 안전지도",

  // 쿠팡 파트너스 추천 영역 (목록 아래 별도 영역)
  // - items 가 비어 있으면 이 영역은 화면에 나타나지 않습니다.
  // - url 에는 쿠팡 파트너스에서 발급받은 본인 링크를 넣으세요.
  coupang: {
    title: "어린이집 입소 준비물 모아보기",
    items: [
      // { title: "어린이집 가방", note: "입소 준비물", url: "https://link.coupang.com/a/xxxxxx" },
    ],
    disclosure: "이 영역은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
  },

  // 한글 지도(국토교통부 브이월드). 인증키를 발급받아 넣으면 한글 배경지도로 바뀝니다. 비워 두면 OpenStreetMap.
  // vworldStyle: "Base"(일반) / "gray"(회색) / "white"(흰색) / "midnight"(어두운) 중 선택
  vworldKey: "7812377E-2023-4E57-A522-C27CD62CC1C6",
  vworldStyle: "Base",

  // 배너 광고 (목록 아래, 이용 안내 위). 비워 두면 표시되지 않습니다.
  // 쿠팡 파트너스 > 링크 생성 > 배너에서 받은 코드의 src="..." 주소와 width/height를 넣으세요.
  // device: "mobile"(휴대폰, 화면 폭 767px 이하) / "pc"(768px 이상). 쓰지 않으면 둘 다에 보입니다.
  // 가로가 화면보다 넓으면 자동으로 줄여서 보여줍니다.
  banner: {
    label: "광고",
    disclosure: "이 배너는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
    items: [
      { device: "mobile", iframeSrc: "https://ads-partners.coupang.com/widgets.html?id=1061129&template=carousel&trackingCode=AF9821862&subId=&width=360&height=120&tsource=", width: 360, height: 120 },
      { device: "pc", iframeSrc: "https://ads-partners.coupang.com/widgets.html?id=1062081&template=carousel&trackingCode=AF9821862&subId=&width=680&height=140&tsource=", width: 680, height: 140 },
    ],
    // 이미지 배너를 쓰려면 items에 { imageUrl: "https://.../banner.png", linkUrl: "https://link.coupang.com/a/xxxx", alt: "광고 배너" } 를 추가하세요.
  },

  // 목록 중간 광고: 카드 N개마다 '광고' 라벨과 함께 한 줄 표시(여러 개면 번갈아). every를 0으로 하면 끕니다.
  inlineBanner: {
    every: 12,
    label: "광고 · 쿠팡 파트너스 활동으로 수수료를 받습니다",
    items: [
      { device: "mobile", iframeSrc: "https://ads-partners.coupang.com/widgets.html?id=1061128&template=carousel&trackingCode=AF9821862&subId=&width=360&height=100&tsource=", width: 360, height: 100 },
      { device: "mobile", iframeSrc: "https://ads-partners.coupang.com/widgets.html?id=1061130&template=banner&trackingCode=AF9821862&subId=&width=320&height=100", width: 320, height: 100 },
      { device: "pc", iframeSrc: "https://ads-partners.coupang.com/widgets.html?id=1061052&template=banner&trackingCode=AF9821862&subId=&width=728&height=90", width: 728, height: 90 },
    ],
  },
};
