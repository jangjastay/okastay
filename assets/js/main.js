/* 공통: 객실 필터, 사진 크게 보기, 유튜브 */
(function () {
  // 객실 필터
  document.querySelectorAll('.filters').forEach(function (bar) {
    var grid = bar.parentElement.querySelector('[data-filter-grid]');
    if (!grid) return;
    bar.addEventListener('click', function (ev) {
      var b = ev.target.closest('.chip'); if (!b) return;
      bar.querySelectorAll('.chip').forEach(function (c) { c.classList.toggle('on', c === b); });
      var f = b.dataset.f;
      grid.querySelectorAll('.card').forEach(function (c) {
        c.hidden = (c.dataset.filter || '').split(' ').indexOf(f) < 0;
      });
    });
  });

  // 사진 크게 보기 (같은 묶음 안에서 좌우 넘기기)
  document.addEventListener('click', function (ev) {
    var t = ev.target.closest('[data-full]'); if (!t) return;
    var grp = t.closest('[data-group]');
    var list = grp ? [].slice.call(grp.querySelectorAll('[data-full]')) : [t];
    var i = list.indexOf(t);
    var box = document.createElement('div');
    box.className = 'lightbox'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', '사진 크게 보기');
    var im = new Image(); box.appendChild(im);
    var cnt = document.createElement('div'); cnt.className = 'lb-count'; box.appendChild(cnt);
    function show(n) { i = (n + list.length) % list.length; im.src = list[i].dataset.full; im.alt = (list[i].querySelector('img') || {}).alt || ''; cnt.textContent = (i + 1) + ' / ' + list.length; }
    if (list.length > 1) {
      ['prev', 'next'].forEach(function (d) {
        var b = document.createElement('button'); b.className = 'lb-nav ' + d; b.textContent = d === 'prev' ? '‹' : '›';
        b.setAttribute('aria-label', d === 'prev' ? '이전 사진' : '다음 사진');
        b.addEventListener('click', function (e) { e.stopPropagation(); show(i + (d === 'prev' ? -1 : 1)); });
        box.appendChild(b);
      });
    }
    var sx = null;
    box.addEventListener('touchstart', function (e) { sx = e.touches[0].clientX; }, { passive: true });
    box.addEventListener('touchend', function (e) { if (sx === null) return; var dx = e.changedTouches[0].clientX - sx; if (Math.abs(dx) > 40) { show(i + (dx < 0 ? 1 : -1)); sx = null; e.preventDefault(); } sx = null; });
    var close = function () { box.remove(); document.removeEventListener('keydown', key); };
    var key = function (e) { if (e.key === 'Escape') close(); if (e.key === 'ArrowRight') show(i + 1); if (e.key === 'ArrowLeft') show(i - 1); };
    box.addEventListener('click', function (e) { if (e.target === box || e.target === im) close(); });
    document.addEventListener('keydown', key);
    show(i); document.body.appendChild(box);
  });

  // 옆으로 넘기기 화살표

  // PC: 옆으로 넘기는 모든 줄에 좌우 화살표
  (function () {
    var sel = '.h-scroll,.sp-row,.sw-track,.mosaic,.why .grid3,.insta,.reels,.vid-grid,.cat-grid,.breed-chips';
    document.querySelectorAll(sel).forEach(function (tr) {
      if (getComputedStyle(tr).overflowX !== 'auto' && getComputedStyle(tr).overflowX !== 'scroll') return;
      var sw = tr.closest('.sw'), host;
      if (sw) { host = sw; host.classList.add('xs'); }
      else { host = document.createElement('div'); host.className = 'xs'; tr.parentNode.insertBefore(host, tr); host.appendChild(tr); }
      var prev = host.querySelector(':scope>.sw-nav.prev'), next = host.querySelector(':scope>.sw-nav.next');
      if (!prev) {
        prev = document.createElement('button'); prev.className = 'sw-nav prev'; prev.type = 'button'; prev.setAttribute('aria-label', '왼쪽으로'); prev.textContent = '‹';
        next = document.createElement('button'); next.className = 'sw-nav next'; next.type = 'button'; next.setAttribute('aria-label', '오른쪽으로'); next.textContent = '›';
        host.appendChild(prev); host.appendChild(next);
      }
      [prev, next].forEach(function (b) {
          if (b.dataset.bound) return; b.dataset.bound = '1'; b.type = 'button';
          b.addEventListener('click', function (ev) {
            ev.preventDefault(); ev.stopPropagation();
            var max = tr.scrollWidth - tr.clientWidth;
            if (max <= 4) return;
            var step = Math.max(200, tr.clientWidth * 0.8), dir = b === prev ? -1 : 1;
            var to = tr.scrollLeft + dir * step;
            if (dir > 0 && tr.scrollLeft >= max - 4) to = 0;          // 끝에서 누르면 처음으로
            else if (dir < 0 && tr.scrollLeft <= 4) to = max;        // 처음에서 누르면 끝으로
            to = Math.max(0, Math.min(max, to));
            var snap = tr.style.scrollSnapType; tr.style.scrollSnapType = 'none';
            tr.scrollTo({ left: to, behavior: 'smooth' });
            setTimeout(function () { tr.style.scrollSnapType = snap; upd(); }, 650);
          });
        });
      var upd = function () {
        var max = tr.scrollWidth - tr.clientWidth - 4;
        host.classList.toggle('at-start', tr.scrollLeft <= 4);
        host.classList.toggle('at-end', tr.scrollLeft >= max);
        host.classList.toggle('no-x', max <= 0);
      };
      tr.addEventListener('scroll', upd, { passive: true }); window.addEventListener('resize', upd); window.addEventListener('load', upd); upd();
      setTimeout(upd, 800); setTimeout(upd, 2500);
      if (window.ResizeObserver) { var ro = new ResizeObserver(upd); ro.observe(tr); [].forEach.call(tr.children, function (c) { ro.observe(c); }); }
      if (window.MutationObserver) new MutationObserver(upd).observe(tr, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'style', 'class'] });
      tr.querySelectorAll('img').forEach(function (im) { if (!im.complete) im.addEventListener('load', upd); });
    });
  })();

  // PC에서 전화 링크: 카톡 등으로 열리지 않게 번호를 크게 보여주고 복사
  if (window.matchMedia('(hover:hover) and (pointer:fine)').matches) {
    document.addEventListener('click', function (ev) {
      var a = ev.target.closest('a[href^="tel:"]'); if (!a) return;
      ev.preventDefault();
      var num = a.getAttribute('href').slice(4);
      var pop = document.createElement('div'); pop.className = 'tel-pop';
      pop.innerHTML = '<div role="dialog" aria-label="전화 예약"><p>전화 예약 · 문의</p><strong>' + num + '</strong>' +
        '<div class="row"><button class="btn" type="button" data-c>번호 복사</button><button class="btn ghost" type="button" data-x>닫기</button></div>' +
        '<p style="margin-top:12px">휴대폰으로 위 번호에 전화 주세요.</p></div>';
      pop.addEventListener('click', function (e2) {
        if (e2.target === pop || e2.target.hasAttribute('data-x')) pop.remove();
        if (e2.target.hasAttribute('data-c')) { try { navigator.clipboard.writeText(num); } catch (e3) {} e2.target.textContent = '복사됨 ✓'; }
      });
      document.body.appendChild(pop);
    });
  }

  // 유튜브 (클릭할 때만 불러옴)
  document.querySelectorAll('.video[data-yt]').forEach(function (v) {
    v.addEventListener('click', function () {
      v.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + v.dataset.yt +
        '?autoplay=1&rel=0" title="오카맨션 소개 영상" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>';
    }, { once: true });
  });
})();
/* 공간 둘러보기: 파란 점 + 링크 복사 */
(function () {
  document.querySelectorAll('.hs-photo').forEach(function (box) {
    box.addEventListener('click', function (ev) {
      var b = ev.target.closest('.hs'); if (!b) return;
      ev.preventDefault();
      var pop = box.querySelector('#hs-pop-' + b.dataset.hs);
      var open = !pop.hidden;
      box.querySelectorAll('.hs-pop').forEach(function (p) { p.hidden = true; });
      box.querySelectorAll('.hs').forEach(function (x) { x.classList.remove('on'); });
      if (open) return;
      pop.classList.toggle('top', parseFloat(b.style.top) > 55);
      pop.hidden = false; b.classList.add('on');
    });
  });
  document.addEventListener('click', function (ev) {
    var c = ev.target.closest('[data-copy]'); if (!c) return;
    try { navigator.clipboard.writeText(c.dataset.copy); c.textContent = '복사됨'; } catch (e) { prompt('링크', c.dataset.copy); }
  });
})();

// 댕댕이 놀이터 접이식 메뉴: 바깥을 누르거나 ESC면 닫기
(function () {
  document.addEventListener('click', function (ev) {
    document.querySelectorAll('.nav-dd[open]').forEach(function (d) { if (!d.contains(ev.target)) d.removeAttribute('open'); });
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') document.querySelectorAll('.nav-dd[open]').forEach(function (d) { d.removeAttribute('open'); });
  });
})();

// 모바일 전체 메뉴
(function () {
  var m = document.getElementById('m-menu'); if (!m) return;
  var burger = document.querySelector('.m-burger');
  var B = document.body;
  // 메뉴가 열려 있는 동안 뒤 페이지가 따라 움직이지 않게 고정 (아이폰 사파리 포함)
  function lock() { B.classList.add('m-lock'); document.documentElement.classList.add('m-lock'); }
  function unlock() { B.classList.remove('m-lock'); document.documentElement.classList.remove('m-lock'); }
  // 메뉴 바깥(어두운 배경)에서 끌면 뒤 페이지가 움직이지 않게 막기
  m.addEventListener('touchmove', function (e) { if (!e.target.closest('.m-menu-in')) e.preventDefault(); }, { passive: false });
  function open() { var t = document.querySelector('.top'); if (t) document.documentElement.style.setProperty('--m-top', Math.round(t.getBoundingClientRect().bottom) + 'px'); m.hidden = false; lock(); if (burger) burger.setAttribute('aria-expanded', 'true'); }
  function close() { if (m.hidden) return; m.hidden = true; unlock(); if (burger) burger.setAttribute('aria-expanded', 'false'); }
  document.querySelectorAll('.m-burger,.m-open').forEach(function (b) { b.addEventListener('click', function () { if (m.hidden) open(); else close(); }); });
  m.querySelector('.m-close').addEventListener('click', close);
  m.addEventListener('click', function (e) { if (e.target === m) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !m.hidden) close(); });
})();

/* 방문 통계: 하루에 한 사람은 한 번만 기록 (개인정보 없이 임의 ID) */
(function () {
  try {
    var C = window.OKA || {};
    if (!C.appsScriptUrl || navigator.webdriver || /bot|crawl|spider|preview|lighthouse/i.test(navigator.userAgent)) return;
    if (location.pathname.indexOf('/admin') === 0 || localStorage.getItem('oka_admin_key')) return;  // 사장님·직원 방문 제외
    // 명시적으로 표시한 점검 접속은 해당 탭에서만 통계 제외. 기존 기록은 변경하지 않음.
    try {
      var testMode = new URLSearchParams(location.search).get('oka_test');
      if (testMode === '1') sessionStorage.setItem('oka_test_mode', '1');
      if (testMode === '0') sessionStorage.removeItem('oka_test_mode');
      if (testMode === '1' || sessionStorage.getItem('oka_test_mode') === '1') return;
    } catch (e) { }
    var day = new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
    var vid = localStorage.getItem('oka_vid');
    if (!vid) { vid = (Date.now().toString(36) + Math.random().toString(36).slice(2, 10)); localStorage.setItem('oka_vid', vid); }
    var ref = document.referrer || '', host = '', q = '';
    try { var u = new URL(ref); host = u.hostname; q = u.searchParams.get('query') || u.searchParams.get('q') || u.searchParams.get('oquery') || ''; } catch (e) { }
    var sp = new URLSearchParams(location.search), utm = sp.get('utm_source') || '';
    var UTM = { 'chatgpt': 'ChatGPT(일반)', 'chatgpt.com': 'ChatGPT(일반)', 'openai': 'ChatGPT(일반)', perplexity: 'Perplexity', 'perplexity.ai': 'Perplexity', gemini: 'Gemini', claude: 'Claude', 'claude.ai': 'Claude', copilot: 'Copilot', 'gemini.google.com': 'Gemini', grok: 'Grok', 'grok.com': 'Grok', muse: '뮤즈(메타)', meta_ai: '뮤즈(메타)', 'meta.ai': '뮤즈(메타)', pickle: '피클', deepseek: 'DeepSeek', wrtn: '뤼튼', bing: '빙', youtube: '유튜브', instagram: '인스타그램', ig: '인스타그램', kakao: '카카오', naver: '네이버', blog: '네이버 블로그', place: '네이버 플레이스', danggeun: '당근', google: '구글', app: '앱(홈 화면)' };
    var isChat = /^(chatgpt(\.com)?|openai)$/i.test(utm) || (!utm && /(^|\.)(chatgpt\.com|chat\.openai\.com)$/i.test(host));
    var src = isChat ? (/^(cpc|paid|ppc|paid_search|paid_social)$/i.test(sp.get('utm_medium') || '') ? 'ChatGPT 광고' : 'ChatGPT(일반)') : (utm === 'google' && sp.get('utm_medium') === 'gbp') ? '구글 비즈니스' : (sp.get('gclid') || (utm === 'google' && sp.get('utm_medium') === 'cpc')) ? '구글 광고' : utm ? (UTM[utm.toLowerCase()] || utm) :
      /(^|\.)perplexity\.ai$/.test(host) ? 'Perplexity' : /^gemini\.google\.com$/.test(host) ? 'Gemini' : /(^|\.)claude\.ai$/.test(host) ? 'Claude' : /^copilot\.(microsoft\.com|cloud\.microsoft)$|^m365\.cloud\.microsoft$/.test(host) ? 'Copilot' :
      /(^|\.)(grok\.com|x\.ai)$/.test(host) ? 'Grok' : /(^|\.)(meta\.ai|muse\.meta\.com)$/.test(host) ? '뮤즈(메타)' : /(^|\.)deepseek\.com$/.test(host) ? 'DeepSeek' : /(^|\.)wrtn\.(ai|io)$/.test(host) ? '뤼튼' : /(^|\.)pickle\.(ai|kr|app)$/.test(host) ? '피클' :
      /blog\.naver/.test(host) ? '네이버 블로그' : /map\.naver|place\.naver|m\.place/.test(host) ? '네이버 지도' : /naver/.test(host) ? '네이버 검색' : /google/.test(host) ? '구글' : /daum|kakao/.test(host) ? (/pf\.kakao|kakao\.com/.test(host) ? '카카오' : '다음') :
      /bing/.test(host) ? '빙' : /instagram/.test(host) ? '인스타그램' : /facebook|fb\./.test(host) ? '페이스북' : /youtube/.test(host) ? '유튜브' :
      /okastay\.kr/.test(host) ? '직접' : host ? host.replace(/^www\./, '') : '직접';
    // 같은 탭의 최근 외부 유입을 예약 신청까지 유지. 원문 URL·검색어는 예약 정보에 추가하지 않음.
    var now = Date.now(), saved = null;
    try { saved = JSON.parse(sessionStorage.getItem('oka_attribution') || 'null'); } catch (e) { }
    var internal = /(^|\.)okastay\.kr$/i.test(host);
    if (!utm && !sp.get('gclid') && (!host || internal) && saved && now - saved.at < 1800000 && typeof saved.source === 'string') {
      src = saved.source;
    }
    var known = ['ChatGPT(일반)','ChatGPT 광고','Perplexity','Gemini','Claude','Copilot','Grok','뮤즈(메타)','피클','DeepSeek','뤼튼','구글','구글 광고','구글 비즈니스','네이버','네이버 검색','네이버 블로그','네이버 플레이스','네이버 지도','빙','인스타그램','페이스북','유튜브','당근','카카오','다음','앱(홈 화면)','직접'];
    window.okaAttribution = { source: known.indexOf(src) >= 0 ? src : '기타' };
    try { sessionStorage.setItem('oka_attribution', JSON.stringify({source: window.okaAttribution.source, at: now})); } catch(e) {}
    if (localStorage.getItem('oka_hit_day') === day) return;
    if (internal) ref = '';
    var dev = /Mobi|Android|iPhone/i.test(navigator.userAgent) ? '모바일' : 'PC';
    var body = JSON.stringify({ hit: 1, vid: vid, src: src, ref: ref.slice(0, 200), page: location.pathname + (utm ? '?utm_source=' + utm : ''), dev: dev, q: q.slice(0, 60) });
    localStorage.setItem('oka_hit_day', day);
    fetch(C.appsScriptUrl, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: body, keepalive: true }).catch(function () { localStorage.removeItem('oka_hit_day'); });
  } catch (e) { }
})();

/* OKA FOREST: 내 여행 찾기 필터 + 사계절 탭 */
(function () {
  var fd = document.querySelector('.finder');
  if (fd) {
    var who = '', len = 'short';
    try { var sp = new URLSearchParams(location.search); if (sp.get('who')) who = sp.get('who'); if (sp.get('len')) len = sp.get('len'); } catch (e) { }
    var apply = function () {
      var n = 0;
      [].forEach.call(fd.querySelectorAll('.pk'), function (c) {
        var ok = c.dataset.len === len && (!who || (' ' + c.dataset.who + ' ').indexOf(' ' + who + ' ') >= 0);
        c.hidden = !ok; if (ok) n++;
      });
      [].forEach.call(fd.querySelectorAll('[data-who]'), function (b) { if (b.tagName === 'BUTTON') b.setAttribute('aria-pressed', b.dataset.who === who ? 'true' : 'false'); });
      [].forEach.call(fd.querySelectorAll('button[data-len]'), function (b) { b.setAttribute('aria-pressed', b.dataset.len === len ? 'true' : 'false'); });
      var em = fd.querySelector('.fd-empty'); if (em) em.hidden = n > 0;
    };
    fd.addEventListener('click', function (ev) {
      var b = ev.target.closest('button'); if (!b || !fd.contains(b)) return;
      if (b.dataset.who !== undefined && b.tagName === 'BUTTON' && b.closest('.fd-row')) { if ('who' in b.dataset) who = b.dataset.who; }
      if (b.dataset.len) len = b.dataset.len;
      apply();
    });
    apply();
  }
  [].forEach.call(document.querySelectorAll('.seasons'), function (sec) {
    var show = function (k) {
      [].forEach.call(sec.querySelectorAll('.ss-tabs button'), function (b) { b.setAttribute('aria-selected', b.dataset.s === k ? 'true' : 'false'); });
      [].forEach.call(sec.querySelectorAll('.ss-p'), function (p) { p.hidden = p.dataset.s !== k; });
    };
    sec.addEventListener('click', function (ev) { var b = ev.target.closest('.ss-tabs button'); if (b) show(b.dataset.s); });
  });
})();

/* 앱 설치 (홈 화면·바탕화면에 추가) — 가능한 곳은 한 번에 설치 */
(function () {
  var btn = document.querySelector('.app-add'); if (!btn) return;
  var standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  if (standalone) { btn.hidden = true; return; }
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () { });
  var deferred = null, waiters = [];
  window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); deferred = e; btn.classList.add('ready'); waiters.splice(0).forEach(function (f) { f(); }); });
  window.addEventListener('appinstalled', function () { btn.hidden = true; deferred = null; closeSheet(); });
  var ua = navigator.userAgent, ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var android = /Android/i.test(ua), kakao = /KAKAOTALK/i.test(ua), inapp = kakao || /NAVER|Instagram|FBAN|FBAV|Line\/|DaumApps|everytimeApp|; wv\)/i.test(ua);
  var iosSafari = ios && !inapp && !/CriOS|FxiOS|EdgiOS|Whale|NAVER/i.test(ua);
  var here = location.origin + '/?install=1';
  var sheet = null;
  function closeSheet() { if (sheet) { sheet.remove(); sheet = null; } }
  function install() {
    if (!deferred) return false;
    var d = deferred; deferred = null;
    d.prompt(); d.userChoice.then(function (r) { if (r.outcome === 'accepted') btn.hidden = true; });
    return true;
  }
  // 아이폰 Safari: 애플이 자동 설치를 막아 둠 → 공유 버튼 위치를 화살표로 콕 집어 줌
  function iosTip() {
    closeSheet();
    sheet = document.createElement('div'); sheet.className = 'ios-tip';
    sheet.innerHTML = '<img src="/assets/app/icon-96.png" alt="" width="40" height="40"><p>아래 <b><i class="ico-share"></i> 공유</b> → <b>홈 화면에 추가</b>만 누르면 끝!</p><button type="button" aria-label="닫기">✕</button><i class="tip-arrow"></i>';
    document.body.appendChild(sheet);
    sheet.querySelector('button').onclick = closeSheet;
    setTimeout(closeSheet, 15000);
  }
  // 안드로이드 크롬에서 열렸을 때: 버튼 한 번으로 설치되는 카드
  function oneTap() {
    closeSheet();
    sheet = document.createElement('div'); sheet.className = 'app-sheet';
    sheet.innerHTML = '<div class="as-in"><button type="button" class="as-x" aria-label="닫기">✕</button><div class="as-head"><img src="/assets/app/icon-192.png" alt="" width="64" height="64"><div><b>오카맨션</b><span>홈 화면에 앱으로 설치</span></div></div><button type="button" class="as-ok">설치하기</button></div>';
    document.body.appendChild(sheet);
    sheet.addEventListener('click', function (e) {
      if (e.target.closest('.as-ok')) { install(); closeSheet(); }
      else if (e.target === sheet || e.target.closest('.as-x')) closeSheet();
    });
  }
  function toast(msg) {
    closeSheet(); sheet = document.createElement('div'); sheet.className = 'ios-tip plain'; sheet.innerHTML = '<p>' + msg + '</p><button type="button" aria-label="닫기">✕</button>';
    document.body.appendChild(sheet); sheet.querySelector('button').onclick = closeSheet; setTimeout(closeSheet, 6000);
  }
  btn.addEventListener('click', function () {
    if (install()) return;
    // 카톡·네이버·인스타 안에서는 설치가 막혀 있어 → 바로 크롬/Safari로 넘겨서 거기서 설치
    if (kakao) { location.href = 'kakaotalk://web/openExternal?url=' + encodeURIComponent(here); return; }
    if (inapp && android) { location.href = 'intent://' + here.replace(/^https?:\/\//, '') + '#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url=' + encodeURIComponent(here) + ';end'; return; }
    if (ios) { if (iosSafari) iosTip(); else toast('아이폰은 <b>Safari</b>에서 열어야 홈 화면에 추가돼요. 주소창의 <b>⋯</b> → <b>Safari로 열기</b>'); return; }
    // 크롬·엣지·삼성 인터넷: 설치 준비가 몇 초 늦게 될 수 있어 잠깐 기다렸다 바로 설치
    btn.classList.add('wait');
    var done = false, t = setTimeout(function () { if (done) return; done = true; btn.classList.remove('wait');
      toast(android ? '크롬 메뉴 <b>⋮</b> → <b>앱 설치</b>를 눌러 주세요.' : '주소창 오른쪽 <b>설치 아이콘 ⊕</b>을 누르거나 <b>Ctrl+D</b>로 즐겨찾기에 추가하세요.'); }, 2500);
    waiters.push(function () { if (done) return; done = true; clearTimeout(t); btn.classList.remove('wait'); install(); });
  });
  // 카톡 등에서 넘어온 경우(?install=1): 바로 설치 화면
  if (/[?&]install=1/.test(location.search)) {
    history.replaceState(null, '', location.pathname);
    if (iosSafari) setTimeout(iosTip, 600);
    else if (deferred) oneTap(); else waiters.push(oneTap);
  }
})();

/* 광고 전환 추적 — data/site.json 에 값을 넣으면 켜짐
   - 구글 애즈: site.google_ads 의 AW- ID와 라벨
   - 네이버 광고: site.naver_ads.wa 에 네이버 공통 스크립트 AccountId(s_로 시작)
   예약 신청 완료 = 네이버 'lead'(신청완료), 카톡 상담 클릭 = custom001, 전화 클릭 = custom002 */
(function () {
  var O = window.OKA || {}, G = O.gads || {}, N = O.nads || {};
  var senders = [];
  window.okaConv = function (kind) { senders.forEach(function (f) { try { f(kind); } catch (e) { } }); };
  if (G.id) {
    var s = document.createElement('script'); s.async = true; s.src = 'https://www.googletagmanager.com/gtag/js?id=' + G.id; document.head.appendChild(s);
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { dataLayer.push(arguments); };
    gtag('js', new Date()); gtag('config', G.id);
    senders.push(function (kind) {
      var l = G['label_' + kind]; if (!l) return;
      gtag('event', 'conversion', { send_to: G.id + '/' + l });
    });
  }
  if (N.wa) {
    var NTYPE = { reserve: 'lead', kakao: 'custom001', tel: 'custom002' };
    var w = document.createElement('script'); w.async = true; w.src = 'https://wcs.naver.net/wcslog.js';
    w.onload = function () {
      window.wcs_add = window.wcs_add || {}; window.wcs_add.wa = N.wa;
      if (window.wcs) { wcs.inflow('okastay.kr'); }
      if (window.wcs_do) wcs_do();
    };
    document.head.appendChild(w);
    senders.push(function (kind) {
      var t = NTYPE[kind]; if (!t || !window.wcs) return;
      window.wcs_add = window.wcs_add || {}; window.wcs_add.wa = N.wa;
      wcs.trans({ type: t });
    });
  }
  if (!senders.length) return;
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[href]'); if (!a) return;
    var h = a.getAttribute('href') || '';
    if (/^tel:/.test(h)) okaConv('tel');
    else if (/pf\.kakao\.com|kakao\.com\/_|open\.kakao/.test(h)) okaConv('kakao');
  }, true);
})();

/* 영상: 하나를 틀면 다른 영상은 멈춤 (소리 겹침 방지) */
document.addEventListener('play', function (ev) {
  if (ev.target.tagName !== 'VIDEO') return;
  [].forEach.call(document.querySelectorAll('video'), function (v) { if (v !== ev.target && !v.paused) v.pause(); });
}, true);
/* 겨울 메인 슬라이드: 무조건 3초마다 다음 장 (손으로 넘겨도 타이머만 다시 시작). 스와이프·화살표·점·키보드 */
(function () {
  var hs = document.querySelector('.hsx'); if (!hs) return;
  var tr = hs.querySelector('.hs-track'), sl = [].slice.call(hs.querySelectorAll('.hs-slide')), dots = [].slice.call(hs.querySelectorAll('.hs-dot'));
  var n = sl.length, cur = 0, timer = null;
  hs.classList.add('js');
  var go = function (i) {
    cur = (i + n) % n;
    tr.style.transform = 'translate3d(' + (-cur * 100) + '%,0,0)';
    dots.forEach(function (d, k) { if (k === cur) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current'); });
    sl.forEach(function (s, k) { s.setAttribute('aria-hidden', k === cur ? 'false' : 'true'); var a = s.querySelector('.hm-cta'); if (a) a.tabIndex = k === cur ? 0 : -1; });
  };
  var play = function () { clearInterval(timer); timer = setInterval(function () { go(cur + 1); }, 3000); };
  var nav = function (i) { go(i); play(); };
  hs.querySelector('.hs-prev').addEventListener('click', function () { nav(cur - 1); });
  hs.querySelector('.hs-next').addEventListener('click', function () { nav(cur + 1); });
  dots.forEach(function (d, k) { d.addEventListener('click', function () { nav(k); }); });
  // 손가락 스와이프
  var x0 = null, y0 = 0, dx = 0;
  tr.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; dx = 0; tr.style.transition = 'none'; }, { passive: true });
  tr.addEventListener('touchmove', function (e) {
    if (x0 === null) return; dx = e.touches[0].clientX - x0;
    if (Math.abs(dx) > Math.abs(e.touches[0].clientY - y0)) tr.style.transform = 'translate3d(calc(' + (-cur * 100) + '% + ' + dx + 'px),0,0)';
  }, { passive: true });
  tr.addEventListener('touchend', function () {
    tr.style.transition = ''; if (x0 === null) return;
    if (dx < -40) nav(cur + 1); else if (dx > 40) nav(cur - 1); else go(cur);
    x0 = null;
  });
  // PC 트랙패드 좌우 스크롤
  var wl = 0; hs.addEventListener('wheel', function (e) {
    if (Math.abs(e.deltaX) < 25 || Math.abs(e.deltaX) < Math.abs(e.deltaY)) return;
    var t = Date.now(); if (t - wl < 600) return; wl = t; nav(cur + (e.deltaX > 0 ? 1 : -1));
  }, { passive: true });
  hs.addEventListener('keydown', function (e) { if (e.key === 'ArrowRight') nav(cur + 1); if (e.key === 'ArrowLeft') nav(cur - 1); });
  go(0); play();
})();
/* 슬라이드 영상: 화면 크기에 맞는 파일을 골라 보일 때만 재생 */
(function(){var vs=document.querySelectorAll('.hsx .hm-vid');if(!vs.length)return;
var mo=window.matchMedia('(max-width:760px)').matches;
vs.forEach(function(v){var src=mo?v.dataset.mo:v.dataset.pc;
  var go=function(){if(!v.src){v.src=src;}v.play().then(function(){v.classList.add('on')}).catch(function(){})};
  if('IntersectionObserver' in window){new IntersectionObserver(function(es){es.forEach(function(en){if(en.isIntersecting)go();else v.pause()})},{threshold:.3}).observe(v.closest('.hs-slide'))}
  else go();});
})();

/* 후기 흐름 띠: 무한 흐름용 두 번째 묶음은 화면에서만 복제(HTML에는 한 번만 둬 중복 콘텐츠 방지) */
(function () {
  document.querySelectorAll('.marquee-track[data-dup]').forEach(function (t) {
    var c = t.cloneNode(true);
    [].slice.call(c.children).forEach(function (f) { f.setAttribute('aria-hidden', 'true'); t.appendChild(f); });
  });
})();

/* 광고·검색어 유입 → 방문 목적별 카테고리로 이동 (홈으로 들어왔을 때만) */
(function(){
  var p=location.pathname; if(p!=='/'&&p!=='/index.html')return;
  var sp=new URLSearchParams(location.search); if(!location.search)return;
  var T=[['org',/어린이집|유치원|기관|기업|워크숍|현장학습|체험학습|야유회|동호회/i],['family',/단체|가족모임|대가족|모임|여러가족|대관/i],['dog',/애견|강아지|반려|펫|댕댕|대형견|소형견|도그/i],['bbq',/바베큐|바비큐|불멍|노래방|캠프파이어/i],['camp',/캠핑|캠프닉|글램핑|야영/i],['kids',/키즈|아이|아기|유아|물놀이|수영장|온수풀/i]];
  var ok={dog:1,kids:1,family:1,bbq:1,camp:1,org:1};
  var c=(sp.get('c')||sp.get('theme')||'').toLowerCase();
  if(!ok[c]){c='';var txt=['n_keyword','n_query','utm_term','utm_campaign','utm_content','keyword','q'].map(function(k){return sp.get(k)||''}).join(' ');
    try{txt=decodeURIComponent(txt)}catch(_){}
    for(var i=0;i<T.length;i++){if(T[i][1].test(txt)){c=T[i][0];break}}}
  if(c)location.replace('/with/'+c+'.html'+location.search+location.hash);
})();
