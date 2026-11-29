/* DrishtiScreen: all pages. Needs i18n.js, config.js and (for login, home, results, history) supabase-js. */
(function () {
  'use strict';
  const PAGE = document.body.dataset.page;
  const STATIC = ['about', 'how', 'privacy', 'disclaimer'];   // information pages: one file each, text comes from DOCS (English) or L.docs (Hindi, Marathi)
  const IS_STATIC = STATIC.indexOf(PAGE) >= 0;
  let stored = 'en'; try { stored = localStorage.getItem('dr_lang') || 'en'; } catch (e) { /* storage blocked */ }
  // Pages with their own _hi/_mr file use that language. Information pages keep the language the visitor chose last.
  const want = IS_STATIC ? stored : document.documentElement.lang;
  const LANG = I18N[want] ? want : 'en';
  const L = I18N[LANG], SUF = LANG === 'en' ? '' : '_' + LANG;
  if (!IS_STATIC) { try { localStorage.setItem('dr_lang', LANG); } catch (e) { /* ignore */ } }
  const LOC = { en: 'en-IN', hi: 'hi-IN', mr: 'mr-IN' }[LANG];
  // API address: DR_API_URL from config.js if set; on localhost the local server; anywhere else the same address as the site.
  const ON_LOCALHOST = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
  const API_URL = (window.DR_API_URL || (ON_LOCALHOST ? 'http://127.0.0.1:8000' : location.origin)).replace(/\/$/, '');
  const MAX_BYTES = 10 * 1024 * 1024;
  const url = (b) => (STATIC.indexOf(b) >= 0 ? b : b + SUF) + '.html';

  // ---------- tiny DOM helpers ----------
  function add(e, k) {
    if (k === null || k === undefined || k === false) return;
    if (Array.isArray(k)) k.forEach((x) => add(e, x));
    else e.appendChild(typeof k === 'object' ? k : document.createTextNode(String(k)));
  }
  function h(tag, attrs, kids) {
    const e = document.createElement(tag);
    if (typeof attrs === 'string') attrs = { class: attrs };
    Object.keys(attrs || {}).forEach((k) => {
      const v = attrs[k];
      if (v === false || v === null || v === undefined) return;
      if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? '' : v);
    });
    add(e, kids);
    return e;
  }
  const NS = 'http://www.w3.org/2000/svg';
  function s(tag, attrs, kids) {
    const e = document.createElementNS(NS, tag);
    Object.keys(attrs || {}).forEach((k) => e.setAttribute(k, attrs[k]));
    add(e, kids);
    return e;
  }
  const row = (a, b) => h('tr', {}, [h('th', { scope: 'row' }, [a]), h('td', {}, [b])]);
  const sec = (title, kids) => h('section', { class: 'sec' }, [title ? h('h2', {}, [title]) : null, kids]);
  const ul = (items) => h('ul', { class: 'plain' }, items.map((t) => h('li', {}, [t])));

  // ---------- Supabase (login and saved records) ----------
  const ready = !!(window.supabase && window.SUPABASE_URL && window.SUPABASE_ANON_KEY && String(window.SUPABASE_URL).indexOf('YOUR-') < 0 && String(window.SUPABASE_ANON_KEY).indexOf('YOUR-') < 0);
  const sb = ready ? window.supabase.createClient(window.SUPABASE_URL, window.SUPABASE_ANON_KEY) : null;
  function requireSession(cb) {
    if (!sb) { location.replace(url('login')); return; }
    sb.auth.getSession().then((r) => {
      const se = r && r.data && r.data.session;
      if (!se) location.replace(url('login')); else cb(se.user);
    });
  }
  function logout() {
    const done = () => { ['dr_result', 'dr_saved'].forEach((k) => sessionStorage.removeItem(k)); location.replace(url('login')); };
    if (sb) sb.auth.signOut().then(done, done); else done();
  }
  function saveRecord(rec) {
    const d = rec.data, p = rec.patient || {}, age = parseInt(p.age, 10);
    return sb.from('screenings').insert({
      patient_ref: p.id || null, patient_name: p.name || null, patient_age: isNaN(age) ? null : age,
      eye: String(rec.eye || '').toLowerCase().indexOf('left') === 0 ? 'left' : 'right',
      grade: d.grade, grade_name: d.grade_name, referable: !!d.referable,
      referable_probability: d.referable_probability, threshold: d.threshold,
      probabilities: d.probabilities, consent: !!rec.consent
    });
  }

  // ---------- page frame: utility bar, masthead, navigation, breadcrumb, footer ----------
  function logo() {
    return s('svg', { viewBox: '0 0 48 48', width: 46, height: 46, 'aria-hidden': 'true' }, [
      s('rect', { width: 48, height: 48, rx: 6, fill: '#12365a' }),
      s('path', { d: 'M5 24c5-9 12-14 19-14s14 5 19 14c-5 9-12 14-19 14S10 33 5 24z', fill: 'none', stroke: '#fff', 'stroke-width': 2.5 }),
      s('circle', { cx: 24, cy: 24, r: 8, fill: '#5fb4e6' }), s('circle', { cx: 24, cy: 24, r: 3.5, fill: '#12365a' }),
      s('path', { d: 'M8 24h8M32 24h8', stroke: '#fff', 'stroke-width': 1.5 })]);
  }
  function openLb(src) { const lb = document.getElementById('lb'); lb.firstChild.src = src; lb.style.display = 'flex'; }
  function chrome(crumbs, title) {
    document.title = title + ' – DrishtiScreen';
    document.documentElement.lang = LANG;
    const body = document.body; body.textContent = ''; body.id = 'top';
    const langs = h('span', { class: 'langs' }, [['', 'EN', 'en'], ['_hi', 'हिन्दी', 'hi'], ['_mr', 'मराठी', 'mr']].map((l) => {
      const remember = () => { try { localStorage.setItem('dr_lang', l[2]); } catch (e) { /* ignore */ } };
      if (l[0] === SUF) return h('b', {}, [l[1]]);
      if (IS_STATIC) return h('a', { href: '#', onclick: (e) => { e.preventDefault(); remember(); location.reload(); } }, [l[1]]);
      return h('a', { href: PAGE + l[0] + '.html', onclick: remember }, [l[1]]);
    }));
    const util = h('div', { class: 'util' }, h('div', { class: 'wrap' }, [h('span', {}, [L.util_note]), h('span', {}, [h('span', { id: 'srv' }, [L.srv_check]), ' · ', langs])]));
    const mast = h('div', { class: 'masthead' }, h('div', { class: 'wrap' }, [
      h('a', { class: 'brand', href: url('home') }, [logo(), h('div', {}, [h('b', {}, ['DrishtiScreen']), h('span', {}, [L.tagline])])]),
      h('div', { class: 'acct', id: 'acct' })]));
    const items = [['home', L.nav_new, ['home', 'results']], ['history', L.nav_hist, ['history']], ['how', L.nav_how, ['how']], ['about', L.nav_about, ['about']], ['privacy', L.nav_priv, ['privacy']]];
    const nav = h('nav', { class: 'nav', 'aria-label': L.nav_aria || 'Main' }, h('ul', {}, items.map((it) =>
      h('li', {}, h('a', { href: url(it[0]), 'aria-current': it[2].indexOf(PAGE) >= 0 ? 'page' : false }, [it[1]])))));
    const trail = [[L.crumb_home, url('home')]].concat(crumbs);
    const cr = h('nav', { class: 'crumbs wrap', 'aria-label': L.crumb_aria || 'Breadcrumb' }, [L.crumb_you + ' '].concat(trail.map((c, i) => [i ? ' → ' : '', c[1] ? h('a', { href: c[1] }, [c[0]]) : c[0]])));
    const main = h('main', { id: 'main', class: 'wrap', tabindex: '-1' });
    const li = (t, href) => h('li', {}, h('a', { href }, [t]));
    const foot = h('footer', {}, h('div', { class: 'wrap' }, [
      h('div', { class: 'cols3' }, [
        h('div', {}, [h('h4', {}, [L.f_about_h]), h('ul', {}, [li(L.nav_about, 'about.html'), li(L.nav_how, 'how.html')])]),
        h('div', {}, [h('h4', {}, [L.f_pol_h]), h('ul', {}, [li(L.nav_priv, 'privacy.html'), li(L.disc_link, 'disclaimer.html')])]),
        h('div', {}, [h('h4', {}, [L.f_proj_h]), h('ul', {}, [h('li', {}, [L.f_proj1]), h('li', {}, [L.f_proj2]), h('li', {}, [L.f_proj3])])])]),
      h('p', { class: 'note', style: 'margin:0 0 12px' }, [L.f_short]),
      h('div', { class: 'base' }, [h('span', {}, [L.f_updated + ': ' + new Date('2026-11-13').toLocaleDateString(LOC, { day: 'numeric', month: 'long', year: 'numeric' })]), h('a', { href: '#top' }, [L.f_top])])]));
    body.append(h('a', { class: 'skip', href: '#main' }, [L.skip]), util, mast, nav, cr, main, foot, h('div', { id: 'lb', onclick: () => { document.getElementById('lb').style.display = 'none'; } }, [h('img', { alt: '' })]));
    // server status
    const t0 = performance.now(), srv = document.getElementById('srv');
    fetch(API_URL + '/health').then((r) => r.json()).then((j) => {
      srv.textContent = j.models_loaded ? L.srv_ok + ' · ' + Math.round(performance.now() - t0) + ' ms' : L.starting;
    }).catch(() => { srv.textContent = L.nosrv; });
    return main;
  }
  function setAcct(user) {
    const a = document.getElementById('acct'); a.textContent = '';
    if (user) a.append(user.email || '', ' · ', h('a', { href: '#', onclick: (e) => { e.preventDefault(); logout(); } }, [L.logout]));
    else a.append(h('a', { href: url('login') }, [L.login_link]));
  }
  function softUser() { if (sb) sb.auth.getSession().then((r) => setAcct(r && r.data && r.data.session ? r.data.session.user : null)); else setAcct(null); }

  // ---------- illustrations (original SVG drawings) ----------
  function severityScale(active) {
    const cols = ['#2e7d32', '#7cb342', '#fbc02d', '#f57c00', '#b71c1c'], names = ['No DR', 'Mild', 'Moderate', 'Severe', 'Proliferative'];
    const kids = [];
    names.forEach((n, i) => {
      kids.push(s('rect', { x: i * 120, y: 36, width: 118, height: 24, fill: cols[i] }));
      kids.push(s('text', { x: i * 120 + 59, y: 80, 'text-anchor': 'middle', 'font-size': 13, fill: '#1b1b1b', 'font-weight': i === active ? 700 : 400 }, [L.grades[n]]));
    });
    if (active !== undefined && active !== null) kids.push(s('polygon', { points: (active * 120 + 49) + ',24 ' + (active * 120 + 69) + ',24 ' + (active * 120 + 59) + ',35', fill: '#1b1b1b' }));
    kids.push(s('path', { d: 'M244 94v6h354v-6', fill: 'none', stroke: '#565c65', 'stroke-width': 1.5 }));
    kids.push(s('text', { x: 421, y: 118, 'text-anchor': 'middle', 'font-size': 12, fill: '#565c65' }, [L.scale_ref]));
    return s('svg', { class: 'illus', viewBox: '0 0 600 126', role: 'img', 'aria-label': L.scale_ref }, kids);
  }
  function eyeDiagram() {
    const E = L.eye || { cornea: 'Cornea', lens: 'Lens', retina: 'Retina (the photo shows this layer)', macula: 'Macula (sharp central vision)', nerve: 'Optic nerve', aria: 'Diagram of the eye showing the retina' };
    const t = (x, y, txt, anchor) => s('text', { x, y, 'font-size': 13, fill: '#1b1b1b', 'text-anchor': anchor || 'start' }, [txt]);
    const ln = (x1, y1, x2, y2) => s('line', { x1, y1, x2, y2, stroke: '#565c65', 'stroke-width': 1 });
    return s('svg', { class: 'illus', viewBox: '0 0 640 230', role: 'img', 'aria-label': E.aria }, [
      s('circle', { cx: 230, cy: 115, r: 82, fill: '#fff', stroke: '#12365a', 'stroke-width': 3 }),
      s('path', { d: 'M150 80Q124 115 150 150', fill: 'none', stroke: '#12365a', 'stroke-width': 5 }),
      s('ellipse', { cx: 172, cy: 115, rx: 9, ry: 22, fill: '#cfe3f5', stroke: '#12365a' }),
      s('path', { d: 'M286 55A82 82 0 0 1 286 175', fill: 'none', stroke: '#b50909', 'stroke-width': 6 }),
      s('circle', { cx: 300, cy: 115, r: 6, fill: '#fbc02d', stroke: '#1b1b1b' }),
      s('path', { d: 'M312 120L372 126', stroke: '#8a949e', 'stroke-width': 14 }),
      ln(110, 40, 140, 82), t(20, 36, E.cornea), ln(172, 190, 172, 138), t(172, 208, E.lens, 'middle'),
      ln(318, 70, 292, 70), t(324, 66, E.retina), ln(318, 160, 302, 120), t(324, 176, E.macula), ln(372, 150, 360, 130), t(300, 208, E.nerve)]);
  }
  function flowDiagram() {
    const F = L.flow || { aria: 'Five steps from photo to doctor review', steps: [['Take a photo', 'of the retina'], ['Upload it', 'on this site'], ['AI checks it', 'two models'], ['Result', 'grade + heatmap'], ['Doctor', 'confirms']] };
    const steps = F.steps.map((st, i) => [String(i + 1), st[0], st[1]]);
    const kids = [];
    steps.forEach((st, i) => {
      const x = i * 152;
      kids.push(s('rect', { x, y: 10, width: 130, height: 84, fill: i === 4 ? '#eaf3fb' : '#fff', stroke: '#12365a', 'stroke-width': 2, rx: 3 }));
      kids.push(s('text', { x: x + 65, y: 36, 'text-anchor': 'middle', 'font-size': 18, 'font-weight': 700, fill: '#12365a' }, [st[0]]));
      kids.push(s('text', { x: x + 65, y: 60, 'text-anchor': 'middle', 'font-size': 14, 'font-weight': 700, fill: '#1b1b1b' }, [st[1]]));
      kids.push(s('text', { x: x + 65, y: 80, 'text-anchor': 'middle', 'font-size': 12, fill: '#565c65' }, [st[2]]));
      if (i < 4) kids.push(s('path', { d: 'M' + (x + 134) + ' 52h14m-6-5l6 5-6 5', fill: 'none', stroke: '#12365a', 'stroke-width': 2 }));
    });
    return s('svg', { class: 'illus', viewBox: '0 0 750 104', role: 'img', 'aria-label': F.aria }, kids);
  }

  // ---------- login ----------
  function pageLogin() {
    const m = chrome([[L.crumb_login]], L.login_t); softUser();
    if (sb) sb.auth.getSession().then((r) => { if (r && r.data && r.data.session) location.replace(url('home')); });
    let mode = 'login';
    const email = h('input', { type: 'email', id: 'email', autocomplete: 'email', required: true });
    const pass = h('input', { type: 'password', id: 'password', autocomplete: 'current-password', required: true, minlength: 6 });
    const err = h('div', { class: 'alert bad', role: 'alert', style: 'display:none;margin-top:14px' });
    const ok = h('div', { class: 'alert ok', role: 'status', style: 'display:none;margin-top:14px' });
    const title = h('h2', {}, [L.login_t]), btn = h('button', { class: 'btn', type: 'submit' }, [L.btn_login]);
    const toggle = h('a', { href: '#', onclick: (e) => {
      e.preventDefault(); mode = mode === 'login' ? 'signup' : 'login'; show(err, '');
      title.textContent = mode === 'login' ? L.login_t : L.btn_signup; btn.textContent = mode === 'login' ? L.btn_login : L.btn_signup;
      toggle.textContent = mode === 'login' ? L.to_signup : L.to_login; pass.setAttribute('autocomplete', mode === 'login' ? 'current-password' : 'new-password');
    } }, [L.to_signup]);
    function show(el, msg) { err.style.display = 'none'; ok.style.display = 'none'; if (msg) { el.textContent = msg; el.style.display = 'block'; } }
    const friendly = (e) => { const t = (e && e.message) || ''; return /invalid login/i.test(t) ? L.err_creds : /at least|weak/i.test(t) ? L.err_weak : /already/i.test(t) ? L.err_exists : L.err_generic; };
    const form = h('form', { onsubmit: (ev) => {
      ev.preventDefault(); show(err, '');
      if (!sb) return show(err, L.err_cfg);
      btn.disabled = true; const label = btn.textContent; btn.textContent = L.working;
      const creds = { email: email.value.trim(), password: pass.value };
      (mode === 'login' ? sb.auth.signInWithPassword(creds) : sb.auth.signUp(creds)).then((r) => {
        if (r.error) throw r.error;
        if (r.data && r.data.session) location.replace(url('home')); else show(ok, L.check_mail);
      }).catch((e) => show(err, friendly(e))).then(() => { btn.disabled = false; btn.textContent = label; });
    } }, [h('label', { for: 'email' }, [L.email]), email, h('label', { for: 'password' }, [L.password]), pass, err, ok, h('div', { class: 'row' }, [btn]), h('p', {}, [toggle])]);
    m.append(h('h1', {}, [L.login_t]), h('p', { class: 'lead' }, [L.login_s]), h('div', { style: 'max-width:480px' }, [sec('', [title, form]), h('p', { class: 'note' }, [L.note])]));
    if (!sb) show(err, L.err_cfg);
  }

  // ---------- home: new screening ----------
  function pageHome() {
    const m = chrome([[L.crumb_new]], L.h_new);
    requireSession((user) => {
      setAcct(user);
      let file = null, eye = 'right';
      const pid = h('input', { type: 'text', id: 'pid', autocomplete: 'off', placeholder: L.ph_id });
      const pname = h('input', { type: 'text', id: 'pname', autocomplete: 'off', placeholder: L.ph_name });
      const page = h('input', { type: 'number', id: 'page', min: 0, max: 120 });
      const radios = [['right', L.od], ['left', L.os]].map((e) => h('label', {}, [h('input', { type: 'radio', name: 'eye', value: e[0], checked: e[0] === 'right', onchange: () => { eye = e[0]; } }), e[1]]));
      const consent = h('input', { type: 'checkbox', id: 'consent', onchange: refresh });
      const left = h('div', {}, [
        sec(L.sec_patient, [h('label', { for: 'pid' }, [L.lbl_id]), pid, h('label', { for: 'pname' }, [L.lbl_name]), pname, h('label', { for: 'page' }, [L.lbl_age]), page,
          h('label', {}, [L.lbl_eye]), h('div', { class: 'radio' }, radios), h('p', { class: 'note', style: 'margin-bottom:0' }, [L.priv_hint])]),
        sec(L.sec_tips, [h('p', { style: 'margin-top:0' }, [L.tips_p]), ul([L.tip1, L.tip2])]),
        sec(L.facts_t, [ul(L.facts)])]);

      const fileIn = h('input', { type: 'file', id: 'file', accept: 'image/png,image/jpeg', hidden: true });
      const drop = h('div', { class: 'drop', id: 'drop', tabindex: '0', role: 'button', 'aria-label': L.drop_main }, [h('b', {}, [L.drop_main]), h('span', { class: 'note' }, [L.drop_sub + ' · ' + L.drop_fmt])]);
      const prev = h('img', { id: 'prev', alt: '', style: 'display:none;max-width:100%;max-height:300px;margin-top:12px;border:1px solid #c9c9c9' });
      const meta = h('p', { class: 'note', style: 'margin:6px 0 0' });
      const check = h('div', { style: 'margin-top:10px' });
      const demo = h('div', { style: 'display:none;margin-top:16px' });
      const go = h('button', { class: 'btn', type: 'button', id: 'go', disabled: true }, [L.btn_analyse]);
      const clear = h('button', { class: 'btn alt', type: 'button' }, [L.btn_clear]);
      const pbar = h('i', { style: 'width:0%' }), ptxt = h('p', { role: 'status', style: 'margin:0 0 6px' });
      const prog = h('div', { style: 'display:none;margin-top:14px' }, [ptxt, h('div', { class: 'bar' }, [pbar])]);
      const err = h('div', { class: 'alert bad', role: 'alert', style: 'display:none;margin-top:14px;margin-bottom:0' });
      const showErr = (t) => { err.textContent = t; err.style.display = t ? 'block' : 'none'; };
      function refresh() { go.disabled = !(file && consent.checked); }
      function pick(f) {
        showErr('');
        if (!f) return;
        if (['image/jpeg', 'image/png'].indexOf(f.type) < 0) return showErr(L.bad_type);
        if (f.size > MAX_BYTES) return showErr(L.too_big);
        file = f; if (prev.src) URL.revokeObjectURL(prev.src);
        prev.src = URL.createObjectURL(f); prev.style.display = 'block';
        meta.textContent = f.name + ' · ' + (f.size / 1048576).toFixed(1) + ' MB'; photoCheck(f, check); refresh();
      }
      drop.addEventListener('click', () => fileIn.click());
      drop.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileIn.click(); } });
      fileIn.addEventListener('change', () => pick(fileIn.files[0]));
      ['dragenter', 'dragover'].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.add('over'); }));
      ['dragleave', 'drop'].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
      drop.addEventListener('drop', (e) => pick(e.dataTransfer.files[0]));
      clear.addEventListener('click', () => { file = null; fileIn.value = ''; prev.style.display = 'none'; meta.textContent = ''; check.textContent = ''; showErr(''); refresh(); });

      go.addEventListener('click', async () => {
        if (!file) return;
        let token = '';
        try { const sess = await sb.auth.getSession(); token = (sess && sess.data && sess.data.session && sess.data.session.access_token) || ''; } catch (e) { /* the server will answer 401 */ }
        showErr(''); go.disabled = true; prog.style.display = 'block'; pbar.style.width = '0%';
        const t0 = performance.now(); let up = 0;
        const tick = setInterval(() => {
          ptxt.textContent = up < 100 ? L.upl.replace('{p}', up) : L.anl.replace('{s}', ((performance.now() - t0) / 1000).toFixed(1));
        }, 100);
        const form = new FormData(); form.append('file', file);
        const x = new XMLHttpRequest(); x.open('POST', API_URL + '/predict');
        if (token) x.setRequestHeader('Authorization', 'Bearer ' + token);
        x.upload.onprogress = (e) => { if (e.lengthComputable) { up = Math.round(e.loaded / e.total * 100); pbar.style.width = up + '%'; } };
        const finish = () => { clearInterval(tick); prog.style.display = 'none'; refresh(); };
        x.onerror = () => { finish(); showErr(L.offline); };
        x.onload = () => {
          let d = {}; try { d = JSON.parse(x.responseText); } catch (e) { /* not JSON */ }
          if (x.status < 200 || x.status >= 300) {
            const code = typeof d.detail === 'string' ? d.detail : '';
            const byCode = { not_fundus: L.not_fundus, too_small: L.too_small, unauthorized: L.err_auth, rate_limited: L.err_rate };
            finish(); return showErr(byCode[code] || L.errs[String(x.status)] || code || L.generic);
          }
          thumb(file).then((image) => {
            clearInterval(tick);
            sessionStorage.setItem('dr_result', JSON.stringify({ data: d, image, eye, time: Date.now(), consent: consent.checked, patient: { id: pid.value.trim(), name: pname.value.trim(), age: page.value } }));
            sessionStorage.removeItem('dr_saved'); location.href = url('results');
          });
        };
        x.send(form);
      });

      m.append(h('h1', {}, [L.h_new]), h('p', { class: 'lead' }, [L.h_intro]),
        h('div', { class: 'cols' }, [left, h('div', {}, [sec(L.sec_photo, [drop, fileIn, prev, meta, check, demo,
          h('label', { class: 'chk' }, [consent, h('span', {}, [L.consent])]), h('div', { class: 'row' }, [go, clear]), prog, err])])]));
      loadDemo(demo, pick);
    });
  }
  function photoCheck(f, box) {
    box.textContent = '';
    const u = URL.createObjectURL(f), im = new Image();
    im.onload = () => {
      const w = im.naturalWidth, hh = im.naturalHeight, k = Math.min(1, 512 / Math.max(w, hh)), cw = Math.round(w * k), ch = Math.round(hh * k);
      const c = document.createElement('canvas'); c.width = cw; c.height = ch;
      const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0, cw, ch); URL.revokeObjectURL(u);
      const px = g.getImageData(0, 0, cw, ch).data, gray = new Float32Array(cw * ch); let sum = 0, n = 0;
      for (let i = 0, j = 0; i < px.length; i += 4, j++) { const v = 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]; gray[j] = v; if (v > 12) { sum += v; n++; } }
      const mean = n ? sum / n : 0; let lap = 0, cnt = 0;
      for (let y = 1; y < ch - 1; y++) for (let x = 1; x < cw - 1; x++) { const p = y * cw + x; if (gray[p] < 12) continue; const v = 4 * gray[p] - gray[p - 1] - gray[p + 1] - gray[p - cw] - gray[p + cw]; lap += v * v; cnt++; }
      const detail = cnt ? Math.round(Math.sqrt(lap / cnt)) : 0;
      box.append(h('div', { class: 'tbl-wrap' }, h('table', { class: 'kv' }, [
        row(L.ck_l_res, w + '×' + hh + ' — ' + (Math.min(w, hh) >= 512 ? L.v_ok : L.v_low)),
        row(L.ck_l_bright, mean < 40 ? L.v_dark : mean > 190 ? L.v_bright : L.v_ok), row(L.ck_l_detail, String(detail))])), h('p', { class: 'note', style: 'margin:6px 0 0' }, [L.ck_title]));
    };
    im.src = u;
  }
  function thumb(f) {
    return new Promise((res) => {
      const u = URL.createObjectURL(f), im = new Image();
      im.onload = () => {
        const k = Math.min(1, 900 / Math.max(im.width, im.height)), c = document.createElement('canvas'); c.width = im.width * k; c.height = im.height * k;
        c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); URL.revokeObjectURL(u); res(c.toDataURL('image/jpeg', 0.85));
      };
      im.onerror = () => res(''); im.src = u;
    });
  }
  function loadDemo(box, pick) {   // demo photos appear only if the demo/ folder exists (made by make_demo.py)
    fetch('demo/demo.json').then((r) => (r.ok ? r.json() : [])).then((list) => {
      if (!list.length) return;
      box.style.display = 'block';
      box.append(h('h3', { style: 'margin-top:0' }, [L.demo_title]), h('p', { class: 'note', style: 'margin:0 0 8px' }, [L.demo_sub]),
        h('div', { class: 'demo' }, list.map((it) => h('button', { type: 'button', onclick: () => {
          fetch('demo/' + it.file).then((r) => r.blob()).then((b) => pick(new File([b], it.file, { type: b.type || 'image/jpeg' })));
        } }, [h('img', { src: 'demo/' + it.file, alt: '' }), h('span', {}, [L.known + (L.grades[it.label_name] || it.label_name)])]))));
    }).catch(() => {});
  }

  // ---------- results (screening report) ----------
  function pageResults() {
    const m = chrome([[L.crumb_new, url('home')], [L.crumb_result]], L.r_title);
    requireSession((user) => {
      setAcct(user);
      let rec = null; try { rec = JSON.parse(sessionStorage.getItem('dr_result')); } catch (e) { /* none */ }
      if (!rec || !rec.data) { m.append(h('h1', {}, [L.empty_t]), h('p', { class: 'lead' }, [L.empty_s]), h('a', { class: 'btn', href: url('home') }, [L.b_new])); return; }
      const d = rec.data, p = rec.patient || {}, bad = !!d.referable, th = Math.round(d.threshold * 100);
      const gname = L.grades[d.grade_name] || d.grade_name, pct = (d.referable_probability * 100).toFixed(1);
      const leftEye = String(rec.eye || '').toLowerCase().indexOf('left') === 0, when = new Date(rec.time).toLocaleString(LOC);
      const advice = bad ? (d.grade >= 3 ? L.adv_urgent : L.adv_ref) : L.adv_none, unc = !!d.uncertain;
      const fig = (src, cap) => h('figure', {}, [h('img', { src, alt: cap, onclick: () => openLb(src) }), h('figcaption', {}, [cap])]);
      const names = Object.keys(d.probabilities);
      const trs = names.map((n, i) => {
        const v = d.probabilities[n] * 100, top = n === d.grade_name;
        return h('tr', { class: top ? 'top' : false }, [h('td', {}, [L.grades[n] + ' (' + L.grade_n.replace('{n}', i) + ')' + (top ? ' ◄ ' + L.top : '')]), h('td', {}, [v.toFixed(1) + '%']), h('td', {}, [h('div', { class: 'bar' }, [h('i', { style: 'width:' + v.toFixed(1) + '%' })])])]);
      });
      const msg = h('p', { class: 'note noprint', role: 'status', style: 'margin:8px 0 0' });
      const bSave = h('button', { class: 'btn', type: 'button' }, [L.b_save]);
      const markSaved = () => { bSave.disabled = true; bSave.textContent = L.saved; };
      bSave.addEventListener('click', () => {
        if (!sb) { msg.textContent = L.save_fail; return; }
        bSave.disabled = true; bSave.textContent = L.saving; msg.textContent = '';
        saveRecord(rec).then((r) => { if (r.error) throw r.error; sessionStorage.setItem('dr_saved', String(rec.time)); markSaved(); msg.textContent = L.saved; })
          .catch(() => { bSave.disabled = false; bSave.textContent = L.b_save; msg.textContent = L.save_fail; });
      });
      if (sessionStorage.getItem('dr_saved') === String(rec.time)) markSaved();
      const bCopy = h('button', { class: 'btn alt', type: 'button', onclick: () => {
        const txt = [L.sum_title, (p.name || L.unnamed) + (p.id ? ' (' + L.id + ' ' + p.id + ')' : ''), [p.age ? p.age + ' ' + L.yrs : null, leftEye ? L.os : L.od, when].filter(Boolean).join(' • '),
          bad ? L.ref_yes : L.ref_no, unc ? L.unc_head : '', L.grade_l + ': ' + gname, L.rp_l + ': ' + pct + '% (' + th + '%)', L.disc].filter(Boolean).join('\n');
        (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject()).then(() => { msg.textContent = L.copied; }, () => { msg.textContent = '—'; });
      } }, [L.b_copy]);
      m.append(h('div', { class: 'printonly' }, [L.print_h]), h('h1', {}, [L.r_title]),
        h('div', { class: 'alert ' + (bad ? 'bad' : unc ? '' : 'ok'), role: 'status' }, [h('h2', {}, [bad ? L.ref_yes : unc ? L.unc_head : L.ref_no]), h('p', {}, [!bad && unc ? L.unc_adv : advice])]),
        bad && unc ? h('div', { class: 'alert' }, [h('b', {}, [L.unc_head + '. ']), L.unc_note]) : null,
        sec(L.r_patient, [h('div', { class: 'tbl-wrap' }, h('table', { class: 'kv' }, [row(L.lbl_name, p.name || L.unnamed), row(L.lbl_id, p.id || '—'), row(L.lbl_age, p.age ? p.age + ' ' + L.yrs : '—'),
          row(L.lbl_eye, leftEye ? L.os : L.od), row(L.r_when, when), row(L.r_by, user.email || '—')]))]),
        sec(L.r_images, [h('div', { class: 'imgs' }, [fig(rec.image || d.heatmap, L.photo + ' — ' + L.enlarge), fig(d.heatmap, L.heat + '. ' + L.heat_cap)])]),
        sec(L.grade_l + ': ' + gname, [h('div', { class: 'tbl-wrap' }, h('table', {}, [h('tr', {}, [h('th', {}, [L.col_grade]), h('th', {}, [L.col_prob]), h('th', {}, [''])])].concat(trs))),
          h('p', {}, [h('b', {}, [L.rp_l + ': ' + pct + '%']), ' ', L.rp_sub.replace('{th}', th)]), severityScale(d.grade)]),
        sec(L.about_t, [ul(L.about.map((t) => t.replace('{th}', th)))]),
        sec(L.doc_t, [h('div', { class: 'sign' }, L.doc_f.map((f) => h('div', {}, [h('span', {}, [f])])))]),
        h('div', { class: 'alert' }, [L.disc]),
        h('div', { class: 'row noprint' }, [bSave, bCopy, h('button', { class: 'btn alt', type: 'button', onclick: () => window.print() }, [L.b_print]), h('a', { class: 'btn alt', href: url('home') }, [L.b_new])]), msg);
    });
  }

  // ---------- history ----------
  function pageHistory() {
    const m = chrome([[L.crumb_hist]], L.hist_t);
    requireSession((user) => {
      setAcct(user);
      m.append(h('h1', {}, [L.hist_t]), h('p', { class: 'lead' }, [L.hist_s]));
      const status = h('p', {}, [L.loading]); m.append(status);
      sb.from('screenings').select('*').order('created_at', { ascending: false }).limit(200).then((r) => {
        status.remove();
        if (r.error) { m.append(h('div', { class: 'alert bad', role: 'alert' }, [L.load_fail])); return; }
        renderHistory(m, r.data || []);
      });
    });
  }
  function renderHistory(m, rows) {
    if (!rows.length) { m.append(sec(L.h_empty_t, [h('p', {}, [L.h_empty_s]), h('a', { class: 'btn', href: url('home') }, [L.start])])); return; }
    const nRef = rows.filter((r) => r.referable).length;
    m.append(h('p', {}, [h('b', {}, [L.h_count.replace('{n}', rows.length).replace('{r}', nRef).replace('{p}', Math.round(nRef / rows.length * 100))])]));
    const state = { q: '', f: 'all' };
    const search = h('input', { type: 'search', placeholder: L.search, 'aria-label': L.search, oninput: (e) => { state.q = e.target.value.trim().toLowerCase(); draw(); } });
    const sel = h('select', { 'aria-label': L.f_all, onchange: (e) => { state.f = e.target.value; draw(); } }, [['all', L.f_all], ['ref', L.f_ref], ['not', L.f_not]].map((o) => h('option', { value: o[0] }, [o[1]])));
    const tbody = h('tbody', {});
    m.append(h('div', { class: 'tools' }, [search, sel]),
      h('div', { class: 'tbl-wrap' }, h('table', {}, [h('thead', {}, h('tr', {}, [L.col_date, L.col_patient, L.col_eye, L.col_grade, L.col_prob, L.col_result].map((c) => h('th', {}, [c])))), tbody])));
    function draw() {
      tbody.textContent = '';
      const shown = rows.filter((r) => (state.f === 'ref' ? r.referable : state.f === 'not' ? !r.referable : true) && (!state.q || ((r.patient_name || '') + ' ' + (r.patient_ref || '')).toLowerCase().indexOf(state.q) >= 0));
      if (!shown.length) { tbody.append(h('tr', {}, h('td', { colspan: 6 }, [L.none_match]))); return; }
      shown.forEach((r) => {
        const probs = r.probabilities || {}, bad = !!r.referable;
        const det = h('tr', { style: 'display:none' }, h('td', { colspan: 6 }, [Object.keys(probs).map((k) => (L.grades[k] || k) + ' ' + (probs[k] * 100).toFixed(1) + '%').join(' • ')]));
        const toggle = () => { det.style.display = det.style.display === 'none' ? 'table-row' : 'none'; };
        const tr = h('tr', { class: 'click', tabindex: '0', onclick: toggle, onkeydown: (e) => { if (e.key === 'Enter') toggle(); } }, [
          h('td', {}, [new Date(r.created_at).toLocaleString(LOC)]),
          h('td', {}, [(r.patient_name || L.unnamed) + (r.patient_ref ? ' (' + r.patient_ref + ')' : '') + (r.patient_age !== null && r.patient_age !== undefined ? ', ' + r.patient_age + ' ' + L.yrs : '')]),
          h('td', {}, [r.eye === 'left' ? L.eye_l : L.eye_r]), h('td', {}, [(L.grades[r.grade_name] || r.grade_name)]),
          h('td', {}, [(r.referable_probability * 100).toFixed(1) + '%']), h('td', {}, [h('span', { class: 'badge ' + (bad ? 'bad' : 'ok') }, [bad ? L.f_ref : L.f_not])])]);
        tbody.append(tr, det);
      });
    }
    draw();
  }

  // ---------- information pages (English text here; Hindi and Marathi text is L.docs in i18n.js) ----------
  const DOCS = {
    about: ['About DrishtiScreen', 'About', [
      ['p', 'DrishtiScreen is a prototype tool that looks at a photo of the back of the eye (the retina) and estimates whether a person with diabetes may need to be referred to an eye specialist. It was built for Smart India Hackathon 2026, problem statement SIH26038: Explainable AI for Diabetic Retinopathy Screening in Rural India.', 'lead'],
      ['h2', 'Why it exists'], ['p', 'Diabetic retinopathy damages the blood vessels in the retina and can lead to blindness if it is found late. In many villages there is no eye specialist nearby. A health worker with a retina camera can take a photo, and this tool helps decide who most needs to see a doctor.'],
      ['h2', 'What it does'], ['ul', ['Reads one retina photo and gives a severity grade from No DR to Proliferative.', 'Shows a heatmap of the areas the model paid most attention to.', 'Flags "referral recommended" when the chance of Moderate or worse disease is 10% or higher.', 'Lets a logged-in health worker save the result and see their own history.']],
      ['h2', 'What it is not'], ['ul', ['It is not a diagnostic device and has no regulatory approval.', 'It has not been clinically validated, or tested on other cameras or in other hospitals.', 'It does not replace a doctor. A qualified doctor must confirm every result.']],
      ['h2', 'How well does it work?'], ['p', 'On held-out photos from the same public dataset (APTOS 2019, 3,662 labelled photos), the two-model ensemble found 297 of 298 referable cases (sensitivity about 99.7%). About 13 in 100 other photos were flagged unnecessarily (specificity about 87%). The referral threshold was chosen on the same photos, so real-world results are likely to be lower.'],
      ['h2', 'Technology'], ['ul', ['Two EfficientNet-B0 image models whose results are averaged.', 'Grad-CAM heatmaps to show where the model looked.', 'A Python (FastAPI) server runs the models. Accounts and saved results use Supabase.', 'Retina photos are analysed in memory and are not stored.']],
      ['h2', 'Contact'], ['p', 'This is a student project. For questions, please contact the project team.']]],
    how: ['How it works', 'How it works', [
      ['h2', 'The retina'], ['eye'], ['p', 'The retina is the light-sensitive layer at the back of the eye. In diabetes, tiny blood vessels in the retina can leak or close. A retina (fundus) photo shows these vessels, so early changes can be seen.'],
      ['h2', 'From photo to result'], ['flow'], ['ol', ['A health worker takes a photo of the retina with a fundus camera.', 'The photo is uploaded on the New screening page.', 'Two AI models look at the photo and their answers are averaged.', 'The page shows a severity grade, the chance that referral is needed, and a heatmap.', 'A doctor reviews the result and decides what to do. The tool never replaces this step.']],
      ['h2', 'Severity grades'], ['scale'], ['p', 'The tool uses the five common stages of diabetic retinopathy.'],
      ['ul', ['No DR: no signs of diabetic retinopathy were found in this photo.', 'Mild: early changes. Follow your doctor’s advice about repeat screening.', 'Moderate: clear changes. Referral to an eye specialist is recommended.', 'Severe: many changes and a higher risk of vision loss. Prompt referral is recommended.', 'Proliferative: fragile new blood vessels have formed. This is the most serious stage. Urgent referral is recommended.']],
      ['h2', 'What “referable” means'], ['p', 'A result is called referable when the combined chance of Moderate, Severe or Proliferative disease is at or above the threshold (10%). A low threshold is used on purpose so that fewer people with disease are missed. The cost is that some healthy people are flagged too.'],
      ['h2', 'The heatmap'], ['p', 'Red areas are where the model paid most attention. A red area does not prove that a lesion is there, and a lesion may exist where the heatmap is not red.']]],
    privacy: ['Privacy and data', 'Privacy & data', [
      ['p', 'This page explains what the prototype stores and who can see it. It describes the demonstration version of the tool.', 'lead'],
      ['h2', 'What is stored'], ['ul', ['Your account: email address and password. Passwords are handled by Supabase and are stored in hashed form.', 'For each screening you choose to save: optional patient ID, name and age; which eye; the severity grade and probabilities; whether the consent box was ticked; the time; and the ID of your account.']],
      ['h2', 'What is not stored'], ['p', 'The retina photo is sent over an encrypted (HTTPS) connection to the screening server, which runs on Render when the site is live. The photo and the heatmap are processed in the server’s memory to produce the result and are not saved by DrishtiScreen. Hosting providers may keep ordinary technical logs. Nothing is stored in the record database unless you press “Save to record”.'],
      ['h2', 'Where it is kept'], ['p', 'Saved results are kept in a Supabase database project in the South Asia (Mumbai) region.'],
      ['h2', 'Who can see it'], ['p', 'Other logged-in users cannot see your records: database rules (row-level security) limit each account to its own rows. People who administer the Supabase project can technically access the database.'],
      ['h2', 'Keeping and removing records'], ['p', 'There is no delete button in the app, because medical records should not be removed casually. To correct or remove data, contact the project team.'],
      ['h2', 'Browser storage and third parties'], ['p', 'Your browser keeps a login session and the latest result of the current session. No advertising or tracking tools are used. The pages load one script library (Supabase) from a public content network (jsDelivr).'],
      ['h2', 'Using real patient data'], ['p', 'This prototype is for demonstration. Please use dummy names and IDs. Before using real patient data, obtain the patient’s consent and follow the data-protection law that applies to you, such as India’s Digital Personal Data Protection Act, 2023.']]],
    disclaimer: ['Disclaimer', 'Disclaimer', [
      ['ul', ['DrishtiScreen is a screening aid. It is not a medical device, it does not diagnose disease, and it does not give medical advice.', 'A qualified doctor must confirm every result. The tool can miss disease and can flag people who are healthy.', 'The models were trained on one public dataset and have not been tested on other cameras, hospitals or patient groups.', 'The heatmap is indicative only.']],
      ['h2', 'When to see a doctor straight away'], ['p', 'If a person has sudden loss of vision, eye pain, a curtain or shadow over their sight, or sudden new floaters or flashes of light, they need to see a doctor urgently. Do not wait for a screening result.']]]
  };
  function pageDoc() {
    const d = (L.docs && L.docs[PAGE]) || DOCS[PAGE], crumb = { about: L.crumb_about, how: L.crumb_how, privacy: L.crumb_priv, disclaimer: L.crumb_disc }[PAGE], m = chrome([[crumb]], d[0]); softUser();
    m.append(h('h1', {}, [d[0]]));
    d[2].forEach((b) => {
      if (b[0] === 'h2') m.append(h('h2', { style: 'margin-top:22px' }, [b[1]]));
      else if (b[0] === 'p') m.append(h('p', { class: b[2] || false }, [b[1]]));
      else if (b[0] === 'ul') m.append(ul(b[1]));
      else if (b[0] === 'ol') m.append(h('ol', { class: 'plain' }, b[1].map((t) => h('li', {}, [t]))));
      else if (b[0] === 'eye') m.append(eyeDiagram());
      else if (b[0] === 'flow') m.append(flowDiagram());
      else if (b[0] === 'scale') m.append(severityScale(null));
    });
  }

  const PAGES = { login: pageLogin, home: pageHome, results: pageResults, history: pageHistory, about: pageDoc, how: pageDoc, privacy: pageDoc, disclaimer: pageDoc };
  PAGES[PAGE]();
})();
