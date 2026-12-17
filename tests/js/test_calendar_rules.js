// Checks the dates, the holiday rules and the event rules in calendar-rules.js.
// Plain Node, nothing to install:  node tests/js/test_calendar_rules.js
//
// The federal holidays are checked against the schedules the Office of
// Personnel Management publishes, and the clock-change days against the
// published dates.
const assert = require('assert');
const path = require('path');
const C = require(path.join(__dirname, '..', '..', 'daybook', 'static', 'calendar-rules.js'));
let passed = 0;
  const problems = [];
const ok = (name, fn) => { try { fn(); passed++; console.log('  ok  ' + name); } catch (e) { problems.push(name); console.log('  FAIL ' + name + ': ' + e.message.replace(/\s+/g, ' ').slice(0, 260)); } };
const on = (year, name) => C.usDays(year).filter(d => d.name === name).map(d => d.date);
const federal = year => C.usDays(year).filter(d => d.kind === 'federal').map(d => d.date + ' ' + d.name);

console.log('dates');
ok('keys, real dates only, shifting across months and years, leap years', () => {
  assert.strictEqual(C.key(2026, 3, 9), '2026-03-09');
  assert.deepStrictEqual(C.parseKey('2028-02-29'), { year: 2028, month: 2, day: 29 });
  for (const bad of ['2027-02-29', '2026-13-01', '2026-00-10', '2026-04-31', '26-04-01', '2026-4-1', '', null, undefined, '2026-04-01T00:00']) assert.strictEqual(C.parseKey(bad), null, String(bad));
  assert.strictEqual(C.shift('2026-12-31', 1), '2027-01-01');
  assert.strictEqual(C.shift('2028-03-01', -1), '2028-02-29');
  assert.strictEqual(C.shift('2027-03-01', -1), '2027-02-28');
  assert.strictEqual(C.shift('2026-03-08', 1), '2026-03-09');
  assert.strictEqual(C.daysApart('2026-03-07', '2026-03-09'), 2);
  assert.strictEqual(C.daysApart('2026-11-01', '2026-11-02'), 1);
  assert.strictEqual(C.daysApart('2026-01-01', '2027-01-01'), 365);
  assert.strictEqual(C.daysApart('2028-01-01', '2029-01-01'), 366);
  assert.strictEqual(C.weekday(2026, 12, 25), 5);
  assert.strictEqual(C.weekday(2028, 1, 1), 6);
  assert.strictEqual(C.daysInMonth(2100, 2), 28);
  assert.strictEqual(C.daysInMonth(2028, 2), 29);
});
ok('nth weekday of a month, and the last one', () => {
  assert.strictEqual(C.nthWeekday(2026, 11, 4, 4), 26);
  assert.strictEqual(C.nthWeekday(2026, 5, 1, -1), 25);
  assert.strictEqual(C.nthWeekday(2027, 5, 1, -1), 31);
  assert.strictEqual(C.nthWeekday(2026, 2, 1, 3), 16);
  assert.strictEqual(C.nthWeekday(2026, 3, 0, 2), 8);
  assert.strictEqual(C.nthWeekday(2026, 2, 0, 1), 1);
});
ok('month grids start on Sunday, cover the whole month, and are 4 to 6 weeks', () => {
  for (let y = 2021; y <= 2100; y++) for (let m = 1; m <= 12; m++) { const g = C.monthGrid(y, m);
  assert.ok(g.length >= 4 && g.length <= 6);
  const flat = [].concat(...g);
  assert.strictEqual(flat.length % 7, 0);
    assert.strictEqual(C.weekday(...Object.values(C.parseKey(flat[0].date))), 0);
  const inside = flat.filter(c => c.inMonth);
  assert.strictEqual(inside.length, C.daysInMonth(y, m));
  assert.strictEqual(inside[0].date, C.key(y, m, 1));
    for (let i = 1; i < flat.length; i++) assert.strictEqual(C.daysApart(flat[i - 1].date, flat[i].date), 1); }
  assert.strictEqual(C.monthGrid(2026, 2).length, 4);
  assert.strictEqual(C.monthGrid(2026, 12).length, 5);
  assert.strictEqual(C.monthGrid(2026, 8).length, 6);
});

console.log('federal holidays, checked against the published OPM schedules');
ok('2026', () => assert.deepStrictEqual(federal(2026), ['2026-01-01 New Year’s Day', '2026-01-19 Martin Luther King Jr. Day', '2026-02-16 Presidents’ Day', '2026-05-25 Memorial Day', '2026-06-19 Juneteenth',
  '2026-07-03 Independence Day (observed)', '2026-07-04 Independence Day', '2026-09-07 Labor Day', '2026-10-12 Columbus Day', '2026-11-11 Veterans Day', '2026-11-26 Thanksgiving', '2026-12-25 Christmas Day']));
ok('2027, including New Year’s Day 2028 observed on December 31', () => assert.deepStrictEqual(federal(2027), ['2027-01-01 New Year’s Day', '2027-01-18 Martin Luther King Jr. Day', '2027-02-15 Presidents’ Day', '2027-05-31 Memorial Day',
  '2027-06-18 Juneteenth (observed)', '2027-06-19 Juneteenth', '2027-07-04 Independence Day', '2027-07-05 Independence Day (observed)', '2027-09-06 Labor Day', '2027-10-11 Columbus Day', '2027-11-11 Veterans Day', '2027-11-25 Thanksgiving',
  '2027-12-24 Christmas Day (observed)', '2027-12-25 Christmas Day', '2027-12-31 New Year’s Day (observed)']));
ok('2028: New Year’s Day is a Saturday (its day off was in 2027); Veterans Day observed on Friday', () => { const f = federal(2028);
  assert.ok(f.includes('2028-01-01 New Year’s Day'));
  assert.ok(!f.some(x => /^2028-01-0[2-9].*observed/.test(x)));
  assert.ok(f.includes('2028-11-10 Veterans Day (observed)'));
  assert.ok(f.includes('2028-01-17 Martin Luther King Jr. Day'));
  assert.ok(f.includes('2028-02-21 Presidents’ Day'));
  assert.ok(f.includes('2028-05-29 Memorial Day'));
  assert.ok(f.includes('2028-09-04 Labor Day'));
  assert.ok(f.includes('2028-10-09 Columbus Day'));
  assert.ok(f.includes('2028-11-23 Thanksgiving')); });
ok('2022 and 2023: Sunday holidays are observed on Monday (as they were)', () => { assert.deepStrictEqual(on(2022, 'Juneteenth (observed)'), ['2022-06-20']);
  assert.deepStrictEqual(on(2022, 'Christmas Day (observed)'), ['2022-12-26']);
  assert.deepStrictEqual(on(2023, 'New Year’s Day (observed)'), ['2023-01-02']);
  assert.deepStrictEqual(on(2021, 'New Year’s Day (observed)'), ['2021-12-31']);
  assert.deepStrictEqual(on(2021, 'Independence Day (observed)'), ['2021-07-05']); });
ok('every year 2021 to 2100: eleven holidays, right weekdays, an observed weekday whenever one falls on a weekend', () => {
  for (let y = 2021; y <= 2100; y++) { const days = C.usDays(y), actual = days.filter(d => d.kind === 'federal' && !/observed/.test(d.name));
  assert.strictEqual(actual.length, 11, y);
  const wd = n => { const p = C.parseKey(on(y, n)[0]); return C.weekday(p.year, p.month, p.day); };
    for (const n of ['Martin Luther King Jr. Day', 'Presidents’ Day', 'Memorial Day', 'Labor Day', 'Columbus Day']) assert.strictEqual(wd(n), 1, n + ' ' + y);
  assert.strictEqual(wd('Thanksgiving'), 4);
    for (const d of days) { assert.ok(C.parseKey(d.date) && d.date.startsWith(y + '-'), JSON.stringify(d));
  if (/observed/.test(d.name)) { const p = C.parseKey(d.date), w = C.weekday(p.year, p.month, p.day);
  assert.ok(w === 1 || w === 5, d.name + ' on weekday ' + w); } }
    for (const d of actual) { const p = C.parseKey(d.date), w = C.weekday(p.year, p.month, p.day);
  if (w === 0) assert.deepStrictEqual(on(y, d.name + ' (observed)'), [C.shift(d.date, 1)]); else if (w === 6 && d.name !== 'New Year’s Day') assert.deepStrictEqual(on(y, d.name + ' (observed)'), [C.shift(d.date, -1)]); else if (w !== 6) assert.deepStrictEqual(on(y, d.name + ' (observed)').filter(x => x !== y + '-12-31'), []); }
    assert.strictEqual(on(y, 'New Year’s Day (observed)').includes(y + '-12-31'), C.weekday(y + 1, 1, 1) === 6);
    for (let i = 1; i < days.length; i++) assert.ok(days[i - 1].date <= days[i].date); }
});

console.log('observances');
ok('daylight saving dates 2026 to 2031 match the published ones', () => { const want = { 2026: ['03-08', '11-01'], 2027: ['03-14', '11-07'], 2028: ['03-12', '11-05'], 2029: ['03-11', '11-04'], 2030: ['03-10', '11-03'], 2031: ['03-09', '11-02'] };
  for (const y in want) { assert.deepStrictEqual(on(+y, 'Daylight saving time begins'), [y + '-' + want[y][0]]);
  assert.deepStrictEqual(on(+y, 'Daylight saving time ends'), [y + '-' + want[y][1]]); } });
ok('Mother’s Day, Father’s Day, Election Day, Patriots’ Day, Black Friday', () => {
  assert.deepStrictEqual([2026, 2027, 2028].map(y => on(y, 'Mother’s Day')[0]), ['2026-05-10', '2027-05-09', '2028-05-14']);
  assert.deepStrictEqual([2026, 2027, 2028].map(y => on(y, 'Father’s Day')[0]), ['2026-06-21', '2027-06-20', '2028-06-18']);
  assert.deepStrictEqual([2026, 2027, 2028, 2029, 2030, 2032].map(y => on(y, 'Election Day')[0]), ['2026-11-03', '2027-11-02', '2028-11-07', '2029-11-06', '2030-11-05', '2032-11-02']);
  assert.deepStrictEqual([2026, 2027, 2028].map(y => on(y, 'Patriots’ Day')[0]), ['2026-04-20', '2027-04-19', '2028-04-17']);
  assert.deepStrictEqual([2026, 2027].map(y => on(y, 'Black Friday')[0]), ['2026-11-27', '2027-11-26']);
  for (let y = 2021; y <= 2100; y++) { const e = C.parseKey(on(y, 'Election Day')[0]);
  assert.strictEqual(C.weekday(e.year, e.month, e.day), 2);
  assert.ok(e.day >= 2 && e.day <= 8);
  assert.strictEqual(C.daysApart(on(y, 'Thanksgiving')[0], on(y, 'Black Friday')[0]), 1);
  assert.strictEqual(C.usDays(y).filter(d => d.kind === 'observance').length, 18); }
});
ok('fixed dates', () => { const fixed = { 'Groundhog Day': '02-02', 'Valentine’s Day': '02-14', 'St. Patrick’s Day': '03-17', 'April Fools’ Day': '04-01', 'Earth Day': '04-22', 'Cinco de Mayo': '05-05', 'Flag Day': '06-14', 'Patriot Day': '09-11', 'Halloween': '10-31', 'Christmas Eve': '12-24', 'New Year’s Eve': '12-31', 'Juneteenth': '06-19', 'Veterans Day': '11-11' };
  for (const n in fixed) assert.deepStrictEqual(on(2029, n), ['2029-' + fixed[n]], n); });

console.log('your own events');
const ev = (o) => C.cleanEvent(Object.assign({ id: 'a1', title: 'Dentist', date: '2027-01-31', time: '', repeat: 'none', notes: '' }, o));
ok('checking the form, and cleaning anything into a well-formed event', () => {
  assert.deepStrictEqual(Object.keys(C.validateEvent({})).sort(), ['date', 'title']);
  assert.deepStrictEqual(C.validateEvent({ title: 'x', date: '2027-01-31', time: '09:30' }), {});
  assert.ok(C.validateEvent({ title: 'x', date: '2027-02-30' }).date);
  assert.ok(C.validateEvent({ title: 'x', date: '2027-01-31', time: '25:00' }).time);
  assert.ok(C.validateEvent({ title: 'y'.repeat(81), date: '2027-01-31' }).title);
  assert.ok(C.validateEvent({ title: '   ', date: '2027-01-31' }).title);
  assert.strictEqual(C.cleanEvent(null), null);
  assert.strictEqual(C.cleanEvent({ title: 'x' }), null);
  assert.strictEqual(C.cleanEvent({ title: ' ', date: '2027-01-01' }), null);
  assert.strictEqual(C.cleanEvent({ title: 'x', date: '2027-02-30' }), null);
  const e = C.cleanEvent({ title: '  Lunch  ', date: '2027-05-05', time: '7pm', repeat: 'daily', notes: 5, id: '<bad id>', extra: 'dropped' });
  assert.deepStrictEqual(Object.keys(e).sort(), ['date', 'id', 'notes', 'repeat', 'time', 'title']);
  assert.strictEqual(e.title, 'Lunch');
  assert.strictEqual(e.time, '');
  assert.strictEqual(e.repeat, 'none');
  assert.strictEqual(e.notes, '5');
  assert.match(e.id, /^e[a-z0-9]+$/);
  assert.strictEqual(C.cleanEvent({ title: 't'.repeat(200), date: '2027-05-05' }).title.length, 80);
  assert.strictEqual(C.cleanEvent({ title: 't', date: '2027-05-05', notes: 'n'.repeat(900) }).notes.length, 500);
});
ok('repeats: weekly, monthly (the 31st skips short months), yearly (February 29 only in leap years), never before the start', () => {
  const w = ev({ date: '2027-01-06', repeat: 'weekly' });
  assert.ok(C.occursOn(w, '2027-01-06') && C.occursOn(w, '2027-01-13') && C.occursOn(w, '2027-03-17') && C.occursOn(w, '2028-01-05'));
  assert.ok(!C.occursOn(w, '2027-01-07') && !C.occursOn(w, '2026-12-30'));
  const m = ev({ date: '2027-01-31', repeat: 'monthly' });
  const months = [];
  for (let i = 1; i <= 12; i++) for (let d = 28; d <= C.daysInMonth(2027, i); d++) if (C.occursOn(m, C.key(2027, i, d))) months.push(i);
  assert.deepStrictEqual(months, [1, 3, 5, 7, 8, 10, 12]);
  const y = ev({ date: '2024-02-29', repeat: 'yearly' });
  assert.deepStrictEqual([2024, 2025, 2026, 2027, 2028].map(yr => C.daysInMonth(yr, 2) === 29 && C.occursOn(y, yr + '-02-29')), [true, false, false, false, true]);
  assert.ok(!C.occursOn(y, '2025-02-28') && !C.occursOn(y, '2025-03-01'));
  const b = ev({ date: '2027-07-09', repeat: 'yearly' });
  assert.ok(C.occursOn(b, '2027-07-09') && C.occursOn(b, '2040-07-09') && !C.occursOn(b, '2026-07-09') && !C.occursOn(b, '2027-07-10'));
  const o = ev({});
  assert.ok(C.occursOn(o, '2027-01-31') && !C.occursOn(o, '2028-01-31'));
});
ok('a day’s items come in order and respect what is switched on', () => {
  const events = [ev({ id: 'b', title: 'Dinner', date: '2027-12-24', time: '18:30' }), ev({ id: 'c', title: 'Airport run', date: '2027-12-24', time: '07:15' }), ev({ id: 'd', title: 'Day off', date: '2027-12-24' }), ev({ id: 'e', title: 'Elsewhere', date: '2027-12-23' })];
  assert.deepStrictEqual(C.itemsOn('2027-12-24', events).map(i => i.title), ['Christmas Day (observed)', 'Christmas Eve', 'Markets closed', 'Day off', 'Airport run', 'Dinner']);
  assert.deepStrictEqual(C.itemsOn('2027-12-24', events, { federal: false, observance: true, mine: false }).map(i => i.title), ['Christmas Eve']);
  assert.deepStrictEqual(C.itemsOn('2027-12-26', events).map(i => i.title), []);
  assert.deepStrictEqual(C.itemsOn('2027-12-31', []).map(i => i.title), ['New Year’s Day (observed)', 'New Year’s Eve']);
});
ok('coming up: starts today, crosses the year end, stops at the limit', () => {
  const list = C.upcoming('2027-12-24', [ev({ id: 'z', title: 'Trip', date: '2027-12-28' })], undefined, 7);
  assert.deepStrictEqual(list.map(i => i.date + ' ' + i.title), ['2027-12-24 Christmas Day (observed)', '2027-12-24 Christmas Eve', '2027-12-24 Markets closed', '2027-12-25 Christmas Day', '2027-12-28 Trip', '2027-12-31 New Year’s Day (observed)', '2027-12-31 New Year’s Eve']);
  assert.strictEqual(C.upcoming('2027-01-01', [], { federal: false, observance: false, mine: true }, 5).length, 0);
  assert.strictEqual(C.upcoming('2027-01-02', [ev({ repeat: 'weekly', date: '2026-01-01' })], { federal: false, observance: false, mine: true }, 3).map(i => i.date).join(), '2027-01-07,2027-01-14,2027-01-21');
});
ok('backup files round-trip; junk is refused or skipped', () => {
  const events = [ev({}), ev({ id: 'b2', title: 'Añiversario “quoted”, with; punctuation', date: '2027-09-10', time: '19:00', repeat: 'yearly', notes: 'line one\nline two' })];
  const back = C.parseBackup(C.toBackup(events, '2026-12-12T00:00:00.000Z'));
  assert.deepStrictEqual(back, { events, skipped: 0 });
  assert.deepStrictEqual(C.parseBackup(JSON.stringify(events)).events, events);
  assert.throws(() => C.parseBackup('not json'), /not a calendar backup/);
  assert.throws(() => C.parseBackup('{"events": 5}'), /not a calendar backup/);
  assert.throws(() => C.parseBackup('"text"'), /not a calendar backup/);
  const mixed = C.parseBackup(JSON.stringify({ events: [events[0], { title: 'no date' }, null, events[0], 7, { title: '<img src=x onerror=alert(1)>', date: '2027-03-03' }] }));
  assert.strictEqual(mixed.events.length, 2);
  assert.strictEqual(mixed.skipped, 4);
  assert.strictEqual(mixed.events[1].title, '<img src=x onerror=alert(1)>');
  const many = C.parseBackup(JSON.stringify(Array.from({ length: 2100 }, (_, i) => ({ id: 'n' + i, title: 'E' + i, date: '2027-01-01' }))));
  assert.strictEqual(many.events.length, 2000);
  assert.strictEqual(many.skipped, 100);
});
ok('.ics export: structure, all-day and timed events, repeats, escaping, folding', () => {
  const ics = C.toIcs([ev({ id: 'a1', title: 'Dentist', date: '2027-01-31' }), ev({ id: 'b2', title: 'Dinner; with, friends \\ family', date: '2027-12-31', time: '19:05', repeat: 'yearly', notes: 'Bring:\nwine' }), ev({ id: 'c3', title: 'Ünïcödé ' + 'long '.repeat(30), date: '2028-02-29', repeat: 'weekly' })], '20261212T000000Z');
  assert.ok(ics.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:'));
  assert.ok(ics.endsWith('END:VEVENT\r\nEND:VCALENDAR\r\n'));
  assert.strictEqual((ics.match(/BEGIN:VEVENT/g) || []).length, 3);
  assert.ok(!/[^\r]\n/.test(ics), 'every line must end CRLF');
  for (const line of ics.split('\r\n')) assert.ok(Buffer.byteLength(line, 'utf8') <= 75, 'line too long: ' + line);
  const unfolded = ics.replace(/\r\n /g, '');
  assert.ok(unfolded.includes('UID:a1@daybook\r\nDTSTAMP:20261212T000000Z\r\nDTSTART;VALUE=DATE:20270131\r\nDTEND;VALUE=DATE:20270201\r\nSUMMARY:Dentist\r\nEND:VEVENT'));
  assert.ok(unfolded.includes('DTSTART:20271231T190500\r\nDURATION:PT1H\r\nRRULE:FREQ=YEARLY\r\nSUMMARY:Dinner\\; with\\, friends \\\\ family\r\nDESCRIPTION:Bring:\\nwine'));
  assert.ok(unfolded.includes('DTSTART;VALUE=DATE:20280229\r\nDTEND;VALUE=DATE:20280301\r\nRRULE:FREQ=WEEKLY\r\nSUMMARY:Ünïcödé long long'));
  assert.strictEqual(C.toIcs([], '20261212T000000Z'), 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Daybook//Calendar//EN\r\nCALSCALE:GREGORIAN\r\nEND:VCALENDAR\r\n');
});

console.log('stock market days');
const closed = year => C.marketClosures(year).map(c => c.date.slice(5)).join(' ');
const early = year => C.marketEarlyCloses(year).map(c => c.date.slice(5)).join(' ');
const expiries = year => [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map(m => C.optionsExpiration(year, m).date.slice(5)).join(' ');
const market = (year, name) => C.usDays(year).filter(d => d.kind === 'market' && d.name === name).map(d => d.date);
ok('Easter Sunday, and so Good Friday', () => {
  const want = { 2021: '04-04', 2022: '04-17', 2023: '04-09', 2024: '03-31', 2025: '04-20', 2026: '04-05', 2027: '03-28', 2028: '04-16', 2038: '04-25', 2100: '03-28' };
  for (const y in want) assert.strictEqual(C.key(+y, ...C.easter(+y)), y + '-' + want[y]);
  for (let y = 2021; y <= 2100; y++) {
    const [m, d] = C.easter(y);
    assert.strictEqual(C.weekday(y, m, d), 0, 'Easter ' + y + ' must be a Sunday');
    assert.ok(C.key(y, m, d) >= y + '-03-22' && C.key(y, m, d) <= y + '-04-25', 'Easter ' + y + ' out of range');
  }
});
ok('closed days 2026 to 2028, as the New York Stock Exchange publishes them', () => {
  assert.strictEqual(closed(2026), '01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25');
  assert.strictEqual(closed(2027), '01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24');
  assert.strictEqual(closed(2028), '01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25');
});
ok('closed days 2021 to 2025, as they were (Juneteenth from 2022; no day off for a Saturday New Year’s Day)', () => {
  assert.strictEqual(closed(2021), '01-01 01-18 02-15 04-02 05-31 07-05 09-06 11-25 12-24');
  assert.strictEqual(closed(2022), '01-17 02-21 04-15 05-30 06-20 07-04 09-05 11-24 12-26');
  assert.strictEqual(closed(2023), '01-02 01-16 02-20 04-07 05-29 06-19 07-04 09-04 11-23 12-25');
  assert.strictEqual(closed(2024), '01-01 01-15 02-19 03-29 05-27 06-19 07-04 09-02 11-28 12-25');
  assert.strictEqual(closed(2025), '01-01 01-20 02-17 04-18 05-26 06-19 07-04 09-01 11-27 12-25');
});
ok('every year: closed days are weekdays in that year, nine or ten of them, and never Columbus Day or Veterans Day', () => {
  for (let y = 2021; y <= 2100; y++) {
    const days = C.marketClosures(y);
    assert.ok(days.length === 10 || days.length === 9, y + ' has ' + days.length);
    assert.strictEqual(days.length === 9, y === 2021 || C.weekday(y, 1, 1) === 6, 'nine only in 2021, or when New Year’s Day is a Saturday: ' + y);
    for (const day of days) {
      const p = C.parseKey(day.date), w = C.weekday(p.year, p.month, p.day);
      assert.ok(p.year === y && w >= 1 && w <= 5, day.holiday + ' ' + day.date);
      assert.strictEqual(C.marketOpen(day.date), false);
    }
    const columbus = C.usDays(y).filter(d => d.name === 'Columbus Day')[0].date;
    assert.strictEqual(C.marketOpen(columbus), true, 'the market trades on Columbus Day ' + y);
  }
  assert.strictEqual(C.marketOpen('2027-11-11'), true);    // Veterans Day, a Thursday
  assert.strictEqual(C.marketOpen('2027-11-13'), false);   // a Saturday
});
ok('early closes: the day after Thanksgiving, Christmas Eve on Monday to Thursday, July 3 before a weekday Fourth', () => {
  const want = { 2021: '11-26', 2022: '11-25', 2023: '07-03 11-24', 2024: '07-03 11-29 12-24', 2025: '07-03 11-28 12-24', 2026: '11-27 12-24', 2027: '11-26', 2028: '07-03 11-24' };
  for (const y in want) assert.strictEqual(early(+y), want[y], y);
  for (let y = 2021; y <= 2100; y++) for (const day of C.marketEarlyCloses(y)) assert.strictEqual(C.marketOpen(day.date), true, 'an early close is a trading day: ' + day.date);
});
ok('options expire on the third Friday, or the Thursday before when the market is closed', () => {
  assert.strictEqual(expiries(2026), '01-16 02-20 03-20 04-17 05-15 06-18 07-17 08-21 09-18 10-16 11-20 12-18');   // June 19 is Juneteenth
  assert.strictEqual(expiries(2027), '01-15 02-19 03-19 04-16 05-21 06-17 07-16 08-20 09-17 10-15 11-19 12-17');   // June 18 is Juneteenth observed
  assert.strictEqual(C.optionsExpiration(2025, 4).date, '2025-04-17');                                              // April 18 was Good Friday
  assert.deepStrictEqual(C.optionsExpiration(2027, 6), { date: '2027-06-17', moved: true, quarterly: true });
  assert.deepStrictEqual(C.optionsExpiration(2027, 5), { date: '2027-05-21', moved: false, quarterly: false });
  assert.deepStrictEqual(market(2027, 'Triple witching'), ['2027-03-19', '2027-06-17', '2027-09-17', '2027-12-17']);
  for (let y = 2021; y <= 2100; y++) {
    assert.strictEqual(market(y, 'Triple witching').length, 4);
    assert.strictEqual(market(y, 'Options expiration').length, 8);
    for (let m = 1; m <= 12; m++) {
      const e = C.optionsExpiration(y, m), p = C.parseKey(e.date), w = C.weekday(p.year, p.month, p.day);
      assert.ok(C.marketOpen(e.date) && p.month === m && p.day >= 14 && p.day <= 21, e.date);
      assert.strictEqual(w, e.moved ? 4 : 5, e.date);
    }
  }
});
ok('the published schedules for 2027: the right number of each, all on trading days', () => {
  const S = C.SCHEDULE, count = name => S.days.filter(d => d.name === name)[0].dates.length;
  assert.deepStrictEqual([S.from, S.to], ['2027-01-01', '2027-12-31']);
  assert.ok(C.parseKey(S.checked));
  assert.deepStrictEqual(S.days.map(d => d.name), ['Fed rate decision', 'Jobs report', 'CPI inflation report', 'PCE inflation report', 'GDP, first estimate']);
  assert.deepStrictEqual([count('Fed rate decision'), count('Jobs report'), count('CPI inflation report'), count('PCE inflation report'), count('GDP, first estimate')], [7, 12, 12, 12, 4]);
  for (const kind of S.days) {
    assert.deepStrictEqual(kind.dates, kind.dates.slice().sort(), kind.name + ' is in date order');
    assert.strictEqual(new Set(kind.dates).size, kind.dates.length, kind.name + ' has no date twice');
    for (const date of kind.dates) {
      assert.ok(C.parseKey(date) && date >= S.from && date <= S.to, kind.name + ' ' + date);
      assert.strictEqual(C.marketOpen(date), true, kind.name + ' on a day the market is closed: ' + date);
    }
    if (kind.dates.length === 12) assert.deepStrictEqual(kind.dates.map(d => d.slice(5, 7)), ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12'], kind.name + ': one a month');
  }
  const weekdayOf = date => { const p = C.parseKey(date); return C.weekday(p.year, p.month, p.day); };
  assert.ok(S.days[0].dates.every(d => weekdayOf(d) === 3), 'Fed decisions come on a Wednesday');
  assert.ok(S.days[1].dates.every(d => weekdayOf(d) === 5), 'the jobs report comes on a Friday');
  assert.ok(S.days[4].dates.every(d => S.days[3].dates.includes(d)), 'in 2027 each first GDP estimate comes with a PCE report');
});
ok('they are on the calendar for 2027 and no other year', () => {
  assert.deepStrictEqual(market(2027, 'Fed rate decision'), ['2027-01-27', '2027-03-17', '2027-04-28', '2027-06-09', '2027-07-28', '2027-09-15', '2027-11-17']);
  assert.deepStrictEqual(market(2027, 'Jobs report').slice(0, 3), ['2027-01-08', '2027-02-05', '2027-03-05']);
  assert.deepStrictEqual(market(2027, 'CPI inflation report').slice(-2), ['2027-11-10', '2027-12-10']);
  for (const year of [2026, 2028, 2050]) for (const kind of C.SCHEDULE.days) assert.deepStrictEqual(market(year, kind.name), [], kind.name + ' ' + year);
  assert.strictEqual(market(2028, 'Markets closed').length, 9);
});
ok('a day’s market items sit after the holidays and before your own events, and can be switched off', () => {
  const mine = [C.cleanEvent({ id: 'm1', title: 'Lunch', date: '2027-01-28', time: '12:00' })];
  assert.deepStrictEqual(C.itemsOn('2027-01-28', mine).map(i => i.kind + ':' + i.title), ['market:PCE inflation report', 'market:GDP, first estimate', 'mine:Lunch']);
  assert.deepStrictEqual(C.itemsOn('2027-01-28', mine, { federal: true, observance: true, market: false, mine: true }).map(i => i.title), ['Lunch']);
  assert.deepStrictEqual(C.itemsOn('2027-11-26', []).map(i => i.kind + ':' + i.title), ['observance:Black Friday', 'market:Markets close early']);
  assert.deepStrictEqual(C.itemsOn('2027-03-26', []).map(i => i.title), ['Markets closed']);
  assert.match(C.itemsOn('2027-03-26', [])[0].note, /closed for Good Friday\.$/);
  assert.match(C.itemsOn('2027-06-18', []).filter(i => i.kind === 'market')[0].note, /closed for Juneteenth, which falls on the weekend\.$/);
  assert.match(C.itemsOn('2027-06-17', [])[0].note, /Moved to the day before/);
  for (const day of C.usDays(2027)) if (day.kind === 'market') assert.ok(day.note.length > 20 && /\.$/.test(day.note), day.name);
});

console.log('\n' + passed + ' passed, ' + problems.length + ' failed');
  if (problems.length) process.exit(1);
