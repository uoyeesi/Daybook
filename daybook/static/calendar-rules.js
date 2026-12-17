/* Daybook: the dates and the event rules.
 *
 * Nothing in this file touches the page or the server, so it also runs under
 * Node, which is how it is tested (tests/js).
 *
 *   dates     plain "YYYY-MM-DD" text, so no time zone can ever move a day
 *   usDays    the federal holidays and observances of a year, from their rules
 *   events    checking an event, repeating, backup files, .ics export
 *
 * The server checks every event again (daybook/rules.py). The checks here are
 * a convenience for the person filling in the form.
 */
(function (root) {
  'use strict';

  /* -------------------------------------------------------------------- dates */

  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const WEEKDAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const SUN = 0, MON = 1, THU = 4, SAT = 6;

  function two(n) { return String(n).padStart(2, '0'); }
  function key(year, month, day) { return year + '-' + two(month) + '-' + two(day); }
  function daysInMonth(year, month) { return new Date(Date.UTC(year, month, 0)).getUTCDate(); }
  function weekday(year, month, day) { return new Date(Date.UTC(year, month - 1, day)).getUTCDay(); }

  // Reads "YYYY-MM-DD". Returns null for anything that is not a real date.
  function parseKey(text) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(text === null || text === undefined ? '' : text));
    if (!m) return null;
    const year = Number(m[1]), month = Number(m[2]), day = Number(m[3]);
    if (month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) return null;
    return { year: year, month: month, day: day };
  }
  function utc(k) { const p = parseKey(k); return Date.UTC(p.year, p.month - 1, p.day); }
  function shift(k, days) {
    const t = new Date(utc(k) + days * 86400000);
    return key(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate());
  }
  function daysApart(from, to) { return Math.round((utc(to) - utc(from)) / 86400000); }

  // The day of the month of, say, the third Monday. n is 1 to 4, or -1 for the last one.
  function nthWeekday(year, month, wanted, n) {
    if (n > 0) return 1 + (wanted - weekday(year, month, 1) + 7) % 7 + (n - 1) * 7;
    const last = daysInMonth(year, month);
    return last - (weekday(year, month, last) - wanted + 7) % 7;
  }

  // The weeks a month view shows, Sunday first, including the days it borrows from its neighbours.
  function monthGrid(year, month) {
    const weeks = [];
    let k = shift(key(year, month, 1), -weekday(year, month, 1));
    do {
      const week = [];
      for (let i = 0; i < 7; i++) {
        week.push({ date: k, inMonth: Number(k.slice(5, 7)) === month });
        k = shift(k, 1);
      }
      weeks.push(week);
    } while (Number(k.slice(5, 7)) === month);
    return weeks;
  }

  /* --------------------------------------------------------------- US holidays */

  // The eleven federal holidays (5 U.S.C. 6103). Each rule gives [month, day] for a year.
  const FEDERAL = [
    { name: 'New Year’s Day', on: function () { return [1, 1]; } },
    { name: 'Martin Luther King Jr. Day', note: 'Officially the Birthday of Martin Luther King, Jr. The third Monday of January.',
      on: function (y) { return [1, nthWeekday(y, 1, MON, 3)]; } },
    { name: 'Presidents’ Day', note: 'Officially Washington’s Birthday. The third Monday of February.',
      on: function (y) { return [2, nthWeekday(y, 2, MON, 3)]; } },
    { name: 'Memorial Day', note: 'The last Monday of May.', on: function (y) { return [5, nthWeekday(y, 5, MON, -1)]; } },
    { name: 'Juneteenth', note: 'Officially Juneteenth National Independence Day.', on: function () { return [6, 19]; } },
    { name: 'Independence Day', on: function () { return [7, 4]; } },
    { name: 'Labor Day', note: 'The first Monday of September.', on: function (y) { return [9, nthWeekday(y, 9, MON, 1)]; } },
    { name: 'Columbus Day', note: 'The second Monday of October. Also observed as Indigenous Peoples’ Day in many states and cities.',
      on: function (y) { return [10, nthWeekday(y, 10, MON, 2)]; } },
    { name: 'Veterans Day', on: function () { return [11, 11]; } },
    { name: 'Thanksgiving', note: 'The fourth Thursday of November.', on: function (y) { return [11, nthWeekday(y, 11, THU, 4)]; } },
    { name: 'Christmas Day', on: function () { return [12, 25]; } },
  ];

  // Days many Americans mark that are not federal holidays. Only days whose date follows a fixed rule.
  const CLOCKS = ' This follows the law as it stood in 2026.';
  const OBSERVANCES = [
    { name: 'Groundhog Day', on: function () { return [2, 2]; } },
    { name: 'Valentine’s Day', on: function () { return [2, 14]; } },
    { name: 'Daylight saving time begins', note: 'Clocks go forward one hour at 2 a.m. The second Sunday of March.' + CLOCKS,
      on: function (y) { return [3, nthWeekday(y, 3, SUN, 2)]; } },
    { name: 'St. Patrick’s Day', on: function () { return [3, 17]; } },
    { name: 'April Fools’ Day', on: function () { return [4, 1]; } },
    { name: 'Patriots’ Day', note: 'A state holiday in Massachusetts and Maine. The third Monday of April.',
      on: function (y) { return [4, nthWeekday(y, 4, MON, 3)]; } },
    { name: 'Earth Day', on: function () { return [4, 22]; } },
    { name: 'Cinco de Mayo', on: function () { return [5, 5]; } },
    { name: 'Mother’s Day', note: 'The second Sunday of May.', on: function (y) { return [5, nthWeekday(y, 5, SUN, 2)]; } },
    { name: 'Flag Day', on: function () { return [6, 14]; } },
    { name: 'Father’s Day', note: 'The third Sunday of June.', on: function (y) { return [6, nthWeekday(y, 6, SUN, 3)]; } },
    { name: 'Patriot Day', note: 'In remembrance of September 11, 2001.', on: function () { return [9, 11]; } },
    { name: 'Halloween', on: function () { return [10, 31]; } },
    { name: 'Daylight saving time ends', note: 'Clocks go back one hour at 2 a.m. The first Sunday of November.' + CLOCKS,
      on: function (y) { return [11, nthWeekday(y, 11, SUN, 1)]; } },
    { name: 'Election Day', note: 'The Tuesday after the first Monday of November.',
      on: function (y) { return [11, nthWeekday(y, 11, MON, 1) + 1]; } },
    { name: 'Black Friday', note: 'The day after Thanksgiving.', on: function (y) { return [11, nthWeekday(y, 11, THU, 4) + 1]; } },
    { name: 'Christmas Eve', on: function () { return [12, 24]; } },
    { name: 'New Year’s Eve', on: function () { return [12, 31]; } },
  ];

  const OBSERVED = 'The weekday most federal offices take off, because the holiday itself falls on a weekend.';
  const cache = {};

  // Every federal holiday and observance of one year, in date order: { date, name, kind, note }.
  function usDays(year) {
    if (cache[year]) return cache[year];
    const days = [];
    FEDERAL.forEach(function (holiday) {
      const on = holiday.on(year), date = key(year, on[0], on[1]), falls = weekday(year, on[0], on[1]);
      days.push({ date: date, name: holiday.name, kind: 'federal', note: holiday.note || '' });
      // On a Saturday it is observed the Friday before; on a Sunday, the Monday after.
      if (falls === SAT || falls === SUN) {
        const observed = shift(date, falls === SAT ? -1 : 1);
        if (observed.slice(0, 4) === String(year)) days.push({ date: observed, name: holiday.name + ' (observed)', kind: 'federal', note: OBSERVED });
      }
    });
    // Next year's New Year's Day, when it falls on a Saturday and is observed on December 31 of this year.
    if (weekday(year + 1, 1, 1) === SAT) days.push({ date: key(year, 12, 31), name: 'New Year’s Day (observed)', kind: 'federal', note: OBSERVED });
    OBSERVANCES.forEach(function (day) {
      const on = day.on(year);
      days.push({ date: key(year, on[0], on[1]), name: day.name, kind: 'observance', note: day.note || '' });
    });
    days.sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
    cache[year] = days;
    return days;
  }

  /* ---------------------------------------------------------------- own events */

  // An event is { id, title, date, time, repeat, notes }. time is "HH:MM" or "" for all day.
  const REPEATS = ['none', 'weekly', 'monthly', 'yearly'];
  const MAX_EVENTS = 2000;

  function makeId() { return 'e' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }
  function text(value, limit) { return String(value === null || value === undefined ? '' : value).trim().slice(0, limit); }

  // What the form checks before saving. Returns one message per field with a problem.
  function validateEvent(input) {
    const errors = {};
    if (!text(input.title, 200)) errors.title = 'Give the event a name.';
    else if (text(input.title, 200).length > 80) errors.title = 'Keep the name to 80 characters or fewer.';
    if (!parseKey(input.date)) errors.date = 'Choose a date.';
    if (input.time && !/^([01]\d|2[0-3]):[0-5]\d$/.test(input.time)) errors.time = 'Enter a time like 09:30, or leave it empty.';
    return errors;
  }

  // Turns anything (form input, a saved record, a line from a backup file) into a well-formed event, or null.
  function cleanEvent(raw) {
    if (!raw || typeof raw !== 'object') return null;
    const title = text(raw.title, 80);
    if (!title || !parseKey(raw.date)) return null;
    return {
      id: /^[A-Za-z0-9_-]{1,40}$/.test(raw.id || '') ? raw.id : makeId(),
      title: title,
      date: String(raw.date),
      time: /^([01]\d|2[0-3]):[0-5]\d$/.test(raw.time || '') ? raw.time : '',
      repeat: REPEATS.indexOf(raw.repeat) === -1 ? 'none' : raw.repeat,
      notes: text(raw.notes, 500),
    };
  }

  // Does this event fall on this day? A monthly event on the 31st skips shorter months,
  // and a yearly one on February 29 only comes round in leap years, as other calendars do.
  function occursOn(event, k) {
    if (k < event.date) return false;
    if (event.repeat === 'weekly') return daysApart(event.date, k) % 7 === 0;
    if (event.repeat === 'monthly') return k.slice(8) === event.date.slice(8);
    if (event.repeat === 'yearly') return k.slice(5) === event.date.slice(5);
    return k === event.date;
  }

  // Everything on one day, in the order it is shown: holidays, observances, then your events by time.
  function itemsOn(k, events, show) {
    show = show || { federal: true, observance: true, mine: true };
    const items = [];
    usDays(Number(k.slice(0, 4))).forEach(function (day) {
      if (day.date === k && show[day.kind]) items.push({ kind: day.kind, title: day.name, note: day.note, time: '' });
    });
    if (show.mine) {
      events.filter(function (event) { return occursOn(event, k); })
        .sort(function (a, b) { return a.time < b.time ? -1 : a.time > b.time ? 1 : a.title.localeCompare(b.title); })
        .forEach(function (event) { items.push({ kind: 'mine', title: event.title, note: event.notes, time: event.time, repeat: event.repeat, id: event.id }); });
    }
    return items;
  }

  // The next things on the calendar, starting from a day (that day included).
  function upcoming(from, events, show, limit, horizon) {
    const found = [];
    for (let i = 0, k = from; i < (horizon || 370) && found.length < limit; i++, k = shift(k, 1)) {
      itemsOn(k, events, show).forEach(function (item) { if (found.length < limit) found.push(Object.assign({ date: k }, item)); });
    }
    return found;
  }

  /* backup files */
  function toBackup(events, savedAt) {
    return JSON.stringify({ app: 'calendar', version: 1, saved: savedAt, events: events }, null, 2);
  }
  function parseBackup(fileText) {
    let data;
    try { data = JSON.parse(fileText); } catch (error) { throw new Error('That file is not a calendar backup.'); }
    const list = Array.isArray(data) ? data : data && Array.isArray(data.events) ? data.events : null;
    if (!list) throw new Error('That file is not a calendar backup.');
    const events = [], seen = {};
    let skipped = 0;
    list.slice(0, MAX_EVENTS).forEach(function (raw) {
      const event = cleanEvent(raw);
      if (!event || seen[event.id]) { skipped++; return; }
      seen[event.id] = true;
      events.push(event);
    });
    return { events: events, skipped: skipped + Math.max(0, list.length - MAX_EVENTS) };
  }

  /* .ics export, the format Outlook, Google Calendar and Apple Calendar all import */
  function icsText(value) {
    return String(value).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');
  }
  // A line may be at most 75 bytes; longer ones continue on the next line after a space.
  function fold(line) {
    const encoder = new TextEncoder();
    let out = '', current = '', bytes = 0;
    for (const ch of line) {
      const size = encoder.encode(ch).length;
      if (bytes + size > 75) { out += current + '\r\n'; current = ' '; bytes = 1; }
      current += ch;
      bytes += size;
    }
    return out + current;
  }
  // stamp is the moment of export, as "YYYYMMDDTHHMMSSZ".
  function toIcs(events, stamp) {
    const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Daybook//Calendar//EN', 'CALSCALE:GREGORIAN'];
    events.forEach(function (event) {
      const day = event.date.replace(/-/g, '');
      lines.push('BEGIN:VEVENT', 'UID:' + event.id + '@daybook', 'DTSTAMP:' + stamp);
      if (event.time) lines.push('DTSTART:' + day + 'T' + event.time.replace(':', '') + '00', 'DURATION:PT1H');
      else lines.push('DTSTART;VALUE=DATE:' + day, 'DTEND;VALUE=DATE:' + shift(event.date, 1).replace(/-/g, ''));
      if (event.repeat !== 'none') lines.push('RRULE:FREQ=' + event.repeat.toUpperCase());
      lines.push('SUMMARY:' + icsText(event.title));
      if (event.notes) lines.push('DESCRIPTION:' + icsText(event.notes));
      lines.push('END:VEVENT');
    });
    lines.push('END:VCALENDAR');
    return lines.map(fold).join('\r\n') + '\r\n';
  }

  const api = {
    MONTHS: MONTHS, WEEKDAYS: WEEKDAYS, FEDERAL: FEDERAL, OBSERVANCES: OBSERVANCES, REPEATS: REPEATS, MAX_EVENTS: MAX_EVENTS,
    key: key, parseKey: parseKey, daysInMonth: daysInMonth, weekday: weekday, shift: shift, daysApart: daysApart, nthWeekday: nthWeekday,
    monthGrid: monthGrid, usDays: usDays, validateEvent: validateEvent, cleanEvent: cleanEvent, occursOn: occursOn, itemsOn: itemsOn,
    upcoming: upcoming, toBackup: toBackup, parseBackup: parseBackup, toIcs: toIcs, fold: fold,
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.CalendarRules = api;
})(typeof window !== 'undefined' ? window : globalThis);
