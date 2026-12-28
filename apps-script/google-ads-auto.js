/**
 * 오카맨션 구글 광고 자동 최적화 (Google Ads 스크립트)
 * 위치: 구글 광고 → 도구 → 일괄 작업 → 스크립트. 실행 빈도: 매일
 * SHEET_ID 에는 '오카맨션 예약' 스프레드시트 ID를 넣는다 (저장소에는 비워 둠).
 *
 * 절대 하지 않는 것: 예산 변경, 캠페인 켜기·끄기·삭제, 입찰 전략 변경, 직접 만든 광고 문구 수정.
 * '미리보기'로 실행하면 광고는 바뀌지 않고 '구글광고변경기록' 탭에 예정 내용만 적힌다.
 * 멈추기: '구글광고설정' 탭의 자동변경을 OFF 로 바꾼다 (실적 기록은 계속).
 */
var SHEET_ID = 'SHEET_ID_HERE';

var LIMIT = {
  targetCpa: 25000,      // 목표 예약당 광고비(원)
  maxCpc: 1000,          // 자동으로 올릴 수 있는 클릭당 입찰가 상한(원)
  bidStep: 0.1,          // 입찰가는 한 번에 10%씩만
  negativesPerDay: 10,
  keywordsPerDay: 3,
  bidsPerWeek: 10,
  minConversions: 3      // 30일 전환이 이보다 적으면 성과 기준 끄기·입찰 조정은 하지 않음
};
var OWN = ['오카', 'oka'];                                                        // 우리 이름: 절대 제외하지 않음
var LOCAL = ['청주', '미원', '옥화', '운암', '충북', '충청', '세종', '대전', '증평', '괴산', '보은', '진천'];
var CORE = ['펜션', '숙소', '숙박', '캠핑', '온수풀', '수영장', '애견', '반려견', '강아지', '키즈', '물놀이', '바베큐', '불멍', '사우나', '갈만한'];
var IRRELEVANT = ['매매', '분양', '임대', '경매', '급매', '알바', '구인', '채용', '창업', '인테리어', '시공', '설계', '도면', '중고', '미용학원', '동물병원', '장례', '사료'];
var FAR = ['가평', '강릉', '속초', '양양', '춘천', '홍천', '평창', '포천', '양평', '남양주', '파주', '강화', '인천', '제주', '부산', '대구', '울산', '경주', '포항', '거제', '통영', '남해', '여수', '순천', '전주', '군산', '목포', '광주', '태안', '안면도', '대천', '보령'];
var MARK = 'utm_source=google&utm_medium=cpc&utm_campaign=okaauto';               // 이 프로그램이 만든 광고 표시

// '구글광고문구' 탭이 없을 때 처음 채우는 문구 (okastay.kr 에 있는 사실만)
var COPY_HEAD = ['종류', '주제', '문구', '설명1', '설명2', '링크', '사용(Y/N)'];
var COPY_SEED = [
  ['링크', '공통', '', '', '', 'https://okastay.kr/', 'Y'],
  ['링크', '반려견', '', '', '', 'https://okastay.kr/cheongju/cheongju-aegyeon-pension.html', 'Y'],
  ['링크', '키즈', '', '', '', 'https://okastay.kr/day/kids.html', 'Y'],
  ['링크', '온수풀', '', '', '', 'https://okastay.kr/day/warm-pool.html', 'Y'],
  ['제목', '공통', '청주 펜션 오카맨션', '', '', '', 'Y'],
  ['제목', '공통', '청주 미원 오카맨션', '', '', '', 'Y'],
  ['제목', '공통', '홈페이지 예약 신청', '', '', '', 'Y'],
  ['제목', '공통', '당일 이용도 숙박도', '', '', '', 'Y'],
  ['제목', '공통', '실내 바베큐와 불멍', '', '', '', 'Y'],
  ['제목', '공통', '준비 없는 하루여행', '', '', '', 'Y'],
  ['제목', '공통', '평일 1박 10만원부터', '', '', '', 'Y'],
  ['제목', '반려견', '청주 애견동반 펜션', '', '', '', 'Y'],
  ['제목', '반려견', '전 객실 반려견 동반', '', '', '', 'Y'],
  ['제목', '반려견', '반려견 1마리 무료', '', '', '', 'Y'],
  ['제목', '반려견', '인조잔디 애견운동장', '', '', '', 'Y'],
  ['제목', '반려견', '대형견은 301호 가능', '', '', '', 'Y'],
  ['제목', '키즈', '청주 아이랑 갈만한 곳', '', '', '', 'Y'],
  ['제목', '키즈', '짚라인과 에어바운스', '', '', '', 'Y'],
  ['제목', '키즈', '모래놀이와 물감놀이', '', '', '', 'Y'],
  ['제목', '키즈', '오후권 15,000원', '', '', '', 'Y'],
  ['제목', '온수풀', '청주 온수풀 공간 대여', '', '', '', 'Y'],
  ['제목', '온수풀', '온수풀과 사우나 텐트', '', '', '', 'Y'],
  ['제목', '온수풀', '2시간 프라이빗 이용', '', '', '', 'Y'],
  ['제목', '온수풀', '회차당 70,000원', '', '', '', 'Y'],
  ['설명', '공통', '청주 미원 오카맨션. 놀이터, 온수풀, 바베큐, 불멍까지 한곳에서 즐기고 숙박도 할 수 있어요.', '', '', '', 'Y'],
  ['설명', '공통', '요금과 이용 조건을 홈페이지에서 확인하고 예약 신청하세요. 카톡 상담도 가능해요.', '', '', '', 'Y'],
  ['설명', '반려견', '반려견 1마리 무료, 2마리째부터 3만원. 애견운동장이 있는 청주 애견동반 펜션이에요.', '', '', '', 'Y'],
  ['설명', '반려견', '대형견은 단독 루프탑 운동장이 딸린 301호에서. 1마리당 5만원, 사전 문의가 필요해요.', '', '', '', 'Y'],
  ['설명', '키즈', '짚라인, 에어바운스, 모래놀이, 물감놀이. 애견존과 분리된 아이 전용 공간이에요.', '', '', '', 'Y'],
  ['설명', '온수풀', '온수풀과 사우나 텐트를 2시간 동안 우리끼리. 기준 2인, 최대 4인까지 이용해요.', '', '', '', 'Y'],
  ['사이트링크', '', '객실·요금 보기', '객실 8개와 캠핑사이트', '입실 15시, 퇴실 11시', 'https://okastay.kr/stay/', 'Y'],
  ['사이트링크', '', '대형견 301호', '단독 루프탑 애견운동장', '사전 문의 필수', 'https://okastay.kr/rooms/301.html', 'Y'],
  ['사이트링크', '', '온수풀·사우나', '2시간 프라이빗 이용', '회차당 70,000원', 'https://okastay.kr/day/warm-pool.html', 'Y'],
  ['사이트링크', '', '오카키즈', '짚라인과 에어바운스', '오후권 15,000원', 'https://okastay.kr/day/kids.html', 'Y'],
  ['사이트링크', '', '예약 신청', '인원과 옵션 요금 계산', '홈페이지에서 바로 신청', 'https://okastay.kr/reserve.html', 'Y'],
  ['콜아웃', '', '반려견 1마리 무료', '', '', '', 'Y'],
  ['콜아웃', '', '애견운동장', '', '', '', 'Y'],
  ['콜아웃', '', '실내 바베큐장', '', '', '', 'Y'],
  ['콜아웃', '', '당일 이용 가능', '', '', '', 'Y'],
  ['콜아웃', '', '카톡 상담', '', '', '', 'Y']
];
var LOG_HEAD = ['시각', '상태', '종류', '캠페인', '대상', '바뀐 내용', '이유'];

var BOOK, PREVIEW, LOG = [], TODAY_COUNT = {}, WEEK_BIDS = 0;

function main() {
  PREVIEW = AdsApp.getExecutionInfo().isPreview();
  BOOK = SpreadsheetApp.openById(SHEET_ID);
  var on = autoOn_();
  step_('실적 기록', report_);
  step_('계정 상태 기록', status_);
  if (on) {
    loadCounts_();
    var copy = readCopy_();
    var conv = rows_('SELECT metrics.conversions FROM customer WHERE segments.date DURING LAST_30_DAYS')
      .reduce(function (a, r) { return a + num_(r.metrics.conversions); }, 0);
    step_('검색어', function () { searchTerms_(conv); });
    step_('입찰', function () { bids_(conv); });
    step_('광고 문구', function () { ads_(copy); });
    step_('추가 링크', function () { extras_(copy); });
  }
  if (!LOG.length) log_('점검', '', '', on ? '바꿀 것 없음' : '자동변경이 OFF라 실적만 기록', '');
  appendLog_();
}

/* ---------- 기록 ---------- */
function report_() {
  var end = new Date(), start = new Date(end.getTime() - 89 * 86400000), byDay = {};
  rows_('SELECT segments.date, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions FROM campaign ' +
    "WHERE segments.date BETWEEN '" + ymd_(start) + "' AND '" + ymd_(end) + "'").forEach(function (r) {
    var d = r.segments.date, m = r.metrics, o = byDay[d] || (byDay[d] = [d, 0, 0, 0, 0]);
    o[1] += num_(m.impressions); o[2] += num_(m.clicks); o[3] += won_(m.costMicros); o[4] += num_(m.conversions);
  });
  var days = Object.keys(byDay).sort().map(function (k) { var o = byDay[k]; o[3] = Math.round(o[3]); o[4] = Math.round(o[4] * 10) / 10; return o; });
  var terms = rows_('SELECT search_term_view.search_term, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions ' +
    'FROM search_term_view WHERE segments.date DURING LAST_30_DAYS ORDER BY metrics.impressions DESC LIMIT 40').map(function (r) {
    return [r.searchTermView.searchTerm, num_(r.metrics.impressions), num_(r.metrics.clicks), Math.round(won_(r.metrics.costMicros)), Math.round(num_(r.metrics.conversions) * 10) / 10];
  });
  write_('구글광고', ['날짜', '노출', '클릭', '비용(원)', '전환'], days);
  write_('구글광고검색어', ['검색어(최근 30일)', '노출', '클릭', '비용(원)', '전환'], terms);
  sheet_('구글광고').getRange(1, 7, 1, 2).setValues([['갱신', now_()]]);
}

function status_() {
  var out = [];
  rows_('SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.primary_status, campaign.primary_status_reasons, ' +
    "campaign_budget.amount_micros, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions FROM campaign WHERE campaign.status != 'REMOVED' AND segments.date DURING LAST_30_DAYS").forEach(function (r) {
    var c = r.campaign;
    out.push(['캠페인', c.name, c.status, c.advertisingChannelType + ' / ' + c.biddingStrategyType,
      c.primaryStatus + ' ' + (c.primaryStatusReasons || []).join(','), '일예산 ' + Math.round(won_(r.campaignBudget && r.campaignBudget.amountMicros)) + '원',
      num_(r.metrics.impressions), num_(r.metrics.clicks), Math.round(won_(r.metrics.costMicros)), num_(r.metrics.conversions)]);
  });
  rows_('SELECT ad_group.name, ad_group_ad.status, ad_group_ad.ad.id, ad_group_ad.ad.final_urls, ad_group_ad.ad_strength, ad_group_ad.policy_summary.approval_status, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions ' +
    "FROM ad_group_ad WHERE ad_group_ad.status != 'REMOVED' AND campaign.status != 'REMOVED' AND segments.date DURING LAST_30_DAYS").forEach(function (r) {
    var a = r.adGroupAd;
    out.push(['광고', r.adGroup.name + ' #' + a.ad.id, a.status, a.adStrength || '', (a.policySummary || {}).approvalStatus || '', (a.ad.finalUrls || [])[0] || '',
      num_(r.metrics.impressions), num_(r.metrics.clicks), Math.round(won_(r.metrics.costMicros)), num_(r.metrics.conversions)]);
  });
  keywords_().forEach(function (k) {
    out.push(['키워드', k.text, k.status, k.match, k.group, '입찰 ' + Math.round(k.bid) + '원', k.imp, k.clk, Math.round(k.cost), k.conv]);
  });
  rows_("SELECT conversion_action.name, conversion_action.status, conversion_action.type, conversion_action.category, conversion_action.primary_for_goal FROM conversion_action WHERE conversion_action.status != 'REMOVED'").forEach(function (r) {
    var v = r.conversionAction;
    out.push(['전환', v.name, v.status, v.type, v.category, v.primaryForGoal ? '기본' : '보조', '', '', '', '']);
  });
  write_('구글광고상태', ['구분', '이름', '상태', '유형', '세부', '참고', '노출(30일)', '클릭', '비용(원)', '전환'], out);
}

/* ---------- 검색어: 엉뚱한 검색 막기 + 좋은 검색어 추가 ---------- */
function searchTerms_(conv) {
  var have = {};
  rows_("SELECT campaign.id, campaign_criterion.keyword.text FROM campaign_criterion WHERE campaign_criterion.negative = TRUE AND campaign_criterion.type = 'KEYWORD'")
    .forEach(function (r) { have[r.campaign.id + '|' + norm_(r.campaignCriterion.keyword.text)] = 1; });
  var kw = {};
  keywords_().forEach(function (k) { kw[norm_(k.text)] = 1; });

  rows_('SELECT campaign.id, campaign.name, ad_group.id, ad_group.name, search_term_view.search_term, search_term_view.status, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions ' +
    "FROM search_term_view WHERE campaign.status = 'ENABLED' AND ad_group.status = 'ENABLED' AND campaign.advertising_channel_type = 'SEARCH' AND segments.date DURING LAST_30_DAYS ORDER BY metrics.cost_micros DESC").forEach(function (r) {
    var t = norm_(r.searchTermView.searchTerm), m = r.metrics, key = r.campaign.id + '|' + t;
    if (!t || t.length > 80 || t.split(' ').length > 10 || r.searchTermView.status !== 'NONE' || have[key]) return;
    var why = wasteReason_(t, won_(m.costMicros), num_(m.clicks), num_(m.conversions), conv);
    if (why) {
      if (!take_('제외 검색어', LIMIT.negativesPerDay)) return;
      var c = first_(AdsApp.campaigns().withIds([r.campaign.id]).get()); if (!c) return;
      c.createNegativeKeyword('[' + t + ']');
      have[key] = 1;
      log_('제외 검색어', r.campaign.name, t, '이 검색어에는 광고를 안 보여줌', why);
      return;
    }
    if (kw[t] || !goodTerm_(t, num_(m.impressions), num_(m.clicks), num_(m.conversions))) return;
    if (!take_('키워드 추가', LIMIT.keywordsPerDay)) return;
    var g = first_(AdsApp.adGroups().withIds([r.adGroup.id]).get()); if (!g) return;
    done_(g.newKeywordBuilder().withText('[' + t + ']').build());
    kw[t] = 1;
    log_('키워드 추가', r.campaign.name, t, '광고그룹 ' + r.adGroup.name + '에 추가', '클릭 ' + num_(m.clicks) + '회, 전환 ' + num_(m.conversions));
  });
}

function wasteReason_(t, cost, clicks, conversions, accountConv) {
  if (has_(t, OWN) || conversions > 0) return '';
  var bad = IRRELEVANT.filter(function (w) { return t.indexOf(w) >= 0; })[0];
  if (bad) return "숙박·나들이와 무관한 말 '" + bad + "'";
  if (has_(t, LOCAL)) return '';
  var far = FAR.filter(function (w) { return t.split(' ').some(function (x) { return x.indexOf(w) === 0; }); })[0];
  if (far) return "다른 지역 '" + far + "' 검색";
  if (accountConv >= LIMIT.minConversions && cost >= LIMIT.targetCpa && clicks >= 15) return '30일 ' + Math.round(cost) + '원 쓰고 전환 0';
  return '';
}

function goodTerm_(t, imp, clicks, conversions) {
  if (!has_(t, CORE) || has_(t, OWN)) return false;
  return conversions >= 1 || (has_(t, LOCAL) && clicks >= 3 && clicks / Math.max(imp, 1) >= 0.05);
}

/* ---------- 입찰: 수동 입찰 캠페인만, 월요일만, 전환 자료가 있을 때만 ---------- */
function bids_(conv) {
  if (Utilities.formatDate(new Date(), 'Asia/Seoul', 'u') !== '1' && !PREVIEW) return;
  if (conv < LIMIT.minConversions || WEEK_BIDS) return;
  var n = 0, list = keywords_().filter(function (k) { return k.live && k.strategy === 'MANUAL_CPC'; }), live = {};
  list.forEach(function (k) { live[k.groupId] = (live[k.groupId] || 0) + 1; });
  list.forEach(function (k) {
    if (n >= LIMIT.bidsPerWeek || !k.bid) return;
    var to = 0, why = '';
    if (!k.conv && !has_(norm_(k.text), OWN) && k.cost >= LIMIT.targetCpa * 1.5 && k.clk >= 30 && live[k.groupId] > 3) {
      var p = keyword_(k); if (!p) return;
      p.pause(); live[k.groupId]--; n++;
      log_('키워드 끄기', k.campaign, k.text, '일시중지', '30일 ' + Math.round(k.cost) + '원 쓰고 전환 0');
      return;
    }
    if (!k.conv && k.cost >= LIMIT.targetCpa * 0.6) { to = k.bid * (1 - LIMIT.bidStep); why = '비용 ' + Math.round(k.cost) + '원, 전환 0'; }
    else if (k.conv >= 2 && k.cost / k.conv <= LIMIT.targetCpa * 0.7 && k.bid < LIMIT.maxCpc) {
      to = Math.min(k.bid * (1 + LIMIT.bidStep), LIMIT.maxCpc); why = '전환당 ' + Math.round(k.cost / k.conv) + '원으로 목표보다 좋음';
    }
    to = Math.round(to / 10) * 10;
    if (!to || to === Math.round(k.bid)) return;
    var w = keyword_(k); if (!w) return;
    w.bidding().setCpc(to); n++;
    log_('입찰가', k.campaign, k.text, Math.round(k.bid) + '원 → ' + to + '원', why);
  });
}

/* ---------- 광고 문구 ---------- */
function ads_(copy) {
  var ads = {}, words = {};
  rows_('SELECT ad_group.id, ad_group_ad.ad.id, ad_group_ad.status, ad_group_ad.ad.final_url_suffix, ad_group_ad.ad.final_urls, ad_group_ad.ad.responsive_search_ad.headlines, ad_group_ad.ad.responsive_search_ad.descriptions ' +
    "FROM ad_group_ad WHERE ad_group_ad.ad.type = 'RESPONSIVE_SEARCH_AD' AND ad_group_ad.status != 'REMOVED'").forEach(function (r) {
    var a = r.adGroupAd, rs = a.ad.responsiveSearchAd || {};
    (ads[r.adGroup.id] = ads[r.adGroup.id] || []).push({
      id: a.ad.id, on: a.status === 'ENABLED', ours: a.ad.finalUrlSuffix === MARK,
      sig: sig_(texts_(rs.headlines), texts_(rs.descriptions), (a.ad.finalUrls || [])[0])
    });
  });
  keywords_().forEach(function (k) { if (k.live) words[k.groupId] = (words[k.groupId] || '') + ' ' + k.text; });

  var it = AdsApp.adGroups().withCondition("campaign.status = 'ENABLED'").withCondition("ad_group.status = 'ENABLED'")
    .withCondition("campaign.advertising_channel_type = 'SEARCH'").get();
  while (it.hasNext()) {
    var g = it.next(), id = String(g.getId()), mine = ads[id] || [];
    var set = adSet_(copy, theme_(g.getName() + ' ' + (words[id] || '')));
    if (!set || mine.some(function (a) { return a.sig === set.sig; })) continue;   // 이미 있거나, 사람이 꺼 둔 같은 광고는 다시 안 만듦
    var old = mine.filter(function (a) { return a.ours && a.on; });
    if (mine.filter(function (a) { return a.on; }).length - old.length >= 3) continue;
    // 광고그룹당 3개 제한 때문에 자리가 없을 때만 예전 자동 광고를 먼저 끔
    var full = mine.filter(function (a) { return a.on; }).length >= 3, off = function () {
      old.forEach(function (a) { var x = first_(AdsApp.ads().withIds([[id, a.id]]).get()); if (x) x.pause(); });
    };
    if (full) off();
    var op = g.newAd().responsiveSearchAdBuilder().withHeadlines(set.heads).withDescriptions(set.descs)
      .withFinalUrl(set.url).withFinalUrlSuffix(MARK).build();
    if (!op.isSuccessful()) {
      if (full) old.forEach(function (a) { var x = first_(AdsApp.ads().withIds([[id, a.id]]).get()); if (x) x.enable(); });
      log_('오류', g.getCampaign().getName(), g.getName(), '광고를 만들지 못함', op.getErrors().join(' / '));
      continue;
    }
    if (!full) off();
    log_('광고 추가', g.getCampaign().getName(), g.getName(), set.theme + ' 광고: ' + set.heads.join(' | ') + ' // ' + set.descs.join(' | ') + ' → ' + set.url,
      old.length ? '문구가 바뀌어 예전 자동 광고와 교체' : '기존 광고는 그대로 두고 함께 비교');
  }
}

function theme_(s) {
  var count = function (list) { return list.reduce(function (n, w) { return n + s.split(w).length - 1; }, 0); };
  var best = '공통', top = 0;
  [['반려견', ['애견', '반려', '강아지', '대형견', '펫']], ['키즈', ['키즈', '아이', '놀이터', '물놀이']], ['온수풀', ['온수풀', '사우나']]].forEach(function (x) {
    var n = count(x[1]); if (n > top) { top = n; best = x[0]; }
  });
  return best;
}

function adSet_(copy, theme) {
  var pick = function (kind, max) {
    var a = copy.filter(function (c) { return c.kind === kind && c.theme === theme; });
    if (theme !== '공통') a = a.concat(copy.filter(function (c) { return c.kind === kind && c.theme === '공통'; }));
    var seen = {}; return a.map(function (c) { return c.text; }).filter(function (t) { return !seen[t] && (seen[t] = 1); }).slice(0, max);
  };
  var link = copy.filter(function (c) { return c.kind === '링크' && c.theme === theme; })[0] || copy.filter(function (c) { return c.kind === '링크' && c.theme === '공통'; })[0];
  var h = pick('제목', 15), d = pick('설명', 4);
  if (!link || h.length < 3 || d.length < 2) return null;
  return { theme: theme, heads: h, descs: d, url: link.url, sig: sig_(h, d, link.url) };
}

/* ---------- 사이트링크·콜아웃 ---------- */
function extras_(copy) {
  var have = {};
  rows_("SELECT campaign.id, campaign_asset.field_type, asset.sitelink_asset.link_text, asset.callout_asset.callout_text FROM campaign_asset WHERE campaign_asset.status != 'REMOVED'")
    .forEach(function (r) { have[r.campaign.id + '|' + assetText_(r.asset)] = 1; });
  rows_("SELECT customer_asset.field_type, asset.sitelink_asset.link_text, asset.callout_asset.callout_text FROM customer_asset WHERE customer_asset.status != 'REMOVED'")
    .forEach(function (r) { have['*|' + assetText_(r.asset)] = 1; });
  var made = {}, it = AdsApp.campaigns().withCondition("campaign.status = 'ENABLED'").withCondition("campaign.advertising_channel_type = 'SEARCH'").get();
  while (it.hasNext()) {
    var c = it.next();
    copy.forEach(function (x) {
      var link = x.kind === '사이트링크';
      if ((!link && x.kind !== '콜아웃') || have[c.getId() + '|' + x.text] || have['*|' + x.text]) return;
      if (!made[x.text]) {
        if (link) {
          var b = AdsApp.extensions().newSitelinkBuilder().withLinkText(x.text).withFinalUrl(x.url);
          if (x.d1 && x.d2) b = b.withDescription1(x.d1).withDescription2(x.d2);
          made[x.text] = done_(b.build());
        } else made[x.text] = done_(AdsApp.extensions().newCalloutBuilder().withText(x.text).build());
      }
      if (link) c.addSitelink(made[x.text]); else c.addCallout(made[x.text]);
      log_(x.kind + ' 추가', c.getName(), x.text, link ? x.url : '광고 아래 짧은 문구', '광고를 더 크게 보여주기 위해');
    });
  }
}
function assetText_(a) { return ((a && a.sitelinkAsset) || {}).linkText || ((a && a.calloutAsset) || {}).calloutText || ''; }

/* ---------- 문구 탭 ---------- */
function readCopy_() {
  var sh = BOOK.getSheetByName('구글광고문구');
  if (!sh) {
    sh = BOOK.insertSheet('구글광고문구');
    sh.getRange(1, 1, 1, COPY_HEAD.length).setValues([COPY_HEAD]);
    sh.getRange(2, 1, COPY_SEED.length, COPY_HEAD.length).setValues(COPY_SEED);
    sh.setFrozenRows(1);
  }
  if (sh.getLastRow() < 2) return [];
  return sh.getRange(2, 1, sh.getLastRow() - 1, COPY_HEAD.length).getValues().map(function (r) {
    r = r.map(function (v) { return String(v).trim(); });
    return { kind: r[0], theme: r[1] || '공통', text: r[2], d1: r[3], d2: r[4], url: r[5], on: r[6].toUpperCase() === 'Y' };
  }).filter(function (c) {
    if (!c.on) return false;
    var bad = copyError_(c);
    if (bad) log_('문구 확인 필요', '', c.text || c.kind, '이 줄은 쓰지 않음', bad);
    return !bad;
  });
}
function copyError_(c) {
  var max = { '제목': 30, '설명': 90, '사이트링크': 25, '콜아웃': 25 }[c.kind];
  if (!max && c.kind !== '링크') return '모르는 종류';
  if (max && !c.text) return '문구가 비어 있음';
  if (max && width_(c.text) > max) return '너무 김 (한글 ' + Math.floor(max / 2) + '자까지)';
  if (width_(c.d1) > 35 || width_(c.d2) > 35) return '설명이 너무 김 (한글 17자까지)';
  if ((c.kind === '링크' || c.kind === '사이트링크') && !/^https:\/\/okastay\.kr\//.test(c.url)) return '링크는 https://okastay.kr/ 로 시작해야 함';
  return '';
}

/* ---------- 도구 ---------- */
var KW;
function keywords_() {
  return KW || (KW = rows_('SELECT campaign.name, campaign.status, campaign.bidding_strategy_type, ad_group.id, ad_group.name, ad_group.status, ad_group_criterion.criterion_id, ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type, ad_group_criterion.status, ad_group_criterion.effective_cpc_bid_micros, ' +
    "metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions FROM keyword_view WHERE ad_group_criterion.status != 'REMOVED' AND campaign.status != 'REMOVED' AND ad_group.status != 'REMOVED' AND segments.date DURING LAST_30_DAYS").map(function (r) {
    var c = r.adGroupCriterion;
    return { id: c.criterionId, groupId: String(r.adGroup.id), group: r.adGroup.name, campaign: r.campaign.name, strategy: r.campaign.biddingStrategyType,
      text: c.keyword.text, match: c.keyword.matchType, status: c.status, live: c.status === 'ENABLED' && r.campaign.status === 'ENABLED' && r.adGroup.status === 'ENABLED',
      bid: won_(c.effectiveCpcBidMicros), imp: num_(r.metrics.impressions), clk: num_(r.metrics.clicks), cost: won_(r.metrics.costMicros), conv: num_(r.metrics.conversions) };
  }));
}
function keyword_(k) { return first_(AdsApp.keywords().withIds([[k.groupId, k.id]]).get()); }
function rows_(q) { var out = [], it = AdsApp.search(q); while (it.hasNext()) out.push(it.next()); return out; }
function first_(it) { return it.hasNext() ? it.next() : null; }
function done_(op) { if (!op.isSuccessful()) throw new Error(op.getErrors().join(' / ')); return op.getResult(); }
function step_(name, f) { try { f(); } catch (e) { log_('오류', '', name, '이 단계를 건너뜀', String(e && e.message || e)); } }
function num_(v) { return Number(v || 0); }
function won_(v) { return Number(v || 0) / 1e6; }
function ymd_(d) { return Utilities.formatDate(d, 'Asia/Seoul', 'yyyy-MM-dd'); }
function now_() { return Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd HH:mm'); }
function norm_(s) { return String(s || '').toLowerCase().replace(/[^0-9a-z가-힣\s]/g, ' ').replace(/\s+/g, ' ').trim(); }
function has_(t, list) { return list.some(function (w) { return t.indexOf(w) >= 0; }); }
function width_(s) { return String(s || '').split('').reduce(function (n, c) { return n + (c.charCodeAt(0) > 255 ? 2 : 1); }, 0); }
function texts_(a) { return (a || []).map(function (x) { return x.text; }); }
function sig_(h, d, url) { return h.slice().sort().join('|') + '#' + d.slice().sort().join('|') + '#' + url; }
function safe_(v) { return typeof v === 'string' && /^[=+\-@]/.test(v) ? "'" + v : v; }

function sheet_(name) { return BOOK.getSheetByName(name) || BOOK.insertSheet(name); }
function write_(name, head, rows) {
  var sh = sheet_(name);
  sh.getRange(1, 1, sh.getMaxRows(), head.length).clearContent();
  sh.getRange(1, 1, 1, head.length).setValues([head]);
  if (rows.length) sh.getRange(2, 1, rows.length, head.length).setValues(rows.map(function (r) { return r.map(safe_); }));
  sh.setFrozenRows(1);
}
function autoOn_() {
  var sh = BOOK.getSheetByName('구글광고설정');
  if (!sh) {
    sh = BOOK.insertSheet('구글광고설정');
    sh.getRange(1, 1, 2, 3).setValues([['항목', '값', '설명'], ['자동변경', 'ON', 'OFF로 바꾸면 광고는 안 건드리고 실적만 기록해요']]);
  }
  return String(sh.getRange(2, 2).getValue()).trim().toUpperCase() === 'ON';
}
function log_(kind, campaign, target, what, why) {
  LOG.push([now_(), PREVIEW ? '미리보기(안 바뀜)' : kind === '오류' || kind === '점검' || kind === '문구 확인 필요' ? '알림' : '적용', kind, campaign, target, what, why]);
  Logger.log([kind, campaign, target, what, why].join(' · '));
}
function loadCounts_() {
  var sh = BOOK.getSheetByName('구글광고변경기록');
  if (!sh || sh.getLastRow() < 2) return;
  var today = ymd_(new Date()), week = ymd_(new Date(Date.now() - 5 * 86400000));
  sh.getRange(2, 1, sh.getLastRow() - 1, 3).getValues().forEach(function (r) {
    var d = r[0] instanceof Date ? ymd_(r[0]) : String(r[0]).slice(0, 10);
    if (r[1] !== '적용') return;
    if (d === today) TODAY_COUNT[r[2]] = (TODAY_COUNT[r[2]] || 0) + 1;
    if (d >= week && (r[2] === '입찰가' || r[2] === '키워드 끄기')) WEEK_BIDS++;
  });
}
function take_(kind, max) {
  if ((TODAY_COUNT[kind] || 0) >= max) return false;
  TODAY_COUNT[kind] = (TODAY_COUNT[kind] || 0) + 1; return true;
}
function appendLog_() {
  var sh = sheet_('구글광고변경기록');
  if (sh.getLastRow() < 1) { sh.getRange(1, 1, 1, LOG_HEAD.length).setValues([LOG_HEAD]); sh.setFrozenRows(1); }
  var at = sh.getLastRow() + 1, need = at + LOG.length - 1 - sh.getMaxRows();
  if (need > 0) sh.insertRowsAfter(sh.getMaxRows(), need);
  sh.getRange(at, 1, LOG.length, LOG_HEAD.length).setValues(LOG.map(function (r) { return r.map(safe_); }));
}
