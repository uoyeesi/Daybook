/* Daybook: the calendar page.
 *
 * calendar-rules.js works out the dates and checks events. This file draws the
 * month and keeps your events on the server through the API, so the same
 * calendar shows up wherever you sign in.
 *
 * Each event carries a version number from the server. Changing an event sends
 * the number back; if another device changed it in the meantime, the server
 * says so instead of overwriting that change.
 */
(function () {
  'use strict';

  const R = window.CalendarRules;
  const stage = document.getElementById('cal');
  const grid = document.getElementById('cal-grid');
  if (!R || !stage || !grid) return;

  const el = function (id) { return document.getElementById(id); };
  const urls = { events: stage.getAttribute('data-events'), bringIn: stage.getAttribute('data-import'), signIn: stage.getAttribute('data-sign-in') };
  const token = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
  const SAVED_SHOW = 'daybook-show-v1';
  const FIRST_YEAR = Number(stage.getAttribute('data-first-year')), LAST_YEAR = Number(stage.getAttribute('data-last-year'));
  const KIND_LABELS = { federal: 'Federal holiday', observance: 'Observance', market: 'Stock market', mine: 'My event' };
  const REPEAT_LABELS = { weekly: 'Every week', monthly: 'Every month', yearly: 'Every year' };

  // Builds an element. Children are added as text unless they are elements, so
  // nothing typed into the form is ever treated as markup.
  function h(tag, attrs) {
    const node = document.createElement(tag);
    for (const name in attrs || {}) {
      const value = attrs[name];
      if (value === false || value === null || value === undefined) continue;
      if (name === 'class') node.className = value;
      else node.setAttribute(name, value === true ? '' : value);
    }
    for (let i = 2; i < arguments.length; i++) append(node, arguments[i]);
    return node;
  }
  function append(node, child) {
    if (child === false || child === null || child === undefined) return;
    if (Array.isArray(child)) child.forEach(function (c) { append(node, c); });
    else node.appendChild(child.nodeType ? child : document.createTextNode(String(child)));
  }

  function longDate(k) { const p = R.parseKey(k); return R.WEEKDAYS[R.weekday(p.year, p.month, p.day)] + ', ' + R.MONTHS[p.month - 1] + ' ' + p.day + ', ' + p.year; }
  function shortDate(k) { const p = R.parseKey(k); return R.WEEKDAYS[R.weekday(p.year, p.month, p.day)].slice(0, 3) + ', ' + R.MONTHS[p.month - 1].slice(0, 3) + ' ' + p.day; }
  function clock(time) {
    if (!time) return '';
    const hour = Number(time.slice(0, 2));
    return (hour % 12 || 12) + ':' + time.slice(3) + (hour < 12 ? ' a.m.' : ' p.m.');
  }
  function todayKey() { const now = new Date(); return R.key(now.getFullYear(), now.getMonth() + 1, now.getDate()); }
  function inRange(k) { const year = Number(k.slice(0, 4)); return year >= FIRST_YEAR && year <= LAST_YEAR; }

  /* talking to the server */

  // Sends one request. Gives back { status, data }. A status of 0 means the
  // server could not be reached at all.
  function send(method, url, body) {
    const headers = { 'X-CSRF-Token': token, 'Accept': 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    return fetch(url, { method: method, credentials: 'same-origin', headers: headers, body: body === undefined ? undefined : JSON.stringify(body) })
      .then(function (response) {
        if (response.status === 401) {
          // Signed out, here or from another device. Nothing more can be done on this page.
          window.location.assign(urls.signIn);
          return new Promise(function () {});
        }
        if (response.status === 204) return { status: 204, data: {} };
        return response.json().then(function (data) { return { status: response.status, data: data || {} }; },
          function () { return { status: response.status, data: {} }; });
      }, function () { return { status: 0, data: {} }; });
  }

  // An event as the server sent it: checked like any other, with its version kept.
  function fromServer(raw) {
    const event = R.cleanEvent(raw);
    if (event) event.version = raw.version;
    return event;
  }
  function withoutVersion(event) {
    return { id: event.id, title: event.title, date: event.date, time: event.time, repeat: event.repeat, notes: event.notes };
  }

  /* what the page remembers */

  let events = [];
  let savedShow = {};
  try { savedShow = JSON.parse(window.localStorage.getItem(SAVED_SHOW)) || {}; } catch (error) { savedShow = {}; }
  const show = { federal: savedShow.federal !== false, observance: savedShow.observance !== false, market: savedShow.market !== false, mine: savedShow.mine !== false };
  const today = todayKey();
  let selected = inRange(today) ? today : R.key(FIRST_YEAR, 1, 1);
  let view = { year: Number(selected.slice(0, 4)), month: Number(selected.slice(5, 7)) };
  let editing = null;             // the id of the event in the form, "new", or null when the form is closed
  let busy = false;               // true while a request to save or delete is on its way
  let lastLoad = 0;

  function say(message) { el('cal-status').textContent = message; }
  function find(id) { return events.filter(function (event) { return event.id === id; })[0]; }
  function put(event) {
    let found = false;
    events = events.map(function (old) { if (old.id !== event.id) return old; found = true; return event; });
    if (!found) events.push(event);
  }
  function fetched() {
    const now = new Date();
    lastLoad = now.getTime();
    // clock() ends in "a.m." or "p.m.", which already closes the sentence.
    el('cal-synced').textContent = 'Up to date with the server at ' + clock(String(now.getHours()).padStart(2, '0') + ':' + String(now.getMinutes()).padStart(2, '0'));
  }

  // Fetches every event. Quiet loads happen in the background and say nothing unless they fail badly.
  function load(quiet) {
    return send('GET', urls.events).then(function (result) {
      if (result.status !== 200) {
        if (!quiet) say('Your events could not be loaded. Check the connection, then reload the page.');
        return false;
      }
      events = (result.data.events || []).map(fromServer).filter(Boolean);
      fetched();
      draw();
      return true;
    });
  }

  /* drawing */

  function drawMonth() {
    el('cal-title').textContent = R.MONTHS[view.month - 1] + ' ' + view.year;
    const body = grid.tBodies[0];
    body.textContent = '';
    R.monthGrid(view.year, view.month).forEach(function (week) {
      const row = h('tr');
      week.forEach(function (cell) {
        const items = inRange(cell.date) ? R.itemsOn(cell.date, events, show) : [];
        const names = items.map(function (item) { return item.title; }).join(', ');
        const classes = 'cal-day' + (cell.inMonth ? '' : ' is-out') + (cell.date === today ? ' is-today' : '') + (cell.date === selected ? ' is-selected' : '');
        row.appendChild(h('td', {}, h('button', {
          type: 'button', 'class': classes, 'data-date': cell.date, tabindex: cell.date === selected ? '0' : '-1', disabled: !inRange(cell.date),
          'aria-label': longDate(cell.date) + (names ? '. ' + names + '.' : ''), 'aria-pressed': cell.date === selected ? 'true' : 'false',
          'aria-current': cell.date === today ? 'date' : false,
        }, h('span', { 'class': 'cal-num' }, Number(cell.date.slice(8))),
          h('span', { 'class': 'cal-chips' },
            items.slice(0, 3).map(function (item) { return h('span', { 'class': 'cal-chip', 'data-kind': item.kind }, item.title); }),
            items.length > 3 && h('span', { 'class': 'cal-more' }, '+' + (items.length - 3))))));
      });
      body.appendChild(row);
    });
    drawCoverage();
    el('cal-prev').disabled = view.year === FIRST_YEAR && view.month === 1;
    el('cal-next').disabled = view.year === LAST_YEAR && view.month === 12;
  }

  // The Fed and report days are copied from published schedules, which only reach so far.
  // Outside that stretch the calendar says so, instead of looking as if nothing is planned.
  function drawCoverage() {
    const schedule = R.SCHEDULE, month = R.key(view.year, view.month, 1).slice(0, 7), note = el('cal-coverage');
    const name = function (k) { return R.MONTHS[Number(k.slice(5, 7)) - 1] + ' ' + k.slice(0, 4); };
    note.hidden = !show.market || (month >= schedule.from.slice(0, 7) && month <= schedule.to.slice(0, 7));
    note.textContent = 'Fed decisions and the jobs, inflation and GDP reports are on this calendar from ' + name(schedule.from) + ' to ' + name(schedule.to) +
      ' only. This month shows the market days that follow a rule.';
  }

  function drawDay() {
    el('cal-day-title').textContent = longDate(selected);
    const list = el('cal-day-list'), items = R.itemsOn(selected, events, show);
    list.textContent = '';
    items.forEach(function (item) {
      const details = [item.time && clock(item.time), item.kind === 'mine' ? REPEAT_LABELS[item.repeat] : KIND_LABELS[item.kind]].filter(Boolean).join(', ');
      list.appendChild(h('li', { 'data-kind': item.kind },
        h('span', { 'class': 'cal-item-title' }, item.title),
        details && h('span', { 'class': 'cal-item-meta' }, details),
        item.note && h('span', { 'class': 'cal-item-note' }, item.note),
        item.kind === 'mine' && h('button', { type: 'button', 'class': 'cal-edit', 'data-edit': item.id, 'aria-label': 'Edit ' + item.title }, 'Edit')));
    });
    if (!items.length) list.appendChild(h('li', { 'class': 'cal-empty' }, 'Nothing on this day.'));
  }

  function drawUpcoming() {
    const list = el('cal-upcoming');
    list.textContent = '';
    R.upcoming(inRange(today) ? today : selected, events, show, 8).forEach(function (item) {
      list.appendChild(h('li', {}, h('button', { type: 'button', 'data-go': item.date, 'data-kind': item.kind },
        h('span', { 'class': 'cal-up-date' }, item.date === today ? 'Today' : shortDate(item.date)),
        h('span', { 'class': 'cal-up-title' }, item.title + (item.time ? ', ' + clock(item.time) : '')))));
    });
    if (!list.children.length) list.appendChild(h('li', { 'class': 'cal-empty' }, 'Nothing in the next year.'));
  }

  function draw() { drawMonth(); drawDay(); drawUpcoming(); }

  // Moves to a day, changing month if needed. Days outside the supported years are ignored.
  function select(k, focus) {
    if (!R.parseKey(k) || !inRange(k)) return;
    selected = k;
    view = { year: Number(k.slice(0, 4)), month: Number(k.slice(5, 7)) };
    if (editing === 'new') el('cal-f-date').value = k;
    draw();
    if (focus) { const button = grid.querySelector('[data-date="' + k + '"]'); if (button) button.focus(); }
  }
  function stepMonth(by) {
    let year = view.year, month = view.month + by;
    if (month < 1) { month = 12; year--; } else if (month > 12) { month = 1; year++; }
    if (year < FIRST_YEAR || year > LAST_YEAR) return;
    select(R.key(year, month, Math.min(Number(selected.slice(8)), R.daysInMonth(year, month))), false);
  }

  /* the form */

  const form = el('cal-form');
  const fields = { title: el('cal-f-title'), date: el('cal-f-date'), time: el('cal-f-time'), repeat: el('cal-f-repeat'), notes: el('cal-f-notes') };

  function showErrors(errors) {
    ['title', 'date', 'time'].forEach(function (name) {
      const message = el('cal-f-' + name + '-error');
      message.textContent = errors[name] || '';
      message.hidden = !errors[name];
      if (errors[name]) { fields[name].setAttribute('aria-invalid', 'true'); fields[name].setAttribute('aria-describedby', message.id); }
      else { fields[name].removeAttribute('aria-invalid'); fields[name].removeAttribute('aria-describedby'); }
    });
  }
  function setBusy(now) {
    busy = now;
    el('cal-save').disabled = now;
    el('cal-delete').disabled = now;
  }
  function openForm(event) {
    editing = event ? event.id : 'new';
    el('cal-form-title').textContent = event ? 'Edit the event' : 'Add an event';
    fields.title.value = event ? event.title : '';
    fields.date.value = event ? event.date : selected;
    fields.time.value = event ? event.time : '';
    fields.repeat.value = event ? event.repeat : 'none';
    fields.notes.value = event ? event.notes : '';
    el('cal-delete').hidden = !event;
    disarmDelete();
    showErrors({});
    form.hidden = false;
    el('cal-add').hidden = true;
    fields.title.focus();
  }
  function closeForm() {
    editing = null;
    form.hidden = true;
    el('cal-add').hidden = false;
  }
  function disarmDelete() { const button = el('cal-delete'); button.textContent = 'Delete'; button.removeAttribute('data-armed'); }

  form.addEventListener('submit', function (submitted) {
    submitted.preventDefault();
    if (busy) return;
    const wasNew = editing === 'new';
    const input = { id: wasNew ? '' : editing, title: fields.title.value, date: fields.date.value, time: fields.time.value, repeat: fields.repeat.value, notes: fields.notes.value };
    const errors = R.validateEvent(input);
    if (!errors.date && !inRange(input.date)) errors.date = 'Choose a date between ' + FIRST_YEAR + ' and ' + LAST_YEAR + '.';
    showErrors(errors);
    if (Object.keys(errors).length) { fields[errors.title ? 'title' : errors.date ? 'date' : 'time'].focus(); return; }

    const event = R.cleanEvent(input);       // for a new event this also makes up its id
    const known = wasNew ? null : find(event.id);
    setBusy(true);
    const request = wasNew
      ? send('POST', urls.events, event)
      : send('PUT', urls.events + '/' + encodeURIComponent(event.id), Object.assign({ version: known ? known.version : 0 }, event));

    request.then(function (result) {
      setBusy(false);
      const latest = result.data.event ? fromServer(result.data.event) : null;
      if ((result.status === 200 || result.status === 201) && latest) {
        put(latest);
        closeForm();
        select(latest.date, false);
        say((wasNew ? 'Added “' : 'Saved “') + latest.title + '”.');
        fetched();
        el('cal-add').focus();
      } else if (result.status === 409 && latest && wasNew) {
        // The same new event reached the server twice. It is there once.
        put(latest);
        closeForm();
        select(latest.date, false);
        say('Added “' + latest.title + '”.');
        el('cal-add').focus();
      } else if (result.status === 409 && latest) {
        // Another device changed it first. Show theirs in the calendar, keep
        // what was typed in the form, and let the person decide.
        put(latest);
        draw();
        say('This event was changed on another device while you were editing it. Save again to replace that change with yours, or Cancel to keep it.');
      } else if (result.status === 404 && !wasNew) {
        events = events.filter(function (old) { return old.id !== event.id; });
        closeForm();
        draw();
        say('“' + event.title + '” was deleted on another device, so there was nothing to save.');
        el('cal-add').focus();
      } else if (result.status === 400 && result.data.fields) {
        showErrors(result.data.fields);
        say(result.data.error || 'Check the marked fields.');
      } else if (result.status === 0) {
        say('The server could not be reached, so nothing was saved. Check the connection and try again.');
      } else {
        say(result.data.error || 'That did not work, and nothing was saved. Try again.');
      }
    });
  });
  el('cal-cancel').addEventListener('click', function () { closeForm(); say(''); el('cal-add').focus(); });
  // Delete asks once more before it does anything.
  el('cal-delete').addEventListener('click', function () {
    const button = el('cal-delete');
    if (busy) return;
    if (!button.hasAttribute('data-armed')) { button.setAttribute('data-armed', ''); button.textContent = 'Really delete?'; return; }
    const gone = find(editing), id = editing;
    setBusy(true);
    send('DELETE', urls.events + '/' + encodeURIComponent(id)).then(function (result) {
      setBusy(false);
      // 404 means another device deleted it first, which comes to the same thing.
      if (result.status === 204 || result.status === 404) {
        events = events.filter(function (event) { return event.id !== id; });
        closeForm();
        draw();
        say(gone ? 'Deleted “' + gone.title + '”.' : 'Deleted.');
        el('cal-add').focus();
      } else {
        disarmDelete();
        say(result.status === 0 ? 'The server could not be reached, so nothing was deleted. Try again.' : (result.data.error || 'That did not work, and nothing was deleted.'));
      }
    });
  });
  el('cal-add').addEventListener('click', function () { openForm(null); });
  el('cal-day-list').addEventListener('click', function (clicked) {
    const id = clicked.target.getAttribute && clicked.target.getAttribute('data-edit');
    const event = id && find(id);
    if (event) openForm(event);
  });

  /* moving around */

  el('cal-prev').addEventListener('click', function () { stepMonth(-1); });
  el('cal-next').addEventListener('click', function () { stepMonth(1); });
  el('cal-today').addEventListener('click', function () { select(inRange(today) ? today : selected, false); });
  grid.addEventListener('click', function (clicked) {
    const button = clicked.target.closest ? clicked.target.closest('.cal-day') : null;
    if (button) select(button.getAttribute('data-date'), true);
  });
  // Arrow keys move day by day and week by week; Page Up and Page Down move by a month.
  grid.addEventListener('keydown', function (pressed) {
    const p = R.parseKey(selected), dow = R.weekday(p.year, p.month, p.day);
    const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -dow, End: 6 - dow };
    let target = null;
    if (Object.prototype.hasOwnProperty.call(moves, pressed.key)) target = R.shift(selected, moves[pressed.key]);
    else if (pressed.key === 'PageUp' || pressed.key === 'PageDown') {
      let year = p.year, month = p.month + (pressed.key === 'PageUp' ? -1 : 1);
      if (month < 1) { month = 12; year--; } else if (month > 12) { month = 1; year++; }
      target = R.key(year, month, Math.min(p.day, R.daysInMonth(year, month)));
    }
    if (!target) return;
    pressed.preventDefault();
    select(target, true);
  });
  el('cal-upcoming').addEventListener('click', function (clicked) {
    const button = clicked.target.closest ? clicked.target.closest('[data-go]') : null;
    if (button) select(button.getAttribute('data-go'), true);
  });

  /* what to show: remembered per browser, since it is about this screen, not the calendar */

  ['federal', 'observance', 'market', 'mine'].forEach(function (kind) {
    const box = el('cal-show-' + kind);
    box.checked = show[kind];
    box.addEventListener('change', function () {
      show[kind] = box.checked;
      try { window.localStorage.setItem(SAVED_SHOW, JSON.stringify(show)); } catch (error) { /* it still works for this visit */ }
      draw();
    });
  });

  /* backup files and export */

  function download(name, contents, type) {
    const link = h('a', { href: URL.createObjectURL(new Blob([contents], { type: type })), download: name });
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }
  function count(n) { return n + (n === 1 ? ' event' : ' events'); }
  el('cal-backup').addEventListener('click', function () {
    download('daybook-backup-' + today + '.json', R.toBackup(events.map(withoutVersion), new Date().toISOString()), 'application/json');
    say('Saved a backup file with ' + count(events.length) + '.');
  });
  el('cal-ics').addEventListener('click', function () {
    if (!events.length) { say('There are no events of yours to export yet.'); return; }
    download('daybook-events.ics', R.toIcs(events, new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z'), 'text/calendar');
    say('Exported ' + count(events.length) + ' as an .ics file.');
  });
  el('cal-restore').addEventListener('change', function () {
    const file = el('cal-restore').files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function () {
      let loaded;
      try { loaded = R.parseBackup(String(reader.result)); } catch (error) { say(error.message); return; }
      say('Loading the backup.');
      send('POST', urls.bringIn, { events: loaded.events }).then(function (result) {
        if (result.status !== 200) {
          say(result.status === 0 ? 'The server could not be reached, so the backup was not loaded.' : (result.data.error || 'The backup could not be loaded.'));
          return;
        }
        events = (result.data.events || []).map(fromServer).filter(Boolean);
        fetched();
        draw();
        const skipped = loaded.skipped + (result.data.skipped || 0);
        say('Loaded the backup: ' + result.data.added + ' new, ' + result.data.updated + ' already here' + (skipped ? ', ' + skipped + ' skipped because they could not be read' : '') + '.');
      });
    };
    reader.onerror = function () { say('That file could not be read.'); };
    reader.readAsText(file);
    el('cal-restore').value = '';
  });

  /* keeping up with other devices: look again whenever this page comes back into view */

  function lookAgain() {
    if (document.visibilityState !== 'visible' || editing !== null || busy) return;
    if (Date.now() - lastLoad < 5000) return;
    load(true);
  }
  document.addEventListener('visibilitychange', lookAgain);
  window.addEventListener('focus', lookAgain);

  draw();
  say('Loading your events.');
  load(false).then(function (loaded) { if (loaded) say(''); });
})();
