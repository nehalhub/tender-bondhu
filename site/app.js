/* Tender Bondhu — vanilla JS. Filters live in the URL query, the open tender in the hash (#t-<id>). */
'use strict';
(function () {
  const $ = (s, el) => (el || document).querySelector(s);
  const BD = '০১২৩৪৫৬৭৮৯';
  const bn = s => String(s).replace(/\d/g, d => BD[d]);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const NA = '<span class="na">তথ্য নেই</span>';
  const MON = ['জানুয়ারি', 'ফেব্রুয়ারি', 'মার্চ', 'এপ্রিল', 'মে', 'জুন', 'জুলাই', 'আগস্ট', 'সেপ্টেম্বর', 'অক্টোবর', 'নভেম্বর', 'ডিসেম্বর'];
  const desk = window.matchMedia('(min-width:1100px)');

  /* ---------- time (all source times are Dhaka, UTC+6) ---------- */
  const NOW = Date.now();
  const TODAY = Math.floor((NOW + 216e5) / 864e5);
  const YEAR = new Date(NOW + 216e5).getUTCFullYear();
  function pt(s) {
    const m = /^(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d))?/.exec(s || '');
    if (!m) return null;
    const y = +m[1], mo = +m[2], d = +m[3], h = +(m[4] || 0), mi = +(m[5] || 0);
    return { y, mo, d, h, mi, t: !!m[4] && (h || mi), ms: Date.UTC(y, mo - 1, d, h - 6, mi), day: Date.UTC(y, mo - 1, d) / 864e5 };
  }
  const fDate = p => bn(p.d) + ' ' + MON[p.mo - 1] + (p.y !== YEAR ? ' ' + bn(p.y) : '');
  function fTime(h, mi) {
    const part = h < 4 ? 'রাত' : h < 12 ? 'সকাল' : h < 15 ? 'দুপুর' : h < 18 ? 'বিকাল' : h < 20 ? 'সন্ধ্যা' : 'রাত';
    return part + ' ' + bn(h % 12 || 12) + (mi ? ':' + bn(String(mi).padStart(2, '0')) : 'টা');
  }
  function fDT(s) { const p = pt(s); return p ? fDate(p) + (p.t ? ', ' + fTime(p.h, p.mi) : '') : ''; }
  function ago(p) {
    if (!p) return '';
    const n = TODAY - p.day;
    return n <= 0 ? 'আজ প্রকাশিত' : n === 1 ? 'গতকাল প্রকাশিত' : bn(n) + ' দিন আগে প্রকাশিত';
  }
  function dueTag(t) {
    if (!t._cl) return '<span class="due off">শেষ তারিখ নেই</span>';
    if (!t._open) return '<span class="due off">বন্ধ হয়ে গেছে</span>';
    const n = t._cl.day - TODAY;
    const txt = n <= 0 ? 'আজ শেষ' : n === 1 ? 'কাল শেষ' : bn(n) + ' দিন বাকি';
    return '<span class="due' + (n <= 3 ? ' hot' : '') + '">' + txt + '</span>';
  }

  /* ---------- money: ৳ ৭৬ হাজার, ৳ ১২.৫ লাখ, ৳ ৩.২ কোটি ---------- */
  function money(v) {
    v = Number(v);
    if (!isFinite(v) || v <= 0) return '';
    const r2 = x => String(Math.round(x * 100) / 100);
    if (v >= 1e7) return '৳ ' + bn(r2(v / 1e7)) + ' কোটি';
    if (v >= 1e5) return '৳ ' + bn(r2(v / 1e5)) + ' লাখ';
    if (v >= 1e3 && v % 100 === 0) return '৳ ' + bn(String(v / 1e3)) + ' হাজার';
    return '৳ ' + bn(Math.round(v).toLocaleString('en-IN'));
  }

  /* ---------- fallbacks for fields another agent adds ---------- */
  const KIND = { works: 'পূর্ত কাজ', goods: 'মালামাল সরবরাহ', services: 'সেবা', physical: 'ভৌত সেবা' };
  const DIST = 'dhaka:ঢাকা,faridpur:ফরিদপুর,gazipur:গাজীপুর,gopalganj:গোপালগঞ্জ,kishoreganj:কিশোরগঞ্জ,madaripur:মাদারীপুর,manikganj:মানিকগঞ্জ,munshiganj:মুন্সীগঞ্জ,narayanganj:নারায়ণগঞ্জ,narsingdi:নরসিংদী,rajbari:রাজবাড়ী,shariatpur:শরীয়তপুর,tangail:টাঙ্গাইল,chattogram:চট্টগ্রাম,chittagong:চট্টগ্রাম,bandarban:বান্দরবান,brahmanbaria:ব্রাহ্মণবাড়িয়া,chandpur:চাঁদপুর,cumilla:কুমিল্লা,comilla:কুমিল্লা,coxsbazar:কক্সবাজার,feni:ফেনী,khagrachhari:খাগড়াছড়ি,khagrachari:খাগড়াছড়ি,lakshmipur:লক্ষ্মীপুর,laxmipur:লক্ষ্মীপুর,noakhali:নোয়াখালী,rangamati:রাঙ্গামাটি,rajshahi:রাজশাহী,bogura:বগুড়া,bogra:বগুড়া,joypurhat:জয়পুরহাট,naogaon:নওগাঁ,natore:নাটোর,chapainawabganj:চাঁপাইনবাবগঞ্জ,nawabganj:চাঁপাইনবাবগঞ্জ,pabna:পাবনা,sirajganj:সিরাজগঞ্জ,khulna:খুলনা,bagerhat:বাগেরহাট,chuadanga:চুয়াডাঙ্গা,jashore:যশোর,jessore:যশোর,jhenaidah:ঝিনাইদহ,kushtia:কুষ্টিয়া,magura:মাগুরা,meherpur:মেহেরপুর,narail:নড়াইল,satkhira:সাতক্ষীরা,barishal:বরিশাল,barisal:বরিশাল,barguna:বরগুনা,bhola:ভোলা,jhalokati:ঝালকাঠি,jhalakathi:ঝালকাঠি,patuakhali:পটুয়াখালী,pirojpur:পিরোজপুর,sylhet:সিলেট,habiganj:হবিগঞ্জ,moulvibazar:মৌলভীবাজার,sunamganj:সুনামগঞ্জ,rangpur:রংপুর,dinajpur:দিনাজপুর,gaibandha:গাইবান্ধা,kurigram:কুড়িগ্রাম,lalmonirhat:লালমনিরহাট,nilphamari:নীলফামারী,panchagarh:পঞ্চগড়,thakurgaon:ঠাকুরগাঁও,mymensingh:ময়মনসিংহ,jamalpur:জামালপুর,netrokona:নেত্রকোনা,sherpur:শেরপুর'
    .split(',').reduce((o, p) => { const [k, v] = p.split(':'); o[k] = v; return o; }, {});
  const slug = s => String(s || '').toLowerCase().replace(/[^a-z0-9ঀ-৿]+/g, '');
  const METH = { OTM: 'উন্মুক্ত দরপত্র পদ্ধতি', LTM: 'সীমিত দরপত্র পদ্ধতি', RFQ: 'কোটেশন আহ্বান পদ্ধতি', DPM: 'সরাসরি ক্রয় পদ্ধতি', OSTETM: 'এক ধাপ, দুই খাম দরপত্র পদ্ধতি', TSTM: 'দুই ধাপ দরপত্র পদ্ধতি', QCBS: 'গুণ ও খরচভিত্তিক বাছাই', SFB: 'নির্দিষ্ট বাজেটে বাছাই', LCS: 'সর্বনিম্ন খরচে বাছাই' };
  function mShort(t) {
    if (t.method_short) return String(t.method_short);
    const m = String(t.method || '').toLowerCase();
    if (!m) return '';
    if (/two envelope/.test(m)) return 'OSTETM';
    if (/two stage/.test(m)) return 'TSTM';
    if (/limited/.test(m)) return 'LTM';
    if (/quotation|rfq/.test(m)) return 'RFQ';
    if (/direct/.test(m)) return 'DPM';
    if (/open/.test(m)) return 'OTM';
    const a = /\b([A-Z]{2,6})\b/.exec(t.method || '');
    return a ? a[1] : '';
  }
  function mBn(t, s) {
    if (t.method_bn) return t.method_bn;
    const b = METH[s];
    if (!b) return '';
    const m = String(t.method || '');
    return (/\bICT\b/.test(m) ? 'আন্তর্জাতিক ' : /\bNCT\b/.test(m) ? 'জাতীয় ' : '') + b;
  }
  function durBn(s) {
    s = String(s || '').trim();
    if (!s) return '';
    const m = /^0*(\d+)\s*(?:\([^)]*\))?\s*(day|month|year|week)s?\b\s*(.*)$/i.exec(s);
    if (!m) return '';
    const u = { day: 'দিন', month: 'মাস', year: 'বছর', week: 'সপ্তাহ' }[m[2].toLowerCase()];
    return bn(m[1]) + ' ' + u;
  }

  function prep(t) {
    const o = Object.assign({}, t);
    o._id = String(t.bppa_id || t.id || '');
    o._cl = pt(t.closing);
    o._pub = pt(t.published);
    o._open = t.status ? t.status === 'open' : (o._cl ? o._cl.ms > NOW : true);
    const dk = slug(t.district);
    o._d = dk;
    o._dl = t.district_bn || DIST[dk] || t.district || '';
    o._k = slug(t.type || t.kind);
    o._kl = t.type_bn || KIND[t.kind] || t.type || t.kind || '';
    o._m = mShort(t);
    o._title = t.title_bn || t.title_en || t.package_name || 'শিরোনাম নেই';
    o._txt = [t.title_bn, t.title_en, t.package_name, t.entity, t.agency, t.ministry, t.district, o._dl, t.ref, o._id, t.summary_bn, t.place].join(' ').toLowerCase();
    return o;
  }

  /* ---------- state <-> URL ---------- */
  const S = { q: '', zila: [], kaj: [], pd: [], all: false, sort: 'soon', moreD: false };
  function readURL() {
    const p = new URLSearchParams(location.search);
    const arr = k => (p.get(k) || '').split(',').map(s => s.trim()).filter(Boolean);
    S.q = p.get('q') || '';
    S.zila = arr('zila').map(slug);
    S.kaj = arr('kaj').map(slug);
    S.pd = arr('poddhoti');
    S.all = p.get('khola') === '0';
    S.sort = ['soon', 'new', 'sec'].includes(p.get('sort')) ? p.get('sort') : 'soon';
  }
  function writeURL() {
    const p = [];
    if (S.q) p.push('q=' + encodeURIComponent(S.q));
    if (S.zila.length) p.push('zila=' + S.zila.join(','));
    if (S.kaj.length) p.push('kaj=' + S.kaj.join(','));
    if (S.pd.length) p.push('poddhoti=' + S.pd.map(encodeURIComponent).join(','));
    if (S.all) p.push('khola=0');
    if (S.sort !== 'soon') p.push('sort=' + S.sort);
    const url = location.pathname + (p.length ? '?' + p.join('&') : '') + location.hash;
    if (url !== location.pathname + location.search + location.hash) history.replaceState(history.state, '', url);
  }

  /* ---------- filtering ---------- */
  let ALL = [], BYID = {}, RES = [], DATA = {};
  const FACETS = [
    { key: 'zila', f: '_d', lab: '_dl', title: 'জেলা', name: 'জেলা' },
    { key: 'kaj', f: '_k', lab: '_kl', title: 'কাজের ধরন', name: 'ধরন' },
    { key: 'pd', f: '_m', lab: '_m', title: 'ক্রয় পদ্ধতি', name: 'পদ্ধতি' }
  ];
  function match(t, skip) {
    if (!S.all && !t._open) return false;
    for (const F of FACETS) if (F.key !== skip && S[F.key].length && !S[F.key].includes(t[F.f])) return false;
    if (S.q) { for (const w of S.q.toLowerCase().split(/\s+/)) if (w && !t._txt.includes(w)) return false; }
    return true;
  }
  const big = 9e15;
  const SORTS = {
    soon: (a, b) => (a._open === b._open ? 0 : a._open ? -1 : 1) || (a._cl ? a._cl.ms : big) - (b._cl ? b._cl.ms : big),
    new: (a, b) => (b._pub ? b._pub.ms : 0) - (a._pub ? a._pub.ms : 0) || (a._cl ? a._cl.ms : big) - (b._cl ? b._cl.ms : big),
    sec: (a, b) => (+a.security || big) - (+b.security || big)
  };
  const nFilters = () => S.zila.length + S.kaj.length + S.pd.length + (S.all ? 1 : 0) + (S.q ? 1 : 0);

  /* ---------- render: facets ---------- */
  function facetCounts(F) {
    const c = {}, lab = {};
    for (const t of ALL) {
      const v = t[F.f];
      if (!v) continue;
      lab[v] = t[F.lab];
      if (!(v in c)) c[v] = 0;
      if (match(t, F.key)) c[v]++;
    }
    S[F.key].forEach(v => { if (!(v in c)) { c[v] = 0; lab[v] = v; } });
    return Object.keys(c).map(v => ({ v, n: c[v], l: lab[v] || v, on: S[F.key].includes(v) }))
      .filter(o => o.n || o.on).sort((a, b) => b.n - a.n || a.l.localeCompare(b.l, 'bn'));
  }
  function renderFacets() {
    const act = document.activeElement;
    const keep = act && act.dataset && act.dataset.fk ? act.dataset.fk + '|' + act.dataset.v : null;
    let h = '<label class="switch"><span>শুধু খোলা টেন্ডার</span><input type="checkbox" data-fk="open" data-v="1"' + (S.all ? '' : ' checked') + '></label>';
    for (const F of FACETS) {
      const opts = facetCounts(F);
      if (!opts.length) continue;
      const lim = F.key === 'zila' && !S.moreD ? 8 : 1e9;
      h += '<fieldset class="facet" style="border:0;margin:0;padding:0"><legend class="vh">' + F.title + '</legend><h3 aria-hidden="true">' + F.title + '</h3>';
      opts.forEach((o, i) => {
        if (i >= lim && !o.on) return;
        h += '<label class="opt' + (o.n ? '' : ' zero') + '"><input type="checkbox" data-fk="' + F.key + '" data-v="' + esc(o.v) + '"' + (o.on ? ' checked' : '') + '><span class="l' + (F.key === 'pd' ? ' en' : '') + '">' + esc(o.l) + '</span><span class="n">' + bn(o.n) + '</span></label>';
      });
      if (opts.length > lim) h += '<button type="button" class="more" data-more="1">আরও ' + bn(opts.length - lim) + 'টি জেলা দেখুন</button>';
      else if (F.key === 'zila' && S.moreD) h += '<button type="button" class="more" data-more="0">কম দেখান</button>';
      h += '</fieldset>';
    }
    $('#facets').innerHTML = h;
    if (keep) { const el = $('#facets [data-fk="' + keep.split('|')[0] + '"][data-v="' + CSS.escape(keep.split('|')[1]) + '"]'); if (el) el.focus(); }
  }

  /* ---------- render: chips ---------- */
  function renderChips() {
    let h = '';
    if (S.q) h += chip('q', '', '“' + esc(S.q) + '”');
    for (const F of FACETS) for (const v of S[F.key]) {
      const t = ALL.find(x => x[F.f] === v);
      h += chip(F.key, v, esc(t ? t[F.lab] : v));
    }
    if (S.all) h += chip('open', '1', 'বন্ধ টেন্ডারও');
    if (h) h += '<button type="button" class="chip clear" data-clear="1">সব মুছুন</button>';
    $('#chips').innerHTML = h;
  }
  const chip = (k, v, l) => '<button type="button" class="chip" data-rm="' + k + '" data-v="' + esc(v) + '" aria-label="' + l + ' ফিল্টার সরান">' + l + '<span aria-hidden="true">×</span></button>';

  /* ---------- render: cards ---------- */
  let shown = 30;
  function card(t) {
    const sec = money(t.security);
    return '<a class="card" href="#t-' + esc(t._id) + '" data-id="' + esc(t._id) + '">' +
      '<div class="row"><span>' + (t._kl ? '<span class="badge">' + esc(t._kl) + '</span>' : '') + '</span>' + dueTag(t) + '</div>' +
      '<h3 class="t' + (t.title_bn ? '' : ' en') + '">' + esc(t._title) + '</h3>' +
      '<div class="ag">' + esc(t.entity || t.agency || 'অফিসের নাম নেই') + '</div>' +
      '<div class="meta"><span>' + esc(t._dl || 'জেলা নেই') + '</span>' +
      (t._m ? '<span class="en">' + esc(t._m) + '</span>' : '') +
      '<span>জামানত ' + (sec ? '<b>' + sec + '</b>' : 'তথ্য নেই') + '</span>' +
      (t._pub ? '<span>' + ago(t._pub) + '</span>' : '') + '</div></a>';
  }
  function renderList() {
    const n = RES.length;
    $('#count').textContent = bn(n) + 'টি ' + (S.all ? '' : 'খোলা ') + 'টেন্ডার';
    const nf = nFilters();
    $('#openF').textContent = 'ফিল্টার (' + bn(nf) + ')';
    $('#showRes').textContent = 'ফলাফল দেখুন (' + bn(n) + ')';
    if (!n) {
      const alt = facetCounts(FACETS[0]).filter(o => !o.on && o.n).slice(0, 8);
      $('#cards').innerHTML = '<div class="empty"><h2>এই ফিল্টারে কোনো ' + (S.all ? '' : 'খোলা ') + 'টেন্ডার নেই — পাশের জেলা দেখুন</h2>' +
        (alt.length ? '<div class="chips">' + alt.map(o => '<button type="button" class="chip" data-go="' + esc(o.v) + '">' + esc(o.l) + ' (' + bn(o.n) + ')</button>').join('') + '</div>' : '') +
        (nf ? '<button type="button" class="btn" data-clear="1">সব ফিল্টার মুছুন</button>' : '') + '</div>';
      return;
    }
    let h = RES.slice(0, shown).map(card).join('');
    if (n > shown) h += '<button type="button" class="btn block" data-page="1">আরও ' + bn(n - shown) + 'টি দেখুন</button>';
    $('#cards').innerHTML = h;
    markCurrent();
  }

  function apply(keepPage) {
    if (!keepPage) shown = 30;
    RES = ALL.filter(t => match(t)).sort(SORTS[S.sort]);
    writeURL();
    renderFacets();
    renderChips();
    renderList();
    if (desk.matches && !hashId()) renderDetail(RES[0] || null);
  }

  /* ---------- detail ---------- */
  const hashId = () => { const m = /^#t-(.+)$/.exec(location.hash); return m ? decodeURIComponent(m[1]) : ''; };
  let curId = '';
  function markCurrent() {
    document.querySelectorAll('.card[aria-current]').forEach(e => e.removeAttribute('aria-current'));
    const c = curId && document.querySelector('.card[data-id="' + CSS.escape(curId) + '"]');
    if (c) c.setAttribute('aria-current', 'true');
  }
  const row = (k, v, cls) => '<div' + (cls ? ' class="' + cls + '"' : '') + '><dt>' + k + '</dt><dd>' + (v || NA) + '</dd></div>';
  function meetingBn(s) {
    s = String(s || '').replace(/\s+/g, ' ').trim();
    if (!s) return '';
    const pl = (/Place\s*:\s*(.*?)\s*(?:Date\s*:|$)/i.exec(s) || [])[1] || '';
    const dt = /Date\s*:\s*(\d{1,2})\/(\d{1,2})\/(\d{4})/i.exec(s);
    const tm = /Time\s*:\s*(\d{1,2}):(\d\d)\s*([AP]M)?/i.exec(s);
    if (!dt && !tm) return /^place\s*:?\s*(date\s*:?\s*)?(time\s*:?\s*)?$/i.test(s) ? '' : '<span class="en">' + esc(s) + '</span>';
    let out = '';
    if (dt) out += fDate({ d: +dt[1], mo: +dt[2], y: +dt[3] });
    if (tm) { let h = +tm[1] % 12; if (/PM/i.test(tm[3] || '')) h += 12; if (!tm[3]) h = +tm[1]; out += (out ? ', ' : '') + fTime(h, +tm[2]); }
    if (!dt) out = 'তারিখ উল্লেখ নেই, ' + out;
    if (pl) out += '<small class="en">' + esc(pl) + '</small>';
    return out;
  }
  function contactHtml(s) {
    s = String(s || '').trim();
    if (!s) return '';
    return esc(s).replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, m => '<a href="mailto:' + m + '">' + m + '</a>');
  }
  function checksHtml(ch) {
    if (!Array.isArray(ch) || !ch.length) return '';
    const LBL = { have: 'আছে', ask: 'আপনি বলুন', no: 'নেই', missing: 'উল্লেখ নেই' };
    return '<section class="checks"><h3>আপনি কি দরপত্র দিতে পারবেন?</h3><ul>' + ch.map((c, i) => {
      const st = LBL[c.state] ? c.state : 'missing';
      const pg = c.page != null && c.page !== '' ? 'পৃ. ' + bn(c.page) : '';
      let tag = '';
      if (pg && c.quote) tag = '<button type="button" class="pg" aria-expanded="false" aria-controls="q' + i + '" title="মূল লাইন দেখুন">' + esc(pg) + '</button><blockquote id="q' + i + '" class="en" hidden>' + esc(c.quote) + '</blockquote>';
      else if (c.quote) tag = '<button type="button" class="pg" aria-expanded="false" aria-controls="q' + i + '">মূল লাইন</button><blockquote id="q' + i + '" class="en" hidden>' + esc(c.quote) + '</blockquote>';
      else if (pg) tag = '<span class="pg">' + esc(pg) + '</span>';
      return '<li class="ck s-' + st + '"><span class="st">' + LBL[st] + '</span><span class="tx">' + esc(c.text || '') + '</span>' + tag + '</li>';
    }).join('') + '</ul><p class="ai">AI দিয়ে তৈরি · জমা দেওয়ার আগে মূল টেন্ডার দেখুন</p></section>';
  }
  function renderDetail(t) {
    const el = $('#detail');
    curId = t ? t._id : '';
    markCurrent();
    if (!t) { el.innerHTML = desk.matches && ALL.length ? '<div class="d"><p class="na" style="padding-bottom:18px">একটি টেন্ডার বেছে নিন।</p></div>' : ''; return; }
    const ms = t._m, mb = mBn(t, ms);
    const cl = fDT(t.closing);
    const comp = t.completion ? (durBn(t.completion) || '<span class="en">' + esc(t.completion) + '</span>') : '';
    const desc = t.description && t.description !== t.title_en ? t.description : '';
    const pkg = t.package_name && t.package_name !== t.title_en && t.package_name !== t.description ? t.package_name : '';
    let h = '<div class="d"><button type="button" class="back" data-back="1">← তালিকায় ফিরুন</button>' +
      '<div class="row"><span>' + (t._kl ? '<span class="badge">' + esc(t._kl) + '</span>' : '') + '</span>' + dueTag(t) + '</div>' +
      '<h2 id="dt" class="' + (t.title_bn ? '' : 'en') + '" tabindex="-1">' + esc(t._title) + '</h2>' +
      '<p class="sub">' + esc([t.entity, t._dl].filter(Boolean).join(' · ') || 'অফিসের নাম নেই') + '</p>' +
      '<dl class="facts">' +
      row('শেষ সময়', cl, 'first') +
      row('জামানত', money(t.security)) +
      row('দরপত্রের দাম', money(t.doc_price)) +
      row('পদ্ধতি', ms ? '<span class="en">' + esc(ms) + '</span>' + (mb ? ' · ' + esc(mb) : '') + (t.method && t.method !== ms ? '<small class="en">' + esc(t.method) + '</small>' : '') : '') +
      row('কাজ শেষের সময়', comp) +
      row('প্রাক-দরপত্র সভা', meetingBn(t.meeting)) +
      row('দলিল কেনার শেষ দিন', fDT(t.last_selling)) +
      row('দরপত্র খোলা হবে', fDT(t.opening)) +
      row('প্রকাশিত', t._pub ? fDate(t._pub) : '') +
      row('জেলা', esc([t._dl, t.division_bn].filter(Boolean).join(', '))) +
      row('অফিস', t.entity ? '<span class="en">' + esc(t.entity) + '</span>' : '') +
      row('সংস্থা', t.agency ? '<span class="en">' + esc(t.agency) + '</span>' : '') +
      row('মন্ত্রণালয়', t.ministry ? '<span class="en">' + esc(t.ministry) + '</span>' : '') +
      row('অর্থের উৎস', t.funding ? '<span class="en">' + esc(t.funding) + '</span>' : '') +
      row('যোগাযোগ', t.contact ? '<span class="en">' + contactHtml(t.contact) + '</span>' : '') +
      row('টেন্ডার আইডি', t._id ? '<span class="en">' + esc(t._id) + '</span>' + (t.ref ? '<small class="en">Ref: ' + esc(t.ref) + '</small>' : '') : '') +
      '</dl>';
    if (t.summary_bn) h += '<section class="sum"><h3>সহজ কথায়</h3><p>' + esc(t.summary_bn) + '</p><p class="ai">AI দিয়ে তৈরি · জমা দেওয়ার আগে মূল টেন্ডার দেখুন</p></section>';
    h += checksHtml(t.checks);
    h += '<section class="orig"><h3>মূল টেন্ডারের ইংরেজি লেখা</h3>' +
      '<p class="en"><span class="lbl">শিরোনাম: </span>' + (t.title_en ? esc(t.title_en) : NA) + '</p>' +
      (pkg ? '<p class="en"><span class="lbl">প্যাকেজ: </span>' + esc(pkg) + '</p>' : '') +
      (desc ? '<p class="en"><span class="lbl">বিবরণ: </span>' + esc(desc) + '</p>' : '') +
      '<p class="en"><span class="lbl">যোগ্যতা: </span>' + (t.eligibility ? esc(t.eligibility) : NA) + '</p>' +
      '<button type="button" class="btn share" data-share="1">লিংক শেয়ার করুন</button></section></div>';
    h += '<div class="cta">' + (t.source ? '<a class="btn primary block" href="' + esc(t.source) + '" target="_blank" rel="noopener">ই-জিপিতে মূল টেন্ডার খুলুন ↗</a><small>সরকারি ওয়েবসাইটে খুলবে</small>' : '<p class="na">মূল টেন্ডারের লিংক পাওয়া যায়নি</p>') + '</div>';
    el.innerHTML = h;
    el.scrollTop = 0;
  }

  /* ---------- routing between list and detail views ---------- */
  let listY = 0, fromList = false;
  function route() {
    const id = hashId();
    const t = id ? BYID[id] : null;
    if (!desk.matches) {
      if (t) {
        if (!document.body.classList.contains('v-detail')) listY = window.scrollY;
        document.body.classList.add('v-detail');
        renderDetail(t);
        window.scrollTo(0, 0);
        const h2 = $('#dt'); if (h2) h2.focus({ preventScroll: true });
      } else {
        const was = document.body.classList.contains('v-detail');
        document.body.classList.remove('v-detail');
        renderDetail(null);
        if (was) window.scrollTo(0, listY);
      }
    } else {
      document.body.classList.remove('v-detail');
      renderDetail(t || RES[0] || null);
    }
    document.title = (t ? t._title.slice(0, 60) + ' — ' : '') + 'টেন্ডার বন্ধু';
  }

  /* ---------- events ---------- */
  function setFilter(fk, v, on) {
    if (fk === 'open') S.all = !on;
    else if (fk === 'q') { S.q = ''; $('#q').value = ''; }
    else { const a = S[fk].filter(x => x !== v); if (on) a.push(v); S[fk] = a; }
    apply();
  }
  function clearAll() { S.q = ''; $('#q').value = ''; S.zila = []; S.kaj = []; S.pd = []; S.all = false; apply(); }
  function openDrawer(open) {
    document.body.classList.toggle('v-filter', open);
    $('#openF').setAttribute('aria-expanded', String(open));
    if (open) $('#closeF').focus(); else $('#openF').focus();
  }

  document.addEventListener('change', e => {
    const d = e.target.dataset;
    if (d.fk) setFilter(d.fk, d.v, e.target.checked);
    else if (e.target.id === 'sort') { S.sort = e.target.value; apply(); }
  });
  document.addEventListener('click', e => {
    const b = e.target.closest('button,a.card');
    if (!b) return;
    const d = b.dataset;
    if (d.rm) setFilter(d.rm, d.v, false);
    else if (d.clear) clearAll();
    else if (d.go) { S.zila = [d.go]; apply(); }
    else if (d.page) { shown += 30; apply(true); }
    else if (d.more) { S.moreD = d.more === '1'; renderFacets(); }
    else if (d.back) { if (fromList) history.back(); else { history.replaceState(null, '', location.pathname + location.search); route(); } }
    else if (d.share) share(b);
    else if (b.classList.contains('pg') && b.getAttribute('aria-controls')) {
      const q = document.getElementById(b.getAttribute('aria-controls'));
      const open = b.getAttribute('aria-expanded') !== 'true';
      b.setAttribute('aria-expanded', String(open)); q.hidden = !open;
    } else if (b.classList.contains('card')) fromList = true;
    else if (b.id === 'openF') openDrawer(true);
    else if (b.id === 'closeF' || b.id === 'showRes') { openDrawer(false); if (b.id === 'showRes') window.scrollTo(0, 0); }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('v-filter')) openDrawer(false); });
  let qt;
  $('#q').addEventListener('input', e => { clearTimeout(qt); qt = setTimeout(() => { S.q = e.target.value.trim(); apply(); }, 250); });
  $('#searchForm').addEventListener('submit', e => { e.preventDefault(); clearTimeout(qt); S.q = $('#q').value.trim(); apply(); $('#q').blur(); });
  window.addEventListener('hashchange', route);
  desk.addEventListener && desk.addEventListener('change', () => { document.body.classList.remove('v-filter'); route(); });
  window.addEventListener('popstate', () => { readURL(); syncInputs(); apply(); route(); });

  function share(b) {
    const url = location.href;
    if (navigator.share) { navigator.share({ title: document.title, url }).catch(() => {}); return; }
    const done = () => { b.textContent = 'লিংক কপি হয়েছে'; setTimeout(() => { b.textContent = 'লিংক শেয়ার করুন'; }, 2000); };
    try { navigator.clipboard.writeText(url).then(done, () => prompt('লিংক কপি করুন', url)); } catch (_) { prompt('লিংক কপি করুন', url); }
  }
  function syncInputs() { $('#q').value = S.q; $('#sort').value = S.sort; }

  /* ---------- load ---------- */
  function load() {
    $('#cards').innerHTML = '<p class="loading">লোড হচ্ছে…</p>';
    fetch('data/tenders.json', { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(d => {
      DATA = d || {};
      ALL = (Array.isArray(DATA.tenders) ? DATA.tenders : []).map(prep);
      BYID = {}; ALL.forEach(t => { if (t._id) BYID[t._id] = t; });
      const u = pt(DATA.updated);
      $('#updated').textContent = 'সর্বশেষ আপডেট: ' + (u ? fDate(u) + ', ' + fTime(u.h, u.mi) : 'তথ্য নেই');
      $('#sample').hidden = !DATA.sample;
      apply();
      route();
    }).catch(() => {
      $('#count').textContent = 'তথ্য আনা যায়নি';
      $('#cards').innerHTML = '<div class="empty"><h2>টেন্ডারের তথ্য আনা যায়নি</h2><p>ইন্টারনেট সংযোগ দেখে আবার চেষ্টা করুন।</p><button type="button" class="btn primary" id="retry">আবার চেষ্টা করুন</button></div>';
      $('#retry').onclick = load;
    });
  }
  readURL();
  syncInputs();
  load();

  /* ---------- offline support (https only, not inside a frame) ---------- */
  try {
    if ('serviceWorker' in navigator && location.protocol === 'https:' && window.self === window.top) {
      window.addEventListener('load', () => { navigator.serviceWorker.register('sw.js').catch(() => {}); });
    }
  } catch (_) { /* ignore */ }
})();
