(function () {
  "use strict";
  var CFG = window.SITE_CONFIG || {};
  var PAGE = 30;
  var $ = function (id) { return document.getElementById(id); };

  var state = { type: "all", sido: "", months: 0, q: "", region: "", near: null, shown: PAGE };
  var data, map, layer, regionPos = {};

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function haversine(a, b, c, d) {
    var R = 6371, rad = Math.PI / 180;
    var dLat = (c - a) * rad, dLng = (d - b) * rad;
    var x = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(a * rad) * Math.cos(c * rad) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 2 * R * Math.asin(Math.sqrt(x));
  }

  function pos(f) {
    if (f.lat != null) return [f.lat, f.lng];
    var r = regionPos[f.region];
    return r ? [r.lat, r.lng] : null;
  }

  function monthsAgo(n) {
    var d = new Date();
    d.setMonth(d.getMonth() - n);
    return d.toISOString().slice(0, 10);
  }

  // ---- 필터 ----
  function filtered(ignoreRegion) {
    var q = state.q.trim().toLowerCase();
    var since = state.months ? monthsAgo(state.months) : null;
    var out = [];
    data.facilities.forEach(function (f) {
      var ents = f.entries.filter(function (e) {
        if (state.type !== "all" && e.type !== state.type) return false;
        if (since && e.date < since) return false;
        return true;
      });
      if (!ents.length) return;
      if (state.sido && f.sido !== state.sido) return;
      if (!ignoreRegion && state.region && f.region !== state.region) return;
      if (q && (f.name + " " + f.sido + " " + f.sigungu).toLowerCase().indexOf(q) < 0) return;
      var item = { f: f, ents: ents, dist: null };
      if (state.near) {
        var p = pos(f);
        if (!p) return;
        item.dist = haversine(state.near.lat, state.near.lng, p[0], p[1]);
        item.approx = !(f.lat && f.lng);
        // 정확한 좌표가 없으면 시·군·구 중심점 기준이라, 구역 크기만큼(약 5km) 여유를 두고 판단
        if (item.dist - (item.approx ? 5 : 0) > state.near.radius) return;
      }
      out.push(item);
    });
    if (state.near) out.sort(function (a, b) { return a.dist - b.dist; });
    else out.sort(function (a, b) { return a.ents[0].date < b.ents[0].date ? 1 : -1; });
    return out;
  }

  // ---- 지도 ----
  var COLORS = ["#e9a23b", "#e0702f", "#c8382b", "#8e1b1b"];
  function colorFor(n) { return n >= 10 ? COLORS[3] : n >= 5 ? COLORS[2] : n >= 2 ? COLORS[1] : COLORS[0]; }

  function drawMap(items) {
    layer.clearLayers();
    var byRegion = {};
    var pts = [];
    items.forEach(function (it) {
      if (it.f.lat != null) {
        // 정확한 좌표가 있는 어린이집: 점 + 이름(확대했을 때만 보임). 자격취소·폐쇄 등 무거운 처분은 진한 빨강
        var heavy = it.ents.some(function (e) { return /자격취소|폐쇄|폐지|말소/.test(e.disp || ""); });
        var m0 = L.circleMarker([it.f.lat, it.f.lng], { radius: 8, color: "#fff", weight: 2, fillColor: heavy ? "#8e1b1b" : "#c8382b", fillOpacity: 1 });
        var pop = el("div");
        pop.appendChild(el("b", "", it.f.name));
        pop.appendChild(el("div", "", it.f.sido + " " + it.f.sigungu));
        var d0 = it.ents[0] && it.ents[0].disp;
        if (d0) pop.appendChild(el("div", "", String(d0)));
        m0.bindPopup(pop);
        m0.bindTooltip(it.f.name, { permanent: true, direction: "top", offset: [0, -8], className: "mname" });
        m0.addTo(layer);
        pts.push([it.f.lat, it.f.lng]);
        return;
      }
      (byRegion[it.f.region] = byRegion[it.f.region] || []).push(it);
    });
    Object.keys(byRegion).forEach(function (key) {
      var r = regionPos[key], n = byRegion[key].length;
      if (!r) return;
      var size = Math.min(26 + n * 3, 54);
      var icon = L.divIcon({
        className: "",
        html: '<div class="bub" style="width:' + size + "px;height:" + size + "px;background:" + colorFor(n) + ';font-size:' + (n > 9 ? 14 : 13) + 'px">' + n + "</div>",
        iconSize: [size, size], iconAnchor: [size / 2, size / 2]
      });
      var m = L.marker([r.lat, r.lng], { icon: icon, title: key + " " + n + "곳", keyboard: true });
      m.on("click", function () { selectRegion(key); });
      m.addTo(layer);
      pts.push([r.lat, r.lng]);
    });
    if (state.near) {
      L.circle([state.near.lat, state.near.lng], { radius: state.near.radius * 1000, color: "#1f5fd1", weight: 1, fillOpacity: 0.05 }).addTo(layer);
      L.circleMarker([state.near.lat, state.near.lng], { radius: 6, color: "#fff", weight: 2, fillColor: "#1f5fd1", fillOpacity: 1 }).addTo(layer);
      map.fitBounds(L.latLng(state.near.lat, state.near.lng).toBounds(state.near.radius * 2000), { padding: [10, 10] });
    } else if (state.region && regionPos[state.region]) {
      map.setView([regionPos[state.region].lat, regionPos[state.region].lng], 10);
    } else if (pts.length) {
      map.fitBounds(pts, { padding: [24, 24], maxZoom: 9 });
    }
  }

  // ---- 목록 ----
  function card(it) {
    var f = it.f;
    var li = el("li", "card");
    var h = el("h3", "", f.name);
    if (f.former) h.appendChild(el("span", "tag", "前 명칭"));
    li.appendChild(h);
    var where = el("p", "where", f.sido + " " + f.sigungu);
    if (it.dist != null) where.appendChild(el("span", "dist", it.approx ? "시·군·구 기준 약 " + Math.max(1, Math.round(it.dist)) + "km" : "약 " + (it.dist < 1 ? Math.max(100, Math.round(it.dist * 10) * 100) + "m" : it.dist.toFixed(1) + "km")));
    li.appendChild(where);
    var types = {};
    it.ents.forEach(function (e) { types[e.type] = 1; });
    var b = el("div", "badges");
    Object.keys(types).forEach(function (t) { b.appendChild(el("span", "badge " + t, t === "F" ? "시설 위반" : "교직원 위반")); });
    li.appendChild(b);
    var ul = el("ul", "ent");
    it.ents.forEach(function (e) {
      var row = el("li");
      var top = el("div", "top");
      top.appendChild(el("span", "dt", e.date + " · " + (e.type === "F" ? "시설 공표" : "교직원 공표")));
      var a = el("a", "", "교육부 원문");
      a.href = e.url; a.target = "_blank"; a.rel = "noopener noreferrer";
      top.appendChild(a);
      row.appendChild(top);
      var tags = el("div", "tags");
      (e.disp || []).forEach(function (t) { tags.appendChild(el("span", "dchip", t)); });
      (e.viol || []).forEach(function (t) { tags.appendChild(el("span", "vchip", t)); });
      if (e.type === "S") {
        var who = (e.roles || []).length ? e.roles.join("·") : "";
        if (e.people) who = (who ? who + " " : "교직원 ") + e.people + "명";
        if (who) tags.appendChild(el("span", "pchip", who));
      }
      if (tags.children.length) row.appendChild(tags);
      ul.appendChild(row);
    });
    li.appendChild(ul);
    return li;
  }

  // 화면 크기에 따라 PC용/모바일용 광고를 나눠 보여준다 (items 의 device: "pc" | "mobile", 없으면 둘 다)
  var pcMq = window.matchMedia ? window.matchMedia("(min-width: 768px)") : null;
  function isPc() { return !!(pcMq && pcMq.matches); }
  function forDevice(items) {
    var pc = isPc();
    return (items || []).filter(function (x) { return !x.device || x.device === (pc ? "pc" : "mobile"); });
  }

  // 목록 중간에 끼우는 광고 한 줄 (카드와 구분되도록 '광고' 라벨이 붙음)
  function inlineAd(it) {
    var wrap = el("li", "adrow");
    wrap.appendChild(el("span", "adtag", (CFG.inlineBanner && CFG.inlineBanner.label) || "광고"));
    var box = el("div", "bbox");
    var w = it.width || 728, h = it.height || 90;
    var inner = el("div", "binner");
    inner.style.width = w + "px"; inner.style.height = h + "px";
    var fr = document.createElement("iframe");
    fr.src = it.iframeSrc; fr.width = String(w); fr.height = String(h);
    fr.title = "광고"; fr.loading = "lazy";
    fr.setAttribute("scrolling", "no"); fr.setAttribute("frameborder", "0");
    fr.setAttribute("referrerpolicy", "unsafe-url");
    fr.setAttribute("sandbox", "allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox");
    inner.appendChild(fr); box.appendChild(inner); wrap.appendChild(box);
    var fit = function () {
      var avail = wrap.clientWidth || w;
      var s = Math.min(1, avail / w);
      inner.style.transform = "scale(" + s + ")";
      box.style.height = Math.round(h * s) + "px";
    };
    setTimeout(fit, 0);
    window.addEventListener("resize", fit);
    return wrap;
  }

  function render() {
    var items = filtered(false);
    var forMap = filtered(true);
    drawMap(forMap);

    var total = items.reduce(function (s, it) { return s + it.ents.length; }, 0);
    $("listTitle").textContent = "어린이집 " + items.length + "곳 · 공표 " + total + "건";
    var list = $("list");
    list.textContent = "";
    var IB = CFG.inlineBanner, ads = IB && IB.items ? forDevice(IB.items).filter(function (x) { return x.iframeSrc; }) : [];
    var every = IB && IB.every > 0 ? IB.every : 0;
    items.slice(0, state.shown).forEach(function (it, i) {
      list.appendChild(card(it));
      if (every && ads.length && (i + 1) % every === 0 && i + 1 < Math.min(items.length, state.shown)) {
        list.appendChild(inlineAd(ads[Math.floor(i / every) % ads.length]));
      }
    });
    $("more").hidden = items.length <= state.shown;
    $("empty").hidden = items.length > 0;
    var cr = $("clearRegion");
    if (state.region) { cr.hidden = false; cr.textContent = state.region + " ✕"; } else cr.hidden = true;
  }

  function reset() { state.shown = PAGE; render(); }

  function selectRegion(key) {
    state.region = key;
    reset();
    $("list").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---- 초기화 ----
  function setup() {
    var c = data.counts;
    $("sTotal").textContent = c.entries;
    $("sFac").textContent = c.facilities;
    $("sF").textContent = c.facilityViolations;
    $("sS").textContent = c.staffViolations;
    $("asof").textContent = data.generated + " 기준";
    $("srcLink").href = data.sourceUrl;
    $("year").textContent = new Date().getFullYear();
    $("siteName").textContent = CFG.siteName || "";
    $("siteName2").textContent = CFG.siteName || "";
    document.title = CFG.siteName || document.title;
    var B = CFG.banner, bFits = [];
    function drawBanner() {
      var body = $("bannerBody");
      body.innerHTML = "";
      bFits = [];
      var bItems = forDevice(B && B.items ? B.items : []).filter(function (x) { return x.iframeSrc || (x.imageUrl && x.linkUrl); });
      if (!bItems.length) { $("banner").hidden = true; return; }
      $("banner").hidden = false;
      $("bannerLabel").textContent = B.label || "광고";
      bItems.forEach(function (it) {
        var box = el("div", "bbox");
        if (it.iframeSrc) {
          var w = it.width || 680, h = it.height || 140;
          var inner = el("div", "binner");
          inner.style.width = w + "px";
          inner.style.height = h + "px";
          var fr = document.createElement("iframe");
          fr.src = it.iframeSrc;
          fr.width = String(w); fr.height = String(h);
          fr.title = "광고";
          fr.setAttribute("scrolling", "no");
          fr.setAttribute("frameborder", "0");
          fr.setAttribute("referrerpolicy", "unsafe-url");
          fr.setAttribute("sandbox", "allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox");
          inner.appendChild(fr);
          box.appendChild(inner);
          bFits.push({ box: box, inner: inner, w: w, h: h });
        } else {
          var ba = el("a");
          ba.href = it.linkUrl; ba.target = "_blank"; ba.rel = "noopener noreferrer sponsored";
          var im = document.createElement("img");
          im.src = it.imageUrl; im.alt = it.alt || "광고 배너"; im.loading = "lazy";
          ba.appendChild(im);
          box.appendChild(ba);
        }
        body.appendChild(box);
      });
      fitBanners();
      $("bannerNote").textContent = B.disclosure || "";
    }
    function fitBanners() {
      bFits.forEach(function (f) {
        var avail = f.box.parentNode.clientWidth || f.w;
        var sc = Math.min(1, avail / f.w);
        f.inner.style.transform = "scale(" + sc + ")";
        f.box.style.height = Math.round(f.h * sc) + "px";
      });
    }
    drawBanner();
    window.addEventListener("resize", fitBanners);
    if (pcMq) {
      var onDevice = function () { drawBanner(); render(); };
      if (pcMq.addEventListener) pcMq.addEventListener("change", onDevice);
      else if (pcMq.addListener) pcMq.addListener(onDevice);
    }
    data.regions.forEach(function (r) { regionPos[r.key] = r; });

    var sidos = {};
    data.facilities.forEach(function (f) { sidos[f.sido] = (sidos[f.sido] || 0) + 1; });
    Object.keys(sidos).sort().forEach(function (s) {
      var o = el("option", "", s + " (" + sidos[s] + ")");
      o.value = s;
      $("sido").appendChild(o);
    });

    var P = CFG.coupang;
    if (P && P.items && P.items.length) {
      $("partner").hidden = false;
      $("partnerTitle").textContent = P.title || "추천";
      P.items.forEach(function (it) {
        var li = el("li");
        var a = el("a", "", it.title);
        a.href = it.url; a.target = "_blank"; a.rel = "noopener noreferrer sponsored";
        if (it.note) a.appendChild(el("small", "", it.note));
        li.appendChild(a);
        $("partnerList").appendChild(li);
      });
      $("partnerNote").textContent = P.disclosure || "";
    }

    map = L.map("map", { scrollWheelZoom: false, zoomControl: true }).setView([36.4, 127.8], 7);
    // 한글 지도: config.js 의 vworldKey 가 있으면 국토교통부 브이월드 배경지도, 없으면 OpenStreetMap
    var VK = CFG.vworldKey, VS = CFG.vworldStyle || "Base";
    if (VK) {
      var vt = L.tileLayer("https://api.vworld.kr/req/wmts/1.0.0/" + VK + "/" + VS + "/{z}/{y}/{x}.png", {
        minZoom: 6, maxZoom: 18, attribution: "© 국토교통부 브이월드(VWorld)"
      });
      var failed = 0;
      vt.on("tileerror", function () {
        // 키 오류·도메인 미등록 등으로 타일이 계속 안 뜨면 OpenStreetMap으로 대체
        if (++failed === 6 && map.hasLayer(vt)) {
          map.removeLayer(vt);
          L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 17, attribution: "© OpenStreetMap contributors" }).addTo(map);
        }
      });
      vt.addTo(map);
    } else {
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 17, attribution: "© OpenStreetMap contributors"
      }).addTo(map);
    }
    layer = L.layerGroup().addTo(map);
    // 어린이집 이름은 충분히 확대했을 때(동네 수준)만 보여 지도가 지저분해지지 않게 한다
    function toggleNames() {
      var c = map.getContainer();
      if (c.classList) c.classList[map.getZoom() >= 14 ? "add" : "remove"]("names-on");
    }
    if (map.on) { map.on("zoomend", toggleNames); toggleNames(); }

    // 이벤트
    var t;
    $("q").addEventListener("input", function () {
      clearTimeout(t);
      t = setTimeout(function () { state.q = $("q").value; state.region = ""; reset(); }, 150);
    });
    document.querySelectorAll(".chip").forEach(function (b) {
      b.addEventListener("click", function () {
        document.querySelectorAll(".chip").forEach(function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        state.type = b.getAttribute("data-type");
        reset();
      });
    });
    $("sido").addEventListener("change", function () { state.sido = this.value; state.region = ""; reset(); });
    $("period").addEventListener("change", function () { state.months = +this.value; reset(); });
    $("more").addEventListener("click", function () { state.shown += PAGE; render(); });
    $("clearRegion").addEventListener("click", function () { state.region = ""; reset(); });

    $("nearBtn").addEventListener("click", function () {
      var msg = $("nearMsg");
      msg.hidden = false;
      if (!navigator.geolocation) { msg.textContent = "이 브라우저에서는 위치 기능을 쓸 수 없어요. 지역 선택이나 검색을 이용해 주세요."; return; }
      msg.textContent = "현재 위치를 확인하는 중…";
      navigator.geolocation.getCurrentPosition(function (p) {
        state.near = { lat: p.coords.latitude, lng: p.coords.longitude, radius: +$("radius").value };
        state.region = "";
        $("radius").hidden = false; $("nearOff").hidden = false;
        msg.textContent = "내 위치 기준 가까운 순으로 보여드립니다. 정확한 주소 좌표가 없는 곳은 시·군·구 중심 기준(±5km 정도 오차)입니다. 위치 정보는 서버로 전송되지 않고 이 기기에서만 사용됩니다.";
        reset();
      }, function () {
        msg.textContent = "위치 권한이 없어 내 주변을 찾지 못했어요. 지역 선택이나 검색을 이용해 주세요.";
      }, { timeout: 10000, maximumAge: 60000 });
    });
    $("radius").addEventListener("change", function () { if (state.near) { state.near.radius = +this.value; reset(); } });
    $("nearOff").addEventListener("click", function () {
      state.near = null;
      $("radius").hidden = true; $("nearOff").hidden = true; $("nearMsg").hidden = true;
      reset();
    });

    render();
  }

  fetch("data/facilities.json")
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (d) { data = d; setup(); })
    .catch(function () {
      $("empty").hidden = false;
      $("empty").textContent = "데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.";
    });
})();
