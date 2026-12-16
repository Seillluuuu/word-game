/**
 * You Will English – 학생 기록 저장 + 명단 제공용 Apps Script (기록 시트에 붙은 스크립트)
 *
 * 설치는 clasp로 한다 (apps-script 폴더에서):
 *   clasp login → clasp create-script --type sheets --title "You Will English 기록" → clasp push
 *   → 스크립트 편집기에서 setup 실행(권한 허용) → 웹 앱 배포(실행: 나 / 액세스: 모든 사용자)
 *   → …/exec URL을 게임 index.html 의 RECORD_URL 에 넣는다.
 *
 * 기록 시트 탭:
 *   설정   B1 = 학원 코드(숫자 4자리). 아이들이 폰에서 처음 한 번 입력한다. 바꾸면 10분 안에 반영.
 *   학생   1행 = 반 이름, 아래로 학생 영어 이름. (명단은 여기에만 둔다. 공개 단어 시트나 git에 두지 말 것)
 *   기록 / 학생별 / 주별   게임 기록과 요약.
 * 이 시트는 공유하지 않는다 (원장: 편집자, 선생님: 뷰어).
 */

// ===== 설정 =====
const WORD_SHEET_ID = '1bocZuP_ZQhVWdxCxXgoLdwCK1-ke9NYYSxk48hwQMMk'; // 단어 시트 (setup 때 반 이름만 읽음)
const TZ = 'Asia/Seoul';
const WEEKS = 8; // '주별' 탭에 보여줄 최근 주 수
const MAX_FAILS = 30; // 10분 동안 코드가 이만큼 틀리면 10분간 잠금

const LOG = '기록', SUM = '학생별', WEEK = '주별', ROSTER = '학생', CONF = '설정';
const LOG_HEAD = ['시간', '반', '이름', '날짜', '방향', '방식', '구분', '문제수', '맞힘', '한번에 맞힘', '정답률', '틀린 단어', '중단', 'ID'];

function setup() {
  const ss = SpreadsheetApp.getActive();
  ss.setSpreadsheetTimeZone(TZ);
  const conf = sheet_(CONF);
  if (!String(conf.getRange('B1').getDisplayValue()).trim()) {
    conf.getRange('A1:B1').setValues([['학원 코드', String(Math.floor(1000 + Math.random() * 9000))]]);
    conf.getRange('B1').setNumberFormat('@');
    conf.getRange('A3').setValue('아이들이 게임 처음 열 때 넣는 숫자입니다. 바꾸면 모든 폰에서 새 코드를 다시 넣어야 해요.').setFontColor('#888888');
  }
  const ros = sheet_(ROSTER);
  if (ros.getLastRow() === 0) {
    let classes = [];
    try {
      const v = SpreadsheetApp.openById(WORD_SHEET_ID).getSheetByName('반목록').getDataRange().getDisplayValues();
      classes = v.slice(1).map(r => String(r[0]).trim()).filter(Boolean);
    } catch (e) {}
    if (classes.length) ros.getRange(1, 1, 1, classes.length).setValues([classes]).setFontWeight('bold');
    ros.setFrozenRows(1);
    ros.getRange('A:Z').setNumberFormat('@');
  }
  const log = sheet_(LOG);
  if (log.getLastRow() === 0) {
    log.appendRow(LOG_HEAD);
    log.setFrozenRows(1);
    log.getRange('A:A').setNumberFormat('yyyy-mm-dd hh:mm');
    log.getRange('K:K').setNumberFormat('0%');
  }
  sheet_(SUM); sheet_(WEEK);
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'updateSummary')
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('updateSummary').timeBased().everyHours(1).create();
  updateSummary();
}

function onOpen() {
  SpreadsheetApp.getUi().createMenu('단어게임').addItem('요약 지금 새로고침', 'updateSummary').addToUi();
}

function sheet_(name) {
  const ss = SpreadsheetApp.getActive();
  return ss.getSheetByName(name) || ss.insertSheet(name);
}

// '학생' 탭 → {반: [이름...]}. 탭이 없거나 비면 null (그때는 이름 확인 없이 저장)
function roster_() {
  const cache = CacheService.getScriptCache();
  const hit = cache.get('roster');
  if (hit) return JSON.parse(hit);
  let out = null;
  const s = SpreadsheetApp.getActive().getSheetByName(ROSTER);
  if (s && s.getLastRow() > 1) {
    const v = s.getDataRange().getDisplayValues();
    out = {};
    (v[0] || []).forEach((h, j) => {
      h = String(h).trim();
      const names = [];
      v.slice(1).forEach(r => { const n = String(r[j]).trim(); if (n && !names.includes(n)) names.push(n); });
      if (h && names.length) out[h] = names;
    });
    if (!Object.keys(out).length) out = null;
  }
  if (out) cache.put('roster', JSON.stringify(out), 600);
  return out;
}

function academyCode_() {
  const cache = CacheService.getScriptCache();
  let c = cache.get('code');
  if (c == null) {
    const s = SpreadsheetApp.getActive().getSheetByName(CONF);
    c = s ? String(s.getRange('B1').getDisplayValue()).trim() : '';
    cache.put('code', c, 600);
  }
  return c;
}

// 'ok' | 'bad' | 'locked'. 틀린 횟수는 스크립트 전체 기준 (마구 넣어보기 방지)
function checkCode_(k) {
  const cache = CacheService.getScriptCache();
  const fails = Number(cache.get('fails') || 0);
  if (fails >= MAX_FAILS) return 'locked';
  const code = academyCode_();
  if (code && String(k == null ? '' : k).trim() === code) return 'ok';
  cache.put('fails', String(fails + 1), 600);
  return 'bad';
}

// ===== 게임에 명단 내려주기 (JSONP: ?action=roster&code=1234&callback=fn) =====
function doGet(e) {
  const p = (e && e.parameter) || {};
  let res;
  try {
    if (p.action === 'ping') res = { ok: true };
    else if (p.action === 'roster') {
      const chk = checkCode_(p.code);
      res = chk === 'ok' ? { ok: true, roster: roster_() || {} } : { ok: false, err: chk };
    } else res = { ok: false, err: 'action' };
  } catch (err) { res = { ok: false, err: 'error' }; }
  const json = JSON.stringify(res);
  const cb = String(p.callback || '');
  if (/^[A-Za-z_$][\w$]{0,63}$/.test(cb))
    return ContentService.createTextOutput(cb + '(' + json + ')').setMimeType(ContentService.MimeType.JAVASCRIPT);
  return ContentService.createTextOutput(json).setMimeType(ContentService.MimeType.JSON);
}

// ===== 게임에서 기록 받기 =====
function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents);
    const str = (x, n) => String(x == null ? '' : x).replace(/[\r\n\t]/g, ' ').trim().slice(0, n);
    const num = x => Math.max(0, Math.min(500, Math.floor(Number(x) || 0)));
    const txt = s => "'" + s; // 시트가 12/8 같은 값을 날짜·수식으로 바꾸지 않게 텍스트로 저장
    const chk = checkCode_(d.k);
    if (chk !== 'ok') return out_(chk === 'locked' ? 'locked' : 'badcode');
    const c = str(d.c, 40), n = str(d.n, 40), id = str(d.id, 40);
    const total = num(d.total), right = Math.min(num(d.right), total), first = Math.min(num(d.first), right);
    if (!c || !n || !total) return out_('bad');
    const r = roster_();
    if (r && !(r[c] || []).includes(n)) return out_('unknown');
    const lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      const cache = CacheService.getScriptCache();
      if (id && cache.get('id:' + id)) return out_('dup');
      const wrong = (Array.isArray(d.wrong) ? d.wrong : []).slice(0, 100).map(w => str(w, 60)).join(', ');
      sheet_(LOG).appendRow([
        new Date(), txt(c), txt(n), txt(str(d.day, 20)),
        d.dir === 'en2ko' ? '영→한' : '한→영',
        d.mode === 'tile' ? '카드' : '키보드',
        d.kind === 'retry' ? '오답복습' : '본게임',
        total, right, first, right / total, txt(wrong), d.quit ? '중단' : '', txt(id)
      ]);
      if (id) cache.put('id:' + id, '1', 21600);
    } finally { lock.releaseLock(); }
    return out_('ok');
  } catch (err) {
    return out_('error');
  }
}
function out_(t) { return ContentService.createTextOutput(t); }

// ===== 요약 만들기 ('학생별', '주별' 탭) =====
function updateSummary() {
  const ss = SpreadsheetApp.getActive();
  const vals = sheet_(LOG).getDataRange().getValues().slice(1).filter(r => r[0] instanceof Date && r[1] && r[2]);
  const recs = vals.map(r => ({
    t: r[0], c: String(r[1]), n: String(r[2]), day: String(r[3]), dir: String(r[4]),
    main: r[6] !== '오답복습', total: Number(r[7]) || 0, right: Number(r[8]) || 0,
    quit: r[12] === '중단', wrong: String(r[11] || '')
  })).filter(x => x.total > 0);
  recs.sort((a, b) => a.t - b.t);

  // 학생 순서: 명단 순서대로, 기록에만 있는 학생은 뒤에
  const students = [], seen = {};
  const add = (c, n) => { const k = c + '|' + n; if (!seen[k]) { seen[k] = { c, n, recs: [] }; students.push(seen[k]); } return seen[k]; };
  const r = roster_();
  if (r) Object.keys(r).forEach(c => r[c].forEach(n => add(c, n)));
  recs.forEach(x => add(x.c, x.n).recs.push(x));

  const now = new Date(), weekAgo = new Date(now.getTime() - 7 * 864e5);
  const pct = v => v == null ? '' : Math.round(v * 100) / 100;
  const avg = a => a.length ? a.reduce((s, v) => s + v, 0) / a.length : null;

  const head = ['반', '이름', '본게임 횟수', '최근 7일', '오답복습', '마지막으로 한 날', '평균 정답률',
    '반복한 날짜 세트', '처음 정답률', '최근 정답률', '상승(%p)', '자주 틀린 단어'];
  const rows = students.map(s => {
    const main = s.recs.filter(x => x.main);
    const full = main.filter(x => !x.quit);
    const last = s.recs.length ? s.recs[s.recs.length - 1].t : '';
    // 상승률: 같은 날짜 세트·같은 방향을 2번 이상 끝까지 푼 경우, 처음 vs 마지막 정답률
    const sets = {};
    full.forEach(x => (sets[x.day + '|' + x.dir] = sets[x.day + '|' + x.dir] || []).push(x.right / x.total));
    const rep = Object.values(sets).filter(a => a.length >= 2);
    const f = avg(rep.map(a => a[0])), l = avg(rep.map(a => a[a.length - 1]));
    const wc = {};
    s.recs.forEach(x => x.wrong.split(',').map(w => w.trim()).filter(Boolean).forEach(w => wc[w] = (wc[w] || 0) + 1));
    const top = Object.keys(wc).sort((a, b) => wc[b] - wc[a]).slice(0, 3).map(w => wc[w] > 1 ? `${w}(${wc[w]})` : w).join(', ');
    return [s.c, s.n, main.length, main.filter(x => x.t >= weekAgo).length,
      s.recs.length - main.length, last,
      pct(avg(full.map(x => x.right / x.total))), rep.length,
      pct(f), pct(l), f == null ? '' : Math.round((l - f) * 100), top];
  });
  writeTable_(ss, SUM, head, rows, sh => {
    sh.getRange(2, 6, Math.max(rows.length, 1), 1).setNumberFormat('yyyy-mm-dd hh:mm');
    sh.getRange(2, 7, Math.max(rows.length, 1), 1).setNumberFormat('0%');
    sh.getRange(2, 9, Math.max(rows.length, 1), 2).setNumberFormat('0%');
  });

  // 주별: 최근 WEEKS주, 칸 = "횟수회 평균%" (본게임, 끝까지 푼 것 기준 평균)
  const monday = d => {
    const u = Number(Utilities.formatDate(d, TZ, 'u'));
    return Utilities.formatDate(new Date(d.getTime() - (u - 1) * 864e5), TZ, 'yyyy-MM-dd');
  };
  const weeks = [];
  for (let i = WEEKS - 1; i >= 0; i--) weeks.push(monday(new Date(now.getTime() - i * 7 * 864e5)));
  const wHead = ['반', '이름'].concat(weeks.map(w => Number(w.slice(5, 7)) + '/' + Number(w.slice(8)) + ' 주'));
  const wRows = students.map(s => [s.c, s.n].concat(weeks.map(w => {
    const xs = s.recs.filter(x => x.main && monday(x.t) === w);
    if (!xs.length) return '';
    const done = xs.filter(x => !x.quit);
    const a = avg(done.map(x => x.right / x.total));
    return xs.length + '회' + (a == null ? '' : ' ' + Math.round(a * 100) + '%');
  })));
  writeTable_(ss, WEEK, wHead, wRows);
}

function writeTable_(ss, name, head, rows, fmt) {
  const sh = sheet_(name);
  sh.clear();
  sh.getRange(1, 1, 1, head.length).setValues([head]).setFontWeight('bold');
  if (rows.length) sh.getRange(2, 1, rows.length, head.length).setValues(rows);
  sh.setFrozenRows(1);
  if (fmt) fmt(sh);
  sh.getRange(rows.length + 3, 1).setValue('업데이트: ' + Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm') + ' (1시간마다 자동, 메뉴 [단어게임]에서 바로 새로고침)')
    .setFontColor('#888888');
}
