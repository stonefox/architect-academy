/* Headless end-to-end smoke test. Run: python3 tools/e2e/run.py */
(function () {
  var errs = []; window.addEventListener('error', function (e) { errs.push(e.message + '@' + e.lineno); });
  var log = []; function L(x) { log.push(x); }
  function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function $(s) { return document.querySelector(s); }
  function $$(s) { return Array.from(document.querySelectorAll(s)); }
  function curId() { var s = JSON.parse(localStorage.getItem('caa.session') || 'null'); return s && s.cur && s.cur.id; }
  async function answerCurrent() {
    var opts = $$('#qbody .opt:not([disabled])');
    var bk = $$('#qbody [data-it]');
    if (opts.length) { var q = CAA.idx.Q[curId()]; var need = q && q.type === 'multi' ? q.answer.length : 1; for (var i = 0; i < need; i++) opts[i].click(); }
    else if (bk.length) { var seen = {}; bk.forEach(function (b) { if (!seen[b.dataset.it]) { seen[b.dataset.it] = 1; b.click(); } }); }
    await wait(15);
    var c = $('#checkBtn'); if (c && !c.disabled) c.click();
    await wait(15);
    var n = $('#nextBtn'); if (n) n.click();
    await wait(15);
  }
  async function run() {
    window.confirm = function () { return true; };
    window.prompt = function () { return 'test note'; };
    await wait(300);
    CAA.start('diag'); await wait(100);
    var guard = 0; while ($('#qbody') && guard++ < 40) { await answerCurrent(); }
    L('diag answered=' + CAA.state().answers + ' result=' + !!$('.result-hero'));
    CAA.start('quick'); await wait(50); guard = 0; while ($('#qbody') && guard++ < 20) { await answerCurrent(); }
    L('after quick answers=' + CAA.state().answers);
    var pd0 = CAA.state().answers;
    CAA.start('diag', 'P'); await wait(80);
    var pq = JSON.parse(localStorage.getItem('caa.session')).queue;
    var allP = pq.every(function (id) { return CAA.idx.Q[id].track === 'P'; });
    guard = 0; while ($('#qbody') && guard++ < 30) { await answerCurrent(); }
    L('pro diag queue=' + pq.length + ' allPro=' + allP + ' answered=' + (CAA.state().answers - pd0) + ' logged=' + CAA.store.events.some(function (e) { return e.k === 'dg' && e.track === 'P'; }));
    CAA.start('adaptive'); await wait(50); guard = 0; while ($('#qbody') && guard++ < 40) { await answerCurrent(); }
    L('after adaptive answers=' + CAA.state().answers);
    var fact0 = CAA.state().answers;
    CAA.start('facts'); await wait(50); guard = 0; var allFact = true;
    while ($('#qbody') && guard++ < 20) { var cid = curId(); if (cid && CAA.idx.Q[cid].kind !== 'fact') allFact = false; await answerCurrent(); }
    L('facts drill answered=' + (CAA.state().answers - fact0) + ' allFact=' + allFact);
    var dq = (CAA.store.events.filter(function (e) { return e.k === 'a' && e.m === 'diag'; }).map(function (e) { return CAA.idx.Q[e.q].kind; }));
    L('diag fact share=' + dq.filter(function (k) { return k === 'fact'; }).length + '/' + dq.length);
    CAA.start('boss', 'S1'); await wait(50); guard = 0; while ($('#qbody') && guard++ < 20) { await answerCurrent(); }
    L('boss events=' + CAA.store.events.filter(function (e) { return e.k === 'b'; }).length);
    CAA.start('boss', 'P3'); await wait(50); guard = 0; while ($('#qbody') && guard++ < 20) { await answerCurrent(); }
    CAA.start('lightning'); await wait(50); for (var i = 0; i < 4; i++) { var o = $('#qbody .opt'); if (o) o.click(); await wait(1200); }
    L('lightning answers=' + CAA.state().answers);
    CAA.quit(); await wait(50);
    location.hash = '#/cards'; await wait(50); CAA.startCards(); await wait(50);
    for (var k = 0; k < 3; k++) { var b = $('[data-g="1"]'); if (b) b.click(); await wait(300); }
    L('cards done=' + CAA.state().cardsDone);
    CAA.endCards(); await wait(50);
    CAA.store.setSetting('mockLen', 'half'); CAA.startMock('F'); await wait(100);
    var ms = JSON.parse(localStorage.getItem('caa.session')); L('mock qids=' + ms.qids.length + ' scen=' + ms.scenarios.join(','));
    for (var j = 0; j < 5; j++) { var op = $('#qbody .opt'); if (op) op.click(); await wait(10); var nx = $('#nxtBtn'); if (nx) nx.click(); await wait(20); }
    var s2 = JSON.parse(localStorage.getItem('caa.session'));
    $$('.mgrid button')[s2.qids.length - 1].click(); await wait(30); $('#subBtn').click(); await wait(100);
    L('mock result=' + !!$('.result-hero') + ' mocks=' + CAA.state().mocks.length + ' scaled=' + CAA.state().mocks[0].scaled);
    CAA.reviewMock(); await wait(50); L('review fb=' + !!$('#fb .feedback'));
    CAA.startMock('P'); await wait(100); var mp = JSON.parse(localStorage.getItem('caa.session')); L('pro mock qids=' + mp.qids.length);
    $$('.mgrid button')[mp.qids.length - 1].click(); await wait(30); $('#subBtn').click(); await wait(100);
    location.hash = '#/labs'; await wait(50); $('#code').value = CAA.labCode('py1'); $('#unlock').click(); await wait(50);
    L('lab unlocked=' + !!CAA.state().labs.py1 + ' code=' + CAA.labCode('py2'));
    var views = ['#/', '#/map', '#/zone/S3', '#/zone/P5', '#/skills', '#/task/F4.3', '#/sheets', '#/sheet/F2', '#/sheet/P7', '#/mock', '#/badges', '#/settings', '#/more', '#/how', '#/flags'];
    for (var v = 0; v < views.length; v++) { location.hash = views[v]; await wait(60); if (/Something went wrong/.test($('#view').innerText)) L('VIEW FAIL ' + views[v]); }
    var st = CAA.state();
    L('xp=' + st.xp + ' lvl=' + st.level + ' badges=' + CAA.earnedBadges().join(','));
    L('readyF=' + st.readiness.F.pred.toFixed(2) + '/' + st.readiness.F.light + '/cov ' + st.readiness.F.coverage.toFixed(2) + ' readyP=' + st.readiness.P.pred.toFixed(2) + '/' + st.readiness.P.light);
    var n0 = CAA.store.events.length; CAA.store.merge(CAA.store.exportBlob()); L('merge idempotent=' + (CAA.store.events.length === n0));
    // merge from a second "device"
    var other = { events: [{ u: 'zz-1', t: Date.now() - 1000, d: 'zz', k: 'a', q: CAA.D.questions[0].id, c: 1, s: 1, m: 'quick' }] };
    var add = CAA.store.merge(other); L('merge other device added=' + add);
    document.title = 'DONE || ' + log.join(' || ') + ' || ERRS: ' + errs.join(' ; ');
  }
  var shot = (location.search.match(/shot=([^&#]+)/) || [])[1];
  async function shotSetup() {
    window.confirm = function () { return true; };
    await wait(200);
    CAA.start('quick'); await wait(50);
    for (var g = 0; g < 5 && $('#qbody'); g++) await answerCurrent();
    if (shot === 'quiz' || shot === 'feedback') {
      CAA.start('adaptive'); await wait(80);
      if (shot === 'feedback') { var o = $$('#qbody .opt'); if (o[0]) o[0].click(); var bk = $$('#qbody [data-it]'); var seen = {}; bk.forEach(function (b) { if (!seen[b.dataset.it]) { seen[b.dataset.it] = 1; b.click(); } }); await wait(20); var c = $('#checkBtn'); if (c && !c.disabled) c.click(); }
    } else if (shot === 'card') { location.hash = '#/cards'; await wait(50); CAA.startCards(); await wait(50); $('#fc').classList.add('flipped'); }
    else if (shot === 'mock') { CAA.startMock('F'); await wait(80); }
    else if (shot === 'boss') { CAA.start('boss', 'S2'); await wait(80); }
    else { location.hash = '#/' + (shot === 'home' ? '' : shot.replace(/_/g, '/')); }
  }
  if (shot) { setTimeout(function () { shotSetup(); }, 300); return; }
  setTimeout(function () { run().catch(function (e) { document.title = 'CRASH ' + e.message + ' ' + (e.stack || '').split('\n').slice(0, 3).join(' ') + ' || ' + log.join(' || ') + ' || ERRS ' + errs.join(';'); }); }, 400);
})();
