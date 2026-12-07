/**
 * 구글 광고 → 예약 시트 '구글광고' 탭으로 매일 실적 보내기 (Google Ads 스크립트)
 * 위치: 구글 광고 → 도구 → 일괄 작업 → 스크립트. 실행 빈도: 매시간
 * SHEET_ID 에는 '오카맨션 예약' 스프레드시트 ID를 넣는다 (저장소에는 비워 둠).
 */
var SHEET_ID = 'SHEET_ID_HERE';
var DAYS = 90;

function ymd(d) { return Utilities.formatDate(d, 'Asia/Seoul', 'yyyy-MM-dd'); }

function main() {
  var end = new Date(), start = new Date(end.getTime() - (DAYS - 1) * 86400000);
  var range = "segments.date BETWEEN '" + ymd(start) + "' AND '" + ymd(end) + "'";
  var byDay = {};
  var it = AdsApp.search('SELECT segments.date, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions ' +
    'FROM campaign WHERE ' + range);
  while (it.hasNext()) {
    var r = it.next(), d = r.segments.date, m = r.metrics;
    var o = byDay[d] || (byDay[d] = [d, 0, 0, 0, 0]);
    o[1] += Number(m.impressions || 0); o[2] += Number(m.clicks || 0);
    o[3] += Number(m.costMicros || 0) / 1e6; o[4] += Number(m.conversions || 0);
  }
  var rows = Object.keys(byDay).sort().map(function (k) { var o = byDay[k]; o[3] = Math.round(o[3]); o[4] = Math.round(o[4] * 10) / 10; return o; });

  var terms = [];
  var t = AdsApp.search('SELECT search_term_view.search_term, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions ' +
    "FROM search_term_view WHERE segments.date DURING LAST_30_DAYS ORDER BY metrics.impressions DESC LIMIT 40");
  while (t.hasNext()) {
    var s = t.next();
    terms.push([s.searchTermView.searchTerm, Number(s.metrics.impressions || 0), Number(s.metrics.clicks || 0),
      Math.round(Number(s.metrics.costMicros || 0) / 1e6), Math.round(Number(s.metrics.conversions || 0) * 10) / 10]);
  }

  var book = SpreadsheetApp.openById(SHEET_ID);
  write_(book, '구글광고', ['날짜', '노출', '클릭', '비용(원)', '전환'], rows);
  write_(book, '구글광고검색어', ['검색어(최근 30일)', '노출', '클릭', '비용(원)', '전환'], terms);
  var meta = book.getSheetByName('구글광고');
  meta.getRange(1, 7).setValue('갱신');
  meta.getRange(1, 8).setValue(Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd HH:mm'));
}

function write_(book, name, head, rows) {
  var sh = book.getSheetByName(name) || book.insertSheet(name);
  sh.getRange(1, 1, Math.max(sh.getMaxRows(), 1), head.length).clearContent();
  sh.getRange(1, 1, 1, head.length).setValues([head]);
  if (rows.length) sh.getRange(2, 1, rows.length, head.length).setValues(rows);
  sh.setFrozenRows(1);
}
