/* 댕댕이 놀이터 — 나이 계산기 · 여행 타입 테스트 · 오늘의 댕댕 지수 · 입실 확인 · 짐싸기 · 명예의 전당 */
(function () {
  var $ = function (s) { return document.querySelector(s); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var dataEl = $('#fun-data'), DATA = {};
  try { if (dataEl) DATA = JSON.parse(dataEl.textContent); } catch (e) { }
  var C = window.OKA || {};
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) { } }
  };

  /* 공유 버튼 */
  document.querySelectorAll('[data-share]').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = b.getAttribute('data-share'), u = location.href;
      if (navigator.share) { navigator.share({ title: t, text: t, url: u }).catch(function () { }); return; }
      try { navigator.clipboard.writeText(t + ' ' + u); b.textContent = '링크 복사됨 ✓'; } catch (e) { prompt('링크를 복사하세요', u); }
    });
  });

  /* 1. 강아지 나이 계산기 */
  var age = $('#age-app');
  if (age && DATA.age) {
    var calc = function () {
      var sz = $('#age-size').value, y = Math.max(0, +$('#age-y').value || 0), m = Math.min(11, Math.max(0, +$('#age-m').value || 0));
      var t = DATA.age[sz], yrs = y + m / 12, h;
      if (yrs <= 0) { $('#age-out').innerHTML = '<p>나이를 넣어 주세요.</p>'; return; }
      if (yrs < 1) h = t[0] * yrs;
      else { var i = Math.min(Math.floor(yrs), t.length) - 1, f = yrs - Math.floor(yrs); h = t[i] + (i + 1 < t.length ? (t[i + 1] - t[i]) * f : (t[i] - t[i - 1]) * f); }
      h = Math.round(h);
      var stage = h < 20 ? '아기·청소년기예요. 새로운 경험을 천천히 쌓아 주세요.' : h < 50 ? '한창 활발한 어른이에요. 운동장과 물놀이를 마음껏 즐겨요.' : h < 65 ? '중년이에요. 무리한 운동보다 꾸준한 산책이 좋아요.' : '어르신이에요. 미끄러운 바닥과 체온 관리를 신경 써 주세요.';
      $('#age-out').innerHTML = '<p class="big">사람 나이로 약 <b>' + h + '살</b></p><p>' + stage + '</p>' +
        '<button class="btn ghost" type="button" data-share-age>결과 공유하기</button>';
      var sb = $('[data-share-age]');
      sb.onclick = function () {
        var txt = '우리 강아지는 사람 나이로 약 ' + h + '살! 🐶';
        if (navigator.share) navigator.share({ title: '강아지 나이 계산기', text: txt, url: location.href }).catch(function () { });
        else { try { navigator.clipboard.writeText(txt + ' ' + location.href); sb.textContent = '복사됨 ✓'; } catch (e) { } }
      };
    };
    ['#age-size', '#age-y', '#age-m'].forEach(function (s) { $(s).addEventListener('input', calc); });
    calc();
  }

  /* 2. 여행 타입 테스트 */
  var tp = $('#type-app');
  if (tp && DATA.questions) {
    var qi = 0, score = {};
    var draw = function () {
      if (qi >= DATA.questions.length) {
        var best = Object.keys(score).sort(function (a, b) { return score[b] - score[a]; })[0];
        location.href = '/fun/dog-type/' + best + '.html';
        return;
      }
      var q = DATA.questions[qi];
      tp.innerHTML = '<div class="q-prog"><i style="width:' + Math.round(qi / DATA.questions.length * 100) + '%"></i></div>' +
        '<p class="note">' + (qi + 1) + ' / ' + DATA.questions.length + '</p><h2 class="q-title">' + esc(q[0]) + '</h2>' +
        '<div class="q-opts">' + q[1].map(function (o, i) { return '<button type="button" class="q-opt" data-i="' + i + '">' + esc(o[0]) + '</button>'; }).join('') + '</div>';
      tp.querySelectorAll('.q-opt').forEach(function (b) {
        b.onclick = function () { var k = q[1][+b.dataset.i][1]; score[k] = (score[k] || 0) + 1; qi++; draw(); };
      });
    };
    tp.innerHTML = '<p class="big">🐶 우리 강아지는 어떤 여행 타입일까?</p><button class="btn lg block" type="button" id="q-start">테스트 시작</button>';
    $('#q-start').onclick = draw;
  }

  /* 3. 오늘의 댕댕 지수 */
  var td = $('#today-app');
  if (td) {
    var lat = td.dataset.lat, lng = td.dataset.lng;
    var W = { 0: '맑음', 1: '대체로 맑음', 2: '구름 조금', 3: '흐림', 45: '안개', 48: '안개', 51: '이슬비', 53: '이슬비', 55: '이슬비', 61: '비', 63: '비', 65: '강한 비', 71: '눈', 73: '눈', 75: '많은 눈', 80: '소나기', 81: '소나기', 82: '강한 소나기', 95: '뇌우' };
    var clamp = function (x) { return Math.max(0, Math.min(100, Math.round(x))); };
    var walk = function (t, p, w) { var s = 100 - Math.max(0, Math.abs(t - 15) - 7) * 6 - p * 0.6 - Math.max(0, w - 15) * 2; if (t > 28) s -= 25; return clamp(s); };
    var swim = function (t, p, wc) { var s = (t - 18) * 7 - p * 0.5 - (wc >= 3 ? 10 : 0); return clamp(s); };
    var fire = function (t, p, w) { var s = 100 - Math.max(0, Math.abs(t - 8) - 8) * 6 - p * 0.8 - Math.max(0, w - 10) * 3; return clamp(s); };
    var label = function (s) { return s >= 80 ? '최고' : s >= 60 ? '좋음' : s >= 40 ? '보통' : s >= 20 ? '별로' : '쉬어요'; };
    var bar = function (name, ic, s, tip) { return '<div class="idx"><div class="idx-h"><span>' + ic + ' ' + name + '</span><b>' + s + ' · ' + label(s) + '</b></div><div class="idx-bar"><i style="width:' + s + '%"></i></div><p class="note">' + tip + '</p></div>'; };
    fetch('https://api.open-meteo.com/v1/forecast?latitude=' + lat + '&longitude=' + lng +
      '&current=temperature_2m,wind_speed_10m,weather_code,precipitation&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code,wind_speed_10m_max&timezone=Asia%2FSeoul&forecast_days=3')
      .then(function (r) { return r.json(); }).then(function (j) {
        var c = j.current, d = j.daily, pp = d.precipitation_probability_max[0] || 0;
        var t = c.temperature_2m, w = c.wind_speed_10m, wc = c.weather_code;
        var sW = walk(t, pp, w), sS = swim(d.temperature_2m_max[0], pp, d.weather_code[0]), sF = fire(d.temperature_2m_min[0] + 4, pp, d.wind_speed_10m_max[0]);
        var walkTip = t > 28 ? '바닥이 뜨거워요. 이른 아침이나 해 진 뒤 산책하세요.' : t < -5 ? '추워요. 짧게, 옷을 입혀 산책하세요.' : pp > 60 ? '비 소식이 있어요. 실내에서 쉬어 가요.' : '산책하기 괜찮은 날이에요.';
        var days = ['오늘', '내일', '모레'];
        td.innerHTML = '<p class="big">지금 청주 미원 <b>' + Math.round(t) + '°</b> · ' + (W[wc] || '') + ' · 바람 ' + Math.round(w) + 'km/h</p>' +
          bar('산책 지수', '🐾', sW, walkTip) +
          bar('물놀이 지수', '🏊', sS, '대형 수영장·반려견 수영장은 여름 시즌 운영이에요.') +
          bar('불멍 지수', '🔥', sF, '오늘 저녁 불멍하기 ' + label(sF) + '. 불멍세트 15,000원.') +
          '<div class="fc">' + d.time.map(function (x, i) {
            return '<div><b>' + days[i] + '</b><span>' + (W[d.weather_code[i]] || '') + '</span><span>' + Math.round(d.temperature_2m_min[i]) + '° / ' + Math.round(d.temperature_2m_max[i]) + '°</span><span>비 ' + (d.precipitation_probability_max[i] || 0) + '%</span><span>산책 ' + walk((d.temperature_2m_max[i] + d.temperature_2m_min[i]) / 2, d.precipitation_probability_max[i] || 0, d.wind_speed_10m_max[i]) + '</span></div>';
          }).join('') + '</div>';
      }).catch(function () { td.innerHTML = '<p class="note">날씨를 불러오지 못했어요. 잠시 후 다시 열어 주세요.</p>'; });
  }

  /* 4. 입실 확인 */
  var ck = $('#check-app');
  if (ck && DATA.breeds) {
    var bmap = {}; DATA.breeds.forEach(function (b) { bmap[b.slug] = b; });
    var won = function (n) { return n.toLocaleString('ko-KR') + '원'; };
    var run = function () {
      var b = bmap[$('#ck-breed').value], kg = +$('#ck-kg').value || 0, n = Math.max(1, +$('#ck-n').value || 1), note = '';
      if (b) note = '<p class="note">' + esc(b.n) + ' 평균 ' + b.kg[0] + '~' + b.kg[1] + 'kg · 우리 강아지 실제 몸무게를 넣어 주세요.</p>';
      var out;
      if (kg < 12 && n <= 2) out = '<p class="big ok">✅ 전 객실 입실 가능</p><p>12kg 미만 소형견 ' + n + '마리 · 반려견 요금 ' + won(DATA.pet_fee * Math.max(0, n - (DATA.pet_free || 0))) + (DATA.pet_free ? ' (1마리 무료)' : '') + '</p><a class="btn" href="/rooms/">객실 고르기 ›</a> <a class="btn ghost" href="/reserve.html">예약 신청 ›</a>';
      else if (kg < 12) out = '<p class="big warn">📞 사전 문의가 필요해요</p><p>소형견은 한 객실에 2마리까지예요. ' + n + '마리는 객실을 나누거나 전화로 문의해 주세요.</p><a class="btn" href="tel:' + esc(C.phone || '') + '">☎ 전화 문의</a>';
      else out = '<p class="big warn">🏠 301호에서 가능 (사전 문의 필수)</p><p>12kg 이상 대형견은 단독 루프탑 애견운동장이 있는 301호만 가능해요. 대형견 요금 ' + won(DATA.large_fee) + (n > 1 ? ' · ' + n + '마리는 꼭 먼저 문의해 주세요.' : '') + '</p><a class="btn" href="/rooms/301.html">301호 보기 ›</a> <a class="btn ghost" href="tel:' + esc(C.phone || '') + '">☎ 전화 문의</a>';
      $('#ck-out').innerHTML = note + out + (b ? '<p><a href="/dog/' + esc(b.slug) + '.html">' + esc(b.n) + ' 여행 가이드 ›</a></p>' : '');
    };
    $('#ck-breed').addEventListener('change', function () { var b = bmap[this.value]; if (b) $('#ck-kg').value = Math.round((b.kg[0] + b.kg[1]) / 2 * 2) / 2; run(); });
    ['#ck-kg', '#ck-n'].forEach(function (s) { $(s).addEventListener('input', run); });
    run();
  }

  /* 5. 짐싸기 체크리스트 */
  var pk = $('#pack-app');
  if (pk) {
    var KEY = 'oka_pack', saved = {};
    try { saved = JSON.parse(store.get(KEY) || '{}'); } catch (e) { }
    var boxes = pk.querySelectorAll('[data-pk]');
    var upd = function () {
      var done = 0; boxes.forEach(function (b) { if (b.checked) done++; });
      $('#pk-fill').style.width = Math.round(done / boxes.length * 100) + '%';
      $('#pk-count').textContent = done + ' / ' + boxes.length + ' 챙김' + (done === boxes.length ? ' — 출발 준비 끝! 🐶' : '');
    };
    boxes.forEach(function (b) {
      b.checked = !!saved[b.dataset.pk];
      b.addEventListener('change', function () { saved[b.dataset.pk] = b.checked; store.set(KEY, JSON.stringify(saved)); upd(); });
    });
    $('#pk-reset').onclick = function () { saved = {}; store.set(KEY, '{}'); boxes.forEach(function (b) { b.checked = false; }); upd(); };
    upd();
  }

  /* 6. 명예의 전당 */
  var hl = $('#hof-list');
  if (hl) {
    if (!C.appsScriptUrl) hl.innerHTML = '<p class="note">준비 중이에요.</p>';
    else fetch(C.appsScriptUrl + '?action=dogs').then(function (r) { return r.json(); }).then(function (j) {
      var L = (j && j.dogs) || [];
      hl.innerHTML = L.length ? L.map(function (d) {
        return '<figure class="hof"><img src="' + esc(d.img) + '" alt="' + esc(d.dog) + ' ' + esc(d.breed) + ' - 오카맨션에 다녀간 강아지" loading="lazy"><figcaption><b>' + esc(d.dog) + '</b>' +
          (d.breed ? ' <span>' + esc(d.breed) + '</span>' : '') + (d.msg ? '<p>' + esc(d.msg) + '</p>' : '') + '<small>' + esc(d.owner) + ' · ' + esc(d.month) + '</small></figcaption></figure>';
      }).join('') : '<p class="note">첫 번째 주인공이 되어 주세요! 아래에서 사진을 올릴 수 있어요.</p>';
    }).catch(function () { hl.innerHTML = '<p class="note">잠시 후 다시 열어 주세요.</p>'; });
  }
  var hf = $('#hof-form');
  if (hf) {
    var shrink = function (file, cb) {
      var r = new FileReader();
      r.onload = function () {
        var im = new Image();
        im.onload = function () {
          var s = Math.min(1, 1280 / Math.max(im.width, im.height)), cv = document.createElement('canvas');
          cv.width = Math.round(im.width * s); cv.height = Math.round(im.height * s);
          cv.getContext('2d').drawImage(im, 0, 0, cv.width, cv.height);
          cb(cv.toDataURL('image/jpeg', 0.82));
        };
        im.onerror = function () { cb(null); };
        im.src = r.result;
      };
      r.readAsDataURL(file);
    };
    hf.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var f = $('#hof-file').files[0], out = $('#hof-msgout'), btn = $('#hof-send');
      if (!f || !$('#hof-ok').checked) { out.textContent = '사진과 동의 체크가 필요해요.'; return; }
      if (!C.appsScriptUrl) { out.textContent = '준비 중이에요.'; return; }
      btn.disabled = true; btn.textContent = '보내는 중…';
      shrink(f, function (data) {
        if (!data) { btn.disabled = false; btn.textContent = '사진 보내기'; out.textContent = '사진을 읽지 못했어요. 다른 사진으로 해 주세요.'; return; }
        var body = JSON.stringify({ dog_submit: 1, dog: $('#hof-dog').value.trim(), breed: $('#hof-breed').value.trim(), msg: $('#hof-msg').value.trim(), owner: $('#hof-owner').value.trim(), image: data });
        fetch(C.appsScriptUrl, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: body })
          .then(function (r) { return r.json(); }).then(function (j) {
            btn.disabled = false; btn.textContent = '사진 보내기';
            if (j.ok) { hf.reset(); out.textContent = '고마워요! 확인 후 명예의 전당에 올려 드릴게요. 🐶'; }
            else out.textContent = j.message || '보내지 못했어요. 잠시 후 다시 해 주세요.';
          }).catch(function () { btn.disabled = false; btn.textContent = '사진 보내기'; out.textContent = '보내지 못했어요. 잠시 후 다시 해 주세요.'; });
      });
    });
  }
})();
