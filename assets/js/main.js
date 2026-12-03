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
  function open() { var t = document.querySelector('.top'); if (t) document.documentElement.style.setProperty('--m-top', Math.round(t.getBoundingClientRect().bottom) + 'px'); m.hidden = false; document.body.classList.add('m-lock'); if (burger) burger.setAttribute('aria-expanded', 'true'); }
  function close() { m.hidden = true; document.body.classList.remove('m-lock'); if (burger) burger.setAttribute('aria-expanded', 'false'); }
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
    var day = new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
    if (localStorage.getItem('oka_hit_day') === day) return;
    var vid = localStorage.getItem('oka_vid');
    if (!vid) { vid = (Date.now().toString(36) + Math.random().toString(36).slice(2, 10)); localStorage.setItem('oka_vid', vid); }
    var ref = document.referrer || '', host = '', q = '';
    try { var u = new URL(ref); host = u.hostname; q = u.searchParams.get('query') || u.searchParams.get('q') || u.searchParams.get('oquery') || ''; } catch (e) { }
    var sp = new URLSearchParams(location.search), utm = sp.get('utm_source') || '';
    var UTM = { instagram: '인스타그램', ig: '인스타그램', kakao: '카카오', naver: '네이버', blog: '네이버 블로그', place: '네이버 플레이스', danggeun: '당근', google: '구글', app: '앱(홈 화면)' };
    var src = utm ? (UTM[utm.toLowerCase()] || utm) :
      /blog\.naver/.test(host) ? '네이버 블로그' : /map\.naver|place\.naver|m\.place/.test(host) ? '네이버 지도' : /naver/.test(host) ? '네이버 검색' : /google/.test(host) ? '구글' : /daum|kakao/.test(host) ? (/pf\.kakao|kakao\.com/.test(host) ? '카카오' : '다음') :
      /bing/.test(host) ? '빙' : /instagram/.test(host) ? '인스타그램' : /facebook|fb\./.test(host) ? '페이스북' : /youtube/.test(host) ? '유튜브' :
      /okastay\.kr/.test(host) ? '직접' : host ? host.replace(/^www\./, '') : '직접';
    if (host && /okastay\.kr$/.test(host)) ref = '';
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

/* 앱 설치 (홈 화면·바탕화면에 추가) */
(function () {
  var btn = document.querySelector('.app-add'); if (!btn) return;
  var standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  if (standalone) { btn.hidden = true; return; }
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () { });
  var deferred = null;
  window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); deferred = e; btn.classList.add('ready'); });
  window.addEventListener('appinstalled', function () { btn.hidden = true; deferred = null; });
  var ua = navigator.userAgent, ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var inapp = /KAKAOTALK|NAVER|Instagram|FBAN|FBAV|Line|DaumApps|everytimeApp/i.test(ua), mob = /Mobi|Android|iPhone|iPad/i.test(ua);
  function guide() {
    var steps;
    if (inapp) steps = ios ? ['오른쪽 아래(또는 위) <b>⋯ 메뉴</b>를 눌러요', '<b>Safari로 열기</b>를 골라요', 'Safari에서 <b>공유 버튼 <i class="ico-share"></i></b> → <b>홈 화면에 추가</b>']
                                 : ['오른쪽 위 <b>⋮ 메뉴</b>를 눌러요', '<b>다른 브라우저로 열기</b>(Chrome·삼성 인터넷)를 골라요', '다시 <b>앱 설치</b> 버튼을 누르면 바로 설치돼요'];
    else if (ios) steps = ['아래(또는 위) 주소창 옆 <b>공유 버튼 <i class="ico-share"></i></b>을 눌러요', '목록을 내려 <b>홈 화면에 추가</b>를 눌러요', '오른쪽 위 <b>추가</b>를 누르면 끝!'];
    else if (mob) steps = ['오른쪽 위 <b>⋮ 메뉴</b>를 눌러요', '<b>홈 화면에 추가</b> 또는 <b>앱 설치</b>를 눌러요', '<b>설치</b>를 누르면 끝!'];
    else steps = ['주소창 오른쪽 끝 <b>설치 아이콘 ⊕</b>을 누르면 바탕화면 앱으로 설치돼요', '아이콘이 없으면 <b>Ctrl + D</b>(맥은 ⌘ + D)로 즐겨찾기에 추가하세요', '크롬·엣지 메뉴 <b>⋮ → 저장 및 공유 → 바로가기 만들기</b>도 가능해요'];
    var w = document.createElement('div'); w.className = 'app-sheet'; w.setAttribute('role', 'dialog'); w.setAttribute('aria-modal', 'true');
    w.innerHTML = '<div class="as-in"><button type="button" class="as-x" aria-label="닫기">✕</button>' +
      '<div class="as-head"><img src="/assets/app/icon-192.png" alt="" width="64" height="64"><div><b>오카맨션</b><span>okastay.kr · 앱처럼 바로 열기</span></div></div>' +
      '<p class="as-t">' + (mob ? '홈 화면에 오카 앱 추가하기' : '바탕화면·즐겨찾기에 추가하기') + '</p>' +
      '<ol>' + steps.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ol>' +
      '<button type="button" class="as-ok">확인</button></div>';
    document.body.appendChild(w);
    var close = function () { w.remove(); };
    w.addEventListener('click', function (e) { if (e.target === w || e.target.closest('.as-x,.as-ok')) close(); });
    document.addEventListener('keydown', function k(e) { if (e.key === 'Escape') { close(); document.removeEventListener('keydown', k); } });
  }
  btn.addEventListener('click', function () {
    if (deferred) { deferred.prompt(); deferred.userChoice.then(function (r) { if (r.outcome === 'accepted') btn.hidden = true; deferred = null; }); }
    else guide();
  });
})();
