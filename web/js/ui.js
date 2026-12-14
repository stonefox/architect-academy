/* UI: router, views, quiz player, flashcards, mock exams, gamification effects. */
(function () {
  'use strict';
  const CAA = window.CAA, D = CAA.D, I = CAA.idx, store = CAA.store, esc = CAA.esc;
  const $view = document.getElementById('view');
  const TR = D.taxonomy.tracks;
  const SCEN_ICON = { headset: '🎧', code: '💻', flask: '🧪', wrench: '🔧', pipe: '🚦', table: '📑' };
  const DOM_ICON = { P1: '🏗️', P2: '🧠', P3: '🔌', P4: '📊', P5: '🛡️', P6: '🤝', P7: '🧰' };
  const PRIOR_LABEL = { gap: 'likely gap', mid: 'partial', strong: 'likely strong' };
  const TARGET = 0.72;
  let session = null;

  /* ================= helpers ================= */
  const pct = (x) => Math.round((x || 0) * 100) + '%';
  const html = (s) => { $view.innerHTML = s; $view.scrollTop = 0; window.scrollTo(0, 0); };
  const q$ = (sel, root) => (root || document).querySelector(sel);
  const qa$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  const go = (h) => { if (location.hash === h) route(); else location.hash = h; };
  CAA.go = go;
  const trackName = (t) => t === 'P' ? 'Professional' : t === 'B' ? 'Both' : 'Foundations';
  const meterCls = (m) => m >= 0.75 ? 'g' : m >= 0.6 ? 'a' : 'r';
  const plural = (n, w) => n + ' ' + w + (n === 1 ? '' : 's');

  function toast(msg, ms) {
    const t = document.getElementById('toast');
    t.textContent = msg; t.classList.add('on');
    clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove('on'), ms || 2200);
  }
  CAA.toast = toast;

  function haptic(p) { if (store.settings.haptics && navigator.vibrate) try { navigator.vibrate(p); } catch (e) {} }
  let actx = null;
  function sound(kind) {
    if (!store.settings.sound) return;
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      const seq = { good: [[660, 0], [880, .08]], bad: [[220, 0], [180, .1]], level: [[523, 0], [659, .1], [784, .2], [1046, .3]], tick: [[1200, 0]] }[kind] || [];
      seq.forEach(([f, d]) => {
        const o = actx.createOscillator(), g = actx.createGain();
        o.type = 'triangle'; o.frequency.value = f; o.connect(g); g.connect(actx.destination);
        const t0 = actx.currentTime + d; g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(0.18, t0 + 0.01);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.16); o.start(t0); o.stop(t0 + 0.18);
      });
    } catch (e) {}
  }

  function confetti(n) {
    const cv = document.getElementById('confetti'); const ctx = cv.getContext('2d');
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const W = cv.width = innerWidth * devicePixelRatio, H = cv.height = innerHeight * devicePixelRatio;
    const cols = ['#e07a55', '#e8b245', '#5cc48b', '#9d9dff', '#ef6b62', '#f2ede4'];
    const ps = Array.from({ length: n || 140 }, () => ({
      x: W / 2 + (Math.random() - .5) * W * .3, y: H * .35, vx: (Math.random() - .5) * 18 * devicePixelRatio,
      vy: (-Math.random() * 16 - 6) * devicePixelRatio, r: (4 + Math.random() * 5) * devicePixelRatio, c: cols[Math.floor(Math.random() * cols.length)],
      a: Math.random() * 6, va: (Math.random() - .5) * .3
    }));
    const t0 = performance.now();
    (function frame(t) {
      ctx.clearRect(0, 0, W, H);
      ps.forEach(p => { p.vy += .5 * devicePixelRatio; p.x += p.vx; p.y += p.vy; p.vx *= .99; p.a += p.va;
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.a); ctx.fillStyle = p.c; ctx.fillRect(-p.r, -p.r / 2, p.r * 2, p.r); ctx.restore(); });
      if (t - t0 < 2200) requestAnimationFrame(frame); else ctx.clearRect(0, 0, W, H);
    })(t0);
  }
  CAA.confetti = confetti;

  function xpFloat(text, el) {
    const r = (el || $view).getBoundingClientRect();
    const d = document.createElement('div'); d.className = 'xpfloat'; d.textContent = text;
    d.style.left = (r.left + r.width / 2 - 30) + 'px'; d.style.top = (Math.max(80, r.top) + 10) + 'px';
    document.body.appendChild(d); setTimeout(() => d.remove(), 1000);
  }

  function modal(ico, title, body, btn) {
    const bg = document.createElement('div'); bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal"><div class="m-ico">${ico}</div><h2>${title}</h2><div class="sub">${body}</div><button class="btn primary block">${btn || 'Nice'}</button></div>`;
    document.body.appendChild(bg);
    const close = () => bg.remove();
    bg.querySelector('button').onclick = close; bg.onclick = (e) => { if (e.target === bg) close(); };
  }

  /** Wrap an action that adds events; celebrate level-ups and new badges. */
  function celebrate(fn) {
    const before = CAA.state(); const lvl = before.level; const b0 = new Set(CAA.earnedBadges());
    const qd0 = CAA.quests().filter(q => q.done).map(q => q.id);
    const r = fn();
    const after = CAA.state();
    // daily quest rewards (logged once per quest per day)
    const today = CAA.dayKey(Date.now());
    CAA.quests().forEach(q => {
      if (q.done && qd0.indexOf(q.id) < 0) {
        const already = store.events.some(e => e.k === 'qd' && e.id === q.id && e.day === today);
        if (!already) { store.add('qd', { id: q.id, day: today }); toast('Daily quest complete: ' + q.title + ' (+60 XP)'); }
      }
    });
    const s2 = CAA.state();
    const newB = CAA.earnedBadges().filter(id => !b0.has(id));
    if (s2.level > lvl) {
      sound('level'); confetti(180); haptic([20, 40, 20, 40, 60]);
      setTimeout(() => modal('⭐', 'Level ' + s2.level, 'You are now a <b>' + esc(s2.levelTitle) + '</b>.', 'Keep going'), 250);
    } else if (newB.length) {
      confetti(90);
    }
    newB.forEach((id, i) => { const b = CAA.BADGES.find(x => x.id === id); setTimeout(() => toast(b.ico + ' Badge unlocked: ' + b.name), 600 + i * 2300); });
    return r;
  }

  /* ================= top bar ================= */
  function topbar() {
    const s = CAA.state();
    q$('#lvlNum').textContent = s.level;
    q$('#lvlTitle').textContent = s.levelTitle + ' · ' + s.xp.toLocaleString() + ' XP';
    q$('#xpFill').style.width = Math.max(2, Math.round(s.levelPct * 100)) + '%';
    const st = q$('#streak'); st.textContent = s.streak; st.classList.toggle('cold', !s.studiedToday);
    st.title = s.studiedToday ? 'Streak: ' + s.streak + ' days' : 'Study today to keep your streak';
    const dot = q$('#syncDot');
    dot.className = 'sync-dot ' + (store.sync.status || 'off');
    dot.title = { ok: 'Synced', pending: 'Syncing…', err: 'Sync error: ' + store.sync.error, off: 'Sync not set up (tap to set up)' }[store.sync.status || 'off'];
    applyTheme();
  }
  function applyTheme() {
    const t = store.settings.theme;
    if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t);
    else document.documentElement.removeAttribute('data-theme');
  }

  /* ================= router ================= */
  const routes = {
    '': home, 'map': mapView, 'zone': zoneView, 'skills': skillsView, 'task': taskView, 'cards': cardsView, 'sheets': sheetsView,
    'sheet': sheetView, 'mock': mockSetup, 'labs': labsView, 'badges': badgesView, 'settings': settingsView, 'more': moreView,
    'play': playView, 'how': howView, 'method': methodView, 'flags': flagsView
  };
  function route() {
    const h = location.hash.replace(/^#\/?/, '');
    const [name, arg] = h.split('/');
    const fn = routes[name] || home;
    document.body.classList.toggle('in-quiz', name === 'play' || name === 'cards' && !!cardSession);
    const tab = { '': 'home', map: 'map', zone: 'map', cards: 'cards', skills: 'skills', task: 'skills' }[name] || 'more';
    qa$('#tabs a').forEach(a => a.classList.toggle('on', a.dataset.tab === tab));
    if (name !== 'play' && session && session.mode !== 'mock' && session.done) session = null;
    if (name !== 'play') { stopTimer(); document.body.classList.remove('in-case'); }
    try { fn(arg ? decodeURIComponent(arg) : undefined); } catch (e) { console.error(e); html(`<div class="card"><h2>Something went wrong</h2><p class="muted">${esc(e.message)}</p><a class="btn" href="#/">Home</a></div>`); }
    topbar();
  }
  window.addEventListener('hashchange', route);
  store.onChange(topbar);

  /* ================= HOME ================= */
  function readyCard(track) {
    const s = CAA.state(), r = s.readiness[track];
    const lightTxt = { grey: 'Not started', red: 'Not ready yet', amber: 'Getting close', green: 'Exam ready' }[r.light];
    const note = r.light === 'grey' ? 'Answer some questions to calibrate.' :
      `Est. ~${r.scaled} scaled · ${pct(r.coverage)} of tasks covered` + (r.weakest ? `<br>Weakest: ${esc(r.weakest.name)}` : '');
    return `<div class="ready-card" onclick="CAA.go('#/skills')">
      <div class="ready-top"><span class="light ${r.light}"></span><div><div class="ready-name">${trackName(track)}</div><div class="small muted">${lightTxt}</div></div></div>
      <div class="ready-pct">${r.light === 'grey' ? '–' : pct(r.pred)}</div>
      <div class="meter ${track === 'P' ? 'p' : meterCls(r.pred)}"><span style="width:${pct(r.pred)}"></span><i style="left:${TARGET * 100}%"></i></div>
      <div class="ready-note" style="margin-top:8px">${note}</div></div>`;
  }

  function home() {
    const s = CAA.state();
    const focus = store.settings.focus;
    const due = CAA.dueCards({ track: focus }).filter(c => { const cs = s.card[c.id]; return !cs || Date.now() >= cs.due; }).length;
    const quests = CAA.quests();
    const fresh = s.answers === 0;
    const diagDone = store.events.some(e => e.k === 'dg');
    const proDiagDone = store.events.some(e => e.k === 'dg' && e.track === 'P');
    const weakest = Object.keys(s.task).filter(id => focus === 'B' || I.TASK[id].track === focus)
      .map(id => ({ id, t: I.TASK[id], m: s.task[id].m, n: s.task[id].n })).sort((a, b) => a.m - b.m).slice(0, 3);
    const bossSuggest = focus === 'P' ? weakestZone('P') : weakestZone('F');
    html(`
      <h1>${greeting()}</h1>
      <p class="sub">${fresh ? 'Two exams, one adaptive path. Start with a quick diagnostic so the app knows where to push.' : motivational(s)}</p>
      <div class="ready">${readyCard('F')}${readyCard('P')}</div>
      <div class="row" style="margin:14px 0 4px"><span class="small muted">Focus</span><span class="spacer"></span>
        <div class="seg" id="focusSeg">${['F', 'P', 'B'].map(t => `<button data-v="${t}" class="${focus === t ? 'on' : ''}">${t === 'F' ? 'Foundations' : t === 'P' ? 'Pro' : 'Both'}</button>`).join('')}</div></div>
      <div class="grid2" style="margin-top:10px">
        ${focus === 'P' && !proDiagDone ? `<a class="tile hero" onclick="CAA.start('diag','P')"><span class="t-icon">🧭</span><span class="t-title">Pro diagnostic (21 questions, ~25 min)</span><span class="t-sub">3 per Professional domain. Calibrates your Pro readiness light.</span></a>`
        : !diagDone ? `<a class="tile hero" onclick="CAA.start('diag')"><span class="t-icon">🧭</span><span class="t-title">Diagnostic (20 questions, ~15 min)</span><span class="t-sub">Calibrates your starting point across both exams. Worth doing first.</span></a>`
        : focus === 'P' && CAA.caseIds().length >= 3 ? `<a class="tile hero" onclick="CAA.start('cases')"><span class="t-icon">🎯</span><span class="t-title">Adaptive case studies · 3 × 5</span><span class="t-sub">Exam format: case on the left, 4 near-identical options, ${PACE_LABEL} a question. Targets your weakest tasks.</span></a>`
        : `<a class="tile hero" onclick="CAA.start('adaptive')"><span class="t-icon">🎯</span><span class="t-title">Adaptive session · 15</span><span class="t-sub">Targets your weakest ${trackName(focus)} tasks and anything due for review.</span></a>`}
        <a class="tile" onclick="CAA.start('quick')"><span class="t-icon">⚡</span><span class="t-title">Quick 5</span><span class="t-sub">Two minutes. Perfect for the couch.</span></a>
        <a class="tile" onclick="CAA.start('facts')"><span class="t-icon">🔩</span><span class="t-title">Product facts · 10</span><span class="t-sub">Flags, files, API fields, frontmatter. Pure Claude knowledge.</span></a>
        <a class="tile" href="#/cards"><span class="t-icon">🃏</span><span class="t-title">Flashcards</span><span class="t-sub">${due} due now</span></a>
        <a class="tile" onclick="CAA.start('lightning')"><span class="t-icon">⏱️</span><span class="t-title">Lightning 60s</span><span class="t-sub">Best: ${s.lightningBest}. Wrong answers cost 5s.</span></a>
        <a class="tile" onclick="CAA.go('#/zone/${bossSuggest}')"><span class="t-icon">⚔️</span><span class="t-title">Boss battle</span><span class="t-sub">Suggested: ${esc(zoneName(bossSuggest))}</span></a>
        <a class="tile" href="#/mock"><span class="t-icon">📝</span><span class="t-title">Mock exam</span><span class="t-sub">Timed, exam-shaped, scored</span></a>
        <a class="tile" href="#/labs"><span class="t-icon">🧪</span><span class="t-title">Labs</span><span class="t-sub">${Object.keys(s.labs).length}/${D.labs.length} unlocked · laptop</span></a>
      </div>
      <h2>Daily quests</h2>
      <div class="card">${quests.map(q => `<div class="quest ${q.done ? 'done' : ''}"><span class="q-check">${q.done ? '✓' : ''}</span><div class="q-body"><div class="q-title">${esc(q.title)}</div>
        <div class="meter" style="margin-top:6px"><span style="width:${q.have / q.need * 100}%"></span></div></div><span class="small muted">${q.have}/${q.need}</span></div>`).join('')}
        <div class="small muted" style="margin-top:8px">+60 XP each. New quests every day.</div></div>
      ${s.answers ? `<h2>Weakest right now</h2><div class="card list">${weakest.map(w => `<a href="#/task/${w.id}"><span class="l-ico">${w.n ? '🔻' : '❔'}</span><div class="l-body"><div class="l-title">${esc(w.t.name)}</div>
        <div class="l-sub">${w.id} · ${pct(w.m)} · ${w.n ? plural(w.n, 'answer') : 'not tried yet'}</div></div><span class="chev">›</span></a>`).join('')}</div>` : ''}
      ${Object.keys(s.flags).length ? '' : ''}
      <p class="small muted" style="margin-top:18px;text-align:center">${D.questions.length} questions · ${D.cards.length} cards · ${D.labs.length} labs · <a href="#/how">How the adaptive engine works</a></p>
    `);
    qa$('#focusSeg button').forEach(b => b.onclick = () => { store.setSetting('focus', b.dataset.v); home(); });
  }
  function greeting() {
    const h = new Date().getHours();
    const n = store.settings.name ? ', ' + esc(store.settings.name) : '';
    return (h < 12 ? 'Morning' : h < 18 ? 'Afternoon' : 'Evening') + n;
  }
  function motivational(s) {
    if (!s.studiedToday && s.streak) return `Your ${s.streak}-day streak is on the line. One Quick 5 keeps it alive.`;
    if (s.studiedToday) return `Today: ${s.todays.answers} answered, ${s.todays.cards} cards, +${s.todays.xp} XP.`;
    return 'Pick up where you left off.';
  }

  /* ================= MAP + ZONES ================= */
  function zoneName(id) { return I.SCEN[id] ? I.SCEN[id].name : I.DOMAIN[id] ? I.DOMAIN[id].name : id; }
  function zonePool(id) { return I.SCEN[id] ? CAA.pool({ scenario: id }) : CAA.pool({ domain: id }); }
  function zoneMastery(id) {
    const s = CAA.state(); const pool = zonePool(id); if (!pool.length) return 0;
    let sum = 0; pool.forEach(q => sum += (s.task[q.task] || { m: .5 }).m); return sum / pool.length;
  }
  function weakestZone(track) {
    const ids = track === 'P' ? TR.P.domains.map(d => d.id) : TR.F.scenarios.map(x => x.id);
    return ids.map(id => ({ id, m: zoneMastery(id) })).sort((a, b) => a.m - b.m)[0].id;
  }
  function stars(id) {
    const b = CAA.state().bosses[id]; const n = b ? b.stars : 0;
    return `<span class="stars">${[1, 2, 3].map(i => `<span class="${i <= n ? '' : 'off'}">★</span>`).join('')}</span>`;
  }

  let mapTrack = 'F';
  function mapView() {
    const nodes = mapTrack === 'F'
      ? TR.F.scenarios.map(sc => ({ id: sc.id, title: sc.name, ico: SCEN_ICON[sc.icon] || '📍', sub: zonePool(sc.id).length + ' questions' }))
      : TR.P.domains.map(d => ({ id: d.id, title: d.name, ico: DOM_ICON[d.id] || '📍', sub: d.weight + '% of exam · ' + zonePool(d.id).length + ' questions', pro: true }));
    html(`<h1>Campaign map</h1>
      <p class="sub">${mapTrack === 'F' ? 'The Foundations exam draws 4 of these 6 scenarios at random. Clear every boss to be safe.' : 'The Professional wing. Foundations is assumed knowledge here, so it pays to be amber or better there first.'}</p>
      <div class="seg" id="mapSeg" style="margin-bottom:16px"><button data-v="F" class="${mapTrack === 'F' ? 'on' : ''}">Foundations</button><button data-v="P" class="${mapTrack === 'P' ? 'on' : ''}">Professional wing</button></div>
      <div class="map">${nodes.map(n => {
        const m = zoneMastery(n.id);
        return `<a class="node ${n.pro ? 'pro' : ''}" href="#/zone/${n.id}"><span class="badge-ico">${n.ico}</span><div class="n-body"><div class="n-title">${esc(n.title)}</div>
          <div class="small muted">${n.sub}</div><div class="meter ${n.pro ? 'p' : meterCls(m)}" style="margin-top:6px"><span style="width:${pct(m)}"></span><i style="left:${TARGET * 100}%"></i></div></div>
          <div style="text-align:right">${stars(n.id)}<div class="small muted">${pct(m)}</div></div></a>`;
      }).join('')}</div>`);
    qa$('#mapSeg button').forEach(b => b.onclick = () => { mapTrack = b.dataset.v; mapView(); });
  }

  function zoneView(id) {
    const s = CAA.state(); const isScen = !!I.SCEN[id];
    const pool = zonePool(id); const m = zoneMastery(id);
    const tasks = {}; pool.forEach(q => tasks[q.task] = (tasks[q.task] || 0) + 1);
    const b = s.bosses[id] || { wins: 0, tries: 0, stars: 0 };
    const sheetIds = isScen ? Array.from(new Set(Object.keys(tasks).map(t => I.TASK[t].domain))) : [id];
    html(`<a href="#/map" class="small">‹ Map</a>
      <h1>${isScen ? (SCEN_ICON[I.SCEN[id].icon] || '') : (DOM_ICON[id] || '')} ${esc(zoneName(id))}</h1>
      <p class="sub">${isScen ? esc(I.SCEN[id].blurb) : I.DOMAIN[id].weight + '% of the Professional exam.'}</p>
      <div class="card"><div class="row"><b>Zone mastery</b><span class="spacer"></span>${stars(id)}</div>
        <div class="meter ${meterCls(m)}" style="margin:8px 0"><span style="width:${pct(m)}"></span><i style="left:${TARGET * 100}%"></i></div>
        <div class="small muted">${pct(m)} · ${pool.length} questions · boss: ${b.wins} win${b.wins === 1 ? '' : 's'} from ${b.tries} tr${b.tries === 1 ? 'y' : 'ies'}</div></div>
      <div class="grid2" style="margin-top:12px">
        <a class="tile" onclick="CAA.start('zone','${id}')"><span class="t-icon">🎯</span><span class="t-title">Practice · 10</span><span class="t-sub">Adaptive within this zone</span></a>
        <a class="tile" onclick="CAA.start('boss','${id}')"><span class="t-icon">⚔️</span><span class="t-title">Boss battle</span><span class="t-sub">10 hard questions, 3 lives. Stars = lives left.</span></a>
      </div>
      <h2>Tasks in this zone</h2>
      <div class="card">${Object.keys(tasks).sort().map(t => skillRow(t)).join('')}</div>
      <h2>Cheat sheets</h2>
      <div class="card list">${sheetIds.filter(x => D.sheets[x]).map(x => `<a href="#/sheet/${x}"><span class="l-ico">📄</span><div class="l-body"><div class="l-title">${esc(I.DOMAIN[x].name)}</div></div><span class="chev">›</span></a>`).join('') || '<p class="muted">None yet.</p>'}</div>`);
  }

  /* ================= SKILLS ================= */
  function skillRow(tid) {
    const s = CAA.state(); const t = I.TASK[tid]; const ts = s.task[tid];
    return `<div class="skill-row" onclick="CAA.go('#/task/${tid}')">
      <div class="s-name">${esc(t.name)}</div><div class="s-pct">${pct(ts.m)}</div>
      <div class="s-meta">${tid} · ${ts.n ? plural(ts.n, 'answer') : 'untested'} · <span class="tag ${t.prior}">${PRIOR_LABEL[t.prior]}</span></div>
      <div class="meter ${t.track === 'P' ? 'p' : meterCls(ts.m)}"><span style="width:${pct(ts.m)}"></span><i style="left:${TARGET * 100}%"></i></div></div>`;
  }
  let skillsTrack = null;
  function skillsView() {
    const s = CAA.state(); skillsTrack = skillsTrack || (store.settings.focus === 'P' ? 'P' : 'F');
    const r = s.readiness[skillsTrack];
    html(`<h1>Skills</h1>
      <p class="sub">Mastery per exam task. The tag is my starting guess about you; your answers overrule it quickly. The marker line is the ~${pct(TARGET)} target.</p>
      <div class="seg" id="skSeg" style="margin-bottom:14px"><button data-v="F" class="${skillsTrack === 'F' ? 'on' : ''}">Foundations</button><button data-v="P" class="${skillsTrack === 'P' ? 'on' : ''}">Professional</button></div>
      <div class="card"><div class="row"><span class="light ${r.light}"></span><div><b>${trackName(skillsTrack)} readiness: ${r.light === 'grey' ? 'not started' : pct(r.pred)}</b>
        <div class="small muted">Est. scaled ~${r.scaled} (pass 720) · coverage ${pct(r.coverage)}</div></div></div>
        <div class="small muted" style="margin-top:8px">Green needs: predicted 75%+, 70%+ of tasks practised at least twice, and no domain under 60%.${skillsTrack === 'P' ? ' Pro readiness includes a 20% share from Foundations, since that scope is assumed knowledge.' : ''}</div></div>
      ${TR[skillsTrack].domains.map(d => {
        const dm = r.domains.find(x => x.id === d.id);
        return `<h2>${esc(d.name)} <span class="tag dom">${d.weight}%</span></h2>
        <div class="meter ${meterCls(dm.m)}" style="margin-bottom:6px"><span style="width:${pct(dm.m)}"></span><i style="left:${TARGET * 100}%"></i></div>
        <div class="row small muted" style="margin-bottom:8px"><span>${pct(dm.m)} · ${pct(dm.cov)} covered</span><span class="spacer"></span>
          <a onclick="CAA.start('domain','${d.id}')" style="cursor:pointer">Drill domain ›</a>${D.sheets[d.id] ? ` · <a href="#/sheet/${d.id}">Cheat sheet</a>` : ''}</div>
        <div class="card">${d.tasks.map(t => skillRow(t.id)).join('')}</div>`;
      }).join('')}`);
    qa$('#skSeg button').forEach(b => b.onclick = () => { skillsTrack = b.dataset.v; skillsView(); });
  }

  function taskView(tid) {
    const s = CAA.state(); const t = I.TASK[tid]; if (!t) return home();
    const ts = s.task[tid]; const qs = CAA.pool({ task: tid });
    const missed = qs.filter(q => s.q[q.id] && !s.q[q.id].lastC);
    const cards = D.cards.filter(c => c.task === tid);
    html(`<a href="#/skills" class="small">‹ Skills</a>
      <h1>${esc(t.name)}</h1>
      <p class="sub">${tid} · ${esc(I.DOMAIN[t.domain].name)} · <span class="tag ${t.prior}">${PRIOR_LABEL[t.prior]}</span></p>
      <div class="card"><div class="row"><b>Mastery</b><span class="spacer"></span><b>${pct(ts.m)}</b></div>
        <div class="meter ${meterCls(ts.m)}" style="margin:8px 0"><span style="width:${pct(ts.m)}"></span><i style="left:${TARGET * 100}%"></i></div>
        <div class="small muted">${ts.n ? `${ts.right}/${ts.n} correct overall. Recent answers count most.` : 'No answers yet: this number is just my starting guess.'}</div></div>
      <div class="grid2" style="margin-top:12px">
        <a class="tile" onclick="CAA.start('task','${tid}')"><span class="t-icon">🎯</span><span class="t-title">Drill · ${Math.min(8, qs.length)}</span><span class="t-sub">${qs.length} questions in this task</span></a>
        <a class="tile" onclick="CAA.startCards({task:'${tid}'})"><span class="t-icon">🃏</span><span class="t-title">Flashcards</span><span class="t-sub">${cards.length} cards</span></a>
      </div>
      ${D.sheets[t.domain] ? `<p><a href="#/sheet/${t.domain}">Open the ${esc(I.DOMAIN[t.domain].name)} cheat sheet ›</a></p>` : ''}
      ${missed.length ? `<h2>Last answered wrong</h2><div class="card list">${missed.map(q => `<a onclick="CAA.start('ids',${esc(JSON.stringify(JSON.stringify([q.id])))})" style="cursor:pointer"><span class="l-ico">↻</span><div class="l-body"><div class="l-sub">${esc((q.stem || '').slice(0, 110))}…</div></div></a>`).join('')}</div>` : ''}`);
  }

  /* ================= SESSIONS ================= */
  const MODES = {
    diag: { title: 'Diagnostic', n: 20 }, adaptive: { title: 'Adaptive session', n: 15 }, quick: { title: 'Quick 5', n: 5 },
    zone: { title: 'Zone practice', n: 10 }, boss: { title: 'Boss battle', n: 10, lives: 3 }, task: { title: 'Task drill', n: 8 },
    domain: { title: 'Domain drill', n: 12 }, lightning: { title: 'Lightning round', seconds: 60 }, mock: { title: 'Mock exam' },
    ids: { title: 'Retry' }, cases: { title: 'Case studies', n: 15 }, facts: { title: 'Product facts', n: 10 }, mistakes: { title: 'Mistakes review', n: 15 }, review: { title: 'Mock review' }
  };

  CAA.start = function (mode, arg) {
    const focus = store.settings.focus;
    const m = MODES[mode];
    const sess = { mode, arg, title: m.title, n: m.n || 0, i: 0, asked: [], log: [], retry: [], lives: m.lives || 0, combo: 0, correct: 0, xp0: CAA.state().xp, started: Date.now(), queue: null, filter: {} };
    if (mode === 'diag') { sess.queue = diagQueue(arg); if (arg === 'P') sess.title = 'Pro diagnostic'; }
    else if (mode === 'zone' || mode === 'boss') { sess.filter = I.SCEN[arg] ? { scenario: arg } : { domain: arg }; sess.title = (mode === 'boss' ? '⚔️ ' : '') + zoneName(arg); }
    else if (mode === 'task') { sess.filter = { task: arg }; sess.title = arg + ' drill'; }
    else if (mode === 'domain') { sess.filter = { domain: arg }; sess.title = I.DOMAIN[arg].name; }
    else if (mode === 'lightning') { sess.filter = { track: focus, lightning: true }; sess.endAt = Date.now() + 60e3; }
    else if (mode === 'ids') { sess.queue = JSON.parse(arg); sess.n = sess.queue.length; }
    else if (mode === 'cases') {
      const picked = CAA.caseQueue(3, 5);
      if (!picked.length) { toast('No case studies yet.'); return; }
      sess.queue = [].concat(...picked.map(c => c.qids)); sess.cases = picked.map(c => c.cid);
    }
    else if (mode === 'facts') { sess.filter = { track: focus, kind: 'fact' }; }
    else if (mode === 'mistakes') {
      const s = CAA.state(); const ids = Object.keys(s.q).filter(id => !s.q[id].lastC && I.Q[id]);
      if (!ids.length) { toast('No mistakes to review. Nice.'); return; }
      sess.queue = CAA.shuffle(ids).slice(0, 15); sess.n = sess.queue.length;
    } else sess.filter = { track: focus };
    if (sess.queue) sess.n = sess.queue.length;
    if (mode === 'task') sess.n = Math.min(8, CAA.pool(sess.filter).length);
    session = sess; saveSession();
    nextQ(); go('#/play');
  };

  function diagQueue(track) {
    const out = [];
    // Per domain: one product-fact item first, then judgement items, each from a different task.
    const pickFrom = (filter, k, nFacts) => {
      const base = CAA.pool(filter).filter(q => q.difficulty <= 2 && (q.type === 'single' || q.type === 'multi'));
      const facts = CAA.shuffle(base.filter(q => q.kind === 'fact'));
      const judg = CAA.shuffle(base.filter(q => q.kind !== 'fact' && q.difficulty === 2));
      const seen = new Set(); let got = 0, gotF = 0;
      const take = (q) => { if (got < k && !seen.has(q.task) && out.indexOf(q.id) < 0) { seen.add(q.task); out.push(q.id); got++; return true; } return false; };
      facts.forEach(q => { if (gotF < nFacts && take(q)) gotF++; });
      judg.forEach(take); facts.forEach(take);
    };
    // about 40% product-fact items overall: 1 of 3 per Foundations domain, and 3 of the 5 Pro picks
    if (track === 'P') {
      // Pro-only: 3 per domain (1 product fact each where available), 21 questions
      TR.P.domains.forEach(d => pickFrom({ domain: d.id }, 3, 1));
      return out;
    }
    TR.F.domains.forEach(d => pickFrom({ domain: d.id }, 3, 1));
    ['P1', 'P2', 'P3', 'P4', 'P5'].forEach((d, i) => pickFrom({ domain: d }, 1, i % 2 === 0 ? 1 : 0));
    return out;
  }

  function saveSession() { CAA.LS.set('caa.session', session); }
  function loadSession() { const s = CAA.LS.get('caa.session', null); if (s && !s.done) session = s; }

  function nextQ() {
    const s = session;
    if (s.mode === 'mock') return;
    let qid = null;
    if (s.queue) { qid = s.queue[s.asked.length]; }
    else {
      const dueRetry = s.retry.findIndex(r => r.at <= s.asked.length);
      if (dueRetry >= 0 && s.mode !== 'lightning' && s.mode !== 'boss') { qid = s.retry[dueRetry].id; s.retry.splice(dueRetry, 1); }
      else {
        const pool = CAA.pool(s.filter);
        const nFact = s.asked.filter(id => I.Q[id] && I.Q[id].kind === 'fact').length;
        const wantKind = s.mode === 'facts' ? null : s.mode === 'lightning' ? 'fact' : (s.asked.length < 2 ? null : (nFact / s.asked.length < 0.4 ? 'fact' : null));
        const q = CAA.pick(pool, s.asked, { hard: s.mode === 'boss', wantKind });
        qid = q && q.id;
      }
    }
    s.cur = qid ? { id: qid, t0: Date.now(), resp: null, cf: null, done: false, order: null } : null;
    if (qid) s.cur.order = makeOrder(I.Q[qid]);
    saveSession();
  }

  function makeOrder(q) {
    if (!q) return null;
    if (q.type === 'order') {
      let o; let tries = 0;
      do { o = CAA.shuffle(q.items.map((_, i) => i)); tries++; } while (o.every((v, i) => v === i) && tries < 10);
      return o;
    }
    if (q.type === 'bucket') return CAA.shuffle(q.items.map((_, i) => i));
    return CAA.shuffle(q.options.map((_, i) => i));
  }

  function sessionOver() {
    const s = session;
    if (!s.cur) return true;
    if (s.mode === 'lightning') return Date.now() >= s.endAt;
    if (s.mode === 'boss' && s.lives <= 0) return true;
    if (s.queue) return s.asked.length >= s.queue.length;
    return s.n && s.asked.length >= s.n;
  }

  /* ================= PLAYER ================= */
  let timerH = null;
  // Real Pro exam: 70 questions in 120 minutes.
  const PACE_S = Math.round(120 * 60 / 70);
  const PACE_LABEL = Math.floor(PACE_S / 60) + ':' + String(PACE_S % 60).padStart(2, '0');
  const mmss = (ms) => { const t = Math.max(0, Math.floor(ms / 1000)); return Math.floor(t / 60) + ':' + String(t % 60).padStart(2, '0'); };

  /** Case-study layout: case text on the left (collapsible on phones), question on the right. */
  function caseWrap(q, inner, openOnPhone) {
    const c = q.case && CAA.CASES[q.case];
    document.body.classList.toggle('in-case', !!c);
    if (!c) return inner;
    return `<div class="casegrid"><aside class="casepanel${openOnPhone ? '' : ' collapsed'}" id="casePanel">
        <button class="cp-head" type="button" onclick="this.parentNode.classList.toggle('collapsed')"><span class="cp-k">Case study</span><span class="cp-t">${esc(c.title)}</span><span class="cp-chev">▾</span></button>
        <div class="cp-body">${CAA.text(c.text)}</div></aside><div class="caseq">${inner}</div></div>`;
  }
  function startPace() {
    stopTimer();
    const tick = () => {
      const el = q$('#pace'); if (!el || !session || !session.cur) return stopTimer();
      const ms = Date.now() - session.cur.t0;
      el.textContent = '⏱ ' + mmss(ms) + ' / ' + PACE_LABEL;
      el.classList.toggle('over', ms > PACE_S * 1000);
    };
    tick(); timerH = setInterval(tick, 1000);
  }
  function stopTimer() { clearInterval(timerH); timerH = null; }

  function playView() {
    if (!session) loadSession();
    if (!session) return home();
    if (session.mode === 'mock' || session.mode === 'review') return mockPlay();
    if (session.done || sessionOver()) return finish();
    renderQ();
  }

  function headerBar() {
    const s = session;
    const total = s.mode === 'lightning' ? 0 : s.n;
    const prog = total ? (s.asked.length / total) * 100 : 0;
    let right = '';
    if (s.mode === 'boss') right = `<span class="lives">${[0, 1, 2].map(i => `<span class="${i < s.lives ? '' : 'lost'}">♥</span>`).join('')}</span>`;
    if (s.mode === 'lightning') right = `<span class="timer" id="timer">60</span>`;
    if (s.mode === 'cases' && !(s.cur && s.cur.done)) right = `<span class="timer pace" id="pace"></span>`;
    const combo = s.combo >= 2 ? `<span class="combo" id="combo">🔥${s.combo}</span>` : `<span class="combo" id="combo"></span>`;
    return `<div class="qhead"><button class="close" onclick="CAA.quit()" aria-label="Quit">✕</button>
      ${s.mode === 'lightning' ? `<b style="flex:1">⚡ ${s.correct} correct</b>` : `<div class="qprog"><span style="width:${prog}%"></span></div>`}${combo}${right}</div>`;
  }

  CAA.quit = function () {
    if (session && session.mode === 'mock' && !session.done) {
      if (!confirm('Leave the mock? Your progress in it is saved and you can resume from the Mock page.')) return;
      go('#/mock'); return;
    }
    if (session && session.asked.length && !session.done && session.mode !== 'lightning') { finish(); return; }
    session = null; CAA.LS.del('caa.session'); go('#/');
  };

  // Human-readable topic tag: "Domain › Task", parenthetical detail dropped. Code stays in the hover title.
  function shortName(n) { return String(n || '').replace(/\s*\(.*\)\s*$/, ''); }
  function topicTag(id, track) {
    const t = I.TASK[id]; if (!t) return `<span class="tag dom">${esc(id)}</span>`;
    const d = I.DOMAIN[t.domain];
    const label = (d ? shortName(d.name) + ' › ' : '') + shortName(t.name);
    return `<span class="tag topic ${track === 'P' ? 'pro' : 'dom'}" title="${esc(id + ': ' + t.name)}">${track === 'P' ? 'PRO · ' : ''}${esc(label)}</span>`;
  }

  function qMeta(q, showScenario) {
    const t = I.TASK[q.task];
    const bits = [];
    if (q.scenario && I.SCEN[q.scenario] && showScenario) bits.push(`<span class="tag dom">${SCEN_ICON[I.SCEN[q.scenario].icon] || ''} ${esc(I.SCEN[q.scenario].name)}</span>`);
    bits.push(topicTag(q.task, q.track));
    if (q.kind === 'fact') bits.push(`<span class="tag fact" title="Needs specific product knowledge">product fact</span>`);
    bits.push(`<span class="tag dom" title="difficulty">${'●'.repeat(q.difficulty)}${'○'.repeat(3 - q.difficulty)}</span>`);
    if (q.verify) bits.push(`<span class="tag verify" title="Relies on product details beyond the exam guide. Double-check against current docs.">verify</span>`);
    return `<div class="qmeta">${bits.join('')}</div>`;
  }

  function artifactHtml(a) {
    if (!a) return '';
    return `<div class="artifact"><div class="a-title"><span>${esc(a.title || a.lang || 'artifact')}</span><span>${esc(a.lang || '')}</span></div><pre><code>${esc(a.code)}</code></pre></div>`;
  }

  function multiNeed(q) { return q.type === 'multi' ? q.answer.length : 1; }

  /** Render the body of a question. locked = show graded state with resp. */
  /* Cross-out (strike-through) of options, as in the real exam. Stored per question on the session so it survives navigation and review. */
  function struckFor(qid) { return (session && session.x && session.x[qid]) || []; }
  function toggleStrike(qid, oi) {
    if (!session) return;
    session.x = session.x || {};
    const a = (session.x[qid] || []).slice(); const k = a.indexOf(oi);
    if (k >= 0) a.splice(k, 1); else a.push(oi);
    if (a.length) session.x[qid] = a; else delete session.x[qid];
    saveSession();
    const b = q$(`#qbody .xout[data-xo="${oi}"]`); if (!b) return;
    const on = k < 0; b.parentNode.classList.toggle('struck', on); b.setAttribute('aria-pressed', on);
  }
  document.addEventListener('click', (e) => {
    const b = e.target.closest && e.target.closest('.xout'); if (!b || b.disabled) return;
    e.preventDefault(); toggleStrike(b.dataset.xq, +b.dataset.xo);
  });

  function questionBody(q, cur, locked) {
    let body = `<div class="stem">${CAA.text(q.stem)}</div>${artifactHtml(q.artifact)}`;
    const order = cur.order || makeOrder(q);
    if (q.type === 'single' || q.type === 'multi') {
      const resp = cur.resp || [];
      const struck = struckFor(q.id);
      body += `<div class="opts">` + order.map((oi, k) => {
        const o = q.options[oi]; const sel = resp.indexOf(oi) >= 0; const isAns = q.answer.indexOf(oi) >= 0;
        let cls = 'opt' + (q.type === 'multi' ? ' multi' : '');
        if (locked) cls += isAns ? (sel ? ' right' : ' right missed') : sel ? ' wrong' : '';
        else if (sel) cls += ' sel';
        const x = struck.indexOf(oi) >= 0;
        return `<div class="optrow${x ? ' struck' : ''}"><button class="${cls}" data-oi="${oi}" ${locked ? 'disabled' : ''}><span class="key">${'ABCDEFG'[k]}</span><span class="ot">${CAA.inline(o.t)}${locked ? `<span class="why">${isAns ? '✓ ' : ''}${CAA.inline(o.why)}</span>` : ''}</span></button>`
          + `<button class="xout" data-xq="${esc(q.id)}" data-xo="${oi}" aria-pressed="${x}" title="${x ? 'Restore' : 'Cross out'} option ${'ABCDEFG'[k]} (Shift+${'ABCDEFG'[k]})" ${locked ? 'disabled' : ''}>abc</button></div>`;
      }).join('') + `</div>`;
    } else if (q.type === 'order') {
      const resp = cur.resp || order;
      body += `<div class="opts">` + resp.map((ii, pos) => {
        const cls = locked ? (ii === pos ? ' right' : ' wrong') : '';
        return `<div class="order-item${cls}"><span class="o-num">${pos + 1}</span><span class="o-txt">${CAA.inline(q.items[ii])}${locked && ii !== pos ? `<span class="why small muted"><br>Belongs at ${ii + 1}</span>` : ''}</span>
          ${locked ? '' : `<span class="o-btns"><button data-mv="${pos}" data-d="-1" aria-label="Move up">▲</button><button data-mv="${pos}" data-d="1" aria-label="Move down">▼</button></span>`}</div>`;
      }).join('') + `</div>`;
      if (locked) body += `<div class="card small" style="margin-top:10px"><b>Correct order</b><ol>${q.items.map(x => `<li>${CAA.inline(x)}</li>`).join('')}</ol></div>`;
    } else if (q.type === 'bucket') {
      const resp = cur.resp || q.items.map(() => -1);
      body += `<div class="opts">` + order.map(ii => {
        const it = q.items[ii]; const a = resp[ii];
        const cls = locked ? (a === it.b ? ' right' : ' wrong') : '';
        return `<div class="bucket-item${cls}"><div class="b-txt">${CAA.inline(it.t)}</div>
          <div class="b-choices">${q.buckets.map((b, bi) => `<button data-it="${ii}" data-b="${bi}" class="${a === bi ? 'sel' : ''}" ${locked ? 'disabled' : ''}>${esc(b)}</button>`).join('')}</div>
          ${locked ? `<div class="why">${a === it.b ? '✓' : '✗ Belongs in <b>' + esc(q.buckets[it.b]) + '</b>.'} ${CAA.inline(it.why)}</div>` : ''}</div>`;
      }).join('') + `</div>`;
    }
    return body;
  }

  function feedbackHtml(q, g) {
    const lens = q.pro ? `<div class="lens"><b>Pro lens:</b> ${CAA.inline(q.pro)}</div>` : '';
    const ver = q.verify ? `<div class="small muted" style="margin-top:8px">⚠️ Marked <b>verify</b>: this relies on product details beyond the exam guide. Use "Ask Claude" or the docs to double-check.</div>` : '';
    const title = g.c ? ['Correct', 'Nailed it', 'Exactly', 'Spot on', 'Yes'][Math.floor(Math.random() * 5)] : (g.s > 0 ? 'Partly right' : 'Not quite');
    return `<div class="feedback ${g.c ? 'good' : 'bad'}"><div class="fb-title">${g.c ? '✓' : '✗'} ${title}${g.s > 0 && !g.c ? ' (' + pct(g.s) + ')' : ''}</div>
      ${q.decider ? `<div class="decider"><b>Decider:</b> ${CAA.inline(q.decider)}</div>` : ''}
      <div>${CAA.inline(q.explain)}</div>${lens}${ver}
      <div class="minis"><button class="btn sm ghost" onclick="CAA.askClaude('${q.id}')">💬 Ask Claude</button><button class="btn sm ghost" onclick="CAA.flagQ('${q.id}')">⚑ Flag</button>
      ${q.source ? `<span class="small muted" style="align-self:center">Source: ${esc(q.source)}</span>` : ''}</div></div>`;
  }

  function renderQ() {
    const s = session, cur = s.cur, q = I.Q[cur.id];
    if (!q) { nextQ(); return playView(); }
    const ask = store.settings.askConfidence && s.mode !== 'lightning' && !cur.done;
    const firstOfScen = true;
    const prevId = s.asked.length ? s.asked[s.asked.length - (cur.done ? 2 : 1)] : null;
    const newCase = !!q.case && (!prevId || !I.Q[prevId] || I.Q[prevId].case !== q.case);
    const caseNo = s.cases && q.case ? ` · case ${s.cases.indexOf(q.case) + 1} of ${s.cases.length}` : '';
    const inner = `<div id="qmetaWrap">${cur.done ? qMeta(q, firstOfScen) : ''}</div>
      <div id="qbody">${questionBody(q, cur, cur.done)}</div>
      ${ask ? `<div class="conf" id="conf"><span>How sure?</span>${['guess', 'unsure', 'sure'].map(c => `<button data-cf="${c}" class="${cur.cf === c ? 'sel' : ''}">${c}</button>`).join('')}</div>` : ''}
      <div id="fb">${cur.done ? feedbackHtml(q, cur.g) : ''}</div>
      <div class="qfoot" id="qfoot"></div>`;
    html(`${headerBar()}
      <div class="small muted" style="margin-bottom:6px">${esc(s.title)}${s.n ? ` · ${Math.min(s.asked.length + (cur.done ? 0 : 1), s.n)} of ${s.n}` : ''}${caseNo}</div>
      ${caseWrap(q, inner, newCase)}`);
    wireQ(q);
    footer(q);
    if (s.mode === 'lightning') startLightningTimer();
    else if (s.mode === 'cases' && !cur.done) startPace();
  }

  function footer(q) {
    const cur = session.cur; const f = q$('#qfoot'); if (!f) return;
    if (cur.done) {
      const last = sessionOver() || (session.n && session.asked.length >= session.n);
      f.innerHTML = `<button class="btn primary" id="nextBtn">${last ? 'Finish' : 'Next'} ›</button>`;
      q$('#nextBtn').onclick = advance;
    } else if (session.mode !== 'lightning' || q.type !== 'single') {
      const ready = isReady(q, cur);
      const hint = q.type === 'multi' ? `Select ${multiNeed(q)}` : q.type === 'bucket' ? 'Sort every item' : q.type === 'order' ? 'Arrange, then check' : 'Check';
      f.innerHTML = `<button class="btn primary" id="checkBtn" ${ready ? '' : 'disabled'}>${ready ? 'Check' : hint}</button>`;
      q$('#checkBtn').onclick = () => check(q);
    } else f.innerHTML = '';
  }

  function isReady(q, cur) {
    if (q.type === 'single') return cur.resp && cur.resp.length === 1;
    if (q.type === 'multi') return cur.resp && cur.resp.length === q.answer.length;
    if (q.type === 'order') return true;
    if (q.type === 'bucket') return cur.resp && cur.resp.every(x => x >= 0);
    return false;
  }

  function wireQ(q) {
    const cur = session.cur; if (cur.done) return;
    qa$('#qbody .opt').forEach(b => b.onclick = () => {
      const oi = +b.dataset.oi;
      if (q.type === 'single') {
        cur.resp = [oi];
        if (session.mode === 'lightning') { check(q); return; }
      } else {
        cur.resp = cur.resp || [];
        const k = cur.resp.indexOf(oi);
        if (k >= 0) cur.resp.splice(k, 1); else if (cur.resp.length < q.answer.length) cur.resp.push(oi); else { cur.resp.shift(); cur.resp.push(oi); }
      }
      qa$('#qbody .opt').forEach(x => x.classList.toggle('sel', cur.resp.indexOf(+x.dataset.oi) >= 0));
      footer(q); saveSession();
    });
    qa$('#qbody [data-mv]').forEach(b => b.onclick = () => {
      cur.resp = cur.resp || cur.order.slice();
      const p = +b.dataset.mv, d = +b.dataset.d, n = p + d;
      if (n < 0 || n >= cur.resp.length) return;
      const t = cur.resp[p]; cur.resp[p] = cur.resp[n]; cur.resp[n] = t;
      q$('#qbody').innerHTML = questionBody(q, cur, false); wireQ(q); saveSession();
    });
    qa$('#qbody [data-it]').forEach(b => b.onclick = () => {
      cur.resp = cur.resp || q.items.map(() => -1);
      cur.resp[+b.dataset.it] = +b.dataset.b;
      qa$(`#qbody [data-it="${b.dataset.it}"]`).forEach(x => x.classList.toggle('sel', x === b));
      footer(q); saveSession();
    });
    qa$('#conf button').forEach(b => b.onclick = () => {
      cur.cf = cur.cf === b.dataset.cf ? null : b.dataset.cf;
      qa$('#conf button').forEach(x => x.classList.toggle('sel', x.dataset.cf === cur.cf));
    });
  }

  function check(q) {
    const s = session, cur = s.cur;
    if (q.type === 'order' && !cur.resp) cur.resp = cur.order.slice();
    const g = CAA.grade(q, cur.resp);
    cur.g = g; cur.done = true;
    s.asked.push(q.id);
    s.log.push({ id: q.id, c: g.c, s: g.s, cf: cur.cf, ms: Date.now() - cur.t0 });
    if (s.mode === 'cases') { stopTimer(); const pe = q$('#pace'); if (pe) pe.remove(); }
    if (g.c) { s.correct++; s.combo++; } else { s.combo = 0; }
    const xpBefore = CAA.state().xp;
    celebrate(() => store.add('a', { q: q.id, c: g.c ? 1 : 0, s: Math.round(g.s * 100) / 100, m: s.mode, cf: cur.cf || undefined, ms: Date.now() - cur.t0 }));
    const gained = CAA.state().xp - xpBefore;
    if (!g.c) {
      if (s.mode === 'boss') s.lives--;
      if (s.mode === 'lightning') s.endAt -= 5000;
      if (!s.queue && s.mode !== 'lightning' && s.mode !== 'boss') s.retry.push({ id: q.id, at: s.asked.length + 3 });
    }
    saveSession();
    if (g.c) { sound('good'); haptic(12); } else { sound('bad'); haptic([30, 50, 30]); }

    if (s.mode === 'lightning') {
      const el = q$('#qbody .opt[data-oi="' + cur.resp[0] + '"]');
      if (el) el.classList.add(g.c ? 'right' : 'wrong');
      if (!g.c) { const r = q$('#qbody .opt[data-oi="' + q.answer[0] + '"]'); if (r) r.classList.add('right'); }
      if (g.c) xpFloat('+' + gained, el);
      setTimeout(() => { if (!session || session.mode !== 'lightning') return; nextQ(); if (sessionOver()) finish(); else renderQ(); }, g.c ? 450 : 1100);
      return;
    }
    q$('#qbody').innerHTML = questionBody(q, cur, true);
    const mw = q$('#qmetaWrap'); if (mw && !mw.innerHTML) mw.innerHTML = qMeta(q, true);
    const conf = q$('#conf'); if (conf) conf.remove();
    q$('#fb').innerHTML = feedbackHtml(q, g);
    if (!g.c) q$('#qbody').classList.add('shake');
    else xpFloat('+' + gained + ' XP' + (s.combo >= 3 ? ' 🔥' : ''), q$('#fb'));
    const cb = q$('#combo'); if (cb) { cb.textContent = s.combo >= 2 ? '🔥' + s.combo : ''; cb.classList.add('bump'); setTimeout(() => cb.classList.remove('bump'), 220); }
    if (s.mode === 'boss') { const lv = q$('.lives'); if (lv) lv.innerHTML = [0, 1, 2].map(i => `<span class="${i < s.lives ? '' : 'lost'}">♥</span>`).join(''); }
    footer(q);
    setTimeout(() => { const fb = q$('#fb'); if (fb && fb.scrollIntoView) fb.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, 50);
  }

  function advance() {
    const s = session;
    if (s.mode === 'boss' && s.lives <= 0) return finish();
    if (s.n && s.asked.length >= s.n) return finish();
    nextQ();
    if (sessionOver()) return finish();
    renderQ();
  }

  function startLightningTimer() {
    stopTimer();
    const tick = () => {
      if (!session || session.mode !== 'lightning') return stopTimer();
      const left = Math.max(0, Math.ceil((session.endAt - Date.now()) / 1000));
      const t = q$('#timer'); if (t) { t.textContent = left; t.classList.toggle('low', left <= 10); }
      if (left <= 0) { stopTimer(); finish(); }
    };
    tick(); timerH = setInterval(tick, 250);
  }

  function finish() {
    stopTimer();
    const s = session; if (!s) return home();
    if (!s.done) {
      s.done = true;
      celebrate(() => {
        if (s.mode === 'boss') { s.win = s.lives > 0 && s.asked.length >= s.n; store.add('b', { id: s.arg, win: s.win, lives: s.lives, n: s.correct }); }
        if (s.mode === 'lightning') store.add('z', { n: s.correct });
        if (s.mode === 'quick' && s.correct === s.n && s.n === 5) store.add('p', {});
        if (s.mode === 'diag') store.add('dg', { n: s.correct, of: s.asked.length, track: s.arg || 'B' });
      });
      saveSession();
      CAA.LS.del('caa.session');
    }
    const st = CAA.state(); const gained = st.xp - s.xp0;
    const acc = s.asked.length ? s.correct / s.asked.length : 0;
    let hero;
    if (s.mode === 'boss') hero = s.win ? `<div class="m-ico" style="font-size:56px">🏆</div><h1>Boss defeated</h1><div class="stars">${[1, 2, 3].map(i => `<span class="${i <= s.lives ? '' : 'off'}">★</span>`).join('')}</div>`
      : `<div style="font-size:56px">💀</div><h1>Defeated</h1><p class="sub">The boss wins this round. Review the misses, then go again.</p>`;
    else if (s.mode === 'lightning') hero = `<div style="font-size:56px">⚡</div><div class="bigscore">${s.correct}</div><p class="sub">correct in 60 seconds · best ${st.lightningBest}</p>`;
    else hero = `<div class="bigscore">${s.correct}/${s.asked.length}</div><p class="sub">${acc >= .8 ? 'Excellent.' : acc >= .6 ? 'Solid. The misses are queued for review.' : 'Tough set. These topics will come back around until they stick.'}</p>`;
    if (s.mode === 'boss' && s.win) { confetti(200); sound('level'); }
    const missed = s.log.filter(l => !l.c).map(l => l.id).filter((v, i, a) => a.indexOf(v) === i);
    const tasks = {}; s.log.forEach(l => { const t = I.Q[l.id].task; tasks[t] = tasks[t] || { n: 0, c: 0 }; tasks[t].n++; if (l.c) tasks[t].c++; });
    html(`<div class="result-hero">${hero}<p><span class="chip">+${gained} XP</span> <span class="chip">Level ${st.level}</span> <span class="chip">🔥 best combo ${Math.max(...s.log.map((_, i) => runLen(s.log, i)), 0)}</span></p></div>
      ${s.mode === 'cases' && s.log.length ? (() => { const avg = s.log.reduce((t, l) => t + (l.ms || 0), 0) / s.log.length; const slow = s.log.filter(l => l.ms > PACE_S * 1000).length;
        return `<div class="card"><b>Pace</b> <span class="muted">average ${mmss(avg)} per question against the exam's ${PACE_LABEL}. ${slow ? plural(slow, 'question') + ' over pace.' : 'Every question within pace.'} ${avg > PACE_S * 1000 ? 'At this pace you would answer about ' + Math.floor(120 * 60e3 / avg) + ' of 70 in the real exam.' : ''}</span></div>`; })() : ''}
      ${s.mode === 'diag' ? `<div class="card"><b>Calibrated.</b> <span class="muted">Your readiness lights now reflect evidence, not just my guesses. From here, the adaptive session will keep pulling you toward your weakest tasks.</span></div>` : ''}
      <div class="card"><b>By task</b>${Object.keys(tasks).sort().map(t => `<div class="row small" style="margin-top:6px"><span>${t} ${esc(I.TASK[t].name)}</span><span class="spacer"></span><b>${tasks[t].c}/${tasks[t].n}</b></div>`).join('')}</div>
      <div class="grid2" style="margin-top:12px">
        ${missed.length ? `<button class="btn" onclick='CAA.start("ids", ${JSON.stringify(JSON.stringify(missed))})'>↻ Retry ${missed.length} missed</button>` : ''}
        <button class="btn primary" onclick="CAA.again()">Go again</button>
        <a class="btn" href="#/">Home</a>
      </div>`);
  }
  function runLen(log, i) { let n = 0; for (let k = i; k < log.length && log[k].c; k++) n++; return n; }
  CAA.again = function () { const s = session; session = null; CAA.start(s.mode === 'ids' ? 'adaptive' : s.mode, s.mode === 'ids' ? undefined : s.arg); };

  /* ================= ASK CLAUDE / FLAG ================= */
  CAA.askClaude = function (id) {
    const q = I.Q[id]; const cur = session && session.cur && session.cur.id === id ? session.cur : (session && session.answers && session.answers[id]) || {};
    const letters = 'ABCDEFG';
    let body = '';
    if (q.type === 'single' || q.type === 'multi') {
      body = q.options.map((o, i) => `${letters[i]}. ${o.t}`).join('\n') + `\n\nKeyed answer: ${q.answer.map(i => letters[i]).join(', ')}` +
        (cur.resp ? `\nMy answer: ${cur.resp.map(i => letters[i]).join(', ')}` : '');
    } else if (q.type === 'order') {
      body = 'Correct order:\n' + q.items.map((x, i) => `${i + 1}. ${x}`).join('\n') + (cur.resp ? '\n\nMy order:\n' + cur.resp.map((ii, i) => `${i + 1}. ${q.items[ii]}`).join('\n') : '');
    } else {
      body = 'Buckets: ' + q.buckets.join(' | ') + '\n' + q.items.map((it, i) => `- ${it.t} -> keyed: ${q.buckets[it.b]}` + (cur.resp && cur.resp[i] >= 0 ? `; mine: ${q.buckets[cur.resp[i]]}` : '')).join('\n');
    }
    const prompt = `I'm studying for the Claude Certified Architect - ${trackName(q.track)} exam (task ${q.task}: ${I.TASK[q.task].name}). Here is a practice question from my study app.

${q.stem}
${q.artifact ? '\n' + (q.artifact.title || '') + ':\n```\n' + q.artifact.code + '\n```\n' : ''}
${body}

App's explanation: ${q.explain}

Please: (1) explain the underlying principle simply, (2) say why each wrong option is wrong, (3) if you think the keyed answer is wrong or out of date with current Anthropic docs, say so and why, (4) give me one new similar question to test me (don't reveal the answer until I reply).`;
    const done = () => {
      const url = 'https://claude.ai/new?q=' + encodeURIComponent(prompt);
      modal('💬', 'Prompt copied', 'Paste it into Claude (any account). ' + (url.length < 7000 ? `Or <a href="${url}" target="_blank" rel="noopener">open claude.ai with it prefilled</a>.` : ''), 'Done');
    };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(prompt).then(done, () => { window.prompt('Copy this prompt:', prompt); });
    else window.prompt('Copy this prompt:', prompt);
  };

  CAA.flagQ = function (id) {
    const note = window.prompt('What looks wrong with this question? (saved to Settings > Flagged questions)', '');
    if (note === null) return;
    store.add('g', { q: id, note: note || 'flagged' });
    toast('Flagged. Thanks.');
  };

  /* ================= FLASHCARDS ================= */
  let cardSession = null;
  CAA.startCards = function (filter) {
    const list = CAA.dueCards(Object.assign({ track: store.settings.focus }, filter || {})).slice(0, (filter && filter.task) ? 50 : 20);
    cardSession = { list, i: 0, again: 0, good: 0, filter: filter || {} };
    if (location.hash === '#/cards') cardsView(); else go('#/cards');
  };
  function cardsView() {
    if (!cardSession) {
      const s = CAA.state(); const focus = store.settings.focus;
      const all = CAA.dueCards({ track: focus });
      const due = all.filter(c => { const cs = s.card[c.id]; return !cs || Date.now() >= cs.due; }).length;
      html(`<h1>Flashcards</h1><p class="sub">Spaced repetition. Cards you miss come back sooner; cards from weak tasks come first.</p>
        <div class="card"><div class="row"><div><div class="bigscore" style="font-size:40px">${due}</div><div class="small muted">due for ${trackName(focus)}</div></div><span class="spacer"></span>
        <button class="btn primary" onclick="CAA.startCards()">Start 20</button></div></div>
        <h2>By domain</h2><div class="card list">${Object.keys(I.DOMAIN).filter(d => focus === 'B' || I.DOMAIN[d].track === focus).map(d => {
          const n = D.cards.filter(c => I.TASK[c.task] && I.TASK[c.task].domain === d).length;
          return `<a onclick="CAA.startCardsDomain('${d}')" style="cursor:pointer"><span class="l-ico">${DOM_ICON[d] || '🃏'}</span><div class="l-body"><div class="l-title">${esc(I.DOMAIN[d].name)}</div><div class="l-sub">${n} cards</div></div><span class="chev">›</span></a>`;
        }).join('')}</div>`);
      document.body.classList.remove('in-quiz');
      return;
    }
    document.body.classList.add('in-quiz');
    const cs = cardSession;
    if (cs.i >= cs.list.length) {
      const n = cs.list.length; cardSession = null; document.body.classList.remove('in-quiz');
      html(`<div class="result-hero"><div style="font-size:56px">🃏</div><div class="bigscore">${n}</div><p class="sub">cards reviewed · ${cs.good} known, ${cs.again} to see again soon</p></div>
        <div class="grid2"><button class="btn primary" onclick="CAA.startCards()">20 more</button><a class="btn" href="#/">Home</a></div>`);
      return;
    }
    const c = cs.list[cs.i]; const t = I.TASK[c.task];
    html(`<div class="qhead"><button class="close" onclick="CAA.endCards()">✕</button><div class="qprog"><span style="width:${cs.i / cs.list.length * 100}%"></span></div><span class="small muted">${cs.i + 1}/${cs.list.length}</span></div>
      <div class="fc-wrap"><div class="fc" id="fc">
        <div class="fc-face"><div class="fc-meta">${topicTag(c.task, t.track)}${c.verify ? '<span class="tag verify">verify</span>' : ''}</div><div class="fc-txt">${CAA.inline(c.front)}</div><div class="fc-hint">Tap to flip</div></div>
        <div class="fc-face back"><div class="fc-meta">${topicTag(c.task, t.track)}</div><div class="fc-txt">${CAA.inline(c.back)}</div><div class="fc-hint">Swipe ← again · → got it</div></div>
      </div></div>
      <div class="grid3"><button class="btn" data-g="0">↺ Again</button><button class="btn primary" data-g="1">Got it</button><button class="btn" data-g="2">Easy</button></div>`);
    const fc = q$('#fc');
    fc.onclick = () => fc.classList.toggle('flipped');
    qa$('[data-g]').forEach(b => b.onclick = () => gradeCard(+b.dataset.g));
    let x0 = null;
    fc.addEventListener('touchstart', e => { x0 = e.touches[0].clientX; }, { passive: true });
    fc.addEventListener('touchend', e => {
      if (x0 == null) return; const dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 60) { if (!fc.classList.contains('flipped')) { fc.classList.add('flipped'); return; } gradeCard(dx < 0 ? 0 : 1); }
    });
  }
  CAA.startCardsDomain = function (d) {
    const list = CAA.dueCards({}).filter(c => I.TASK[c.task] && I.TASK[c.task].domain === d).slice(0, 20);
    cardSession = { list, i: 0, again: 0, good: 0 }; cardsView();
  };
  CAA.endCards = function () { cardSession = null; document.body.classList.remove('in-quiz'); go('#/cards'); cardsView(); };
  function gradeCard(g) {
    const cs = cardSession; const c = cs.list[cs.i];
    celebrate(() => store.add('f', { id: c.id, g }));
    if (g === 0) { cs.again++; if (cs.list.length < 60) cs.list.splice(Math.min(cs.list.length, cs.i + 4), 0, c); } else cs.good++;
    haptic(8);
    const fc = q$('#fc'); fc.parentNode.classList.add(g === 0 ? 'fc-swipe-l' : 'fc-swipe-r');
    setTimeout(() => { cs.i++; cardsView(); }, 220);
  }

  /* ================= CHEAT SHEETS ================= */
  function sheetsView() {
    const s = CAA.state();
    html(`<h1>Cheat sheets</h1><p class="sub">One per domain. About three minutes each. Tables of "do this, not the trap".</p>
      <h2>Deep reading</h2><div class="card list"><a href="reading/pro-weak-spots.html"><span class="l-ico">📖</span><div class="l-body"><div class="l-title">Pro reading: hosting, infra and governance</div><div class="l-sub">P1.6, P3.2, P3.8, P5, P7 · diagrams, traps, doc links</div></div><span class="chev">›</span></a></div>
      ${['F', 'P'].map(tk => `<h2>${trackName(tk)}</h2><div class="card list">${TR[tk].domains.filter(d => D.sheets[d.id]).map(d =>
        `<a href="#/sheet/${d.id}"><span class="l-ico">${s.reads[d.id] ? '✓' : '📄'}</span><div class="l-body"><div class="l-title">${esc(d.name)}</div><div class="l-sub">${d.id} · ${d.weight}% of exam</div></div><span class="chev">›</span></a>`).join('')}</div>`).join('')}`);
  }
  function sheetView(id) {
    if (!D.sheets[id]) return sheetsView();
    const deep = { P1: 'surfaces', P3: 'auth', P5: 'compliance', P7: 'enable' }[id];
    html(`<a href="#/sheets" class="small">‹ Cheat sheets</a>${deep ? `<div class="card" style="margin-top:8px"><a href="reading/pro-weak-spots.html#${deep}">📖 Read the full explainer with diagrams ›</a></div>` : ''}<div class="md card" style="margin-top:8px">${CAA.md(D.sheets[id])}</div>
      <div class="grid2" style="margin-top:12px"><button class="btn primary" onclick="CAA.start('domain','${id}')">Drill this domain</button><button class="btn" onclick="CAA.startCardsDomain('${id}');CAA.go('#/cards')">Flashcards</button></div>`);
    const today = CAA.dayKey(Date.now());
    if (!store.events.some(e => e.k === 'r' && e.id === id && CAA.dayKey(e.t) === today)) celebrate(() => store.add('r', { id }));
  }

  /* ================= MOCK EXAMS ================= */
  function mockSetup() {
    loadSession();
    const s = CAA.state();
    const inProg = session && session.mode === 'mock' && !session.done;
    const hist = s.mocks.slice(-6).reverse();
    const half = store.settings.mockLen === 'half';
    html(`<h1>Mock exam</h1>
      <p class="sub">Exam conditions: no feedback until you submit, a countdown, flag-for-review, and a scaled-score estimate. Professional: ${half ? '35 questions in 60 minutes' : '70 questions in 120 minutes'}, built from case studies like the real exam. Foundations: ${half ? '30 questions, 60 minutes' : '60 questions, 120 minutes'}.</p>
      ${inProg ? `<div class="card"><b>Mock in progress</b><div class="small muted">${trackName(session.track)} · ${Object.keys(session.answers).length}/${session.qids.length} answered</div><button class="btn primary block" style="margin-top:10px" onclick="CAA.go('#/play')">Resume</button></div>` : ''}
      <div class="row" style="margin:12px 0"><span class="small muted">Length</span><span class="spacer"></span><div class="seg" id="lenSeg"><button data-v="full" class="${!half ? 'on' : ''}">Full</button><button data-v="half" class="${half ? 'on' : ''}">Half</button></div></div>
      <div class="grid2">
        <a class="tile" onclick="CAA.startMock('F')"><span class="t-icon">🎓</span><span class="t-title">Foundations mock</span><span class="t-sub">4 random scenarios of 6, like the real thing</span></a>
        <a class="tile pro-tile" onclick="CAA.startMock('P')"><span class="t-icon">👑</span><span class="t-title">Professional mock</span><span class="t-sub">Case studies, 4-option single answer, ${PACE_LABEL} a question</span></a>
      </div>
      <p class="small muted">The real exams use multi-response items that state how many to select; so does this. [Assumption] The scaled score is an estimate (720 ≈ 70% correct); the real scale is equated per exam form.</p>
      ${hist.length ? `<h2>History</h2><div class="card list">${hist.map(m => `<div class="row" style="padding:10px 0;border-bottom:1px solid var(--line)"><span class="light ${m.scaled >= 720 ? 'green' : m.scaled >= 650 ? 'amber' : 'red'}" style="width:16px;height:16px"></span>
        <div><b>${trackName(m.track)}${m.full ? '' : ' (half)'}</b><div class="small muted">${new Date(m.t).toLocaleDateString()} · ${pct(m.pct)} · est. ${m.scaled}</div></div></div>`).join('')}</div>` : ''}`);
    qa$('#lenSeg button').forEach(b => b.onclick = () => { store.setSetting('mockLen', b.dataset.v); mockSetup(); });
  }

  CAA.startMock = function (track) {
    const half = store.settings.mockLen === 'half';
    const N = track === 'P' ? (half ? 35 : 70) : (half ? 30 : 60), minutes = half ? 60 : 120;
    let qids = [], scenarios = [];
    if (track === 'F') {
      scenarios = CAA.shuffle(TR.F.scenarios.map(x => x.id)).slice(0, 4);
      const per = Math.ceil(N / 4);
      const used = new Set();
      scenarios.forEach(sc => { CAA.mixPick(CAA.pool({ scenario: sc }), per, 0.4).forEach(id => { qids.push(id); used.add(id); }); });
      if (qids.length < N) CAA.shuffle(CAA.pool({ track: 'F' }).filter(q => !used.has(q.id) && scenarios.indexOf(q.scenario) >= 0)).slice(0, N - qids.length).forEach(q => qids.push(q.id));
      if (qids.length < N) CAA.shuffle(CAA.pool({ track: 'F' }).filter(q => qids.indexOf(q.id) < 0)).slice(0, N - qids.length).forEach(q => qids.push(q.id));
      qids = qids.slice(0, N);
      const ord = {}; scenarios.forEach((s, i) => ord[s] = i);
      qids.sort((a, b) => (ord[I.Q[a].scenario] ?? 9) - (ord[I.Q[b].scenario] ?? 9));
    } else if (CAA.caseIds().length) {
      // Whole case studies in random order, as the real exam presents them; top up with other Pro items if the case bank is still small.
      CAA.shuffle(CAA.caseIds()).forEach(cid => { if (qids.length < N) CAA.caseQs(cid).slice(0, N - qids.length).forEach(q => qids.push(q.id)); });
      if (qids.length < N) CAA.shuffle(CAA.pool({ track: 'P' }).filter(q => !q.case && qids.indexOf(q.id) < 0)).slice(0, N - qids.length).forEach(q => qids.push(q.id));
    } else {
      TR.P.domains.forEach(d => { const k = Math.max(1, Math.round(N * d.weight / 100)); CAA.mixPick(CAA.pool({ domain: d.id }), k, 0.35).forEach(id => qids.push(id)); });
      if (qids.length < N) CAA.shuffle(CAA.pool({ track: 'P' }).filter(q => qids.indexOf(q.id) < 0)).slice(0, N - qids.length).forEach(q => qids.push(q.id));
      qids = CAA.shuffle(qids).slice(0, N);
    }
    const orders = {}; qids.forEach(id => orders[id] = makeOrder(I.Q[id]));
    session = { mode: 'mock', track, title: trackName(track) + ' mock', qids, answers: {}, flags: {}, orders, i: 0, endAt: Date.now() + minutes * 60e3, full: !half, scenarios, xp0: CAA.state().xp, started: Date.now() };
    saveSession(); go('#/play');
  };

  function mockPlay() {
    const s = session;
    if (s.mode === 'mock' && !s.done && Date.now() >= s.endAt) return submitMock(true);
    if (s.done && s.mode === 'mock') return mockResults();
    const review = s.mode === 'review';
    const id = s.qids[s.i]; const q = I.Q[id];
    const cur = { id, resp: s.answers[id] || null, order: s.orders[id], done: review };
    if (review) cur.g = CAA.grade(q, cur.resp || []);
    const prevQ = s.i > 0 ? I.Q[s.qids[s.i - 1]] : null;
    const newScen = q.scenario && (!prevQ || prevQ.scenario !== q.scenario);
    const answered = Object.keys(s.answers).length;
    html(`<div class="qhead"><button class="close" onclick="${review ? "CAA.go('#/mock')" : 'CAA.quit()'}">✕</button><div class="qprog"><span style="width:${(answered / s.qids.length) * 100}%"></span></div>
        ${review ? '' : `<span class="timer" id="timer"></span>`}</div>
      <div class="row small muted" style="margin-bottom:6px"><span>${esc(s.title)} · ${s.i + 1} of ${s.qids.length}</span><span class="spacer"></span>
        ${review ? '' : `<button class="btn sm ghost" id="flagBtn">${s.flags[id] ? '⚑ Flagged' : '⚐ Flag'}</button>`}<button class="btn sm ghost" id="gridBtn">▦</button></div>
      ${newScen && s.track === 'F' && I.SCEN[q.scenario] ? `<div class="card small" style="margin-bottom:10px"><b>Scenario: ${esc(I.SCEN[q.scenario].name)}</b><div class="muted">${esc(I.SCEN[q.scenario].blurb)}</div></div>` : ''}
      ${caseWrap(q, `${review ? qMeta(q, true) : `<div class="qmeta">${q.type === 'multi' ? `<span class="tag dom">Select ${q.answer.length}</span>` : ''}</div>`}
      <div id="qbody">${questionBody(q, cur, review)}</div>
      ${review ? `<div id="fb">${feedbackHtml(q, cur.g)}</div>` : ''}`, !prevQ || prevQ.case !== q.case)}
      <div id="gridWrap" style="display:none;margin-top:14px" class="card"><div class="mgrid">${s.qids.map((qid, k) => {
        let c = review ? (s.answers[qid] && CAA.grade(I.Q[qid], s.answers[qid]).c ? 'r' : 'w') : (s.answers[qid] ? 'ans' : '');
        if (s.flags[qid]) c += ' flag'; if (k === s.i) c += ' cur';
        return `<button class="${c}" data-k="${k}">${k + 1}</button>`; }).join('')}</div></div>
      <div class="qfoot"><button class="btn" id="prevBtn" ${s.i === 0 ? 'disabled' : ''}>‹ Prev</button>
        ${s.i < s.qids.length - 1 ? `<button class="btn primary" id="nxtBtn">Next ›</button>` : review ? `<a class="btn primary" href="#/mock">Done</a>` : `<button class="btn primary" id="subBtn">Submit</button>`}</div>`);
    const g = q$('#gridBtn'); if (g) g.onclick = () => { const w = q$('#gridWrap'); w.style.display = w.style.display === 'none' ? 'block' : 'none'; };
    qa$('.mgrid button').forEach(b => b.onclick = () => { s.i = +b.dataset.k; saveSession(); mockPlay(); });
    const p = q$('#prevBtn'); if (p) p.onclick = () => { s.i--; saveSession(); mockPlay(); };
    const n = q$('#nxtBtn'); if (n) n.onclick = () => { s.i++; saveSession(); mockPlay(); };
    const sb = q$('#subBtn'); if (sb) sb.onclick = () => {
      const un = s.qids.length - Object.keys(s.answers).length;
      if (confirm(un ? `${un} unanswered. Submit anyway?` : 'Submit the exam?')) submitMock(false);
    };
    const fl = q$('#flagBtn'); if (fl) fl.onclick = () => { s.flags[id] = !s.flags[id]; saveSession(); mockPlay(); };
    if (review) return;
    // answer wiring (no feedback)
    qa$('#qbody .opt').forEach(b => b.onclick = () => {
      const oi = +b.dataset.oi; let r = (s.answers[id] || []).slice();
      if (q.type === 'single') r = [oi];
      else { const k = r.indexOf(oi); if (k >= 0) r.splice(k, 1); else { if (r.length >= q.answer.length) r.shift(); r.push(oi); } }
      if (r.length) s.answers[id] = r; else delete s.answers[id];
      saveSession(); qa$('#qbody .opt').forEach(x => x.classList.toggle('sel', r.indexOf(+x.dataset.oi) >= 0));
    });
    qa$('#qbody [data-mv]').forEach(b => b.onclick = () => {
      const r = (s.answers[id] || s.orders[id]).slice(); const pp = +b.dataset.mv, nn = pp + (+b.dataset.d);
      if (nn < 0 || nn >= r.length) return; const t = r[pp]; r[pp] = r[nn]; r[nn] = t; s.answers[id] = r; saveSession(); mockPlay();
    });
    qa$('#qbody [data-it]').forEach(b => b.onclick = () => {
      const r = (s.answers[id] || q.items.map(() => -1)).slice(); r[+b.dataset.it] = +b.dataset.b; s.answers[id] = r; saveSession();
      qa$(`#qbody [data-it="${b.dataset.it}"]`).forEach(x => x.classList.toggle('sel', x === b));
    });
    stopTimer();
    const tick = () => {
      const left = Math.max(0, s.endAt - Date.now()); const m = Math.floor(left / 60e3), sec = Math.floor(left / 1000) % 60;
      const t = q$('#timer'); if (t) { t.textContent = m + ':' + String(sec).padStart(2, '0'); t.classList.toggle('low', left < 5 * 60e3); }
      if (left <= 0) { stopTimer(); submitMock(true); }
    };
    tick(); timerH = setInterval(tick, 1000);
  }

  function submitMock(timeUp) {
    stopTimer();
    const s = session; if (s.done) return mockResults();
    const per = {}; let tot = 0, right = 0;
    celebrate(() => {
      s.qids.forEach(id => {
        const q = I.Q[id]; const r = s.answers[id];
        const g = r ? CAA.grade(q, r) : { c: false, s: 0 };
        const dom = I.TASK[q.task].domain;
        per[dom] = per[dom] || { n: 0, c: 0 }; per[dom].n++; tot++;
        if (g.c) { per[dom].c++; right++; }
        if (r) store.add('a', { q: id, c: g.c ? 1 : 0, s: Math.round(g.s * 100) / 100, m: 'mock' });
      });
      const p = tot ? right / tot : 0;
      s.result = { pct: p, scaled: CAA.toScaled(p), per, right, tot, timeUp };
      store.add('x', { track: s.track, pct: Math.round(p * 1000) / 1000, scaled: s.result.scaled, full: s.full, per });
    });
    s.done = true; saveSession();
    if (timeUp) toast("Time's up. Exam submitted.");
    mockResults();
  }

  function mockResults() {
    const s = session, r = s.result;
    const pass = r.scaled >= 720;
    if (pass) confetti(220);
    html(`<div class="result-hero"><div style="font-size:52px">${pass ? '🎓' : '📈'}</div><div class="bigscore">${r.scaled}</div>
      <p class="sub">estimated scaled score · ${r.right}/${r.tot} correct (${pct(r.pct)}) · ${pass ? '<b style="color:var(--good)">Pass territory</b>' : '<b style="color:var(--bad)">Below the 720 line</b>'}</p></div>
      <div class="card"><b>By domain</b> <span class="small muted">(the real score report shows this too)</span>
      ${Object.keys(r.per).sort().map(d => { const x = r.per[d]; const m = x.c / x.n; return `<div style="margin-top:10px"><div class="row small"><span>${d} ${esc(I.DOMAIN[d].name)}</span><span class="spacer"></span><b>${x.c}/${x.n}</b></div>
        <div class="meter ${meterCls(m)}"><span style="width:${pct(m)}"></span><i style="left:${TARGET * 100}%"></i></div></div>`; }).join('')}</div>
      <div class="grid2" style="margin-top:12px"><button class="btn primary" onclick="CAA.reviewMock()">Review answers</button><a class="btn" href="#/">Home</a></div>
      <p class="small muted">Every mock answer also feeds your mastery and spaced repetition, so misses will come back in adaptive sessions.</p>`);
  }
  CAA.reviewMock = function () { session = Object.assign({}, session, { mode: 'review', i: 0, done: false, title: session.title + ' review' }); playView(); };

  /* ================= LABS ================= */
  function labsView() {
    const s = CAA.state();
    const py = D.labs.filter(l => l.kind === 'py').sort((a, b) => a.num - b.num);
    const cc = D.labs.filter(l => l.kind === 'cc').sort((a, b) => a.num - b.num);
    const row = (l) => `<div class="card" style="margin-top:10px"><div class="row"><span class="l-ico" style="width:34px;height:34px;border-radius:10px;background:var(--bg2);display:grid;place-items:center">${s.labs[l.id] ? '✅' : l.kind === 'py' ? '🐍' : '🛠️'}</span>
      <div style="flex:1;min-width:0"><b>${esc(l.title)}</b><div class="small muted">${(l.tasks || []).join(', ')} · ${l.minutes || 20} min · ${l.xp || 150} XP${l.track === 'P' ? ' · <span class="tag pro">PRO</span>' : ''}</div></div></div>
      ${l.summary ? `<div class="small" style="margin-top:6px">${esc(l.summary)}</div>` : ''}
      <div class="artifact" style="margin:8px 0 0"><pre><code>${l.kind === 'py' ? `python3 labs/run.py ${l.num}` : `python3 claude-code-labs/missions.py start ${l.num}`}</code></pre></div></div>`;
    html(`<h1>Labs</h1>
      <p class="sub">Hands-on practice on your laptop, in the <code>claude-architect-academy</code> folder. Python labs are fully offline. Claude Code missions use whatever account your <code>claude</code> CLI is signed in to. Pass a lab to get an unlock code, then enter it here for XP and a mastery boost.</p>
      <div class="card"><div class="field"><label for="code">Unlock code</label><input id="code" placeholder="PY1-XXXXXXXX" autocapitalize="characters" autocomplete="off"></div><button class="btn primary block" id="unlock">Unlock</button></div>
      <h2>Python labs <span class="small muted">${py.filter(l => s.labs[l.id]).length}/${py.length}</span></h2>${py.map(row).join('') || '<p class="muted">No labs found in the build.</p>'}
      <h2>Claude Code missions <span class="small muted">${cc.filter(l => s.labs[l.id]).length}/${cc.length}</span></h2>${cc.map(row).join('') || '<p class="muted">No missions found in the build.</p>'}`);
    q$('#unlock').onclick = () => {
      const v = q$('#code').value.trim().toUpperCase();
      const lab = D.labs.find(l => CAA.labCode(l.id) === v);
      if (!lab) { toast('That code does not match any lab.'); q$('#code').classList.add('shake'); return; }
      if (s.labs[lab.id]) { toast('Already unlocked.'); return; }
      celebrate(() => store.add('l', { id: lab.id }));
      confetti(200); sound('level');
      modal('🧪', 'Lab unlocked', `<b>${esc(lab.title)}</b><br>+${lab.xp || 150} XP and a mastery boost for ${(lab.tasks || []).join(', ')}.`);
      labsView();
    };
  }

  /* ================= BADGES ================= */
  function badgesView() {
    const s = CAA.state(); const got = new Set(CAA.earnedBadges());
    const nextAt = CAA.levelFloor(s.level + 1);
    html(`<h1>Level ${s.level}</h1><p class="sub">${esc(s.levelTitle)} · ${s.xp.toLocaleString()} XP · ${(nextAt - s.xp).toLocaleString()} XP to level ${s.level + 1}</p>
      <div class="xpbar" style="height:12px;margin-bottom:16px"><span style="width:${Math.round(s.levelPct * 100)}%"></span></div>
      <div class="card small"><b>XP sources:</b> correct answers 10 × difficulty, multiplied by combo (×1.5 at 3, ×2 at 5, ×3 at 10) · flashcards 3 · boss wins 75 to 125 · mock exams 150+ · labs 150+ · daily quests 60 · cheat sheets 15.</div>
      <h2>Badges <span class="small muted">${got.size}/${CAA.BADGES.length}</span></h2>
      <div class="badges">${CAA.BADGES.map(b => `<div class="bdg ${got.has(b.id) ? 'got' : ''}"><div class="b-ico">${b.ico}</div><div class="b-name">${esc(b.name)}</div><div class="b-desc">${esc(b.desc)}</div></div>`).join('')}</div>
      <h2>Ranks</h2><div class="card">${CAA.LEVELS.map((t, i) => `<div class="row small" style="padding:4px 0;${i + 1 === s.level ? 'font-weight:800;color:var(--accent)' : i + 1 > s.level ? 'color:var(--ink3)' : ''}"><span>Lv ${i + 1}</span><span>${esc(t)}</span><span class="spacer"></span><span>${CAA.levelFloor(i + 1).toLocaleString()} XP</span></div>`).join('')}</div>`);
  }

  /* ================= MORE ================= */
  function moreView() {
    const s = CAA.state();
    const nm = Object.keys(s.q).filter(id => !s.q[id].lastC).length;
    const items = [
      ['#/mock', '📝', 'Mock exam', 'Timed, full or half length'],
      ['js:lightning', '⏱️', 'Lightning round', '60 seconds, quick-fire'],
      ['js:facts', '🔩', 'Product facts drill', 'Claude-specific knowledge only'],
      ['js:mistakes', '↻', 'Mistakes review', nm + ' questions you last got wrong'],
      ['#/method', '🧩', 'How to tackle case questions', 'Frame, sort, eliminate. A process for long questions'],
      ['#/sheets', '📄', 'Cheat sheets', '12 domains, phone-sized'],
      ['reading/pro-weak-spots.html', '📖', 'Pro reading: hosting and governance', 'Surfaces, runtimes, compliance, auth, rollout. With diagrams'],
      ['#/labs', '🧪', 'Labs', 'Python + Claude Code, on your laptop'],
      ['#/badges', '🏅', 'Level and badges', CAA.earnedBadges().length + '/' + CAA.BADGES.length + ' badges'],
      ['js:diag', '🧭', 'Diagnostic (both exams)', '15 Foundations + 5 Pro'],
      ['js:diagP', '🧭', 'Pro diagnostic', '21 questions, 3 per Pro domain'],
      ['#/how', '❓', 'How it works', 'Adaptivity, readiness, scoring'],
      ['#/flags', '⚑', 'Flagged questions', Object.keys(s.flags).length + ' flagged'],
      ['#/settings', '⚙️', 'Settings and sync', store.sync.status === 'ok' ? 'Sync on' : 'Sync off']
    ];
    html(`<h1>More</h1><div class="card list">${items.map(([h, ico, t, sub]) => `<a ${h.startsWith('js:') ? `onclick="${h === 'js:diagP' ? "CAA.start('diag','P')" : `CAA.start('${h.slice(3)}')`}" style="cursor:pointer"` : `href="${h}"`}><span class="l-ico">${ico}</span><div class="l-body"><div class="l-title">${t}</div><div class="l-sub">${esc(sub)}</div></div><span class="chev">›</span></a>`).join('')}</div>`);
  }

  function flagsView() {
    const s = CAA.state(); const ids = Object.keys(s.flags);
    const txt = ids.map(id => `${id}: ${s.flags[id]}`).join('\n');
    html(`<a href="#/more" class="small">‹ More</a><h1>Flagged questions</h1><p class="sub">Questions you thought were wrong or unclear. Copy the list to fix them later (or ask Claude to).</p>
      ${ids.length ? `<div class="card list">${ids.map(id => `<a onclick='CAA.start("ids", ${JSON.stringify(JSON.stringify([id]))})' style="cursor:pointer"><span class="l-ico">⚑</span><div class="l-body"><div class="l-title">${id}</div><div class="l-sub">${esc(s.flags[id])}</div></div></a>`).join('')}</div>
      <div class="field"><label>Copyable list</label><textarea readonly>${esc(txt)}</textarea></div>` : '<p class="muted">Nothing flagged yet.</p>'}`);
  }

  function methodView() {
    html(`<a href="#/more" class="small">‹ More</a><h1>How to tackle case questions</h1><p class="sub">Three steps for long scenario questions: frame, sort, eliminate. Most of the text is there to distract you, so don't try to take it all in at once.</p><div class="md card">${CAA.md(`
## 1. Frame: work out what's being decided
- Read the **last sentence of the question first**, for example *"Which design should the team use?"*
- **Skim the four options and ask what they disagree about.** That's the real topic, and the exam won't label it for you.
- **Look for a 2×2 grid.** If the options are combinations of two yes/no choices (Files API or inline × Batches or Messages, say), settle each choice separately. The question usually has one deciding fact per choice.
- **"One request" vs "two requests"** usually means the question is testing whether two features can be combined. If they can't, it's testing what order to use them in.
- Use the case study only for what the question refers to. Don't reread all of it for every question.

## 2. Sort: three buckets
| Bucket | What goes in it | Clues |
|---|---|---|
| **Decides it** | Hard constraints, which any option must meet, and the priority, which decides between the options left | "Must", "insists", "will not accept", "requires", deadlines, volumes, client terms. "Cares most about" |
| **Weigh it** | Evidence and proposals. Consider them, but don't let them choose for you | Pilot results, error rates. "The team plans to…", "a developer suggests…", "wants to… so that…" |
| **Ignore it** | Noise that pushes you towards a wrong option | Competitors, billing worries, "cost is secondary", impatient executives |

- **Test proposals against the constraints.** A plan and its stated benefits are often the trap. A benefit can break a constraint on its own: "results stay retrievable for 29 days" is retention.
- **"Should" can still be a constraint.** If every option is about it, it's what the question is testing.
- **Be suspicious of reassurance.** "Confirmed by the account team" or "available on every model" are there to stop you checking.
- **If the stem lowers a priority** ("cost is secondary"), an option that's mainly attractive for that reason, such as a discount, gets weaker.

## 3. Eliminate: cross out options with a reason
- Cross out each option by naming **the exact constraint it breaks**, quoting its wording. "Sign off every report" isn't the same as "check every contract".
- Give **the strongest reason**. A broken hard constraint beats "probably slower".
- **Absolutes** ("zero miss rate", "fully automated", "100%"): does the current process meet that bar? Usually it doesn't.
- **What can't this option detect?** Sampling catches wrong findings but not missing ones.
- **Patches:** "…and delete afterwards" or "…then confirm it with X". If an option needs a fix-up step, prefer the one that never has the problem.
- **Fixes the noise but breaks a constraint?** Cross it out. Safe-looking options that protect billing or headcount are common traps.
- **Don't expect the right option to repeat the requirement.** The real exam rarely says how an option meets a constraint, so you need to know which feature keeps data where, or which one runs on whose systems. When an option does repeat the stem's wording, don't treat that as proof it's right.
- **Decide between the remaining options with the priority sentence.**

## When you don't know a product fact
- The process narrows the question down to the **one fact** you need. Work out what that fact is first.
- **Work out what the feature has to do to work.** A file you can refer to in several prompts has to be stored. Batch results you collect later have to be stored. Stored data conflicts with zero retention.
- **Generated from the source vs checked afterwards:** a feature that makes the model quote the document is stronger than one where the model writes text and something checks it later.

## Quick checklist
1. What's being decided? What do the options disagree about?
2. Decides it, weigh it, ignore it
3. A reason for each option you cross out, quoting the stem
4. Use the priority sentence to decide between the rest
5. Pick how sure you are, then move on. Don't reread the whole case.
`)}</div>`);
  }

  function howView() {
    html(`<a href="#/more" class="small">‹ More</a><h1>How it works</h1><div class="md card">${CAA.md(`
## Adaptive engine
| Piece | How it works |
|---|---|
| Starting guess | Each exam task starts with a prior based on what you likely know already (tagged *likely strong*, *partial*, *likely gap*). It is worth about four answers of evidence. |
| Evidence | Every answer updates that task's mastery. Older evidence fades (×0.9 per new answer), so recent performance dominates. Harder questions count more. |
| Confidence taps | Marking **guess** on a correct answer gives half credit and does not promote the question in spaced repetition. |
| Picking questions | Weakest tasks first, weighted by exam domain weight, plus anything due for spaced review. Unseen questions rank high. Difficulty adapts: easier when a task is weak, harder when strong. |
| Misses | A wrong answer re-queues the question three questions later in the same session, resets it to box 0, and pulls the task's mastery down so related questions appear more. |
| Spaced repetition | Boxes: now, 20 min, 1 day, 3 days, 7 days, 16 days, 35 days. |

## Product facts vs judgement
Every question is tagged **product fact** (needs specific knowledge of Claude, Claude Code, the Agent SDK or MCP: flags, files, fields, frontmatter) or **judgement** (architecture and trade-off reasoning). The exam tests both. The diagnostic, mock exams and adaptive sessions keep about 40% product-fact items; the **Product facts** drill is 100%.

## Readiness light
| Light | Rule |
|---|---|
| 🟢 Green | Predicted 75%+ **and** 70%+ of tasks practised at least twice **and** no domain under 60% |
| 🟡 Amber | Predicted 62%+ |
| 🔴 Red | Below that |

Predicted score = domain mastery weighted by the official blueprint weights. Untested tasks count pessimistically. Professional readiness takes 20% from Foundations, because the Foundations scope is assumed knowledge for the Pro exam.

**[Assumption]** The scaled score estimate maps ~70% correct to 720. Anthropic does not publish the conversion and equates scores per exam form.

## Content
Foundations questions are written against the official exam guide's task statements. Professional questions use the Pro guide's skills plus general product knowledge; items beyond the guide are tagged **verify**. Use **Ask Claude** on any question to get a second opinion from any Claude account.

## Sync
Progress is a list of events. With sync on, each device pushes its events to a private GitHub Gist and pulls the others. Merging is a union, so nothing is overwritten.
`)}</div>`);
  }

  /* ================= SETTINGS ================= */
  function settingsView() {
    const st = store.settings, sy = store.sync;
    const sw = (key, label, sub) => `<div class="switch"><div><div><b>${label}</b></div>${sub ? `<div class="small muted">${sub}</div>` : ''}</div><input type="checkbox" data-k="${key}" ${st[key] ? 'checked' : ''} style="width:22px;height:22px"></div>`;
    const syncStatus = { ok: '🟢 Synced ' + (sy.last ? new Date(sy.last).toLocaleTimeString() : ''), pending: '🟡 Syncing…', err: '🔴 ' + esc(sy.error), off: '⚪ Not set up' }[sy.status || 'off'];
    html(`<h1>Settings</h1>
      <h2>Sync across devices</h2>
      <div class="card">
        <div class="small" style="margin-bottom:8px">${syncStatus}</div>
        ${CAA.Sync.enabled() ? `<div class="small muted">Gist: <code>${esc(sy.gistId)}</code></div>
          <div class="grid2" style="margin-top:10px"><button class="btn" id="syncNow">Sync now</button><button class="btn ghost" id="syncOff">Disconnect this device</button></div>`
        : `<p class="small">Uses a private GitHub Gist on <b>your personal GitHub account</b> as the shared save file. Do this once on each device (laptop and phone), using the same token.</p>
          <ol class="small"><li><a href="https://github.com/settings/tokens/new?scopes=gist&description=Architect%20Academy%20sync" target="_blank" rel="noopener">Create a classic token with only the <b>gist</b> scope</a> (set an expiry you're happy with).</li>
          <li>Paste it below and tap Connect. The first device creates the gist; others find it automatically.</li></ol>
          <div class="field"><label for="tok">GitHub token</label><input id="tok" type="password" placeholder="ghp_…" autocomplete="off"></div>
          <button class="btn primary block" id="syncOn">Connect</button>
          <p class="small muted">The token is stored only in this browser. It can read and write your gists, nothing else.</p>`}
      </div>
      <h2>Preferences</h2>
      <div class="card">
        <div class="field"><label for="nm">Your name (for greetings)</label><input id="nm" value="${esc(st.name || '')}" maxlength="30"></div>
        ${sw('askConfidence', 'Ask how sure I am', 'Builds calibration; guesses earn half credit')}
        ${sw('sound', 'Sound effects')}
        ${sw('haptics', 'Vibration', 'Android only; iOS browsers ignore it')}
        <div class="switch"><b>Theme</b><div class="seg" id="thSeg">${['auto', 'light', 'dark'].map(t => `<button data-v="${t}" class="${st.theme === t ? 'on' : ''}">${t}</button>`).join('')}</div></div>
      </div>
      <h2>Backup</h2>
      <div class="card">
        <div class="grid2"><button class="btn" id="exp">Copy backup</button><button class="btn" id="dl">Download file</button></div>
        <div class="field"><label for="imp">Restore or merge a backup</label><textarea id="imp" placeholder="Paste backup JSON here"></textarea></div>
        <button class="btn block" id="impBtn">Merge into this device</button>
      </div>
      <h2>Danger zone</h2>
      <div class="card"><button class="btn block" id="reset" style="color:var(--bad)">Reset all progress</button>
        <p class="small muted">Erases XP, mastery, mock results and history. If sync is on, the reset also clears your other devices on their next sync.</p></div>
      <p class="small muted" style="text-align:center;margin-top:16px">Content build ${esc(D.version || 'dev')} · ${D.questions.length} questions · device ${esc(store.device)}</p>`);
    qa$('[data-k]').forEach(i => i.onchange = () => store.setSetting(i.dataset.k, i.checked));
    q$('#nm').onchange = (e) => store.setSetting('name', e.target.value.trim());
    qa$('#thSeg button').forEach(b => b.onclick = () => { store.setSetting('theme', b.dataset.v); settingsView(); });
    const on = q$('#syncOn'); if (on) on.onclick = () => {
      const t = q$('#tok').value.trim(); if (!t) return toast('Paste a token first');
      on.disabled = true; on.textContent = 'Connecting…';
      CAA.Sync.connect(t).then(how => { toast(how === 'found' ? 'Found your sync gist and merged progress' : 'Created your sync gist'); celebrate(() => {}); settingsView(); })
        .catch(e => { toast('Sync failed: ' + e.message, 4000); settingsView(); });
    };
    const now = q$('#syncNow'); if (now) now.onclick = () => CAA.Sync.now().then(settingsView);
    const off = q$('#syncOff'); if (off) off.onclick = () => { if (confirm('Stop syncing on this device? Your progress stays here and in the gist.')) { CAA.Sync.disconnect(); settingsView(); } };
    q$('#exp').onclick = () => { const t = JSON.stringify(store.exportBlob()); (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(() => toast('Backup copied'), () => window.prompt('Copy:', t)); };
    q$('#dl').onclick = () => { const b = new Blob([JSON.stringify(store.exportBlob())], { type: 'application/json' }); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'architect-academy-backup-' + new Date().toISOString().slice(0, 10) + '.json'; a.click(); };
    q$('#impBtn').onclick = () => { try { const n = store.merge(JSON.parse(q$('#imp').value)); toast('Merged ' + n + ' events'); CAA.Sync.schedule(); } catch (e) { toast('That is not a valid backup'); } };
    q$('#reset').onclick = () => { if (confirm('Erase all progress? With sync on, this also clears your other devices.') && confirm('Really? This cannot be undone.')) { store.resetAll(); toast('Reset'); go('#/'); } };
  }

  /* ================= keyboard (desktop) ================= */
  document.addEventListener('keydown', (e) => {
    if (!location.hash.startsWith('#/play') || !session || e.target.matches('input, textarea')) return;
    const k = e.key;
    if (e.shiftKey && /^[a-gA-G]$/.test(k)) {
      const b = qa$('#qbody .xout')[k.toLowerCase().charCodeAt(0) - 97]; if (b && !b.disabled) { b.click(); e.preventDefault(); }
    } else if (/^[1-7a-gA-G]$/.test(k)) {
      const n = /\d/.test(k) ? +k - 1 : 'abcdefg'.indexOf(k.toLowerCase());
      const b = qa$('#qbody .opt')[n]; if (b && !b.disabled) { b.click(); e.preventDefault(); }
    } else if (k === 'Enter') {
      const b = q$('#nextBtn') || q$('#checkBtn:not([disabled])') || q$('#nxtBtn'); if (b) { b.click(); e.preventDefault(); }
    } else if (k === 'ArrowRight') { const b = q$('#nxtBtn'); if (b) b.click(); }
    else if (k === 'ArrowLeft') { const b = q$('#prevBtn'); if (b && !b.disabled) b.click(); }
  });

  /* ================= boot ================= */
  loadSession();
  applyTheme();
  if (CAA.Sync.enabled()) CAA.Sync.now();
  route();
})();
