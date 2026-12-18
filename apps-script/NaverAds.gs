/**
 * 네이버 검색광고 매일 리포트 (조회 전용)
 *
 * 하는 일 (매일 아침 7시, 전날 실적)
 *  1) 캠페인·키워드·검색어 실적을 네이버 검색광고 API에서 "읽기만" 한다. 광고 설정은 절대 바꾸지 않는다.
 *  2) 공통 작업함 시트 '일일지표' 탭에 하루 합계(노출·클릭·CTR·광고비·예약신청·확정·예약당 광고비)를 적는다.
 *  3) '광고상세' 탭에 캠페인·키워드·검색어별 실적을 쌓는다.
 *  4) 예약과 상관없어 보이는 검색어를 '승인대기' 탭에 "제외 검색어 후보"로 올린다 (실제 제외는 사장님이 직접).
 *
 * 설치 (기존 예약 Apps Script 프로젝트에 파일 하나 추가)
 *  - 왼쪽 '파일' 옆 + → 스크립트 → 이름 '네이버광고' → 이 파일 전체를 붙여넣기 → 저장
 *  - 프로젝트 설정(톱니바퀴) → 스크립트 속성에 아래 3개를 직접 입력 (코드·채팅에 키를 적지 말 것)
 *      NAVER_API_KEY      : 액세스라이선스
 *      NAVER_SECRET_KEY   : 비밀키
 *      NAVER_CUSTOMER_ID  : 3482762
 *  - 위쪽 함수 선택에서 naverAdsSetup 선택 → 실행 (한 번만). 이후 매일 아침 자동.
 */

var NAD_WORKBOX_ID = '1_PvqndJC_OEqAAZr_EO4EjNqWQvDAuXt_y29AJDv-lI'; // 공통 작업함 (GPT→Claude 작업함)
var NAD_BASE = 'https://api.searchad.naver.com';
var NAD_TZ = 'Asia/Seoul';
var NAD_DETAIL = '광고상세';

// 예약과 관련 있다고 보는 말 (하나라도 있으면 정상 검색어로 봄)
var NAD_GOOD = /펜션|숙소|숙박|애견|반려|강아지|댕댕|멍멍|애완|견|독채|풀빌라|온수풀|수영장|스파|사우나|글램핑|캠핑|청주|미원|오창|오송|세종|충북|충청|괴산|보은|증평|대전|오카|스테이|여행|1박|2박|루프탑|바베큐|바비큐|키즈|아이|가족|커플|단체|워크샵|불멍|여름|겨울|휴가|주말/;
// 예약과 관련 없을 가능성이 큰 말 (있으면 후보)
var NAD_BAD = /알바|채용|구인|분양|입양|중고|월세|전세|매매|부동산|분양가|병원|동물병원|미용|용품|사료|간식|호텔링|유치원|훈련|맛집|카페|무료|가격비교|하는법|뜻|만들기|도안|그림|노래|게임|영화|드라마|웹툰/;

/** 한 번만 실행: 연결 확인 + 매일 아침 7시 자동 실행 예약 + 어제 리포트 바로 한 번 */
function naverAdsSetup() {
  var c = nadCreds_();
  var camps = nadGet_('/ncc/campaigns', {});
  Logger.log('네이버 연결 성공: 캠페인 ' + camps.length + '개 (고객 ID ' + c.customer + ')');
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'naverAdsDaily') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('naverAdsDaily').timeBased().everyDays(1).atHour(7).inTimezone(NAD_TZ).create();
  Logger.log('매일 오전 7시 자동 실행 예약 완료');
  naverAdsDaily();
}

/** 매일 자동 실행: 전날 실적 기록 */
function naverAdsDaily() { naverAdsReport_(nadYesterday_()); }

/** 원하는 날짜 다시 받기 (편집기에서 날짜만 바꿔 실행) */
function naverAdsRerun() { naverAdsReport_('2026-12-17'); }

function naverAdsReport_(day) {
  var book = SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('WORKBOX_SHEET_ID') || NAD_WORKBOX_ID);

  // 1) 구조 읽기: 캠페인 → 광고그룹 → 키워드
  var camps = nadGet_('/ncc/campaigns', {}), campName = {}, grpName = {}, grpCamp = {}, kws = [];
  camps.forEach(function (c) { campName[c.nccCampaignId] = c.name; });
  camps.forEach(function (c) {
    nadGet_('/ncc/adgroups', { nccCampaignId: c.nccCampaignId }).forEach(function (g) {
      grpName[g.nccAdgroupId] = g.name; grpCamp[g.nccAdgroupId] = c.nccCampaignId;
      nadGet_('/ncc/keywords', { nccAdgroupId: g.nccAdgroupId }).forEach(function (k) {
        kws.push({ id: k.nccKeywordId, kw: k.keyword, grp: g.nccAdgroupId });
      });
    });
  });

  // 2) 실적 읽기
  var campStat = nadStats_(Object.keys(campName), day);
  var grpStat = nadStats_(Object.keys(grpName), day);
  var kwStat = nadStats_(kws.map(function (k) { return k.id; }), day);
  var tot = { imp: 0, clk: 0, cost: 0 };
  Object.keys(campName).forEach(function (id) { var s = campStat[id]; if (s) { tot.imp += s.imp; tot.clk += s.clk; tot.cost += s.cost; } });

  var terms = [];
  try { terms = nadSearchTerms_(day); } catch (e) { Logger.log('검색어 보고서 실패(나머지는 정상 기록): ' + e.message); }
  var kwGot = Object.keys(kwStat).length, kwImp = kws.filter(function (k) { return kwStat[k.id] && kwStat[k.id].imp; }).length;
  Logger.log('점검: 광고그룹 ' + Object.keys(grpName).length + '개, 키워드 실적 응답 ' + kwGot + '개 중 노출 있는 키워드 ' + kwImp + '개');

  // 3) 예약 (예약 시트 '예약신청')
  var res = nadBookings_(day);

  // 4) 일일지표 (같은 날짜 있으면 덮어쓰기, K·L열 목표값은 안 건드림)
  var sh = book.getSheetByName('일일지표') || book.insertSheet('일일지표');
  if (!sh.getRange(1, 1).getValue()) sh.getRange(1, 1, 1, 9).setValues([['날짜', '노출', '클릭', 'CTR', '광고비(원)', '예약신청', '확정예약', '예약당 광고비(원)', '메모']]);
  var top = Object.keys(campName).map(function (id) { return [campName[id], campStat[id] || { imp: 0, clk: 0, cost: 0 }]; })
    .filter(function (x) { return x[1].imp > 0; }).sort(function (a, b) { return b[1].cost - a[1].cost; })
    .map(function (x) { return x[0] + ' ' + x[1].clk + '클릭/' + Math.round(x[1].cost) + '원'; }).join(', ');
  var row = [day, tot.imp, tot.clk, tot.imp ? Math.round(tot.clk / tot.imp * 10000) / 100 + '%' : '', Math.round(tot.cost),
    res.req, res.ok, res.ok ? Math.round(tot.cost / res.ok) : '', '자동(네이버 API, VAT 포함) ' + top];
  var last = sh.getLastRow(), at = 0;
  if (last >= 2) sh.getRange(2, 1, last - 1, 1).getDisplayValues().forEach(function (r, i) { if (r[0] === day) at = i + 2; });
  if (!at) { at = 2; while (at <= Math.max(last, 1) && sh.getRange(at, 1).getValue() !== '') at++; }
  sh.getRange(at, 1, 1, 9).setValues([row]);
  sh.getRange(at, 1).setNumberFormat('@').setValue(day);

  // 5) 광고상세 (그날 줄 지우고 다시 쓰기)
  var det = book.getSheetByName(NAD_DETAIL) || book.insertSheet(NAD_DETAIL);
  var head = ['날짜', '구분', '캠페인', '광고그룹', '키워드/검색어', '노출', '클릭', 'CTR', '광고비(원)', 'CPC(원)'];
  if (!det.getRange(1, 1).getValue()) { det.getRange(1, 1, 1, head.length).setValues([head]).setFontWeight('bold'); det.setFrozenRows(1); }
  var dl = det.getLastRow();
  if (dl >= 2) { var dv = det.getRange(2, 1, dl - 1, 1).getDisplayValues(); for (var i = dv.length - 1; i >= 0; i--) if (dv[i][0] === day) det.deleteRow(i + 2); }
  var rows = [];
  function line(kind, camp, grp, name, s) {
    rows.push([day, kind, camp || '', grp || '', name || '', s.imp, s.clk, s.imp ? Math.round(s.clk / s.imp * 10000) / 100 + '%' : '',
      Math.round(s.cost), s.clk ? Math.round(s.cost / s.clk) : '']);
  }
  Object.keys(campName).forEach(function (id) { var s = campStat[id]; if (s && s.imp) line('캠페인', campName[id], '', '', s); });
  Object.keys(grpName).forEach(function (id) { var s = grpStat[id]; if (s && s.imp) line('광고그룹', campName[grpCamp[id]], grpName[id], '', s); });
  kws.forEach(function (k) { var s = kwStat[k.id]; if (s && s.imp) line('키워드', campName[grpCamp[k.grp]], grpName[k.grp], k.kw, s); });
  terms.sort(function (a, b) { return b.imp - a.imp; }).forEach(function (t) { line('검색어', campName[t.camp], grpName[t.grp], t.term, t); });
  if (rows.length) {
    det.getRange(det.getLastRow() + 1, 1, rows.length, head.length).setValues(rows);
    det.getRange(det.getLastRow() - rows.length + 1, 1, rows.length, 1).setNumberFormat('@');
  }

  // 6) 제외 검색어 후보 → 승인대기 (이미 올라간 검색어는 다시 안 올림)
  var cands = terms.filter(function (t) { return (t.clk > 0 || t.cost > 0) && (NAD_BAD.test(t.term) || !NAD_GOOD.test(t.term)); });
  var added = 0;
  if (cands.length) {
    var ap = book.getSheetByName('승인대기') || book.insertSheet('승인대기');
    var seen = {};
    if (ap.getLastRow() >= 2) ap.getRange(2, 3, ap.getLastRow() - 1, 1).getValues().forEach(function (r) { seen[String(r[0])] = 1; });
    var today = Utilities.formatDate(new Date(), NAD_TZ, 'yyyy-MM-dd');
    cands.forEach(function (t) {
      var item = '네이버 제외 검색어 후보: "' + t.term + '"';
      if (seen[item]) return; seen[item] = 1;
      ap.appendRow([today, '네이버 검색광고', item,
        (campName[t.camp] || '') + ' / ' + (grpName[t.grp] || '') + ' 광고그룹에 제외 검색어로 추가 (' + day + ' 노출 ' + t.imp + ', 클릭 ' + t.clk + ', 광고비 ' + Math.round(t.cost) + '원). 승인하면 사장님이 광고시스템에서 직접 추가',
        '예 (제외 해제하면 원래대로)', 'Claude 자동 리포트', '', '', '']);
      added++;
    });
  }
  Logger.log(day + ' 기록 완료: 노출 ' + tot.imp + ', 클릭 ' + tot.clk + ', 광고비 ' + Math.round(tot.cost) + '원, 키워드 ' + kws.length + '개, 검색어 ' + terms.length + '개, 제외 후보 ' + added + '개');
}

// ───────── 네이버 API (읽기 전용) ─────────

function nadCreds_() {
  var p = PropertiesService.getScriptProperties();
  var c = { key: (p.getProperty('NAVER_API_KEY') || '').trim(), secret: (p.getProperty('NAVER_SECRET_KEY') || '').trim(), customer: (p.getProperty('NAVER_CUSTOMER_ID') || '').trim() };
  if (!c.key || !c.secret || !c.customer) throw new Error('프로젝트 설정 → 스크립트 속성에 NAVER_API_KEY, NAVER_SECRET_KEY, NAVER_CUSTOMER_ID 세 개를 먼저 넣어주세요.');
  return c;
}

function nadHeaders_(method, path) {
  var c = nadCreds_(), ts = String(Date.now());
  var sig = Utilities.base64Encode(Utilities.computeHmacSha256Signature(ts + '.' + method + '.' + path, c.secret, Utilities.Charset.UTF_8));
  return { 'X-Timestamp': ts, 'X-API-KEY': c.key, 'X-Customer': c.customer, 'X-Signature': sig };
}

function nadFetch_(method, path, query, body) {
  var qs = Object.keys(query || {}).map(function (k) { return encodeURIComponent(k) + '=' + encodeURIComponent(query[k]); }).join('&');
  for (var tries = 0; tries < 4; tries++) {
    var opt = { method: method.toLowerCase(), headers: nadHeaders_(method, path), muteHttpExceptions: true };
    if (body) { opt.contentType = 'application/json'; opt.payload = JSON.stringify(body); }
    var r = UrlFetchApp.fetch(NAD_BASE + path + (qs ? '?' + qs : ''), opt), code = r.getResponseCode();
    if (code === 429 || code >= 500) { Utilities.sleep(1000 * (tries + 1)); continue; }
    if (code >= 300) throw new Error('네이버 API ' + method + ' ' + path + ' 오류 ' + code + ': ' + r.getContentText().slice(0, 300));
    var t = r.getContentText();
    return t ? JSON.parse(t) : null;
  }
  throw new Error('네이버 API 응답 없음: ' + path);
}

function nadGet_(path, query) { return nadFetch_('GET', path, query) || []; }

/** id 목록의 하루 실적 → { id: {imp, clk, cost} } */
function nadStats_(ids, day) {
  var out = {}, fields = JSON.stringify(['impCnt', 'clkCnt', 'salesAmt']), range = JSON.stringify({ since: day, until: day });
  function put(list) { (list || []).forEach(function (d) { out[d.id] = { imp: Number(d.impCnt || 0), clk: Number(d.clkCnt || 0), cost: Number(d.salesAmt || 0) }; }); }
  for (var i = 0; i < ids.length; i += 50) {
    var chunk = ids.slice(i, i + 50);
    try {
      var res = nadGet_('/stats', { ids: chunk.join(','), fields: fields, timeRange: range }) || {};
      if (!res.data) Logger.log('점검: /stats 응답 모양 ' + JSON.stringify(res).slice(0, 300));
      put(res.data);
    }
    catch (e) { chunk.forEach(function (id) { put((nadGet_('/stats', { id: id, fields: fields, timeRange: range }) || {}).data); }); }
  }
  return out;
}

/** 검색어 보고서(EXPKEYWORD): 실제로 사람들이 친 검색어별 실적 */
function nadSearchTerms_(day) {
  var formats = [day.replace(/-/g, ''), day + 'T00:00:00Z', day + 'T00:00:00.000+09:00'], job = null;
  for (var f = 0; f < formats.length; f++) {
    try { job = nadFetch_('POST', '/stat-reports', {}, { reportTp: 'EXPKEYWORD', statDt: formats[f] }); }
    catch (e) { Logger.log('점검: 검색어 보고서 요청(' + formats[f] + ') 거절 ' + e.message.slice(0, 200)); continue; }
    var started = Date.now();
    while (job.status !== 'BUILT' && job.status !== 'NONE') {
      if (job.status === 'FAILED' || Date.now() - started > 240000) break;
      Utilities.sleep(3000);
      job = nadFetch_('GET', '/stat-reports/' + job.reportJobId, {});
    }
    Logger.log('점검: 검색어 보고서(' + formats[f] + ') 상태 ' + job.status);
    if (job.status === 'BUILT') break;
  }
  if (!job || job.status !== 'BUILT') return [];
  var url = job.downloadUrl, path = url.replace(/^https?:\/\/[^\/]+/, '').split('?')[0];
  var blob = UrlFetchApp.fetch(url, { headers: nadHeaders_('GET', path), muteHttpExceptions: true }).getBlob();
  var bytes = blob.getBytes();
  if (bytes.length > 1 && (bytes[0] & 255) === 0x1f && (bytes[1] & 255) === 0x8b) blob = Utilities.ungzip(blob.setContentType('application/x-gzip'));
  var text = blob.getDataAsString('UTF-8'), agg = {};
  Logger.log('점검: 검색어 보고서 ' + text.split(/\r?\n/).length + '줄, 첫 줄 열 ' + text.split(/\r?\n/)[0].split('\t').length + '개: ' + text.split(/\r?\n/)[0].slice(0, 200));
  // 열 순서: 날짜, 고객ID, 캠페인ID, 광고그룹ID, 검색어, 매체코드, PC/모바일, (검색유형), 노출, 클릭, 비용 ...
  text.split(/\r?\n/).forEach(function (ln) {
    var c = ln.split('\t'); if (c.length < 10) return;
    var b = c.length >= 12 ? 8 : 7, key = c[2] + '|' + c[3] + '|' + c[4];
    var o = agg[key] || (agg[key] = { camp: c[2], grp: c[3], term: c[4], imp: 0, clk: 0, cost: 0 });
    o.imp += Number(c[b]) || 0; o.clk += Number(c[b + 1]) || 0; o.cost += Number(c[b + 2]) || 0; // 같은 검색어가 여러 줄이면 합침
  });
  return Object.keys(agg).map(function (k) { return agg[k]; });
}

// ───────── 예약 시트 ─────────

/** '오카맨션 예약' 시트에서 그날 접수된 예약신청 수와 그중 확정 수 */
function nadBookings_(day) {
  var out = { req: '', ok: '' };
  try {
    var ss = typeof book_ === 'function' ? book_() : null, sh = ss && ss.getSheetByName('예약신청');
    if (!sh || sh.getLastRow() < 2) return out;
    var req = 0, ok = 0;
    sh.getRange(2, 1, sh.getLastRow() - 1, 2).getValues().forEach(function (r) {
      var d = r[0] instanceof Date ? Utilities.formatDate(r[0], NAD_TZ, 'yyyy-MM-dd') : String(r[0]).slice(0, 10);
      if (d !== day) return;
      req++; if (String(r[1]) === '확정') ok++;
    });
    out.req = req; out.ok = ok;
  } catch (e) { Logger.log('예약 시트 읽기 실패: ' + e.message); }
  return out;
}

function nadYesterday_() { return Utilities.formatDate(new Date(Date.now() - 86400000), NAD_TZ, 'yyyy-MM-dd'); }
