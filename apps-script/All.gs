// 붙여넣기용 전체본: Code.gs + NaverAds.gs (Code.gs 전체를 이것으로 바꾸면 됨). 수정은 원본 두 파일에서.
/**
 * 오카맨션 예약 신청 저장소 (구글 스프레드시트 + Apps Script)
 *
 * 하는 일
 *  1) 홈페이지 예약 신청을 '예약신청' 시트에 한 줄씩 저장하고 사장님께 메일 알림
 *  2) 홈페이지 달력에 마감 날짜를 알려줌  (예약신청 + 막기 시트 + 에어비앤비 iCal)
 *  3) 에어비앤비가 가져갈 수 있도록 홈페이지 확정 예약을 iCal로 내보냄
 *
 * 설치 방법은 docs/SETUP.md 의 "4. 예약 신청 시트 연결" 참고.
 */

var NOTIFY_EMAIL = '';            // 비우면 시트 주인 메일로 알림
var SHEET_REQ = '예약신청';
var SHEET_BLOCK = '막기';
var SHEET_ICAL = 'iCal';
var SHEET_ICAL_CACHE = 'iCal가져옴';
var HEAD_REQ = ['접수시각', '상태', '구분', '객실/상품', 'ID', '체크인', '체크아웃', '시간', '동반', '성인', '어린이', '36개월미만',
  '소형견', '대형견', '옵션', '이름', '연락처', '요청사항', '예상금액', '관리메모', '문자발송'];
var SHEET_SET = '설정';
var SHEET_STAFF = '직원';
var SHEET_DOGS = '댕댕이';
var STATUS = ['신청', '입금대기', '확정', '취소'];

/** 시트 찾기: 시트에서 연 스크립트면 그 시트, 따로 만든 스크립트면 '오카맨션 예약' 시트를 새로 만들어 기억 */
function book_() {
  var ss = SpreadsheetApp.getActive();
  if (ss) return ss;
  var props = PropertiesService.getScriptProperties(), id = props.getProperty('SHEET_ID');
  if (id) return SpreadsheetApp.openById(id);
  ss = SpreadsheetApp.create('오카맨션 예약');
  props.setProperty('SHEET_ID', ss.getId());
  return ss;
}

/** 처음 한 번 실행: 시트와 머리글, 30분마다 에어비앤비 동기화 예약을 만든다 */
function setup() {
  var ss = book_();
  ensure_(ss, SHEET_REQ, HEAD_REQ);
  ensure_(ss, SHEET_BLOCK, ['ID(객실/상품)', '시작일', '종료일(체크아웃일, 비우면 하루)', '사유(야놀자·여기어때·네이버·전화 등)']);
  ensure_(ss, SHEET_ICAL, ['ID(객실)', '에어비앤비 iCal 주소']);
  ensure_(ss, SHEET_ICAL_CACHE, ['ID', '날짜', '가져온 시각']);
  ensure_(ss, SHEET_DOGS, ['접수시각', '승인(Y/N)', '강아지 이름', '견종', '한마디', '보호자', '사진 ID']);
  ensure_(ss, SHEET_STAFF, ['이름', '비밀번호(8자 이상)', '권한(전체/보기)', '사용(Y/N)']);
  var set = ensure_(ss, SHEET_SET, ['항목', '값', '설명']);
  var old = set.getDataRange().getValues();
  for (var i = old.length - 1; i >= 1; i--) if (/^문자_|^자동문자 사용$/.test(String(old[i][0]))) set.deleteRow(i + 1); // 예전 문자용 항목 정리
  var have = {}; set.getDataRange().getValues().forEach(function (r) { have[r[0]] = 1; });
  SETTINGS_.forEach(function (r) { if (!have[r[0]]) set.appendRow(r); });
  var reqSh = ss.getSheetByName(SHEET_REQ);
  if (!reqSh.getRange(1, 21).getValue()) reqSh.getRange(1, 21).setValue('문자발송').setFontWeight('bold');
  var req = ss.getSheetByName(SHEET_REQ);
  var rule = SpreadsheetApp.newDataValidation().requireValueInList(STATUS, true).build();
  req.getRange('B2:B').setDataValidation(rule);
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'syncIcal') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncIcal').timeBased().everyMinutes(30).create();
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'onStatusEdit') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('onStatusEdit').forSpreadsheet(ss).onEdit().create();
  setupReminders();
  var s1 = ss.getSheetByName('Sheet1') || ss.getSheetByName('시트1');
  if (s1 && ss.getSheets().length > 1 && s1.getLastRow() === 0) ss.deleteSheet(s1);
  Logger.log('예약 시트 주소: ' + ss.getUrl());
}

function ensure_(ss, name, head) {
  var sh = ss.getSheetByName(name) || ss.insertSheet(name);
  if (sh.getLastRow() === 0) { sh.appendRow(head); sh.setFrozenRows(1); sh.getRange(1, 1, 1, head.length).setFontWeight('bold'); }
  return sh;
}

// 별도 마이그레이션: 기존 A~U 열과 고객 데이터는 건드리지 않는다.
var ATTR_HEAD = ['예약유입', '실제입금액'];
var ATTR_SOURCES = ['ChatGPT(일반)','ChatGPT 광고','Perplexity','Gemini','Claude','Copilot','Grok','뮤즈(메타)','피클','DeepSeek','뤼튼','구글','구글 광고','구글 비즈니스','네이버','네이버 검색','네이버 블로그','네이버 플레이스','네이버 지도','빙','인스타그램','페이스북','유튜브','당근','카카오','다음','앱(홈 화면)','직접','기타','미분류'];
function attributionReady_(sh) {
  if (!sh || sh.getMaxColumns() < 23) return false;
  var h = sh.getRange(1, 22, 1, 2).getValues()[0];
  return h[0] === ATTR_HEAD[0] && h[1] === ATTR_HEAD[1];
}
function setupAttribution() {
  var sh = book_().getSheetByName(SHEET_REQ);
  if (!sh) throw new Error('기존 예약신청 시트를 확인하세요.');
  if (attributionReady_(sh)) return;
  if (sh.getLastColumn() > 21) throw new Error('V열 이후 기존 데이터가 있습니다. 덮어쓰지 않습니다.');
  if (sh.getMaxColumns() < 23) sh.insertColumnsAfter(sh.getMaxColumns(), 23 - sh.getMaxColumns());
  sh.getRange(1, 22, 1, 2).setValues([ATTR_HEAD]).setFontWeight('bold');
  sh.getRange('W2:W').setNumberFormat('#,##0');
}
function cleanSource_(v) {
  return ATTR_SOURCES.indexOf(v) >= 0 ? v : '미분류';
}
function channelSales_(rows, since) {
  var out = Object.create(null);
  rows.forEach(function(r) {
    if (!(r[0] instanceof Date) || d_(r[0]) < since) return;
    var src = cleanSource_(r[21]), a = out[src] || (out[src] = {source:src, requests:0, confirmed:0, paidKnown:0, paidMissing:0, revenue:0});
    a.requests++;
    if (r[1] !== '확정') return;
    a.confirmed++;
    var amount = r[22];
    if (typeof amount === 'number' && isFinite(amount) && amount >= 0) { a.paidKnown++; a.revenue += amount; }
    else a.paidMissing++;
  });
  return Object.keys(out).map(function(k){return out[k];}).sort(function(a,b){return b.revenue-a.revenue || b.requests-a.requests;});
}

function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function d_(v) {
  if (v instanceof Date) return Utilities.formatDate(v, 'Asia/Seoul', 'yyyy-MM-dd');
  return String(v || '').trim().replace(/\./g, '-').slice(0, 10);
}
function nextDay_(s) { var d = new Date(s + 'T00:00:00+09:00'); d.setDate(d.getDate() + 1); return d_(d); }
function nights_(from, to) { // from 포함, to 미포함
  var out = [], s = from; if (!to || to <= from) to = nextDay_(from);
  for (var i = 0; s < to && i < 400; i++) { out.push(s); s = nextDay_(s); }
  return out;
}

/** 날짜별 마감 목록 { rooms: {id:[날짜]}, day: {id:[날짜]} } */
function blocked_() {
  var ss = book_(), rooms = {}, day = {};
  var add = function (bag, id, dates) { bag[id] = bag[id] || {}; dates.forEach(function (x) { bag[id][x] = 1; }); };
  var req = ss.getSheetByName(SHEET_REQ).getDataRange().getValues().slice(1);
  req.forEach(function (r) {
    if (r[1] === '취소') return;
    if (r[2] === '숙박') add(rooms, r[4], nights_(d_(r[5]), d_(r[6])));
  });
  ss.getSheetByName(SHEET_BLOCK).getDataRange().getValues().slice(1).forEach(function (r) {
    if (!r[0] || !r[1]) return;
    var id = String(r[0]).trim(), ds = nights_(d_(r[1]), r[2] ? d_(r[2]) : '');
    add(rooms, id, ds); add(day, id, ds);
  });
  ss.getSheetByName(SHEET_ICAL_CACHE).getDataRange().getValues().slice(1).forEach(function (r) { if (r[0]) add(rooms, r[0], [d_(r[1])]); });
  var flat = function (bag) { var o = {}; Object.keys(bag).forEach(function (k) { o[k] = Object.keys(bag[k]).sort(); }); return o; };
  return { rooms: flat(rooms), day: flat(day), updated: new Date().toISOString() };
}

function doGet(e) {
  var a = (e && e.parameter.action) || 'avail';
  if (a === 'ical') return icalOut_(e.parameter.room);
  if (a === 'dogs') return json_({ dogs: dogsPublic_() });
  if (a === 'igmedia') return json_(igMedia_());
  if (a === 'dogcards') return json_(cardsPublic_(+e.parameter.p || 0));
  return json_(blocked_());
}

function doPost(e) {
  try { var h = JSON.parse(e.postData.contents); if (h && h.hit) return json_(hit_(h)); } catch (x) { }
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var d = JSON.parse(e.postData.contents);
    if (d.admin) return json_(admin_(d));
    if (d.dog_submit) return json_(dogSubmit_(d));
    if (d.dog_card) return json_(cardSubmit_(d));
    if (!d.name || !d.phone || !d.checkin) return json_({ ok: false, message: '필수 항목이 비었어요.' });
    var sh = book_().getSheetByName(SHEET_REQ);
    // 같은 사람이 10분 안에 같은 날짜로 다시 보낸 것은 한 번만 저장
    var rows = sh.getDataRange().getValues().slice(1), now = new Date();
    for (var i = rows.length - 1; i >= 0 && i >= rows.length - 30; i--) {
      var r = rows[i];
      if (r[16] === d.phone && d_(r[5]) === d.checkin && r[4] === d.itemId && now - new Date(r[0]) < 600000) return json_({ ok: true, dup: true });
    }
    if (d.type === '숙박') {
      var bl = (blocked_().rooms[d.itemId] || []);
      var clash = nights_(d.checkin, d.checkout).filter(function (x) { return bl.indexOf(x) >= 0; });
      if (clash.length) return json_({ ok: false, message: clash.join(', ') + ' 은(는) 이미 마감됐어요. 다른 날짜나 객실을 골라주세요.' });
    }
    var withMap = { kids: '아이', pet: '반려견', all: '가족 모두' };
    var bookingRow = [now, '신청', d.type, d.item, d.itemId, d.checkin, d.checkout || '', d.time || '', withMap[d.with] || d.with,
      +d.adults || 0, +d.kids || 0, +d.infants || 0, +d.dogs || 0, +d.bigdogs || 0, d.addons || '', d.name, "'" + d.phone, d.memo || '', d.estimate || '', ''];
    if (attributionReady_(sh)) bookingRow.push('', cleanSource_(d.source), '');
    sh.appendRow(bookingRow);
    try { notifyGuest_(sh, sh.getLastRow(), '신청'); } catch (e2) { }
    try { notifyOwner_(d); } catch (e3) { }
    var to = NOTIFY_EMAIL || Session.getEffectiveUser().getEmail();
    if (to) MailApp.sendEmail(to, '[오카맨션] 새 예약 신청 — ' + d.name + ' ' + d.checkin + ' ' + d.item,
      [d.type + ' · ' + d.item, d.checkin + (d.checkout ? ' ~ ' + d.checkout : '') + ' ' + (d.time || ''),
        '성인 ' + d.adults + ' / 어린이 ' + d.kids + ' / 36개월 미만 ' + d.infants + ' / 소형견 ' + d.dogs + ' / 대형견 ' + d.bigdogs,
        '옵션: ' + (d.addons || '-'), '예상 금액: ' + d.estimate, d.name + ' ' + d.phone, '요청: ' + (d.memo || '-'),
        '', '관리자 화면: https://okastay.kr/admin/', '→ 날짜 확인 후 "입금대기" → 입금 확인 후 "확정"을 누르면 손님에게 카톡이 자동 발송돼요.'].join('\n'));
    return json_({ ok: true });
  } catch (err) {
    return json_({ ok: false, message: '접수 중 오류가 났어요. 전화로 문의해주세요.' });
  } finally { lock.releaseLock(); }
}

/** 에어비앤비 iCal → 'iCal가져옴' 시트 (30분마다 자동) */
function syncIcal() {
  var ss = book_(), out = [], stamp = new Date();
  ss.getSheetByName(SHEET_ICAL).getDataRange().getValues().slice(1).forEach(function (r) {
    var id = String(r[0] || '').trim(), url = String(r[1] || '').trim();
    if (!id || !url) return;
    try {
      var txt = UrlFetchApp.fetch(url, { muteHttpExceptions: true }).getContentText();
      txt.split('BEGIN:VEVENT').slice(1).forEach(function (ev) {
        var s = (ev.match(/DTSTART(?:;VALUE=DATE)?:(\d{8})/) || [])[1], en = (ev.match(/DTEND(?:;VALUE=DATE)?:(\d{8})/) || [])[1];
        if (!s) return;
        var f = function (x) { return x.slice(0, 4) + '-' + x.slice(4, 6) + '-' + x.slice(6, 8); };
        nights_(f(s), en ? f(en) : '').forEach(function (x) { out.push([id, x, stamp]); });
      });
    } catch (e) { /* 한 숙소 실패해도 나머지 진행 */ }
  });
  var c = ss.getSheetByName(SHEET_ICAL_CACHE);
  if (c.getLastRow() > 1) c.getRange(2, 1, c.getLastRow() - 1, 3).clearContent();
  if (out.length) c.getRange(2, 1, out.length, 3).setValues(out);
}

/** 홈페이지 확정 예약 → 에어비앤비 '캘린더 가져오기'에 넣을 주소: 웹앱주소?action=ical&room=객실ID */
function icalOut_(room) {
  var rows = book_().getSheetByName(SHEET_REQ).getDataRange().getValues().slice(1);
  var ev = rows.filter(function (r) { return r[2] === '숙박' && r[4] === room && r[1] !== '취소'; }).map(function (r, i) {
    var s = d_(r[5]).replace(/-/g, ''), en = d_(r[6] || nextDay_(d_(r[5]))).replace(/-/g, '');
    return ['BEGIN:VEVENT', 'UID:okastay-' + room + '-' + s + '-' + i + '@okastay.kr', 'DTSTAMP:' + s + 'T000000Z',
      'DTSTART;VALUE=DATE:' + s, 'DTEND;VALUE=DATE:' + en, 'SUMMARY:Reserved (okastay.kr)', 'END:VEVENT'].join('\r\n');
  });
  var cal = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//okastay.kr//KO', 'CALSCALE:GREGORIAN'].concat(ev, ['END:VCALENDAR']).join('\r\n');
  return ContentService.createTextOutput(cal).setMimeType(ContentService.MimeType.ICAL);
}


/* ===================== 놓친 예약 리마인드 (사장님 메일) ===================== */
// 손님에게는 아무것도 보내지 않는다. 사장님이 놓친 줄만 메일로 알려준다.
//  - '신청' 상태로 REMIND_PENDING_HOURS 시간이 지난 줄 → 날짜 확인 후 '입금대기'로 바꿔 달라는 메일
//  - '입금대기' 알림을 보낸 뒤 입금기한(설정 탭)이 지난 줄 → 입금 확인 또는 취소 여부를 정해 달라는 메일
// 최근 7일 안의 줄만 보고, 같은 줄은 종류별로 한 번만 보내고, 문자발송(U열)에 [리마인드-…] 표시를 남긴다.
var REMIND_PENDING_HOURS = 2;

/** 한 번만 실행: 1시간마다 remindMissed 를 돌리는 트리거를 만든다 (setup 에서도 자동 실행) */
function setupReminders() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'remindMissed') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('remindMissed').timeBased().everyHours(1).create();
}

function remindMissed() {
  var sh = book_().getSheetByName(SHEET_REQ); if (!sh || sh.getLastRow() < 2) return;
  var S = settings_(), hours = Number(S['입금기한(시간)']) || 3, now = new Date();
  var rows = sh.getRange(2, 1, sh.getLastRow() - 1, 21).getValues(), pending = [], unpaid = [];
  rows.forEach(function (r, i) {
    var row = i + 2, st = String(r[1]).trim(), log = String(r[20] || '');
    var line = r[15] + ' ' + r[16] + ' · ' + r[3] + ' · ' + d_(r[5]) + (r[6] ? ' ~ ' + d_(r[6]) : '');
    if (st === '신청' && log.indexOf('[리마인드-미확인]') < 0) {
      var at = r[0] instanceof Date ? r[0] : new Date(r[0]);
      if (!isNaN(at) && now - at > REMIND_PENDING_HOURS * 3600000 && now - at < 7 * 86400000) pending.push({ row: row, log: log, line: line });
    }
    if (st === '입금대기' && log.indexOf('[리마인드-입금기한]') < 0) {
      var m = log.match(/입금대기 카톡발송 (\d+)\/(\d+) (\d+):(\d+)/); if (!m) return;
      var y = Number(Utilities.formatDate(now, 'Asia/Seoul', 'yyyy'));
      var sent = Utilities.parseDate(y + '-' + m[1] + '-' + m[2] + ' ' + m[3] + ':' + m[4], 'Asia/Seoul', 'yyyy-M-d H:m');
      if (sent - now > 86400000) sent = Utilities.parseDate((y - 1) + '-' + m[1] + '-' + m[2] + ' ' + m[3] + ':' + m[4], 'Asia/Seoul', 'yyyy-M-d H:m');
      if (now - sent > hours * 3600000 && now - sent < 7 * 86400000) unpaid.push({ row: row, log: log, line: line });
    }
  });
  if (!pending.length && !unpaid.length) return;
  var body = [];
  if (pending.length) body.push('아직 확인하지 않은 예약 신청 (' + REMIND_PENDING_HOURS + '시간 넘음)', pending.map(function (x) { return '- ' + x.line; }).join('\n'), '→ 날짜를 확인해 "입금대기"로 바꾸면 손님에게 입금 안내 카톡이 나가요.', '');
  if (unpaid.length) body.push('입금기한(' + hours + '시간)이 지난 입금대기', unpaid.map(function (x) { return '- ' + x.line; }).join('\n'), '→ 입금을 확인했으면 "확정", 아니면 손님께 연락하거나 "취소"로 바꿔 주세요.', '');
  body.push('관리자 화면: https://okastay.kr/admin/');
  var to = NOTIFY_EMAIL || Session.getEffectiveUser().getEmail();
  if (to) MailApp.sendEmail(to, '[오카맨션] 확인이 필요한 예약 ' + (pending.length + unpaid.length) + '건', body.join('\n'));
  var stamp = Utilities.formatDate(now, 'Asia/Seoul', 'M/d HH:mm');
  pending.forEach(function (x) { sh.getRange(x.row, 21).setValue((x.log ? x.log + ' / ' : '') + '[리마인드-미확인] ' + stamp); });
  unpaid.forEach(function (x) { sh.getRange(x.row, 21).setValue((x.log ? x.log + ' / ' : '') + '[리마인드-입금기한] ' + stamp); });
}

/* ===================== 손님 자동 카카오 알림톡 (솔라피) ===================== */

var SETTINGS_ = [
  ['솔라피 API Key', '', 'solapi.com → 개발/연동 → API Key 관리'],
  ['솔라피 API Secret', '', '위와 같은 화면에서 발급'],
  ['카카오 채널 ID(pfId)', '', '솔라피 → 카카오 채널 연동 후 나오는 pfId (KA01PF…)'],
  ['발신번호', '', '솔라피에 등록한 번호 (솔라피가 요구하는 경우만)'],
  ['입금계좌', '', '예: 농협 000-0000-0000-00 장자스테이(주)'],
  ['입금기한(시간)', '3', '입금대기 알림 보낸 뒤 몇 시간 안에 입금'],
  ['주소', '충청북도 청주시 상당구 미원면 운암옥화길 186-16', '확정 알림에 들어감'],
  ['문의전화', '', '알림 끝에 들어감'],
  ['자동알림 사용', 'N', 'Y로 바꾸면 카카오 알림톡 발송 시작'],
  ['관리자 비밀번호', '', '휴대폰 관리자 화면(okastay.kr/admin) 로그인용. 8자 이상, 남에게 알려주지 마세요'],
  ['템플릿ID_신청', '', '카카오 심사 통과 후 솔라피에 나오는 템플릿 ID (KA01TP…)'],
  ['템플릿ID_입금대기', '', ''],
  ['템플릿ID_확정', '', ''],
  ['템플릿ID_취소', '', ''],
  ['템플릿ID_사장님알림', '', '새 예약이 들어오면 아래 번호로 카톡 (관리자 새 예약 알림 템플릿 ID)'],
  ['인스타 자동게시 사용', 'N', 'Y로 바꾸면 매일 저녁 7시쯤 홈페이지 내용(okastay.kr/ig/queue.json)을 인스타그램에 1개씩 올림'],
  ['인스타 토큰', '', 'Meta 개발자 앱 → Instagram API → 액세스 토큰 생성에서 받은 장기 토큰. 1주일마다 자동 연장됨'],
  ['인스타 계정ID', '', '비워두면 igSetup 실행 때 토큰으로 자동 채움'],
  ['새 예약 알림 받을 번호', '010-7369-1855', '사장님·직원 휴대폰. 여러 명이면 쉼표로 구분 (예: 010-1111-2222, 010-3333-4444)']
];

function settings_() {
  var o = {}, sh = book_().getSheetByName(SHEET_SET);
  if (!sh) return o;
  sh.getDataRange().getValues().slice(1).forEach(function (r) { if (r[0]) o[String(r[0]).trim()] = r[1]; });
  return o;
}

/** 상태 칸(B열)을 바꾸면 실행 (설치형 트리거) */
function onStatusEdit(e) {
  var sh = e.range.getSheet();
  if (sh.getName() !== SHEET_REQ || e.range.getColumn() !== 2 || e.range.getRow() < 2) return;
  for (var i = 0; i < e.range.getNumRows(); i++) {
    var row = e.range.getRow() + i, st = String(sh.getRange(row, 2).getValue()).trim();
    if (st && st !== '신청') notifyGuest_(sh, row, st);
  }
}

function notifyGuest_(sh, row, status) {
  var S = settings_();
  if (String(S['자동알림 사용']).toUpperCase() !== 'Y') return;
  var tid = String(S['템플릿ID_' + status] || '').trim(); if (!tid) return;
  var r = sh.getRange(row, 1, 1, 21).getValues()[0];
  var log = String(r[20] || '');
  if (log.indexOf(status + ' ') >= 0) return; // 같은 상태 알림은 한 번만
  var phone = String(r[16]).replace(/[^0-9]/g, '');
  if (!/^01\d{8,9}$/.test(phone)) return;
  var ci = d_(r[5]), co = r[6] ? d_(r[6]) : '';
  var hours = Number(S['입금기한(시간)']) || 3;
  var due = Utilities.formatDate(new Date(Date.now() + hours * 3600000), 'Asia/Seoul', 'M월 d일 HH:mm');
  var inTime = r[2] === '숙박' ? ({ dokchae2: '17:00', campstay1: '18:00', campstay2: '18:00' }[r[4]] || '15:00') : (r[7] || '예약 시간');
  var amount = String(r[18] || '').trim().replace(/\s*\+\s*확인 후 안내/, '') || '안내드린 금액'; // 예상금액 칸을 최종 금액으로 고쳐 쓰면 그 금액이 나감
  var v = {
    '이름': r[15], '상품': r[3], '날짜': co ? ci + ' ~ ' + co : ci + (r[7] ? ' ' + r[7] : ''),
    '금액': amount, '입금계좌': S['입금계좌'], '입금기한': due, '입실': inTime,
    '주소': S['주소'], '문의전화': S['문의전화']
  };
  var vars = {}; Object.keys(v).forEach(function (k) { vars['#{' + k + '}'] = String(v[k] == null ? '' : v[k]); });
  var res = solapiSend_(S, phone, tid, vars);
  var stamp = Utilities.formatDate(new Date(), 'Asia/Seoul', 'M/d HH:mm');
  sh.getRange(row, 21).setValue((log ? log + ' / ' : '') + status + ' ' + (res.ok ? '카톡발송 ' : '실패(' + res.msg + ') ') + stamp);
}

function solapiSend_(S, to, templateId, vars) {
  try {
    var key = String(S['솔라피 API Key']).trim(), secret = String(S['솔라피 API Secret']).trim(), pfId = String(S['카카오 채널 ID(pfId)']).trim();
    if (!key || !secret || !pfId) return { ok: false, msg: '설정 비어있음' };
    var date = new Date().toISOString(), salt = Utilities.getUuid().replace(/-/g, '');
    var sig = Utilities.computeHmacSha256Signature(date + salt, secret).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
    var msg = { to: to, kakaoOptions: { pfId: pfId, templateId: templateId, variables: vars, disableSms: true } };
    var from = String(S['발신번호'] || '').replace(/[^0-9]/g, ''); if (from) msg.from = from;
    var resp = UrlFetchApp.fetch('https://api.solapi.com/messages/v4/send', {
      method: 'post', contentType: 'application/json', muteHttpExceptions: true,
      headers: { Authorization: 'HMAC-SHA256 apiKey=' + key + ', date=' + date + ', salt=' + salt + ', signature=' + sig },
      payload: JSON.stringify({ message: msg })
    });
    var code = resp.getResponseCode();
    if (code >= 200 && code < 300) return { ok: true };
    var j = {}; try { j = JSON.parse(resp.getContentText()); } catch (x) { }
    return { ok: false, msg: j.errorMessage || ('HTTP ' + code) };
  } catch (err) { return { ok: false, msg: String(err).slice(0, 60) }; }
}

/** 설정 확인용: 예약신청 시트 맨 아래 줄 손님에게 '확정' 알림을 시험 발송 (본인 번호로 신청한 줄에서 실행하세요) */
function testKakao() {
  var sh = book_().getSheetByName(SHEET_REQ), row = sh.getLastRow(), S = settings_();
  var r = sh.getRange(row, 1, 1, 21).getValues()[0];
  Logger.log(r[15] + ' ' + r[16] + ' 에게 시험 발송: ' + JSON.stringify(solapiSend_(S, String(r[16]).replace(/[^0-9]/g, ''), String(S['템플릿ID_확정']).trim(),
    { '#{이름}': r[15], '#{상품}': r[3], '#{날짜}': d_(r[5]), '#{입실}': '15:00', '#{주소}': S['주소'], '#{문의전화}': S['문의전화'] })));
}


/* ===================== 휴대폰 관리자 화면 (okastay.kr/admin) ===================== */

// 관리자 화면에 들어올 수 있는 사람 — 이 두 명 말고는 직원 탭에 비밀번호가 있어도 못 들어와요.
var ADMIN_ALLOW = ['김세운', '송영희'];

function adminAuth_(key) {
  var cache = CacheService.getScriptCache(), fails = Number(cache.get('admin_fail') || 0);
  if (fails >= 10) return { err: '잠시 잠겼어요. 10분 뒤 다시 시도하세요.' };
  key = String(key || '');
  var pw = String(settings_()['관리자 비밀번호'] || '').trim();
  if (pw.length >= 8 && key === pw) return { who: '김세운', role: '전체' };
  var st = book_().getSheetByName(SHEET_STAFF);
  if (st && key.length >= 8) {
    var rows = st.getDataRange().getValues().slice(1);
    for (var i = 0; i < rows.length; i++) {
      var r = rows[i], p = String(r[1] || '').trim();
      if (p.length >= 8 && key === p && String(r[3] || 'Y').toUpperCase() !== 'N' && ADMIN_ALLOW.indexOf(String(r[0] || '').replace(/\s/g, '')) >= 0)
        return { who: String(r[0] || '직원'), role: String(r[2]).indexOf('보기') >= 0 ? '보기' : '전체' };
    }
  }
  if (pw.length < 8 && !(st && st.getLastRow() > 1)) return { err: '시트 설정 탭에 관리자 비밀번호(8자 이상)를 먼저 넣어주세요.' };
  cache.put('admin_fail', String(fails + 1), 600);
  return { err: '비밀번호가 맞지 않아요.' };
}

function admin_(d) {
  var au = adminAuth_(d.key); if (au.err) return { ok: false, message: au.err };
  var ss = book_(), sh = ss.getSheetByName(SHEET_REQ);
  if (d.admin === 'stats') return stats_(d);
  if (d.admin !== 'list' && au.role !== '전체') return { ok: false, message: '보기 전용 계정이에요.' };
  if (d.admin === 'list') {
    var vals = sh.getDataRange().getValues(), out = [];
    for (var i = vals.length - 1; i >= 1 && out.length < 300; i--) {
      var r = vals[i]; if (!r[0] && !r[15]) continue;
      out.push({ row: i + 1, at: r[0] instanceof Date ? Utilities.formatDate(r[0], 'Asia/Seoul', 'M/d HH:mm') : String(r[0]),
        status: r[1], type: r[2], item: r[3], id: r[4], checkin: d_(r[5]), checkout: r[6] ? d_(r[6]) : '', time: r[7], with_: r[8],
        adults: r[9], kids: r[10], infants: r[11], dogs: r[12], bigdogs: r[13], addons: r[14], name: r[15], phone: String(r[16]).replace(/^'/, ''),
        memo: r[17], estimate: r[18], note: r[19], log: r[20] });
    }
    var blocks = ss.getSheetByName(SHEET_BLOCK).getDataRange().getValues().slice(1).map(function (r, i) {
      return { row: i + 2, id: r[0], from: r[1] ? d_(r[1]) : '', to: r[2] ? d_(r[2]) : '', why: r[3] }; }).filter(function (b) { return b.id; });
    return { ok: true, items: out, blocks: blocks, dogs: dogsAll_(), who: au.who, role: au.role, now: Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd HH:mm') };
  }
  { // doPost가 이미 잠금을 잡고 있음
    if (d.admin === 'status') {
      var row = Number(d.row); if (row < 2 || STATUS.indexOf(d.status) < 0) return { ok: false, message: '잘못된 요청' };
      if (String(sh.getRange(row, 16).getValue()) !== String(d.name)) return { ok: false, message: '시트가 바뀌었어요. 새로고침하세요.' };
      if (d.amount) sh.getRange(row, 19).setValue(String(d.amount));
      sh.getRange(row, 2).setValue(d.status);
      if (d.status !== '신청') notifyGuest_(sh, row, d.status);
      var lg = String(sh.getRange(row, 21).getValue());
      sh.getRange(row, 21).setValue((lg ? lg + ' / ' : '') + '[' + au.who + ' → ' + d.status + ' ' + Utilities.formatDate(new Date(), 'Asia/Seoul', 'M/d HH:mm') + ']');
      return { ok: true };
    }
    if (d.admin === 'note') {
      var rw = Number(d.row); if (rw < 2) return { ok: false };
      sh.getRange(rw, 20).setValue(String(d.note || '').slice(0, 500));
      return { ok: true };
    }
    if (d.admin === 'block') {
      if (!d.id || !/^\d{4}-\d{2}-\d{2}$/.test(d.from)) return { ok: false, message: '객실과 날짜를 확인하세요.' };
      ss.getSheetByName(SHEET_BLOCK).appendRow([d.id, d.from, d.to || '', (String(d.why || '관리자 화면') + ' (' + au.who + ')').slice(0, 120)]);
      return { ok: true };
    }
    if (d.admin === 'dog_set') {
      var ds = ss.getSheetByName(SHEET_DOGS), dr = Number(d.row);
      if (dr < 2 || String(ds.getRange(dr, 7).getValue()) !== String(d.fid)) return { ok: false, message: '새로고침 후 다시 해 주세요.' };
      if (d.value === '삭제') { try { DriveApp.getFileById(d.fid).setTrashed(true); } catch (x) { } ds.deleteRow(dr); }
      else ds.getRange(dr, 2).setValue(d.value === 'Y' ? 'Y' : 'N');
      return { ok: true };
    }
    if (d.admin === 'unblock') {
      var b = ss.getSheetByName(SHEET_BLOCK), br = Number(d.row);
      if (br >= 2 && String(b.getRange(br, 1).getValue()) === String(d.id)) b.deleteRow(br);
      return { ok: true };
    }
    return { ok: false, message: '알 수 없는 요청' };
  }
}

/** 새 예약이 들어오면 사장님·직원 휴대폰으로 카톡 알림 */
function notifyOwner_(d) {
  var S = settings_();
  if (String(S['자동알림 사용']).toUpperCase() !== 'Y') return;
  var tid = String(S['템플릿ID_사장님알림'] || '').trim(); if (!tid) return;
  var nums = String(S['새 예약 알림 받을 번호'] || '').split(/[,\s]+/).map(function (x) { return x.replace(/[^0-9]/g, ''); })
    .filter(function (x) { return /^01\d{8,9}$/.test(x); });
  var ppl = ['성인 ' + (d.adults || 0), +d.kids ? '어린이 ' + d.kids : '', +d.infants ? '36개월 미만 ' + d.infants : '',
    +d.dogs ? '소형견 ' + d.dogs : '', +d.bigdogs ? '대형견 ' + d.bigdogs : ''].filter(String).join(', ');
  var vars = { '#{상품}': (d.type || '') + ' ' + (d.item || ''), '#{날짜}': d.checkin + (d.checkout ? ' ~ ' + d.checkout : '') + (d.time ? ' ' + d.time : ''),
    '#{이름}': d.name, '#{연락처}': d.phone, '#{인원}': ppl };
  nums.forEach(function (n) { solapiSend_(S, n, tid, vars); });
}

/* ===================== 이달의 오카 댕댕이 (사진 명예의 전당) ===================== */

function dogFolder_() {
  var props = PropertiesService.getScriptProperties(), id = props.getProperty('DOG_FOLDER');
  if (id) { try { return DriveApp.getFolderById(id); } catch (e) { } }
  var f = DriveApp.createFolder('오카맨션 댕댕이 사진');
  props.setProperty('DOG_FOLDER', f.getId());
  return f;
}

function dogSubmit_(d) {
  var cache = CacheService.getScriptCache(), n = Number(cache.get('dog_n') || 0);
  if (n >= 30) return { ok: false, message: '지금은 사진이 많이 들어와서 잠시 후 다시 올려 주세요.' };
  var dog = String(d.dog || '').trim().slice(0, 20), owner = String(d.owner || '').trim().slice(0, 20);
  var m = String(d.image || '').match(/^data:image\/(jpeg|png|webp);base64,(.+)$/);
  if (!dog || !owner || !m) return { ok: false, message: '사진, 강아지 이름, 보호자 이름을 확인해 주세요.' };
  if (m[2].length > 4500000) return { ok: false, message: '사진이 너무 커요. 다른 사진으로 해 주세요.' };
  var blob = Utilities.newBlob(Utilities.base64Decode(m[2]), 'image/' + m[1], 'dog-' + Date.now() + '.' + (m[1] === 'jpeg' ? 'jpg' : m[1]));
  var file = dogFolder_().createFile(blob);
  file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  book_().getSheetByName(SHEET_DOGS).appendRow([new Date(), 'N', dog, String(d.breed || '').slice(0, 20), String(d.msg || '').slice(0, 60), owner, file.getId()]);
  cache.put('dog_n', String(n + 1), 3600);
  try {
    var to = NOTIFY_EMAIL || Session.getEffectiveUser().getEmail();
    if (to) MailApp.sendEmail(to, '[오카맨션] 댕댕이 사진이 올라왔어요 — ' + dog, '관리자 화면 > 댕댕이 탭에서 확인 후 승인해 주세요.\nhttps://okastay.kr/admin/');
  } catch (e) { }
  return { ok: true };
}

function dogImg_(id) { return 'https://lh3.googleusercontent.com/d/' + id + '=w800'; }

function dogsAll_() {
  var sh = book_().getSheetByName(SHEET_DOGS); if (!sh) return [];
  return sh.getDataRange().getValues().slice(1).map(function (r, i) {
    return { row: i + 2, at: r[0] instanceof Date ? Utilities.formatDate(r[0], 'Asia/Seoul', 'M/d HH:mm') : String(r[0]), ok: String(r[1]).toUpperCase(),
      dog: r[2], breed: r[3], msg: r[4], owner: r[5], fid: r[6], img: dogImg_(r[6]) };
  }).filter(function (x) { return x.fid; }).reverse();
}

function dogsPublic_() {
  var sh = book_().getSheetByName(SHEET_DOGS); if (!sh) return [];
  return sh.getDataRange().getValues().slice(1).filter(function (r) { return String(r[1]).toUpperCase() === 'Y' && r[6]; }).reverse().slice(0, 60).map(function (r) {
    var o = String(r[5] || ''), when = r[0] instanceof Date ? Utilities.formatDate(r[0], 'Asia/Seoul', 'yyyy년 M월') : '';
    return { dog: r[2], breed: r[3], msg: r[4], owner: (o.charAt(0) || '') + '**', month: when, img: dogImg_(r[6]) };
  });
}

/** 솔라피 알림톡 심사 통과 후 채널·템플릿 ID를 설정 탭에 채워 넣음 (항목 이름으로 찾아서 빈칸만 채움) */
function kakaoIds() {
  var ids = {
    '카카오 채널 ID(pfId)': 'KA01PF261120123013082G5anpRx7avR',
    '템플릿ID_신청': 'KA01TP2611201231459043iSCb2gxHC7',
    '템플릿ID_입금대기': 'KA01TP261120123255272nGr2x6V7OnF',
    '템플릿ID_확정': 'KA01TP261120123338642xbrPZAl7QVy',
    '템플릿ID_취소': 'KA01TP2611201234186624C951WQLKJf',
    '템플릿ID_사장님알림': 'KA01TP261120130409778OnP0o1dj5Tp'
  };
  var sh = book_().getSheetByName(SHEET_SET), v = sh.getDataRange().getValues(), done = [];
  for (var i = 1; i < v.length; i++) {
    var k = String(v[i][0]).trim();
    if (ids[k] && !String(v[i][1]).trim()) { sh.getRange(i + 1, 2).setValue(ids[k]); done.push(k); }
  }
  Logger.log('채움: ' + done.join(', '));
}

/** 자동알림 켜기 + 사장님·직원 번호로 '새 예약 알림' 시험 발송 (결과는 실행 로그에) */
function kakaoOn() {
  var sh = book_().getSheetByName(SHEET_SET), v = sh.getDataRange().getValues();
  for (var i = 1; i < v.length; i++) if (String(v[i][0]).trim() === '자동알림 사용') sh.getRange(i + 1, 2).setValue('Y');
  SpreadsheetApp.flush();
  var S = settings_(), tid = String(S['템플릿ID_사장님알림']).trim();
  String(S['새 예약 알림 받을 번호'] || '').split(/[,\s]+/).map(function (x) { return x.replace(/[^0-9]/g, ''); })
    .filter(function (x) { return /^01\d{8,9}$/.test(x); }).forEach(function (n) {
      Logger.log(n.slice(0, 3) + '-****-' + n.slice(-4) + ' → ' + JSON.stringify(solapiSend_(S, n, tid,
        { '#{상품}': '시험 발송', '#{날짜}': '알림 연결 확인용', '#{이름}': '테스트', '#{연락처}': '-', '#{인원}': '-' })));
    });
}


/* ================= 인스타그램 자동 게시 =================
 * 홈페이지 빌드가 만든 대기열(ig/queue.json)에서 하루 1개씩 순서대로 올린다.
 * 처음 한 번: 설정 탭에 '인스타 토큰'을 넣고 → igSetup 실행 → '인스타 자동게시 사용'을 Y로.
 */
var IG_QUEUE = 'https://okastay.kr/ig/queue.json';
var IG_API = 'https://graph.facebook.com/v21.0/';      // 시스템 사용자 토큰(EAA…) — 만료 없음
var IG_API_IG = 'https://graph.instagram.com/v21.0/';  // 인스타 로그인 토큰(IG…)
var IG_USER_DEFAULT = '17841460793094582';             // @stay_oka 인스타 계정 ID (비즈니스 설정에서 확인)
var SHEET_IG = '인스타';

function setSetting_(name, value) {
  var sh = book_().getSheetByName(SHEET_SET), v = sh.getDataRange().getValues();
  for (var i = 1; i < v.length; i++) if (String(v[i][0]).trim() === name) { sh.getRange(i + 1, 2).setValue(value); return; }
  sh.appendRow([name, value, '']);
}

function igCall_(method, path, params) {
  var opt = { method: method, muteHttpExceptions: true };
  var tok = String(params.access_token || '');
  var url = (tok.indexOf('IG') === 0 ? IG_API_IG : IG_API) + path;
  if (method === 'post') opt.payload = params;
  else url += '?' + Object.keys(params).map(function (k) { return k + '=' + encodeURIComponent(params[k]); }).join('&');
  var res = UrlFetchApp.fetch(url, opt), j = {};
  try { j = JSON.parse(res.getContentText()); } catch (x) { j = { error: { message: res.getContentText().slice(0, 200) } }; }
  if (j.error) throw new Error(j.error.message || JSON.stringify(j.error));
  return j;
}

function igWait_(id, tok, tries) {
  for (var i = 0; i < (tries || 20); i++) {
    var st = igCall_('get', id, { fields: 'status_code', access_token: tok }).status_code;
    if (st === 'FINISHED') return;
    if (st === 'ERROR' || st === 'EXPIRED') throw new Error('사진 처리 실패: ' + st);
    Utilities.sleep(3000);
  }
  throw new Error('사진 처리 시간 초과');
}

/** 처음 한 번 실행: 토큰 확인, 계정ID 채우기, 매일 게시·주간 토큰연장 예약 만들기 */
function igSetup() {
  setup();
  var S = settings_(), tok = String(S['인스타 토큰'] || '').trim();
  if (!tok) throw new Error('설정 탭 "인스타 토큰" 칸에 토큰을 먼저 넣어주세요.');
  var uid = String(S['인스타 계정ID'] || '').trim() || IG_USER_DEFAULT;
  var me = igCall_('get', uid, { fields: 'id,username', access_token: tok });
  setSetting_('인스타 계정ID', String(me.id));
  me.user_id = me.id; me.account_type = 'BUSINESS';
  ensure_(book_(), SHEET_IG, ['게시시각', '순번', '게시물', '결과', '인스타 링크']);
  ScriptApp.getProjectTriggers().forEach(function (t) { if (/^ig(Post|PostNoon|Refresh)$/.test(t.getHandlerFunction())) ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('igPostNoon').timeBased().everyDays(1).atHour(12).inTimezone('Asia/Seoul').create();
  ScriptApp.newTrigger('igPost').timeBased().everyDays(1).atHour(19).inTimezone('Asia/Seoul').create();
  ScriptApp.newTrigger('igRefresh').timeBased().everyDays(7).atHour(4).inTimezone('Asia/Seoul').create();
  Logger.log('연결됨: @' + me.username + ', 계정ID ' + me.user_id + ' — 매일 12시(새 글 있을 때)·19시 게시 예약');
}

/** 토큰 60일 만료 전에 연장 (igSetup이 1주일마다 실행되게 걸어둠) */
function igRefresh() {
  var tok = String(settings_()['인스타 토큰'] || '').trim();
  if (!tok || tok.indexOf('IG') !== 0) return;  // 시스템 사용자 토큰은 만료가 없어 연장 불필요
  var res = UrlFetchApp.fetch('https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=' + encodeURIComponent(tok), { muteHttpExceptions: true });
  var j = JSON.parse(res.getContentText());
  if (j.access_token) setSetting_('인스타 토큰', j.access_token);
  else Logger.log('토큰 연장 실패: ' + res.getContentText());
}

/** 매일 실행: 대기열 다음 순번을 인스타에 올림 */
/** 낮 12시: 아직 안 올린 새 게시물이 있을 때만 1개 더 (한 바퀴 다 돈 뒤에는 저녁 1개만 → 반복 노출 줄이기) */
function igPostNoon() { igPost(false, true); }

function igPost(force, onlyFresh) {
  var S = settings_();
  if (force !== true && String(S['인스타 자동게시 사용']).trim().toUpperCase() !== 'Y') return;
  var tok = String(S['인스타 토큰'] || '').trim(), uid = String(S['인스타 계정ID'] || '').trim() || IG_USER_DEFAULT;
  var ss = book_(), log = ensure_(ss, SHEET_IG, ['게시시각', '순번', '게시물', '결과', '인스타 링크']);
  var n = Math.max(0, log.getLastRow() - 1);
  var stamp = Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd HH:mm');
  try {
    if (!tok || !uid) throw new Error('설정 탭의 인스타 토큰/계정ID가 비어 있어요 (igSetup 실행 필요)');
    var q = JSON.parse(UrlFetchApp.fetch(IG_QUEUE + '?t=' + Date.now()).getContentText()).posts;
    if (!q.length) throw new Error('대기열이 비어 있어요');
    var done = {}, lv = log.getLastRow() > 1 ? log.getRange(2, 3, log.getLastRow() - 1, 2).getValues() : [];
    lv.forEach(function (r) { if (r[1] === '게시 완료') done[r[0]] = (done[r[0]] || 0) + 1; });
    var round = 0; while (q.every(function (x) { return (done[x.id] || 0) > round; })) round++;
    if (onlyFresh === true && round > 0) return;
    var p = q.filter(function (x) { return (done[x.id] || 0) <= round; })[0], creation;  // 아직 안 올린 것부터, 다 올렸으면 처음부터 다시
    var reelDone = false;
    if (p.video) {  // 릴스: 사진 슬라이드 + 오카맨션이 직접 만든 배경음악 (실패하면 아래 사진 게시로)
      try {
        creation = igCall_('post', uid + '/media', { media_type: 'REELS', video_url: p.video, caption: p.caption, share_to_feed: 'true', thumb_offset: '1000', access_token: tok }).id;
        igWait_(creation, tok, 40);
        reelDone = true;
      } catch (rx) { creation = null; }
    }
    if (reelDone) {
      // 릴스 준비 끝
    } else if (p.images.length === 1) {
      creation = igCall_('post', uid + '/media', { image_url: p.images[0], caption: p.caption, access_token: tok }).id;
    } else {
      var kids = p.images.slice(0, 10).map(function (u) {
        var c = igCall_('post', uid + '/media', { image_url: u, is_carousel_item: 'true', access_token: tok }).id;
        igWait_(c, tok); return c;
      });
      creation = igCall_('post', uid + '/media', { media_type: 'CAROUSEL', children: kids.join(','), caption: p.caption, access_token: tok }).id;
    }
    if (!reelDone) igWait_(creation, tok);
    var media = igCall_('post', uid + '/media_publish', { creation_id: creation, access_token: tok }).id;
    var link = '';
    try { link = igCall_('get', media, { fields: 'permalink', access_token: tok }).permalink || ''; } catch (x) { }
    log.appendRow([stamp, n, p.id, '게시 완료', link]);
    if (p.video && !reelDone) Logger.log('릴스 실패 → 사진으로 게시: ' + p.id);
  } catch (err) {
    log.appendRow([stamp, n, '', '실패: ' + err.message, '']);
  }
}

/** 지금 바로 1개 올려보기 (사용 Y/N과 상관없이) */
function igPostNow() { igPost(true); }

/** 자동게시 켜기 / 끄기 */
function igOn() { setSetting_('인스타 자동게시 사용', 'Y'); }
function igOff() { setSetting_('인스타 자동게시 사용', 'N'); }


/* ================= 방문 통계 (하루 한 사람 = 1번만 기록) ================= */
var SHEET_HIT = '방문';
var HEAD_HIT = ['날짜', '시각', '방문자ID', '유입', '유입 주소', '첫 페이지', '기기', '검색어'];

function hit_(d) {
  var vid = String(d.vid || '').replace(/[^a-z0-9]/gi, '').slice(0, 24);
  if (vid.length < 8) return { ok: false };
  var now = new Date(), day = Utilities.formatDate(now, 'Asia/Seoul', 'yyyy-MM-dd');
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return { ok: false };
  try {
    var sh = ensure_(book_(), SHEET_HIT, HEAD_HIT);
    var last = sh.getLastRow(), n = Math.min(last - 1, 800);
    if (n > 0) {  // 같은 날 같은 사람은 한 번만
      var v = sh.getRange(last - n + 1, 1, n, 3).getValues();
      for (var i = v.length - 1; i >= 0; i--) {
        var dd = v[i][0] instanceof Date ? Utilities.formatDate(v[i][0], 'Asia/Seoul', 'yyyy-MM-dd') : String(v[i][0]);
        if (dd !== day) break;
        if (String(v[i][2]) === vid) return { ok: true, dup: true };
      }
    }
    var cut = function (x, k) { return String(x || '').slice(0, k); };
    sh.appendRow(["'" + day, Utilities.formatDate(now, 'Asia/Seoul', 'HH:mm'), vid, cut(d.src, 20), cut(d.ref, 200), cut(d.page, 200), cut(d.dev, 10), cut(d.q, 60)]);
    return { ok: true };
  } finally { lock.releaseLock(); }
}

function stats_(d) {
  var days = Math.min(Math.max(Number(d.days) || 30, 1), 180);
  var sh = book_().getSheetByName(SHEET_HIT);
  var rows = sh && sh.getLastRow() > 1 ? sh.getRange(2, 1, sh.getLastRow() - 1, 8).getValues() : [];
  var since = Utilities.formatDate(new Date(Date.now() - (days - 1) * 86400000), 'Asia/Seoul', 'yyyy-MM-dd');
  var out = [];
  rows.forEach(function (r) {
    var dd = r[0] instanceof Date ? Utilities.formatDate(r[0], 'Asia/Seoul', 'yyyy-MM-dd') : String(r[0]);
    if (dd >= since) out.push({ d: dd, t: r[1] instanceof Date ? Utilities.formatDate(r[1], 'Asia/Seoul', 'HH:mm') : String(r[1]), v: String(r[2]).slice(-4), s: r[3], r: r[4], p: r[5], m: r[6], q: r[7] });
  });
  var ig = book_().getSheetByName(SHEET_IG), igN = ig && ig.getLastRow() > 1 ? ig.getRange(2, 4, ig.getLastRow() - 1, 1).getValues().filter(function (x) { return x[0] === '게시 완료'; }).length : 0;
  var req = book_().getSheetByName(SHEET_REQ), reqs = [];
  if (req && req.getLastRow() > 1) req.getRange(2, 1, req.getLastRow() - 1, 1).getValues().forEach(function (x) {
    if (x[0] instanceof Date) { var dd = Utilities.formatDate(x[0], 'Asia/Seoul', 'yyyy-MM-dd'); if (dd >= since) reqs.push(dd); }
  });
  var ads = [], adsTerms = [], adsUpdated = '';
  var as = book_().getSheetByName('구글광고');
  if (as && as.getLastRow() > 1) {
    adsUpdated = String(as.getRange(1, 8).getDisplayValue() || '');
    as.getRange(2, 1, as.getLastRow() - 1, 5).getValues().forEach(function (r) {
      var dd = r[0] instanceof Date ? Utilities.formatDate(r[0], 'Asia/Seoul', 'yyyy-MM-dd') : String(r[0]);
      if (dd && dd >= since) ads.push({ d: dd, imp: Number(r[1]) || 0, clk: Number(r[2]) || 0, cost: Number(r[3]) || 0, conv: Number(r[4]) || 0 });
    });
  }
  var at = book_().getSheetByName('구글광고검색어');
  if (at && at.getLastRow() > 1) at.getRange(2, 1, Math.min(at.getLastRow() - 1, 40), 5).getValues().forEach(function (r) {
    if (r[0]) adsTerms.push({ q: String(r[0]), imp: Number(r[1]) || 0, clk: Number(r[2]) || 0, cost: Number(r[3]) || 0, conv: Number(r[4]) || 0 });
  });
  var trackingReady = attributionReady_(req);
  var channelSales = trackingReady && req.getLastRow() > 1 ? channelSales_(req.getRange(2, 1, req.getLastRow() - 1, 23).getValues(), since) : [];
  return { ok: true, since: since, visits: out, igPosts: igN, requests: reqs, ads: ads, adsTerms: adsTerms, adsUpdated: adsUpdated, trackingReady: trackingReady, channelSales: channelSales };
}


/** 인스타 게시물 전체 목록 (공개 게시물만) — GitHub Action이 받아 홈페이지 사진·영상으로 저장 */
function igMedia_() {
  var c = CacheService.getScriptCache(), hit = c.get('igmedia');
  if (hit) return JSON.parse(hit);
  var S = settings_(), tok = String(S['인스타 토큰'] || '').trim(), uid = String(S['인스타 계정ID'] || '').trim() || IG_USER_DEFAULT;
  if (!tok) return { ok: false, message: 'no token' };
  var f = 'id,media_type,media_url,thumbnail_url,permalink,caption,timestamp,children{id,media_type,media_url,thumbnail_url}';
  var url = IG_API + uid + '/media?fields=' + encodeURIComponent(f) + '&limit=50&access_token=' + encodeURIComponent(tok), out = [], guard = 0;
  while (url && guard++ < 40) {
    var j = JSON.parse(UrlFetchApp.fetch(url, { muteHttpExceptions: true }).getContentText());
    if (j.error) return { ok: false, message: j.error.message };
    (j.data || []).forEach(function (m) { out.push(m); });
    url = j.paging && j.paging.next;
  }
  var res = { ok: true, count: out.length, media: out };
  try { c.put('igmedia', JSON.stringify(res), 1800); } catch (x) { }
  return res;
}

// 솔라피 템플릿 심사 상태 확인 → 승인 시 설정 자동 교체 (비밀값은 로그에 남기지 않음)
function solapiGet_(S, path) {
  var key = String(S['솔라피 API Key']).trim(), secret = String(S['솔라피 API Secret']).trim();
  var date = new Date().toISOString(), salt = Utilities.getUuid().replace(/-/g, '');
  var sig = Utilities.computeHmacSha256Signature(date + salt, secret).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
  var r = UrlFetchApp.fetch('https://api.solapi.com' + path, { muteHttpExceptions: true,
    headers: { Authorization: 'HMAC-SHA256 apiKey=' + key + ', date=' + date + ', salt=' + salt + ', signature=' + sig } });
  var j = {}; try { j = JSON.parse(r.getContentText()); } catch (x) { }
  return { code: r.getResponseCode(), body: j };
}
function tplCheckDeposit() {
  var id = 'KA01TP261202005510763IIwriLocUQE', S = settings_();
  var r = solapiGet_(S, '/kakao/v2/templates/' + id), t = r.body || {};
  Logger.log('HTTP ' + r.code + ' | 상태=' + t.status + ' | 이름=' + t.name + ' | 코멘트=' + JSON.stringify(t.comments || t.errorMessage || ''));
  if (t.status === 'APPROVED') { setSetting_('템플릿ID_입금대기', id); Logger.log('설정 템플릿ID_입금대기 교체 완료'); }
  Logger.log('입금계좌 설정: ' + (String(S['입금계좌'] || '').trim() ? '채워짐' : '비어있음'));
}


// ===== 댕댕 스타 카드 (댕댕이 놀이터) — 카드 이미지를 드라이브에 저장하고 도감(게시판)에 자동 등록 =====
// 숨기려면 '댕댕카드' 시트 B열(공개)을 N 으로 바꾸면 돼요.
var SHEET_CARDS = '댕댕카드';
function cardSheet_() {
  var b = book_(), sh = b.getSheetByName(SHEET_CARDS);
  if (!sh) { sh = b.insertSheet(SHEET_CARDS); sh.appendRow(['등록시각', '공개(Y/N)', '방문자', '이름', '견종', '등급', '별점', '파일ID']); sh.setFrozenRows(1); }
  return sh;
}
function cardSubmit_(d) {
  var cache = CacheService.getScriptCache(), vid = String(d.vid || 'x').slice(0, 40);
  var nv = Number(cache.get('card_v_' + vid) || 0), ng = Number(cache.get('card_g') || 0);
  if (nv >= 6) return { ok: false, message: '오늘은 카드를 충분히 만들었어요. 내일 또 만들어 주세요!' };
  if (ng >= 300) return { ok: false, message: '지금 카드가 많이 올라오고 있어요. 잠시 후 다시 해 주세요.' };
  var m = String(d.image || '').match(/^data:image\/jpeg;base64,(.+)$/);
  if (!m || m[1].length > 1500000) return { ok: false, message: '카드 이미지를 확인해 주세요.' };
  var name = String(d.name || '').replace(/[<>]/g, '').trim().slice(0, 12) || '이름 비밀';
  var blob = Utilities.newBlob(Utilities.base64Decode(m[1]), 'image/jpeg', 'card-' + Date.now() + '.jpg');
  var file = dogFolder_().createFile(blob);
  file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  cardSheet_().appendRow([new Date(), 'Y', vid, name, String(d.breed || '').slice(0, 20), String(d.tier || '').slice(0, 10), Number(d.stars) || 0, file.getId()]);
  cache.put('card_v_' + vid, String(nv + 1), 21600); cache.put('card_g', String(ng + 1), 3600);
  cache.remove('cards_0');
  return { ok: true, img: 'https://lh3.googleusercontent.com/d/' + file.getId() + '=w540' };
}
function cardsPublic_(p) {
  var cache = CacheService.getScriptCache(), key = 'cards_' + p, hit = cache.get(key);
  if (hit) return JSON.parse(hit);
  var sh = book_().getSheetByName(SHEET_CARDS);
  var rows = sh ? sh.getDataRange().getValues().slice(1).filter(function (r) { return String(r[1]).toUpperCase() !== 'N' && r[7]; }).reverse() : [];
  var per = 24, out = { total: rows.length, page: p, cards: rows.slice(p * per, p * per + per).map(function (r) {
    return { name: r[3], breed: r[4], tier: r[5], stars: r[6], img: 'https://lh3.googleusercontent.com/d/' + r[7] + '=w540',
      when: r[0] instanceof Date ? Utilities.formatDate(r[0], 'Asia/Seoul', 'M월 d일') : '' };
  }) };
  try { cache.put(key, JSON.stringify(out), 60); } catch (x) { }
  return out;
}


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
