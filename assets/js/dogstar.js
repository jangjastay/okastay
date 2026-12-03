/* 댕댕 스타 카드 — 사진 한 장으로 견종 판별 + 전생 연예인 스타일 카드 + 도감 자동 등록 */
(function () {
  var root = document.getElementById('dogstar'); if (!root) return;
  var C = window.OKA || {}, B = window.DOGSTAR_BREEDS || [], BY = {};
  B.forEach(function (b) { BY[b.slug] = b; });
  var $ = function (s) { return root.querySelector(s); };
  var fileIn = $('#ds-file'), stage = $('#ds-stage'), msg = $('#ds-msg'), form = $('#ds-form'), sel = $('#ds-breed'),
    nameIn = $('#ds-name'), makeBtn = $('#ds-make'), out = $('#ds-out'), cardCv = $('#ds-card'), aiTxt = $('#ds-ai');
  var photo = null, seedBase = 0, models = null;

  // 견종 선택지
  sel.innerHTML = '<option value="mix">믹스견 · 잘 모르겠어요</option>' + B.map(function (b) { return '<option value="' + b.slug + '">' + b.name + '</option>'; }).join('');

  // ImageNet 이름 → 견종
  var MAP = [[/maltese/, 'maltese'], [/toy poodle|miniature poodle/, 'toy-poodle'], [/standard poodle/, 'standard-poodle'], [/pomeranian/, 'pomeranian'],
    [/shih-tzu/, 'shih-tzu'], [/chihuahua/, 'chihuahua'], [/yorkshire/, 'yorkshire-terrier'], [/pembroke|cardigan/, 'welsh-corgi'],
    [/golden retriever/, 'golden-retriever'], [/labrador/, 'labrador-retriever'], [/french bulldog/, 'french-bulldog'], [/beagle/, 'beagle'],
    [/border collie/, 'border-collie'], [/samoyed/, 'samoyed'], [/miniature schnauzer/, 'miniature-schnauzer'], [/\bpug\b/, 'pug'],
    [/cocker spaniel/, 'cocker-spaniel'], [/shetland/, 'shetland-sheepdog'], [/italian greyhound/, 'italian-greyhound'], [/pekinese/, 'pekingese'],
    [/papillon/, 'papillon'], [/siberian husky|eskimo dog/, 'siberian-husky'], [/bedlington/, 'bedlington-terrier'], [/blenheim/, 'cavalier-king-charles-spaniel'],
    [/west highland/, 'west-highland-white-terrier'], [/miniature pinscher/, 'miniature-pinscher'], [/boston bull/, 'boston-terrier'], [/malamute/, 'alaskan-malamute'],
    [/german shepherd/, 'german-shepherd'], [/cairn/, 'cairn-terrier'], [/bernese/, 'bernese-mountain-dog'], [/dalmatian/, 'dalmatian'], [/\bchow\b/, 'chow-chow'],
    [/dingo/, 'jindo'], [/basenji/, 'shiba-inu']];
  var DOGWORD = /terrier|retriever|spaniel|hound|poodle|collie|shepherd|setter|pointer|schnauzer|bulldog|mastiff|corgi|husky|malamute|dingo|basenji|\bpug\b|chihuahua|maltese|pomeranian|shih-tzu|pekinese|papillon|beagle|samoyed|\bchow\b|dalmatian|boxer|great dane|doberman|rottweiler|whippet|greyhound|keeshond|kelpie|briard|malinois|groenendael|komondor|kuvasz|leonberg|newfoundland|pyrenees|saint bernard|sheepdog|eskimo dog|pinscher|griffon|basset|bloodhound|borzoi|wolfhound|saluki|deerhound|redbone|coonhound|foxhound|weimaraner|vizsla|schipperke|lhasa|japanese spaniel|blenheim|bernese|appenzeller|entlebucher|bouvier|boston bull|affenpinscher|toy terrier|brabancon|clumber|brittany|springer|sussex|welsh springer|curly-coated|flat-coated|chesapeake|labrador|golden/;

  function load(src) { return new Promise(function (ok, no) { var s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); }
  function getModels() {
    if (models) return models;
    models = load('https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.20.0/dist/tf.min.js')
      .then(function () { return Promise.all([load('https://cdn.jsdelivr.net/npm/@tensorflow-models/mobilenet@2.1.1/dist/mobilenet.min.js'), load('https://cdn.jsdelivr.net/npm/@tensorflow-models/blazeface@0.1.0/dist/blazeface.min.js')]); })
      .then(function () { return Promise.all([window.mobilenet.load({ version: 2, alpha: 1.0 }), window.blazeface.load()]); })
      .then(function (m) { return { net: m[0], face: m[1] }; });
    models.catch(function () { models = null; });
    return models;
  }
  function say(t, bad) { msg.innerHTML = t; msg.className = 'ds-msg' + (bad ? ' bad' : ''); }

  // 사진 → 캔버스(최대 900px)
  fileIn.addEventListener('change', function () {
    var f = fileIn.files && fileIn.files[0]; if (!f) return;
    out.hidden = true; form.hidden = true; say('사진을 보고 있어요… 🐾');
    var img = new Image(); img.onload = function () {
      var k = Math.min(1, 900 / Math.max(img.width, img.height)), cv = document.createElement('canvas');
      cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
      cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height); URL.revokeObjectURL(img.src);
      analyze(cv);
    };
    img.onerror = function () { say('사진을 열 수 없어요. 다른 사진으로 해 주세요.', true); };
    img.src = URL.createObjectURL(f);
  });

  function analyze(cv) {
    getModels().then(function (m) {
      return Promise.all([m.net.classify(cv, 10), m.face.estimateFaces(cv, false)]);
    }).then(function (r) {
      var preds = r[0], faces = r[1] || [];
      var dogP = preds.filter(function (p) { return DOGWORD.test(p.className.toLowerCase()); });
      var sum = dogP.reduce(function (a, p) { return a + p.probability; }, 0);
      if (sum < 0.2) { say('사진에서 강아지를 찾지 못했어요 😢 강아지 얼굴과 몸이 크게 나오게 다시 찍어 주세요.', true); return; }
      // 사람 얼굴은 자동 모자이크
      var g = cv.getContext('2d');
      faces.forEach(function (f) {
        if (f.probability && f.probability[0] < 0.9) return;
        var x = Math.max(0, f.topLeft[0] - 20), y = Math.max(0, f.topLeft[1] - 30), w = Math.min(cv.width - x, f.bottomRight[0] - f.topLeft[0] + 40), h = Math.min(cv.height - y, f.bottomRight[1] - f.topLeft[1] + 50);
        if (w < 8 || h < 8) return;
        var s = Math.max(6, Math.round(Math.max(w, h) / 9)), t = document.createElement('canvas'); t.width = Math.ceil(w / s); t.height = Math.ceil(h / s);
        t.getContext('2d').drawImage(cv, x, y, w, h, 0, 0, t.width, t.height);
        g.imageSmoothingEnabled = false; g.drawImage(t, 0, 0, t.width, t.height, x, y, w, h); g.imageSmoothingEnabled = true;
      });
      photo = cv;
      // 견종 추정
      var guess = null, conf = 0, raw = dogP[0];
      for (var i = 0; i < dogP.length && !guess; i++) for (var j = 0; j < MAP.length; j++) if (MAP[j][0].test(dogP[i].className.toLowerCase())) { guess = MAP[j][1]; conf = dogP[i].probability / sum; break; }
      sel.value = guess || 'mix';
      aiTxt.innerHTML = guess ? 'AI가 본 견종: <b>' + BY[guess].name + '</b> <small>(' + Math.round(conf * 100) + '% 확신)</small> — 다르면 아래에서 바꿔 주세요.'
        : 'AI가 견종을 확실히 모르겠대요 <small>(' + raw.className.split(',')[0] + ' 느낌)</small> — 아래에서 골라 주세요.';
      seedBase = hashCanvas(cv);
      stage.innerHTML = ''; var pv = document.createElement('img'); pv.src = cv.toDataURL('image/jpeg', 0.8); pv.alt = '올린 강아지 사진'; stage.appendChild(pv);
      say(faces.length ? '사람 얼굴은 자동으로 모자이크했어요.' : '');
      form.hidden = false; nameIn.focus();
    }).catch(function () { say('인공지능을 불러오지 못했어요. 인터넷 연결을 확인하고 다시 해 주세요.', true); });
  }

  function hashCanvas(cv) {
    var t = document.createElement('canvas'); t.width = 16; t.height = 16; t.getContext('2d').drawImage(cv, 0, 0, 16, 16);
    var d = t.getContext('2d').getImageData(0, 0, 16, 16).data, h = 2166136261;
    for (var i = 0; i < d.length; i += 4) { h ^= (d[i] >> 3) * 31 + (d[i + 1] >> 3) * 7 + (d[i + 2] >> 3); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function strHash(s) { var h = 0; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 2654435761); return h >>> 0; }

  var STAR_M = ['국민 남동생 아이돌상', '부드러운 멜로 남주인공상', '카리스마 액션 배우상', '예능 치트키 개그맨상', '꽃미남 K-POP 센터상', '츤데레 재벌 2세 배우상', '감성 발라드 가수상', '훈훈한 국가대표 운동선수상', '천재 프로듀서상', '사극 왕세자 배우상'];
  var STAR_F = ['청순 첫사랑 여배우상', '걸크러시 메인댄서상', '사랑스러운 로코퀸상', '우아한 레드카펫 여배우상', '통통 튀는 예능 MC상', '감성 싱어송라이터상', '도도한 패션모델상', '국민 여동생 아역배우상', '똑 부러지는 앵커상', '사극 공주 배우상'];
  var JOBS = ['조선시대 궁중 수라간 요리사', '임금님 호위 무사', '비단길 대상인', '동네 서당 훈장님', '바닷가 등대지기', '유럽 왕실 제빵사', '마을 우편배달부', '구름 관측 기상학자', '방앗간 사장님', '런던 명탐정', '서커스 곡예사', '파리의 거리 화가', '해적선 선장', '용감한 소방관', '마을 이장님', '왕실 간식 시식관', '산신령 비서', '고깃집 불판 장인'];
  var DREAMS = ['간식 회사 CEO', '공 던지기 국가대표', '세계 낮잠 연구소장', '오카맨션 홍보대사', '전국 산책로 개척자', '수영장 인명구조대장', '구독자 100만 유튜버', '월드투어 아이돌', '미슐랭 3스타 셰프', '달까지 산책하는 우주비행사', '동물병원 원장님', '소파 디자이너', '불멍 전문 캠핑 크리에이터'];
  var SKILLS = [['애교 빔', 120], ['간식 레이더', 90], ['꼬리 프로펠러', 70], ['킁킁 수사', 60], ['베개 점령', 50], ['산책 독촉', 80], ['멍멍 콘서트', 110], ['눈빛 공격', 100], ['발라당 방어', 40], ['개인기 연타', 130]];

  function result() {
    var slug = sel.value, b = BY[slug], name = (nameIn.value || '').trim().slice(0, 10) || '우리 댕댕이';
    var r = rng(seedBase ^ strHash(name + slug));
    var pick = function (a) { return a[Math.floor(r() * a.length)]; };
    var male = r() < 0.5, starsArr = [3, 3.5, 3.5, 4, 4, 4, 4.5, 4.5, 5, 5];
    var stars = pick(starsArr), energy = b ? b.energy : 3;
    var type = energy >= 4 ? { k: '⚡ 에너지', c1: '#f6c445', c2: '#f39a2b' } : energy <= 2 ? { k: '🌙 힐링', c1: '#9fc3e8', c2: '#6f8fc9' } : { k: '💖 애교', c1: '#f7b1c4', c2: '#e2799a' };
    var sk1 = pick(SKILLS), sk2; do { sk2 = pick(SKILLS); } while (sk2 === sk1);
    if (b && /즐기|좋아/.test(b.swim || '') && r() < 0.6) sk2 = ['물놀이 스플래시', 100];
    var size = b ? b.size : '';
    var hp = 10 * Math.round((size === '대형' ? 150 : size === '중형' ? 120 : 90) / 10 + r() * 4);
    return { name: name, slug: slug, b: b, male: male, star: male ? pick(STAR_M) : pick(STAR_F), job: pick(JOBS), age: 7 + Math.floor(r() * 54),
      dream: pick(DREAMS), stars: stars, tier: stars >= 5 ? 'LEGEND' : stars >= 4 ? 'RARE' : 'NORMAL', type: type, sk: [sk1, sk2], hp: hp };
  }

  function rr(g, x, y, w, h, rad) { g.beginPath(); g.moveTo(x + rad, y); g.arcTo(x + w, y, x + w, y + h, rad); g.arcTo(x + w, y + h, x, y + h, rad); g.arcTo(x, y + h, x, y, rad); g.arcTo(x, y, x + w, y, rad); g.closePath(); }
  function fit(g, text, max, size, weight) { var s = size; do { g.font = weight + ' ' + s + 'px "Pretendard Variable", Pretendard, sans-serif'; s--; } while (g.measureText(text).width > max && s > 10); }

  function draw(R) {
    var W = 720, H = 1008, g = cardCv.getContext('2d'); cardCv.width = W; cardCv.height = H;
    var frame = R.tier === 'LEGEND' ? ['#f9e27d', '#d4a017'] : R.tier === 'RARE' ? ['#e6e9ef', '#9aa4b5'] : ['#f2e6c9', '#cdb684'];
    var gr = g.createLinearGradient(0, 0, W, H); gr.addColorStop(0, frame[0]); gr.addColorStop(1, frame[1]);
    rr(g, 0, 0, W, H, 36); g.fillStyle = gr; g.fill();
    var inner = g.createLinearGradient(0, 0, 0, H); inner.addColorStop(0, R.type.c1); inner.addColorStop(1, R.type.c2);
    rr(g, 22, 22, W - 44, H - 44, 24); g.fillStyle = inner; g.fill();
    // 머리줄
    g.fillStyle = '#1d1d1d'; fit(g, R.name, 400, 44, 900); g.textBaseline = 'middle'; g.fillText(R.name, 46, 70);
    g.textAlign = 'right'; g.font = '900 22px "Pretendard Variable", sans-serif'; g.fillText('HP', 600, 74); g.font = '900 44px "Pretendard Variable", sans-serif'; g.fillText(String(R.hp), 676, 70); g.textAlign = 'left';
    g.font = '700 20px "Pretendard Variable", sans-serif'; g.fillStyle = 'rgba(0,0,0,.72)';
    g.fillText(R.type.k + ' 타입 · ' + (R.b ? R.b.name : '믹스견') + (R.b ? ' · ' + R.b.size : ''), 48, 112);
    // 사진 창
    var px = 44, py = 132, pw = W - 88, ph = 430;
    g.save(); rr(g, px - 8, py - 8, pw + 16, ph + 16, 14); g.fillStyle = frame[1]; g.fill(); rr(g, px, py, pw, ph, 10); g.clip();
    var s = Math.max(pw / photo.width, ph / photo.height), dw = photo.width * s, dh = photo.height * s;
    g.drawImage(photo, px + (pw - dw) / 2, py + (ph - dh) / 2.4, dw, dh);
    if (R.tier !== 'NORMAL') { var holo = g.createLinearGradient(px, py, px + pw, py + ph); holo.addColorStop(0, 'rgba(255,255,255,0)'); holo.addColorStop(0.45, 'rgba(255,255,255,.28)'); holo.addColorStop(0.55, 'rgba(255,240,180,.18)'); holo.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = holo; g.fillRect(px, py, pw, ph); }
    g.restore();
    // 정보 띠
    var by = py + ph + 18; rr(g, 44, by, W - 88, 44, 10); g.fillStyle = 'rgba(255,255,255,.65)'; g.fill();
    g.fillStyle = '#333'; var info = R.b ? (R.b.origin + ' · ' + R.b.kg[0] + '~' + R.b.kg[1] + 'kg · 수명 ' + R.b.life) : '세상에 하나뿐인 믹스견 · 정보는 보호자가 제일 잘 알아요';
    fit(g, info, W - 120, 19, 700); g.textAlign = 'center'; g.fillText(info, W / 2, by + 22); g.textAlign = 'left';
    // 전생 정보
    var rows = [['🌟 사람이었다면', R.star + ' (' + (R.male ? '남' : '여') + ')'], ['📜 전생 직업', R.job], ['🎂 사람 나이', R.age + '살'], ['🚀 장래희망', R.dream]];
    var y = by + 66; rows.forEach(function (row) {
      g.font = '800 21px "Pretendard Variable", sans-serif'; g.fillStyle = 'rgba(0,0,0,.6)'; g.fillText(row[0], 50, y);
      g.fillStyle = '#111'; fit(g, row[1], 420, 25, 900); g.fillText(row[1], 236, y); y += 44;
    });
    // 기술
    y += 4; g.strokeStyle = 'rgba(0,0,0,.18)'; g.lineWidth = 2; g.beginPath(); g.moveTo(50, y - 22); g.lineTo(W - 50, y - 22); g.stroke();
    R.sk.forEach(function (k) { g.font = '900 24px "Pretendard Variable", sans-serif'; g.fillStyle = '#111'; g.fillText('◆ ' + k[0], 54, y + 6); g.textAlign = 'right'; g.fillText(String(k[1]), W - 56, y + 6); g.textAlign = 'left'; y += 40; });
    // 별점·등급
    var sy = H - 92; g.font = '900 34px "Pretendard Variable", sans-serif'; var full = Math.floor(R.stars), half = R.stars % 1 ? 1 : 0, txt = '';
    for (var i = 0; i < 5; i++) txt += i < full ? '★' : (i === full && half ? '⯪' : '☆');
    g.fillStyle = '#7a4b00'; g.fillText(txt, 50, sy); g.font = '800 20px "Pretendard Variable", sans-serif'; g.fillStyle = '#222'; g.fillText(R.stars.toFixed(1) + ' / 5.0', 252, sy + 2);
    g.textAlign = 'right'; g.font = '900 26px "Pretendard Variable", sans-serif'; g.fillStyle = R.tier === 'LEGEND' ? '#8a5a00' : R.tier === 'RARE' ? '#3e4a5e' : '#5c4a24'; g.fillText(R.tier, W - 50, sy);
    g.font = '700 16px "Pretendard Variable", sans-serif'; g.fillStyle = 'rgba(0,0,0,.55)'; g.textAlign = 'center';
    g.fillText('OKA MANSION · 댕댕 스타 카드 · okastay.kr', W / 2, H - 46); g.textAlign = 'left'; g.textBaseline = 'alphabetic';
  }

  makeBtn.addEventListener('click', function () {
    if (!photo) return;
    var R = result();
    (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(function () {
      draw(R); out.hidden = false; out.scrollIntoView({ behavior: 'smooth', block: 'start' });
      $('#ds-detail').innerHTML = R.b ? ('<b>' + R.b.name + '</b> · ' + R.b.size + ' · ' + R.b.kg[0] + '~' + R.b.kg[1] + 'kg · 수명 ' + R.b.life + '<br>' + (R.b.traits || []).slice(0, 2).join(' · ') + ' <a href="/dog/' + R.b.slug + '.html">견종 정보 더 보기 ›</a>') : '믹스견은 견종 정보 대신 보호자가 제일 잘 알아요 💛';
      if ($('#ds-post').checked) post(R);
    });
  });

  function post(R) {
    var st = $('#ds-posted'); st.textContent = '도감에 올리는 중…';
    var t = document.createElement('canvas'); t.width = 540; t.height = 756; t.getContext('2d').drawImage(cardCv, 0, 0, 540, 756);
    var vid = ''; try { vid = localStorage.getItem('oka_vid') || ''; } catch (e) { }
    var body = JSON.stringify({ dog_card: 1, vid: vid, name: R.name, breed: R.b ? R.b.name : '믹스견', tier: R.tier, stars: R.stars, image: t.toDataURL('image/jpeg', 0.86) });
    if (!C.appsScriptUrl) { st.textContent = ''; return; }
    fetch(C.appsScriptUrl, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: body })
      .then(function (r) { return r.json(); }).then(function (j) { st.textContent = j.ok ? '✅ 댕댕 카드 도감에 올라갔어요!' : (j.message || '도감 등록에 실패했어요.'); if (j.ok) loadBoard(0); })
      .catch(function () { st.textContent = '도감 등록에 실패했어요. 잠시 후 다시 해 주세요.'; });
  }

  $('#ds-save').addEventListener('click', function () {
    var a = document.createElement('a'); a.download = 'oka-dog-card.jpg'; a.href = cardCv.toDataURL('image/jpeg', 0.92); a.click();
  });
  $('#ds-share').addEventListener('click', function () {
    cardCv.toBlob(function (bl) {
      var f = new File([bl], 'oka-dog-card.jpg', { type: 'image/jpeg' });
      if (navigator.canShare && navigator.canShare({ files: [f] })) navigator.share({ files: [f], title: '우리 댕댕이 스타 카드', text: '전생에 연예인이었대요 🐶 okastay.kr/fun/dog-star.html' }).catch(function () { });
      else { var a = document.createElement('a'); a.download = 'oka-dog-card.jpg'; a.href = URL.createObjectURL(bl); a.click(); }
    }, 'image/jpeg', 0.92);
  });
  $('#ds-again').addEventListener('click', function () { fileIn.value = ''; fileIn.click(); });

  // 도감(게시판)
  var board = document.getElementById('ds-board'), more = document.getElementById('ds-more'), page = 0;
  function loadBoard(p) {
    if (!board || !C.appsScriptUrl) return;
    fetch(C.appsScriptUrl + '?action=dogcards&p=' + p).then(function (r) { return r.json(); }).then(function (j) {
      var html = (j.cards || []).map(function (c) {
        return '<figure class="ds-c"><img src="' + c.img + '" alt="' + String(c.name).replace(/"/g, '') + ' 댕댕 스타 카드" loading="lazy"><figcaption><b>' + escapeH(c.name) + '</b><span>' + escapeH(c.breed) + ' · ' + escapeH(c.when) + '</span></figcaption></figure>';
      }).join('');
      if (p === 0) board.innerHTML = html || '<p class="note">아직 카드가 없어요. 첫 번째 주인공이 되어 주세요! 🐶</p>'; else board.insertAdjacentHTML('beforeend', html);
      page = p; document.getElementById('ds-count').textContent = j.total ? '지금까지 ' + j.total + '마리' : '';
      more.hidden = (p + 1) * 24 >= (j.total || 0);
    }).catch(function () { });
  }
  function escapeH(s) { return String(s || '').replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  if (more) more.addEventListener('click', function () { loadBoard(page + 1); });
  loadBoard(0);
})();
