/**
 * You Will English – 학생 기록 저장용 Apps Script
 *
 * 설치 (기록용 스프레드시트 하나당 한 번):
 *  1. 구글 드라이브에서 새 스프레드시트를 만든다 (예: "You Will English 기록"). 링크 공유는 하지 않는다.
 *  2. [확장 프로그램] → [Apps Script] → 이 파일 내용을 통째로 붙여넣고 저장.
 *  3. 위쪽 함수 목록에서 setup 을 고르고 [실행] → 권한 허용.
 *     ('기록', '학생별', '주별' 탭과 1시간마다 요약을 새로 고치는 트리거가 만들어짐)
 *  4. [배포] → [새 배포] → 유형 "웹 앱" → 다음 사용자 인증 정보로 실행: "나",
 *     액세스 권한이 있는 사용자: "모든 사용자" → 배포 → 나오는 웹 앱 URL(…/exec)을 복사.
 *  5. 그 URL을 게임 index.html 의 RECORD_URL 에 넣는다.
 *  6. 선생님(친구)에게는 이 스프레드시트만 "뷰어" 또는 "편집자"로 공유한다.
 *
 * 코드를 고친 뒤에는 [배포] → [배포 관리] → 연필 → 버전 "새 버전" → 배포 해야 반영된다 (URL 그대로).
 */

// ===== 설정 =====
const WORD_SHEET_ID = '1bocZuP_ZQhVWdxCxXgoLdwCK1-ke9NYYSxk48hwQMMk'; // 단어 시트 ('학생' 탭 명단 확인용)
const TZ = 'Asia/Seoul';
const WEEKS = 8; // '주별' 탭에 보여줄 최근 주 수

const LOG = '기록', SUM = '학생별', WEEK = '주별';
const LOG_HEAD = ['시간', '반', '이름', '날짜', '방향', '방식', '구분', '문제수', '맞힘', '한번에 맞힘', '정답률', '틀린 단어', '중단', 'ID'];

function setup() {
  const ss = SpreadsheetApp.getActive();
  ss.setSpreadsheetTimeZone(TZ);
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

// 단어 시트 '학생' 탭 → {반: [이름...]}. 못 읽으면 null (그때는 이름 확인 없이 저장)
function roster_() {
  const cache = CacheService.getScriptCache();
  const hit = cache.get('roster');
  if (hit) return JSON.parse(hit);
  let out = null;
  try {
    const s = SpreadsheetApp.openById(WORD_SHEET_ID).getSheetByName('학생');
    if (s) {
      const v = s.getDataRange().getDisplayValues();
      out = {};
      (v[0] || []).forEach((h, j) => {
        h = String(h).trim();
        if (h) out[h] = v.slice(1).map(r => String(r[j]).trim()).filter(Boolean);
      });
    }
  } catch (e) { out = null; }
  if (out) cache.put('roster', JSON.stringify(out), 600);
  return out;
}

// ===== 게임에서 기록 받기 =====
function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents);
    const str = (x, n) => String(x == null ? '' : x).replace(/[\r\n\t]/g, ' ').trim().slice(0, n);
    const num = x => Math.max(0, Math.min(500, Math.floor(Number(x) || 0)));
    const txt = s => "'" + s; // 시트가 12/8 같은 값을 날짜·수식으로 바꾸지 않게 텍스트로 저장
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
