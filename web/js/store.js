/* Store: event-sourced progress, local persistence, GitHub Gist sync.
 *
 * Every learning action is an immutable event {u, t, d, k, ...}. All scores,
 * XP, streaks and mastery are derived from the event list, so merging two
 * devices is a simple union by event id (u) with no conflicts.
 */
(function () {
  'use strict';
  var CAA = window.CAA = window.CAA || {};

  var LS = {
    get: function (k, dflt) {
      try { var v = localStorage.getItem(k); return v == null ? dflt : JSON.parse(v); } catch (e) { return dflt; }
    },
    set: function (k, v) {
      try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; }
    },
    del: function (k) { try { localStorage.removeItem(k); } catch (e) {} }
  };
  CAA.LS = LS;

  function rid(n) {
    var s = '', c = 'abcdefghijkmnpqrstuvwxyz23456789';
    for (var i = 0; i < (n || 8); i++) s += c[Math.floor(Math.random() * c.length)];
    return s;
  }
  CAA.rid = rid;

  var device = LS.get('caa.device', null);
  if (!device) { device = rid(6); LS.set('caa.device', device); }

  var DEFAULT_SETTINGS = {
    focus: 'F',          // F | P | B (both)
    sound: false,
    haptics: true,
    theme: 'auto',       // auto | light | dark
    askConfidence: true,
    mockLen: 'full',     // full | half
    name: '',
    resetAt: 0,          // progress reset time: events before it are dropped everywhere (synced via settings)
    t: 0                 // last-modified (for LWW merge)
  };

  var store = {
    device: device,
    events: LS.get('caa.events', []),
    settings: Object.assign({}, DEFAULT_SETTINGS, LS.get('caa.settings', {})),
    sync: LS.get('caa.sync', { token: '', gistId: '', last: 0, status: 'off', error: '' }),
    listeners: []
  };
  CAA.store = store;

  function afterReset(e) { return !store.settings.resetAt || (e.t || 0) >= store.settings.resetAt; }
  store.events = store.events.filter(afterReset);
  var known = {};
  store.events.forEach(function (e) { known[e.u] = 1; });

  function persist() {
    if (!LS.set('caa.events', store.events)) CAA.toast && CAA.toast('Storage full or blocked: progress may not save');
    LS.set('caa.settings', store.settings);
  }

  store.onChange = function (fn) { store.listeners.push(fn); };
  function emit() { store.listeners.forEach(function (fn) { try { fn(); } catch (e) { console.error(e); } }); }

  /** Append an event. kind: a=answer, f=flashcard, l=lab, b=boss, x=mock, r=read sheet, g=flag question */
  store.add = function (k, data) {
    var e = Object.assign({ u: device + '-' + Date.now().toString(36) + '-' + rid(4), t: Date.now(), d: device, k: k }, data || {});
    store.events.push(e);
    known[e.u] = 1;
    persist();
    emit();
    Sync.schedule();
    return e;
  };

  store.setSetting = function (key, val) {
    store.settings[key] = val;
    store.settings.t = Date.now();
    persist();
    emit();
    Sync.schedule();
  };

  store.merge = function (remote) {
    var added = 0;
    if (remote.settings && (remote.settings.t || 0) > (store.settings.t || 0)) {
      store.settings = Object.assign({}, DEFAULT_SETTINGS, remote.settings);
      // A reset made on another device: drop local events from before it.
      var before = store.events.length;
      store.events = store.events.filter(afterReset);
      if (store.events.length !== before) { known = {}; store.events.forEach(function (e) { known[e.u] = 1; }); added++; }
    }
    (remote.events || []).forEach(function (e) {
      if (e && e.u && !known[e.u] && afterReset(e)) { store.events.push(e); known[e.u] = 1; added++; }
    });
    if (added) store.events.sort(function (a, b) { return a.t - b.t; });
    if (added || remote.settings) { persist(); emit(); }
    return added;
  };

  store.exportBlob = function () {
    return { app: 'claude-architect-academy', v: 1, exported: Date.now(), events: store.events, settings: store.settings };
  };

  /** Erase all progress. Recorded as settings.resetAt so synced devices and the gist drop older events too. */
  store.resetAll = function () {
    var now = Date.now();
    store.events = []; known = {};
    store.settings = Object.assign({}, DEFAULT_SETTINGS, { resetAt: now, t: now });
    persist(); emit();
    Sync.schedule();
  };

  /* ---------------- GitHub Gist sync ---------------- */
  var GIST_FILE = 'caa-progress.json';
  var GIST_DESC = 'Claude Architect Academy progress (auto-sync)';
  var API = 'https://api.github.com';
  var timer = null, inflight = false, again = false;

  function saveSync() { LS.set('caa.sync', store.sync); emit(); }
  function setStatus(s, err) { store.sync.status = s; store.sync.error = err || ''; saveSync(); }

  function gh(method, path, body) {
    return fetch(API + path, {
      method: method,
      headers: {
        'Accept': 'application/vnd.github+json',
        'Authorization': 'Bearer ' + store.sync.token,
        'X-GitHub-Api-Version': '2022-11-28',
        'Content-Type': 'application/json'
      },
      body: body ? JSON.stringify(body) : undefined,
      cache: 'no-store'
    }).then(function (r) {
      if (!r.ok) {
        return r.text().then(function (t) {
          var msg = 'GitHub ' + r.status;
          if (r.status === 401) msg = 'Token rejected (401). Check it has the gist scope and has not expired.';
          if (r.status === 404) msg = 'Gist not found (404). It may have been deleted, or the token cannot see it.';
          throw new Error(msg + (t && r.status !== 401 && r.status !== 404 ? ': ' + t.slice(0, 120) : ''));
        });
      }
      return r.status === 204 ? null : r.json();
    });
  }

  function readGist(g) {
    var f = g.files && g.files[GIST_FILE];
    if (!f) return Promise.resolve({ events: [] });
    if (f.truncated && f.raw_url) {
      return fetch(f.raw_url, { cache: 'no-store' }).then(function (r) { return r.json(); });
    }
    try { return Promise.resolve(JSON.parse(f.content || '{}')); } catch (e) { return Promise.resolve({ events: [] }); }
  }

  var Sync = {
    enabled: function () { return !!(store.sync.token && store.sync.gistId); },

    /** First-time setup on a device: find the existing sync gist or create one. */
    connect: function (token) {
      store.sync.token = (token || '').trim();
      saveSync();
      setStatus('pending');
      return gh('GET', '/gists?per_page=100').then(function (list) {
        var found = (list || []).filter(function (g) { return g.files && g.files[GIST_FILE]; })[0];
        if (found) { store.sync.gistId = found.id; saveSync(); return 'found'; }
        return gh('POST', '/gists', {
          description: GIST_DESC, public: false,
          files: (function () { var o = {}; o[GIST_FILE] = { content: JSON.stringify(store.exportBlob()) }; return o; })()
        }).then(function (g) { store.sync.gistId = g.id; saveSync(); return 'created'; });
      }).then(function (how) {
        return Sync.now().then(function () { return how; });
      }).catch(function (e) { setStatus('err', e.message); throw e; });
    },

    disconnect: function () {
      store.sync = { token: '', gistId: '', last: 0, status: 'off', error: '' };
      saveSync();
    },

    schedule: function () {
      if (!Sync.enabled()) return;
      if (store.sync.status !== 'err') setStatus('pending');
      clearTimeout(timer);
      timer = setTimeout(Sync.now, 4000);
    },

    /** Pull, merge, push if remote is missing anything. */
    now: function () {
      if (!Sync.enabled()) return Promise.resolve();
      if (inflight) { again = true; return Promise.resolve(); }
      inflight = true;
      setStatus('pending');
      return gh('GET', '/gists/' + store.sync.gistId).then(readGist).then(function (remote) {
        remote = remote || {};
        var remoteIds = {};
        (remote.events || []).forEach(function (e) { remoteIds[e.u] = 1; });
        var added = store.merge(remote);
        var missing = store.events.some(function (e) { return !remoteIds[e.u]; });
        var settingsNewer = (store.settings.t || 0) > ((remote.settings && remote.settings.t) || 0);
        if (missing || settingsNewer || !remote.events) {
          var files = {}; files[GIST_FILE] = { content: JSON.stringify(store.exportBlob()) };
          return gh('PATCH', '/gists/' + store.sync.gistId, { files: files }).then(function () { return added; });
        }
        return added;
      }).then(function (added) {
        store.sync.last = Date.now();
        setStatus('ok');
        if (added && CAA.toast) CAA.toast('Synced ' + added + ' update' + (added === 1 ? '' : 's') + ' from your other device');
      }).catch(function (e) {
        setStatus('err', e.message || String(e));
      }).then(function () {
        inflight = false;
        if (again) { again = false; Sync.schedule(); }
      });
    }
  };
  CAA.Sync = Sync;

  document.addEventListener('visibilitychange', function () {
    if (!Sync.enabled()) return;
    if (document.visibilityState === 'visible') Sync.now();
    else if (store.sync.status === 'pending') { clearTimeout(timer); Sync.now(); }
  });
  window.addEventListener('online', function () { Sync.enabled() && Sync.now(); });
  if (!Sync.enabled()) store.sync.status = 'off';
})();
