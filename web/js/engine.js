/* Engine: derives all game state from the event log, and picks questions adaptively. */
(function () {
  'use strict';
  var CAA = window.CAA;
  var D = window.CAA_DATA || { taxonomy: { tracks: {} }, questions: [], cards: [], sheets: {}, labs: [] };
  CAA.D = D;

  /* ---------- indexes ---------- */
  var Q = {}, CARDS = {}, TASK = {}, DOMAIN = {}, SCEN = {};
  D.questions.forEach(function (q) { Q[q.id] = q; });
  D.cards.forEach(function (c) { CARDS[c.id] = c; });
  Object.keys(D.taxonomy.tracks).forEach(function (tk) {
    var tr = D.taxonomy.tracks[tk];
    tr.domains.forEach(function (d) {
      d.track = tk;
      DOMAIN[d.id] = d;
      d.tasks.forEach(function (t) { t.domain = d.id; t.track = tk; TASK[t.id] = t; });
    });
    (tr.scenarios || []).forEach(function (s) { SCEN[s.id] = s; });
  });
  CAA.idx = { Q: Q, CARDS: CARDS, TASK: TASK, DOMAIN: DOMAIN, SCEN: SCEN };

  /* ---------- constants ---------- */
  var PRIOR = { strong: [3, 1], mid: [2, 2], gap: [1, 3] };       // pseudo-counts: worth ~4 answers
  var DECAY = 0.9;                                                // older evidence fades so recent answers dominate
  var DIFF_W = { 1: 0.8, 2: 1, 3: 1.25 };
  var BOX_MS = [10 * 60e3, 864e5, 3 * 864e5, 7 * 864e5, 16 * 864e5, 35 * 864e5, 70 * 864e5]; // box 0 = missed, retry soon
  var CONF_CREDIT = { guess: 0.5, unsure: 0.85, sure: 1 };
  var LEVELS = ['Prompt Apprentice', 'Token Wrangler', 'Context Keeper', 'Tool Smith', 'Loop Engineer', 'Schema Whisperer',
    'Hook Master', 'Orchestrator', 'Solution Architect', 'Senior Architect', 'Principal Architect', 'Distinguished Architect'];
  CAA.LEVELS = LEVELS;

  function dayKey(t) { var d = new Date(t); return d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate(); }
  CAA.dayKey = dayKey;
  function levelFloor(n) { return Math.round(120 * Math.pow(n - 1, 1.6)); } // XP needed to reach level n
  CAA.levelFloor = levelFloor;

  /* ---------- derive ---------- */
  var cache = { n: -1, s: null };

  CAA.state = function () {
    var ev = CAA.store.events;
    if (cache.n === ev.length && cache.s) return cache.s;
    var s = derive(ev);
    cache = { n: ev.length, s: s };
    return s;
  };

  function derive(events) {
    var s = {
      q: {}, card: {}, task: {}, xp: 0, answers: 0, correct: 0, days: {}, labs: {}, bosses: {}, mocks: [],
      reads: {}, flags: {}, combo: 0, bestCombo: 0, wrongTwiceThenRight: 0, overconfident: 0, sureRight: 0,
      sureTotal: 0, lightningBest: 0, perfectQuick: 0, night: 0, early: 0, cardsDone: 0, todays: null
    };
    Object.keys(TASK).forEach(function (id) {
      var p = PRIOR[TASK[id].prior] || PRIOR.mid;
      s.task[id] = { a: p[0], b: p[1], n: 0, right: 0, last: 0 };
    });
    var today = dayKey(Date.now());
    var td = s.todays = { answers: 0, cards: 0, bosses: 0, bossWins: 0, bestCombo: 0, combo: 0, weak: 0, lightning: 0, reads: 0, mock: 0, labs: 0, xp: 0 };
    var weakSet = null; // computed lazily from mastery at time of answer (approximation: tasks with prior gap or low mastery)

    events.forEach(function (e) {
      var dk = dayKey(e.t);
      var isToday = dk === today;
      var hour = new Date(e.t).getHours();
      var xp0 = s.xp;
      if (e.k === 'a' || e.k === 'f') s.days[dk] = 1;

      if (e.k === 'a') {
        var q = Q[e.q];
        var taskId = (q && q.task) || e.ta;
        var sc = typeof e.s === 'number' ? e.s : (e.c ? 1 : 0);
        var credit = sc * (e.cf ? CONF_CREDIT[e.cf] || 1 : 1);
        var diff = (q && q.difficulty) || 2;
        var ts = s.task[taskId];
        if (ts) {
          var wasWeak = ts.a / (ts.a + ts.b) < 0.45;
          var w = DIFF_W[diff] || 1;
          ts.a = ts.a * DECAY + credit * w;
          ts.b = ts.b * DECAY + (1 - credit) * w;
          ts.n++; if (e.c) ts.right++; ts.last = e.t;
          if (isToday && wasWeak) td.weak++;
        }
        var qs = s.q[e.q] || (s.q[e.q] = { box: 0, due: 0, n: 0, right: 0, wrong: 0, last: 0, lastC: 0 });
        qs.n++; qs.last = e.t; qs.lastC = e.c ? 1 : 0;
        if (e.c) {
          if (qs.wrong >= 2 && qs.right === 0) s.wrongTwiceThenRight++;
          qs.right++;
          var step = e.cf === 'guess' ? 0 : (qs.n === 1 && e.cf === 'sure') ? 2 : 1;
          qs.box = Math.min(qs.box + step, BOX_MS.length - 1);
          if (qs.box === 0) qs.box = 1;
        } else {
          qs.wrong++;
          qs.box = 0;
        }
        qs.due = e.t + BOX_MS[qs.box];
        s.answers++; if (e.c) s.correct++;
        if (e.cf === 'sure') { s.sureTotal++; if (e.c) s.sureRight++; else s.overconfident++; }
        // XP and combo (mock answers do not build combos; no feedback is shown there)
        if (e.m !== 'mock') {
          if (e.c) { s.combo++; } else { s.combo = 0; }
          s.bestCombo = Math.max(s.bestCombo, s.combo);
          var mult = s.combo >= 10 ? 3 : s.combo >= 5 ? 2 : s.combo >= 3 ? 1.5 : 1;
          s.xp += e.c ? Math.round(10 * diff * mult) : 2;
          if (isToday) { td.combo = e.c ? td.combo + 1 : 0; td.bestCombo = Math.max(td.bestCombo, td.combo); }
        } else {
          s.xp += e.c ? 8 * diff : 1;
        }
        if (isToday) td.answers++;
        if (hour >= 22 || hour < 4) s.night++;
        if (hour >= 4 && hour < 7) s.early++;
      } else if (e.k === 'f') {
        var cs = s.card[e.id] || (s.card[e.id] = { box: 0, due: 0, n: 0 });
        cs.n++;
        cs.box = e.g === 0 ? 0 : Math.min(cs.box + e.g, BOX_MS.length - 1);
        cs.due = e.t + BOX_MS[cs.box];
        s.cardsDone++;
        s.xp += e.g === 0 ? 1 : 3;
        // flashcards are light evidence for mastery
        var c = CARDS[e.id];
        if (c && s.task[c.task]) {
          var t2 = s.task[c.task];
          var cr = e.g === 0 ? 0 : 1;
          t2.a = t2.a * 0.97 + cr * 0.35; t2.b = t2.b * 0.97 + (1 - cr) * 0.35;
        }
        if (isToday) td.cards++;
      } else if (e.k === 'l') {
        if (!s.labs[e.id]) {
          s.labs[e.id] = e.t;
          var lab = (D.labs || []).filter(function (l) { return l.id === e.id; })[0];
          s.xp += (lab && lab.xp) || 150;
          (lab && lab.tasks || []).forEach(function (tid) {
            var t3 = s.task[tid]; if (t3) { t3.a += 1.5; }
          });
          if (isToday) td.labs++;
        }
      } else if (e.k === 'b') {
        var key = e.id;
        var bs = s.bosses[key] || (s.bosses[key] = { wins: 0, tries: 0, stars: 0 });
        bs.tries++;
        if (e.win) { bs.wins++; bs.stars = Math.max(bs.stars, e.lives || 1); s.xp += 50 + 25 * (e.lives || 1); }
        if (isToday) { td.bosses++; if (e.win) td.bossWins++; }
      } else if (e.k === 'x') {
        s.mocks.push(e);
        s.xp += 150 + Math.round((e.pct || 0) * 200);
        if (isToday) td.mock++;
      } else if (e.k === 'r') {
        if (!s.reads[e.id]) s.xp += 15;
        s.reads[e.id] = (s.reads[e.id] || 0) + 1;
        if (isToday) td.reads++;
      } else if (e.k === 'z') {
        s.lightningBest = Math.max(s.lightningBest, e.n || 0);
        s.xp += 5 * (e.n || 0);
        if (isToday) td.lightning = Math.max(td.lightning, e.n || 0);
      } else if (e.k === 'g') {
        s.flags[e.q] = e.note || 'flagged';
      } else if (e.k === 'p') {
        s.perfectQuick++;
        s.xp += 25;
      } else if (e.k === 'qd') {
        s.xp += 60; // daily quest reward (logged once per quest per day)
      }
      if (isToday) td.xp += s.xp - xp0;
    });

    // mastery numbers
    Object.keys(s.task).forEach(function (id) {
      var t = s.task[id];
      t.m = t.a / (t.a + t.b);
    });

    // streak
    var streak = 0, d = new Date();
    if (!s.days[dayKey(d.getTime())]) d.setDate(d.getDate() - 1); // today not done yet does not break streak
    while (s.days[dayKey(d.getTime())]) { streak++; d.setDate(d.getDate() - 1); }
    s.streak = streak;
    s.studiedToday = !!s.days[today];

    // level
    var lvl = 1;
    while (s.xp >= levelFloor(lvl + 1)) lvl++;
    s.level = lvl;
    s.levelTitle = LEVELS[Math.min(lvl - 1, LEVELS.length - 1)] + (lvl > LEVELS.length ? ' ' + (lvl - LEVELS.length + 1) : '');
    s.levelPct = (s.xp - levelFloor(lvl)) / (levelFloor(lvl + 1) - levelFloor(lvl));

    s.readiness = { F: readiness(s, 'F'), P: readiness(s, 'P') };
    return s;
  }

  /* ---------- readiness ---------- */
  function readiness(s, track) {
    var tr = D.taxonomy.tracks[track];
    if (!tr) return null;
    var pred = 0, totalW = 0, covered = 0, total = 0, weakest = null, doms = [];
    tr.domains.forEach(function (d) {
      var sum = 0, n = 0, cov = 0;
      d.tasks.forEach(function (t) {
        var ts = s.task[t.id];
        // unseen tasks are counted pessimistically: prior shrunk towards 0.4
        var m = ts.n >= 2 ? ts.m : (ts.n === 1 ? (ts.m + 0.45) / 2 : Math.min(ts.m, 0.45));
        sum += m; n++;
        if (ts.n >= 2) { covered++; cov++; }
        total++;
      });
      var dm = sum / n;
      doms.push({ id: d.id, name: d.name, weight: d.weight, m: dm, cov: cov / d.tasks.length });
      pred += dm * d.weight; totalW += d.weight;
      if (!weakest || dm < weakest.m) weakest = { id: d.id, name: d.name, m: dm };
    });
    pred = pred / totalW;
    if (track === 'P') {
      // Foundations scope is assumed knowledge for Professional: let it carry a share of the score.
      var f = readiness(s, 'F');
      pred = 0.8 * pred + 0.2 * f.pred;
    }
    var coverage = covered / total;
    var light;
    if (s.answers === 0) light = 'grey';
    else if (pred >= 0.75 && coverage >= 0.7 && weakest.m >= 0.6) light = 'green';
    else if (pred >= 0.62) light = 'amber';
    else light = 'red';
    return { pred: pred, coverage: coverage, light: light, weakest: weakest, domains: doms, scaled: toScaled(pred) };
  }

  // [Assumption] the 720 cut maps to roughly 70% correct; the real scale is equated per form and is not published.
  function toScaled(p) {
    var v = p <= 0.7 ? 100 + (p / 0.7) * 620 : 720 + ((p - 0.7) / 0.3) * 280;
    return Math.round(Math.max(100, Math.min(1000, v)) / 10) * 10;
  }
  CAA.toScaled = toScaled;

  /* ---------- adaptive picker ---------- */
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function shuffle(a) { a = a.slice(); for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  CAA.shuffle = shuffle;

  CAA.pool = function (f) {
    f = f || {};
    return D.questions.filter(function (q) {
      if (f.track && f.track !== 'B' && q.track !== f.track) return false;
      if (f.task && q.task !== f.task) return false;
      if (f.domain && TASK[q.task] && TASK[q.task].domain !== f.domain) return false;
      if (f.scenario && q.scenario !== f.scenario) return false;
      if (f.lightning && (q.type !== 'single' || q.artifact || (q.stem || '').length > 420 || q.difficulty === 3)) return false;
      if (f.ids && f.ids.indexOf(q.id) < 0) return false;
      if (f.kind && q.kind !== f.kind) return false;
      if (f.cases && !q.case) return false;
      // The Pro exam only uses 4-option single-answer items, so Pro practice does too.
      if (q.track === 'P' && q.type !== 'single') return false;
      return true;
    });
  };

  /** Score every candidate and return the best one not in `avoid`. */
  CAA.pick = function (pool, avoid, opts) {
    opts = opts || {};
    var s = CAA.state(), now = Date.now(), best = null, bestScore = -1;
    pool.forEach(function (q) {
      if (avoid && avoid.indexOf(q.id) >= 0) return;
      var qs = s.q[q.id];
      var ts = s.task[q.task] || { m: 0.5 };
      var dom = DOMAIN[TASK[q.task] && TASK[q.task].domain] || { weight: 15 };
      var due;
      if (!qs) due = 1.3;                                   // never seen
      else if (now >= qs.due) due = qs.box === 0 ? 1.6      // missed before: re-test
        : 1.0 + Math.min(0.5, (now - qs.due) / 864e5 / 14); // due for review
      else due = 0.03;                                      // not due yet: almost never
      var weakness = 1 - ts.m;
      var diffFit = 1;
      if (ts.m < 0.45) diffFit = q.difficulty === 3 ? 0.7 : 1.15;
      else if (ts.m > 0.72) diffFit = q.difficulty === 3 ? 1.3 : q.difficulty === 1 ? 0.6 : 1;
      if (opts.hard) diffFit *= q.difficulty === 1 ? 0.3 : q.difficulty === 3 ? 1.4 : 1;
      var kindFit = 1;
      if (opts.wantKind) kindFit = q.kind === opts.wantKind ? 1.9 : 0.75;
      var score = (0.35 + 1.6 * weakness) * due * (0.6 + dom.weight / 40) * diffFit * kindFit * rnd(0.75, 1.25);
      if (score > bestScore) { bestScore = score; best = q; }
    });
    return best;
  };

  /** Pick n ids from pool with about `share` of them product-fact items (exam-like mix). */
  CAA.mixPick = function (pool, n, share) {
    share = share == null ? 0.4 : share;
    var facts = shuffle(pool.filter(function (q) { return q.kind === 'fact'; }));
    var judg = shuffle(pool.filter(function (q) { return q.kind !== 'fact'; }));
    var nf = Math.min(facts.length, Math.round(n * share));
    var out = facts.slice(0, nf).concat(judg.slice(0, n - nf));
    if (out.length < n) out = out.concat(facts.slice(nf, nf + (n - out.length)));
    return shuffle(out).map(function (q) { return q.id; });
  };

  /* ---------- case studies (Pro exam format) ---------- */
  CAA.CASES = D.cases || {};
  CAA.caseIds = function () { return Object.keys(CAA.CASES); };
  CAA.caseQs = function (cid) { return D.questions.filter(function (q) { return q.case === cid; }); };

  /** Priority of one question for adaptive picking (weak tasks, unseen, due, missed). */
  function qPriority(q, s, now) {
    var qs = s.q[q.id];
    var ts = s.task[q.task] || { m: 0.5 };
    var due;
    if (!qs) due = 1.3;
    else if (now >= qs.due) due = qs.box === 0 ? 1.6 : 1.0 + Math.min(0.5, (now - qs.due) / 864e5 / 14);
    else due = 0.05;
    return (0.35 + 1.6 * (1 - ts.m)) * due;
  }

  /**
   * Build an exam-shaped queue: nCases case studies, up to `per` questions each, kept in case order.
   * Cases are chosen by how much useful practice they hold; questions within a case by priority.
   */
  CAA.caseQueue = function (nCases, per, avoidCases) {
    var s = CAA.state(), now = Date.now();
    var scored = CAA.caseIds().filter(function (c) { return !avoidCases || avoidCases.indexOf(c) < 0; }).map(function (cid) {
      var qs = CAA.caseQs(cid).map(function (q) { return { q: q, p: qPriority(q, s, now) * rnd(0.85, 1.15) }; });
      qs.sort(function (a, b) { return b.p - a.p; });
      var top = qs.slice(0, per);
      var score = top.reduce(function (t, x) { return t + x.p; }, 0) / Math.max(1, per) * rnd(0.8, 1.2);
      return { cid: cid, score: score, qids: top.map(function (x) { return x.q.id; }) };
    });
    scored.sort(function (a, b) { return b.score - a.score; });
    var pick = scored.slice(0, nCases);
    // Keep each case's questions in authored order, as the exam does.
    return pick.map(function (c) {
      var order = CAA.caseQs(c.cid).map(function (q) { return q.id; });
      return { cid: c.cid, qids: c.qids.slice().sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); }) };
    });
  };

  CAA.dueCards = function (filter) {
    var s = CAA.state(), now = Date.now();
    var cards = D.cards.filter(function (c) {
      if (filter && filter.track && filter.track !== 'B' && TASK[c.task] && TASK[c.task].track !== filter.track) return false;
      if (filter && filter.task && c.task !== filter.task) return false;
      return true;
    });
    var scored = cards.map(function (c) {
      var cs = s.card[c.id];
      var ts = s.task[c.task] || { m: 0.5 };
      var due = !cs ? 1 : now >= cs.due ? 1.5 : 0.1;
      return { c: c, sc: due * (0.4 + (1 - ts.m)) * rnd(0.7, 1.3) };
    });
    scored.sort(function (a, b) { return b.sc - a.sc; });
    return scored.map(function (x) { return x.c; });
  };

  /* ---------- grading ---------- */
  CAA.grade = function (q, resp) {
    if (q.type === 'single') {
      var ok = resp.length === 1 && resp[0] === q.answer[0];
      return { c: ok, s: ok ? 1 : 0 };
    }
    if (q.type === 'multi') {
      var set = {}; q.answer.forEach(function (a) { set[a] = 1; });
      var tp = 0, fp = 0;
      resp.forEach(function (r) { if (set[r]) tp++; else fp++; });
      var exact = tp === q.answer.length && fp === 0;
      return { c: exact, s: Math.max(0, (tp - fp) / q.answer.length) };
    }
    if (q.type === 'order') {
      // resp = array of original indices in learner's order
      var good = 0;
      for (var i = 0; i < resp.length; i++) if (resp[i] === i) good++;
      return { c: good === resp.length, s: good / resp.length };
    }
    if (q.type === 'bucket') {
      var g = 0;
      q.items.forEach(function (it, i) { if (resp[i] === it.b) g++; });
      return { c: g === q.items.length, s: g / q.items.length };
    }
    return { c: false, s: 0 };
  };

  /* ---------- daily quests ---------- */
  var QUEST_POOL = [
    { id: 'ans15', title: 'Answer 15 questions', need: 15, get: function (t) { return t.answers; } },
    { id: 'ans25', title: 'Answer 25 questions', need: 25, get: function (t) { return t.answers; } },
    { id: 'cards10', title: 'Review 10 flashcards', need: 10, get: function (t) { return t.cards; } },
    { id: 'cards20', title: 'Review 20 flashcards', need: 20, get: function (t) { return t.cards; } },
    { id: 'boss', title: 'Win a boss battle', need: 1, get: function (t) { return t.bossWins; } },
    { id: 'combo5', title: 'Hit a 5-answer combo', need: 5, get: function (t) { return t.bestCombo; } },
    { id: 'weak5', title: 'Answer 5 in your weak areas', need: 5, get: function (t) { return t.weak; } },
    { id: 'light8', title: 'Score 8+ in a lightning round', need: 8, get: function (t) { return t.lightning; } },
    { id: 'read1', title: 'Read a cheat sheet', need: 1, get: function (t) { return t.reads; } }
  ];
  CAA.quests = function () {
    var s = CAA.state();
    var seed = 0, dk = dayKey(Date.now());
    for (var i = 0; i < dk.length; i++) seed = (seed * 31 + dk.charCodeAt(i)) >>> 0;
    var picks = [], pool = QUEST_POOL.slice();
    // always one answering quest, one flashcard or reading quest, one challenge quest
    var groups = [['ans15', 'ans25'], ['cards10', 'cards20', 'read1'], ['boss', 'combo5', 'weak5', 'light8']];
    groups.forEach(function (g, gi) {
      var id = g[(seed >> (gi * 3)) % g.length];
      picks.push(pool.filter(function (q) { return q.id === id; })[0]);
    });
    return picks.map(function (q) {
      var have = q.get(s.todays);
      return { id: q.id, title: q.title, need: q.need, have: Math.min(have, q.need), done: have >= q.need };
    });
  };

  /* ---------- badges ---------- */
  CAA.BADGES = [
    { id: 'first', ico: '🌱', name: 'First Step', desc: 'Answer your first question', test: function (s) { return s.answers >= 1; } },
    { id: 'diag', ico: '🧭', name: 'Calibrated', desc: 'Finish the diagnostic', test: function (s) { return CAA.store.events.some(function (e) { return e.k === 'dg'; }); } },
    { id: 'c5', ico: '🔥', name: 'On Fire', desc: '5-answer combo', test: function (s) { return s.bestCombo >= 5; } },
    { id: 'c10', ico: '☄️', name: 'Unstoppable', desc: '10-answer combo', test: function (s) { return s.bestCombo >= 10; } },
    { id: 'c20', ico: '🌋', name: 'Stop Reason: Never', desc: '20-answer combo', test: function (s) { return s.bestCombo >= 20; } },
    { id: 'a100', ico: '💯', name: 'Centurion', desc: 'Answer 100 questions', test: function (s) { return s.answers >= 100; } },
    { id: 'a500', ico: '🏛️', name: 'Pillar of the Loop', desc: 'Answer 500 questions', test: function (s) { return s.answers >= 500; } },
    { id: 's3', ico: '📆', name: 'Habit Forming', desc: '3-day streak', test: function (s) { return s.streak >= 3; } },
    { id: 's7', ico: '🗓️', name: 'Week Warrior', desc: '7-day streak', test: function (s) { return s.streak >= 7; } },
    { id: 'f50', ico: '🃏', name: 'Card Shark', desc: 'Review 50 flashcards', test: function (s) { return s.cardsDone >= 50; } },
    { id: 'f200', ico: '🎴', name: 'Deck Master', desc: 'Review 200 flashcards', test: function (s) { return s.cardsDone >= 200; } },
    { id: 'boss1', ico: '⚔️', name: 'Boss Slayer', desc: 'Win any boss battle', test: function (s) { return Object.keys(s.bosses).some(function (k) { return s.bosses[k].wins; }); } },
    { id: 'bossF', ico: '🗺️', name: 'Six for Six', desc: 'Beat all six Foundations scenario bosses', test: function (s) { return ['S1', 'S2', 'S3', 'S4', 'S5', 'S6'].every(function (k) { return s.bosses[k] && s.bosses[k].wins; }); } },
    { id: 'flawless', ico: '💎', name: 'Flawless', desc: 'Win a boss with all 3 lives', test: function (s) { return Object.keys(s.bosses).some(function (k) { return s.bosses[k].stars >= 3; }); } },
    { id: 'bossP', ico: '🛡️', name: 'Pro Wing Cleared', desc: 'Beat all seven Professional domain bosses', test: function (s) { return ['P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7'].every(function (k) { return s.bosses[k] && s.bosses[k].wins; }); } },
    { id: 'mock1', ico: '📝', name: 'Dress Rehearsal', desc: 'Complete a mock exam', test: function (s) { return s.mocks.length >= 1; } },
    { id: 'mockF', ico: '🎓', name: 'Foundations Ready', desc: 'Pass a full Foundations mock (est. 720+)', test: function (s) { return s.mocks.some(function (m) { return m.track === 'F' && m.full && m.scaled >= 720; }); } },
    { id: 'mockP', ico: '👑', name: 'Professional Ready', desc: 'Pass a full Professional mock (est. 720+)', test: function (s) { return s.mocks.some(function (m) { return m.track === 'P' && m.full && m.scaled >= 720; }); } },
    { id: 'pro1', ico: '🚪', name: 'Into the Pro Wing', desc: 'Answer a Professional question', test: function (s) { return Object.keys(s.q).some(function (id) { return id.charAt(0) === 'P'; }); } },
    { id: 'lab1', ico: '🧪', name: 'Hands Dirty', desc: 'Unlock your first lab', test: function (s) { return Object.keys(s.labs).length >= 1; } },
    { id: 'labPy', ico: '🐍', name: 'Loop Builder', desc: 'Unlock every Python lab', test: function (s) { var py = D.labs.filter(function (l) { return l.kind === 'py'; }); return py.length && py.every(function (l) { return s.labs[l.id]; }); } },
    { id: 'labCc', ico: '🛠️', name: 'Config Wizard', desc: 'Unlock every Claude Code mission', test: function (s) { var cc = D.labs.filter(function (l) { return l.kind === 'cc'; }); return cc.length && cc.every(function (l) { return s.labs[l.id]; }); } },
    { id: 'comeback', ico: '🔁', name: 'Comeback', desc: 'Nail a question you missed twice', test: function (s) { return s.wrongTwiceThenRight >= 1; } },
    { id: 'calib', ico: '🎯', name: 'Well Calibrated', desc: '20+ "sure" answers at 90%+ accuracy', test: function (s) { return s.sureTotal >= 20 && s.sureRight / s.sureTotal >= 0.9; } },
    { id: 'light', ico: '⚡', name: 'Lightning Rod', desc: 'Score 12+ in a lightning round', test: function (s) { return s.lightningBest >= 12; } },
    { id: 'perfect5', ico: '✨', name: 'Clean Sweep', desc: 'Perfect Quick 5', test: function (s) { return s.perfectQuick >= 1; } },
    { id: 'owl', ico: '🦉', name: 'Night Owl', desc: 'Study after 10pm', test: function (s) { return s.night >= 1; } },
    { id: 'lark', ico: '🐦', name: 'Early Bird', desc: 'Study before 7am', test: function (s) { return s.early >= 1; } },
    { id: 'reader', ico: '📚', name: 'Well Read', desc: 'Open every cheat sheet', test: function (s) { var k = Object.keys(D.sheets); return k.length && k.every(function (x) { return s.reads[x]; }); } },
    { id: 'domF', ico: '🏅', name: 'Domain Master', desc: 'Any domain at 85%+ with every task practised', test: function (s) { return Object.keys(DOMAIN).some(function (d) { return DOMAIN[d].tasks.every(function (t) { var x = s.task[t.id]; return x.n >= 2 && x.m >= 0.85; }); }); } },
    { id: 'greenF', ico: '🟢', name: 'Green Light', desc: 'Foundations readiness turns green', test: function (s) { return s.readiness.F && s.readiness.F.light === 'green'; } },
    { id: 'greenP', ico: '💚', name: 'Pro Green Light', desc: 'Professional readiness turns green', test: function (s) { return s.readiness.P && s.readiness.P.light === 'green'; } },
    { id: 'sync', ico: '☁️', name: 'Everywhere', desc: 'Set up cross-device sync', test: function () { return CAA.Sync.enabled(); } },
    { id: 'lvl5', ico: '⭐', name: 'Level 5', desc: 'Reach level 5', test: function (s) { return s.level >= 5; } },
    { id: 'lvl10', ico: '🌟', name: 'Level 10', desc: 'Reach level 10', test: function (s) { return s.level >= 10; } }
  ];
  CAA.earnedBadges = function () {
    var s = CAA.state();
    return CAA.BADGES.filter(function (b) { try { return b.test(s); } catch (e) { return false; } }).map(function (b) { return b.id; });
  };

  /* ---------- lab unlock codes (FNV-1a 32-bit, matches labs/run.py) ---------- */
  CAA.labCode = function (id) {
    var h = 0x811c9dc5;
    var bytes = unescape(encodeURIComponent(id + ':claude-architect-academy'));
    for (var i = 0; i < bytes.length; i++) {
      h ^= bytes.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return id.toUpperCase() + '-' + ('00000000' + h.toString(16).toUpperCase()).slice(-8);
  };
})();
