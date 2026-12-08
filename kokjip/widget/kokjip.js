/*! kokjip widget — MIT License. Point at an element, write, attach a picture, send.
 * <script src="https://feedback.example.com/kokjip.js" data-endpoint="https://feedback.example.com"
 *         data-key="pk_..." data-project="my-site" data-lang="ko|en" data-mode="fix|question" defer></script>
 * Optional: data-position="right|left" data-color="#c8a15a" data-turnstile="<site key>" data-open="1"
 *           data-url="full|path|origin" — how much of the page address to send (full masks secret-looking query values)
 * Privacy: password / card / personal autocomplete fields, [data-kj-mask] and [data-kokjip-mask] are masked
 * in pictures and location text; [data-kj-exclude] is left out of pictures and cannot be picked.
 * Trail: the last 30 errors, failed requests and clicks / changes / address changes go with a report (no input values,
 * no request contents; emails, phones, JWTs and query values cut). Drop `defer` to catch errors while the page loads.
 */
(function () {
  'use strict';
  if (window.kokjip && window.kokjip.version) return;
  var VERSION = '0.2.0';

  // ------------------------------------------------------------------ trail (first: errors while the page loads count)
  // Recent errors, failed requests and the last clicks / changes / address changes, 30 each. Never request or response
  // bodies, headers, cookies or input values. Emails, phones, JWTs, auth tokens and query values are cut here and again
  // on the relay. Load kokjip.js early in <head> without defer to catch errors that happen while the page loads.
  var TRAIL_N = 30;
  var trail = { errors: [], requests: [], crumbs: [] };
  var rawFetch = window.fetch ? window.fetch.bind(window) : null;
  function keep(a, v) { a.push(v); if (a.length > TRAIL_N) a.shift(); }
  function msNow() { return Math.round(window.performance && performance.now ? performance.now() : 0); }
  // personal data and secrets in page-made text (the relay runs the same rules again)
  var SECRET_NAMES = '(token|access_token|refresh_token|id_token|password|passwd|pwd|pw|secret|client_secret|api[_-]?key|apikey|auth|session|sessionid|sid|code|otp|pin|signature|sig|key)';
  var NAMED_RE = new RegExp('(^|[^\\w])' + SECRET_NAMES + '(\\s*[=:]\\s*)("[^"]*"|\'[^\']*\'|[^\\s&#,;]+)', 'gi');
  var KEY_RE = /\b(?:sk|rk|pk)_(?:live|test)_\w{6,}|\b(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{16,}|\bgithub_pat_\w{16,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bxox[abposr]-[\w-]{6,}|\bAIza[\w-]{30,}|\bsk-(?:ant-)?[\w-]{16,}|\bwhsec_[\w+\/=]{8,}/g;
  var EMAIL_RE = /[\w.+-]+(?:@|%40)[\w-]+(?:\.[\w-]+)+/gi;
  function scrubText(v) {
    return String(v == null ? '' : v)
      .replace(/\beyJ[\w-]{4,}\.[\w-]{4,}\.[\w-]*/g, '<jwt>')
      .replace(KEY_RE, '<secret>')
      .replace(/\b(Bearer|Basic|Token)\s+[\w.~+\/=-]{8,}/gi, '$1 <token>')
      .replace(NAMED_RE, '$1$2$3…')
      .replace(EMAIL_RE, '<email>')
      .replace(/\b\d{6}[ -]?[1-8]\d{6}\b/g, '<rrn>')
      .replace(/(^|[^\w])(?:\+?\d{1,3}[ .-]?)?\(?\d{2,4}\)?[ .-]\d{3,4}[ .-]\d{4}(?!\w)/g, '$1<phone>')
      .replace(/\b01[016789]\d{7,8}\b/g, '<phone>')
      .replace(/\b(?:\d[ -]?){13,19}\b/g, '<number>')
      .replace(/([?&][^=\s&#]{1,40}=)[^\s&#]+/g, '$1…')
      .slice(0, 300);
  }
  // path parts that are secrets: everything after reset / magic / invite / … and any long letters-and-digits part
  var PATH_WORDS = /^(reset|password|password-reset|magic|magic-link|token|tokens|verify|verification|confirm|confirmation|invite|invites|invitation|activate|activation|unsubscribe|login|signin|auth|oauth|callback|share|download|key|keys|secret|otp|sso)$/i;
  var LONG_TOKEN = /^(?=[\w.~%-]*\d)(?=[\w.~%-]*[A-Za-z])[\w.~%-]{16,}$|^[\w~-]{32,}$/;
  function maskPath(path, ids, email) {
    var after = false;
    return path.split('/').map(function (seg) {
      var out = seg;
      if (!seg) out = seg;
      else if (EMAIL_RE.test(seg)) out = email;
      else if (ids && /^(\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})$/i.test(seg)) out = ':id';
      else if (after || LONG_TOKEN.test(seg)) out = ':secret';
      EMAIL_RE.lastIndex = 0;
      if (PATH_WORDS.test(seg)) after = true;
      return out;
    }).join('/');
  }
  function trailUrl(u) {
    try {
      var x = new URL(String(u && u.url ? u.url : u), location.href);
      // a string on purpose: URL.search = '?…' would percent-encode the ellipsis
      return scrubText((x.origin === location.origin ? '' : x.origin) + maskPath(x.pathname, true, '<email>')) + (x.search ? '?…' : '');
    } catch (e) { return '?'; }
  }
  function ours(u) { try { return !!(CFG && CFG.endpoint) && new URL(String(u && u.url ? u.url : u), location.href).href.indexOf(CFG.endpoint + '/') === 0; } catch (e) { return false; } }
  function errText(x) {
    if (x && x.message) return x.message;
    // an object logged with the error may hold a person's data: its keys only, never the values
    if (x && typeof x === 'object') { try { return '{' + Object.keys(x).slice(0, 8).join(',') + '}'; } catch (e) { return '{object}'; } }
    return x;
  }
  if (window.console && console.error) {
    var origError = console.error;
    console.error = function () {
      try { keep(trail.errors, { t: msNow(), k: 'console', m: scrubText(Array.prototype.map.call(arguments, errText).join(' ')) }); } catch (e) { /* never break the page */ }
      return origError.apply(this, arguments);
    };
  }
  addEventListener('error', function (e) {
    var tg = e.target;
    if (tg && tg !== window && tg.tagName) {   // a picture / script / stylesheet that did not load
      if (!host || !host.contains(tg)) keep(trail.errors, { t: msNow(), k: 'resource', m: tg.tagName.toLowerCase() + ' ' + trailUrl(tg.currentSrc || tg.src || tg.href || '') });
      return;
    }
    keep(trail.errors, { t: msNow(), k: 'error', m: scrubText(e.message), at: scrubText(String(e.filename || '').split('/').pop().split('?')[0] + ':' + (e.lineno || 0) + ':' + (e.colno || 0)) });
  }, true);
  addEventListener('unhandledrejection', function (e) { keep(trail.errors, { t: msNow(), k: 'promise', m: scrubText(errText(e.reason)) }); });
  if (rawFetch) {
    window.fetch = function (input, init) {
      var t0 = msNow(), p = rawFetch(input, init);
      if (!ours(input)) {
        var url = trailUrl(input), method = String((init && init.method) || (input && input.method) || 'GET').toUpperCase();
        p.then(function (r) { if (!r.ok) keep(trail.requests, { t: t0, method: method, url: url, status: r.status, ms: msNow() - t0 }); },
          function (e) { keep(trail.requests, { t: t0, method: method, url: url, status: 0, ms: msNow() - t0, m: scrubText(e && e.name) }); });
      }
      return p;
    };
  }
  if (window.XMLHttpRequest) {
    var XP = XMLHttpRequest.prototype, xOpen = XP.open, xSend = XP.send;
    XP.open = function (m, u) { try { this.__kj = ours(u) ? null : { method: String(m).toUpperCase(), url: trailUrl(u) }; } catch (e) { /* ignore */ } return xOpen.apply(this, arguments); };
    XP.send = function () {
      var x = this, t0 = msNow();
      try { x.addEventListener('loadend', function () { if (x.__kj && (x.status === 0 || x.status >= 400)) keep(trail.requests, { t: t0, method: x.__kj.method, url: x.__kj.url, status: x.status, ms: msNow() - t0 }); }); } catch (e) { /* ignore */ }
      return xSend.apply(this, arguments);
    };
  }
  function crumbOf(el) {
    if (!el || !el.tagName) return '?';
    var tag = el.tagName.toLowerCase();
    if (isMasked(el) || isExcluded(el)) return tag + ' ' + t.masked;
    var form = /^(input|select|textarea)$/.test(tag);
    var name = el.getAttribute('aria-label') || (form ? el.getAttribute('name') || el.getAttribute('placeholder') || '' : visibleText(el, 40));
    if (form && el.type) tag += '[' + el.type + ']';
    return tag + (el.id && !AUTO_ID.test(el.id) ? '#' + el.id : '') + (name ? ' "' + scrubText(squeeze(name, 40)) + '"' : '');   // never the value
  }
  function fromUs(e) { return !!(host && e.composedPath && e.composedPath().indexOf(host) >= 0); }
  addEventListener('click', function (e) {
    if (fromUs(e) || (S && S.picking) || !e.target || !e.target.closest) return;
    keep(trail.crumbs, { t: msNow(), k: 'click', el: crumbOf(e.target.closest('a,button,input,select,textarea,summary,label,[role]') || e.target) });
  }, true);
  addEventListener('change', function (e) { if (!fromUs(e)) keep(trail.crumbs, { t: msNow(), k: 'change', el: crumbOf(e.target) }); }, true);
  function navCrumb() { keep(trail.crumbs, { t: msNow(), k: 'nav', url: trailUrl(location.href) }); }
  ['pushState', 'replaceState'].forEach(function (k) {
    var o = history[k];
    if (o) history[k] = function () { var r = o.apply(this, arguments); try { navCrumb(); } catch (e) { /* ignore */ } return r; };
  });
  addEventListener('popstate', navCrumb);
  addEventListener('hashchange', navCrumb);
  var vitals = {};
  function observe(type, fn, extra) {
    try { var o = new PerformanceObserver(function (l) { l.getEntries().forEach(fn); }); var opt = { type: type, buffered: true }; for (var k in extra) opt[k] = extra[k]; o.observe(opt); } catch (e) { /* not in this browser */ }
  }
  if (window.PerformanceObserver) {
    observe('largest-contentful-paint', function (e) { vitals.lcp = Math.round(e.startTime); });
    observe('layout-shift', function (e) { if (!e.hadRecentInput) vitals.cls = Math.round(((vitals.cls || 0) + e.value) * 1000) / 1000; });
    observe('event', function (e) { if (e.interactionId) vitals.inp = Math.max(vitals.inp || 0, Math.round(e.duration)); }, { durationThreshold: 40 });
    observe('longtask', function () { vitals.longTasks = (vitals.longTasks || 0) + 1; });
  }
  function trailOut() { return { errors: trail.errors.slice(), requests: trail.requests.slice(), crumbs: trail.crumbs.slice() }; }
  var script = document.currentScript || document.querySelector('script[src*="kokjip.js"]');
  var ds = (script && script.dataset) || {};
  var srcBase = script && script.src ? script.src.replace(/\/kokjip\.js(\?.*)?$/, '') : '';
  var CFG = {
    endpoint: (ds.endpoint || srcBase || '').replace(/\/+$/, ''),
    key: ds.key || '',
    project: ds.project || '',
    lang: (ds.lang || (navigator.language || 'en')).slice(0, 2) === 'ko' ? 'ko' : 'en',
    mode: ds.mode === 'question' ? 'question' : 'fix',
    position: ds.position === 'left' ? 'left' : 'right',
    color: /^#[0-9a-f]{3,8}$/i.test(ds.color || '') ? ds.color : '#c8a15a',
    turnstile: ds.turnstile || '',
    url: ds.url === 'path' || ds.url === 'origin' ? ds.url : 'full',
    openOnLoad: ds.open === '1'
  };
  if (ds.lang === 'ko' || ds.lang === 'en') CFG.lang = ds.lang;
  // Without data-endpoint the relay is guessed from where kokjip.js was loaded. That is only right when the relay
  // served it. From a public CDN the guess would post reports to the CDN — refuse instead and say why.
  var CDN = /(^|\.)(jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|esm\.sh|esm\.run|skypack\.dev|jspm\.io|githack\.com|statically\.io|githubusercontent\.com|cloudfront\.net|fastly\.net|akamaihd\.net)$/i;
  if (!ds.endpoint) {
    var srcHost = '';
    try { srcHost = script && script.src ? new URL(script.src).hostname : ''; } catch (e) { srcHost = ''; }
    if (!srcHost || CDN.test(srcHost)) {
      CFG.endpoint = '';
      if (window.console) console.warn('[kokjip] data-endpoint is missing' + (srcHost ? ' and kokjip.js was loaded from ' + srcHost : '') +
        '. Sending is off. Add data-endpoint="https://<your relay>" to the <script> tag.');
    }
  }

  var T = {
    ko: {
      launcher: '콕짚', title: '이 화면에 대해 말하기', close: '닫기', modeQ: '질문만', modeF: '수정 요청',
      pick: '짚기', picking: '고를 곳을 누르세요 · Esc 그만', pickHelp: '화면에서 고칠 곳을 누르세요. 키보드는 Tab 으로 옮기고 Enter 로 고릅니다. Esc 로 그만.',
      repick: '다시 짚기', pinNote: '이곳에 대해', pinRemove: '빼기', noPins: '짚은 곳이 없어요. 「짚기」 를 누르고 화면을 누르세요.',
      ask: '한 줄로 물어보기', message: '무엇을 바꾸면 좋을까요? (전체 설명)', images: '사진',
      snap: '화면 담기', exact: '정확한 사진', file: '파일', dropHint: '붙여넣기(⌘V · Ctrl+V) · 끌어놓기도 됩니다',
      contact: '연락받을 곳 (선택)', name: '이름', email: '이메일', next: '미리보기', back: '고치기', send: '보내기',
      trailHead: '함께 보내는 기록 (입력값 · 요청 내용은 담지 않음)', tErr: '최근 오류', tReq: '실패한 요청', tCrumb: '직전 동작', env: '환경',
      sending: '보내는 중…', previewTitle: '이렇게 보냅니다', previewNote: '가린 칸(비밀번호 · 카드 · 개인정보)은 사진과 글에서 빠졌습니다.',
      doneTitle: '받았습니다', doneId: '접수 번호', copy: '복사', copied: '복사됨', again: '새로 쓰기', statusLink: '처리 상태 보기 · 답글', closed: '지금은 의견을 받는 기간이 아닙니다.', shownPins: '문의 {id} 의 짚은 곳 {n}개 — 닫기',
      errEmpty: '글을 한 줄 이상 적어 주세요.', errRate: '너무 자주 보냈어요. 잠시 뒤에 다시 보내 주세요.',
      errLarge: '사진이 너무 큽니다. 몇 장을 빼고 다시 보내 주세요.', errNet: '보내지 못했어요. 연결을 확인하고 다시 눌러 주세요. 적은 글은 그대로 있습니다.',
      errForbidden: '이 사이트에서는 보낼 수 없게 설정돼 있어요. 담당자에게 알려 주세요.',
      snapFail: '이 화면은 그림으로 못 담았어요. 「정확한 사진」 을 눌러 주세요.', exactNo: '이 브라우저는 정확한 사진을 지원하지 않아요. 캡처해서 붙여넣어 주세요.',
      excluded: '이 부분은 고를 수 없게 설정돼 있어요.', masked: '(가림)', tooMany: '사진은 10장까지 넣을 수 있어요.',
      removeImg: '사진 빼기', pinLabel: '짚은 곳', page: '화면', viewport: '화면 크기', noText: '(글 없음)',
      errCaptcha: '사람 확인이 끝나지 않았어요. 확인 상자를 다시 눌러 주세요.',
      errNoEndpoint: '보낼 곳(data-endpoint)이 설정되지 않아 보낼 수 없어요. 사이트 담당자에게 알려 주세요.', exactWrong: '「이 탭」 을 골라 주세요. 다른 창 · 화면 전체는 가린 칸이 맞지 않아 받지 않습니다.'
    },
    en: {
      launcher: 'Feedback', title: 'Tell us about this page', close: 'Close', modeQ: 'Question', modeF: 'Change request',
      pick: 'Pick', picking: 'Click the spot · Esc to stop', pickHelp: 'Click the part of the page you mean. Keyboard: Tab to move, Enter to pick, Esc to stop.',
      repick: 'Pick again', pinNote: 'About this spot', pinRemove: 'Remove', noPins: 'Nothing picked yet. Press “Pick” and click the page.',
      ask: 'Ask in one line', message: 'What should change? (overall)', images: 'Pictures',
      snap: 'Capture page', exact: 'Exact picture', file: 'File', dropHint: 'You can also paste (⌘V / Ctrl+V) or drop images',
      contact: 'How to reach you (optional)', name: 'Name', email: 'Email', next: 'Preview', back: 'Edit', send: 'Send',
      trailHead: 'Also sent (no input values, no request contents)', tErr: 'Recent errors', tReq: 'Failed requests', tCrumb: 'Last actions', env: 'Environment',
      sending: 'Sending…', previewTitle: 'This is what we will send', previewNote: 'Masked fields (passwords, cards, personal data) are left out of pictures and text.',
      doneTitle: 'Received', doneId: 'Ticket', copy: 'Copy', copied: 'Copied', again: 'Write another', statusLink: 'See status · reply', closed: 'Feedback is not being collected right now.', shownPins: 'Pins of {id} ({n}) — close',
      errEmpty: 'Please write at least one line.', errRate: 'Too many in a short time. Please try again in a minute.',
      errLarge: 'Pictures are too large. Remove some and try again.', errNet: 'Could not send. Check the connection and press Send again — your text is kept.',
      errForbidden: 'Sending is not allowed from this site. Please tell the site owner.',
      snapFail: 'This page could not be drawn. Try “Exact picture”.', exactNo: 'This browser cannot take an exact picture. Take a screenshot and paste it.',
      excluded: 'This part is excluded from feedback.', masked: '(masked)', tooMany: 'Up to 10 pictures.',
      removeImg: 'Remove picture', pinLabel: 'Pins', page: 'Page', viewport: 'Viewport', noText: '(no text)',
      errCaptcha: 'The human check did not finish. Please tick the box again.',
      errNoEndpoint: 'Sending is not set up (data-endpoint is missing). Please tell the site owner.', exactWrong: 'Please choose “This tab”. Other windows or the whole screen are refused because masked fields would not line up.'
    }
  };
  var t = T[CFG.lang];

  // ------------------------------------------------------------------ privacy
  var PERSONAL_AC = /^(name|given-name|family-name|additional-name|honorific-prefix|honorific-suffix|nickname|email|username|new-password|current-password|one-time-code|organization|street-address|address-line\d|address-level\d|postal-code|country|country-name|cc-[a-z-]+|bday(-day|-month|-year)?|sex|tel(-[a-z-]+)?|transaction-amount|webauthn)$/;
  var SECRET_NAME = /pass|pwd|card|cvc|cvv|ccnum|cc-?num|iban|ssn|jumin|주민|resident|account.?n|secret|token|otp/i;
  var MASK_SEL = '[data-kj-mask],[data-kokjip-mask]';
  var EXCLUDE_SEL = '[data-kj-exclude],[data-kokjip-exclude]';

  function isSensitiveField(el) {
    if (!el || !el.tagName) return false;
    var tag = el.tagName.toLowerCase();
    if (tag !== 'input' && tag !== 'textarea' && tag !== 'select') return false;
    var type = (el.getAttribute('type') || '').toLowerCase();
    if (type === 'password' || type === 'email' || type === 'tel') return true;
    var ac = (el.getAttribute('autocomplete') || '').trim().toLowerCase().split(/\s+/).pop();
    if (ac && PERSONAL_AC.test(ac)) return true;
    return SECRET_NAME.test((el.name || '') + ' ' + (el.id || ''));
  }
  function isMasked(el) {
    return !!(el && el.closest && (el.closest(MASK_SEL) || isSensitiveField(el)));
  }
  function isExcluded(el) {
    return !!(el && el.closest && el.closest(EXCLUDE_SEL));
  }
  function maskedRects() {
    var out = [];
    var all = document.querySelectorAll(MASK_SEL + ',input,textarea,select,' + EXCLUDE_SEL);
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el === host) continue;
      if (el.matches(MASK_SEL) || el.matches(EXCLUDE_SEL) || isSensitiveField(el)) {
        var r = el.getBoundingClientRect();
        if (r.width && r.height && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth) out.push(r);
      }
    }
    return out;
  }

  // ------------------------------------------------------------------ location (several layers)
  function cssEsc(s) { return window.CSS && CSS.escape ? CSS.escape(s) : String(s).replace(/[^a-zA-Z0-9_-]/g, '\\$&'); }
  // Selector: a stable attribute or a hand-written id on the element itself; otherwise the nearest "anchor" above it
  // (an ancestor whose own stable selector is unique) plus the shortest path under it. Generated ids (:r3:, ember412,
  // mui-12, hashes) and classes (CSS modules, Tailwind, styled-components change per build) are never used.
  var STABLE_ATTRS = ['data-testid', 'data-test-id', 'data-test', 'data-cy', 'data-qa'];
  var AUTO_ID = /^(:r\w*:|«r\w*»|ember\d+|mui-\d+|radix-.*|headlessui-.*|react-aria\d*-.*|rc[-_].*|el-id-.*|[a-f0-9]{8,}|.*\d{3,}.*)$/i;
  function attrSel(name, v) { return '[' + name + '="' + String(v).replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"]'; }
  function ownSels(n) {
    var out = [], tag = n.tagName.toLowerCase(), v;
    for (var i = 0; i < STABLE_ATTRS.length; i++) if ((v = n.getAttribute(STABLE_ATTRS[i])) && v.length <= 80) out.push(attrSel(STABLE_ATTRS[i], v));
    if (n.id && !AUTO_ID.test(n.id)) out.push('#' + cssEsc(n.id));
    if (/^(input|select|textarea|button|form|fieldset|output|iframe)$/.test(tag) && (v = n.getAttribute('name')) && v.length <= 80) out.push(tag + attrSel('name', v));
    if ((v = n.getAttribute('aria-label')) && v.length <= 50) out.push(tag + attrSel('aria-label', v));
    return out;
  }
  function only(sel, el) { try { var a = document.querySelectorAll(sel); return a.length === 1 && a[0] === el; } catch (e) { return false; } }
  function stepOf(n) {
    var own = ownSels(n)[0], p = n.parentElement, tag = n.tagName.toLowerCase();
    if (!p) return own || tag;
    var same = 0, idx = 0, likeOwn = 0;
    for (var c = p.firstElementChild; c; c = c.nextElementSibling) {
      if (c.tagName === n.tagName) { same++; if (c === n) idx = same; }
      if (own) { try { if (c.matches(own)) likeOwn++; } catch (e) { likeOwn = 2; } }
    }
    if (own && likeOwn === 1) return own;
    return (own || tag) + (same > 1 ? ':nth-of-type(' + idx + ')' : '');
  }
  function uniqueSelector(el) {
    var own = ownSels(el);
    for (var i = 0; i < own.length; i++) if (only(own[i], el)) return own[i];
    var chain = [stepOf(el)];
    for (var n = el.parentElement; n && n.nodeType === 1 && n !== document.documentElement; n = n.parentElement) {
      var anchors = ownSels(n).filter(function (sel) { return only(sel, n); });
      if (anchors.length) {
        for (var k = 1; k <= chain.length; k++) {
          var sel = anchors[0] + ' ' + chain.slice(chain.length - k).join(' > ');
          if (only(sel, el)) return sel;
        }
      }
      chain.unshift(stepOf(n));
    }
    for (var j = Math.min(chain.length, 2); j <= chain.length; j++) {
      var tail = chain.slice(chain.length - j).join(' > ');
      if (only(tail, el)) return tail;
    }
    return chain.join(' > ');
  }
  // Fingerprint: what a person sees around the element. A selector misses moves (a row added above); the fingerprint
  // misses inputs with no text. Together they found every element again in the R5 test. Masked text is never in it.
  // Text a person may see, without masked or excluded parts inside (they become "(가림)" / disappear). Used for
  // every piece of page text that leaves the page: fingerprint, trail, labels.
  function visibleText(el, n) {
    if (!el) return '';
    if (isMasked(el) || isExcluded(el)) return '';
    var risky = el.querySelector && el.querySelector(MASK_SEL + ',' + EXCLUDE_SEL + ',input,textarea,select');
    return squeeze(risky ? safeClone(el).textContent : el.textContent, n || 40);
  }
  function plainText(el) { return visibleText(el, 40); }
  function fingerprint(el) {
    var up = el.parentElement;
    var row = up && up.closest('li,tr,[role=row],[role=listitem],[role=option]');
    var sec = up && up.closest('section,form,dialog,article,fieldset,[role=dialog],[role=region]');
    var head = sec && sec.querySelector('h1,h2,h3,h4,h5,h6,legend,[role=heading]');
    return { tag: el.tagName.toLowerCase(), text: plainText(el), row: row ? plainText(row) : '', sec: head ? visibleText(head, 40) : '' };
  }
  function sameFp(el, fp) { var f = fingerprint(el); return f.tag === fp.tag && f.text === fp.text && f.row === fp.row && f.sec === fp.sec; }
  // Find a pin's element again after the page re-rendered: selector + fingerprint, then fingerprint alone, then selector alone.
  function relocate(p) {
    if (p.el && p.el.isConnected) return p.el;
    if (p.lostAt && Date.now() - p.lostAt < 500) return null;
    var hit = null, a = [];
    try { a = document.querySelectorAll(p.selector); } catch (e) { a = []; }
    if (a.length === 1 && (!p.fp || sameFp(a[0], p.fp))) hit = a[0];
    if (!hit && p.fp && (p.fp.text || p.fp.row)) {
      var cands = document.getElementsByTagName(p.fp.tag), found = [];
      for (var i = 0; i < cands.length && found.length < 2; i++) if (!host.contains(cands[i]) && sameFp(cands[i], p.fp)) found.push(cands[i]);
      if (found.length === 1) hit = found[0];
    }
    if (!hit && a.length === 1) hit = a[0];
    if (hit) { p.el = hit; p.lostAt = 0; } else p.lostAt = Date.now();
    return hit;
  }
  function xpath(el) {
    var parts = [];
    for (var n = el; n && n.nodeType === 1; n = n.parentElement) {
      var i = 1;
      for (var s = n.previousElementSibling; s; s = s.previousElementSibling) if (s.tagName === n.tagName) i++;
      parts.unshift(n.tagName.toLowerCase() + '[' + i + ']');
    }
    return '/' + parts.join('/');
  }
  function humanPath(el) {
    var path = [];
    for (var n = el; n && n !== document.body && path.length < 5; n = n.parentElement) {
      if (n.id) { path.unshift('#' + n.id); break; }
      var cls = Array.prototype.filter.call(n.classList, function (c) { return !/^(active|show|hover|focus|is-|has-)/.test(c) && c.length < 30; }).slice(0, 2).join('.');
      path.unshift(n.tagName.toLowerCase() + (cls ? '.' + cls : ''));
    }
    return path.join(' > ');
  }
  var SRC_ATTRS = ['data-kb-src', 'data-loc', 'data-tsd-source', 'data-locatorjs', 'data-inspector-relative-path', 'data-source-loc', 'data-svelte-trace', 'data-astro-source-file'];
  function sourceOf(el) {
    for (var n = el; n && n.nodeType === 1; n = n.parentElement)
      for (var i = 0; i < SRC_ATTRS.length; i++) {
        var v = n.getAttribute(SRC_ATTRS[i]);
        if (v) return (SRC_ATTRS[i] === 'data-astro-source-file' && n.getAttribute('data-astro-source-loc') ? v + ':' + n.getAttribute('data-astro-source-loc') : v).slice(0, 300);
      }
    return '';
  }
  function labelOf(el) {
    var l = el.getAttribute('aria-label') || '';
    if (!l && el.id) { var lab = document.querySelector('label[for="' + cssEsc(el.id) + '"]'); if (lab) l = visibleText(lab, 120); }
    if (!l && el.closest('label')) l = visibleText(el.closest('label'), 120);
    return squeeze(l, 120);
  }
  function squeeze(s, n) { s = String(s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; }
  // a copy with masked text replaced and form values dropped — used for the text and DOM excerpt
  function safeClone(el) {
    var c = el.cloneNode(true);
    var pairsO = [el].concat(Array.prototype.slice.call(el.querySelectorAll('*')));
    var pairsC = [c].concat(Array.prototype.slice.call(c.querySelectorAll('*')));
    for (var i = pairsC.length - 1; i >= 0; i--) {
      var o = pairsO[i], k = pairsC[i];
      if (!o || !k) continue;
      var tag = k.tagName.toLowerCase();
      if (tag === 'script' || tag === 'style' || tag === 'template' || tag === 'noscript') { if (k !== c) k.remove(); continue; }
      if (o.matches(EXCLUDE_SEL)) { if (k !== c) k.remove(); else k.textContent = ''; continue; }
      if (o.matches(MASK_SEL) || isSensitiveField(o)) { k.textContent = t.masked; }
      k.removeAttribute('value');
      Array.prototype.slice.call(k.attributes).forEach(function (a) { if (/^on/i.test(a.name) || a.name === 'style') k.removeAttribute(a.name); });
    }
    return c;
  }
  function describe(el) {
    var r = el.getBoundingClientRect();
    var masked = isMasked(el);
    var clone = safeClone(el);
    var text = masked ? '' : squeeze(clone.textContent || el.getAttribute('placeholder') || el.getAttribute('alt') || el.getAttribute('title'), 200);
    var dom = masked ? '' : clone.outerHTML.replace(/\s+/g, ' ').slice(0, 1500);
    return {
      selector: uniqueSelector(el), fp: fingerprint(el), xpath: xpath(el), path: humanPath(el), tag: el.tagName.toLowerCase(),
      role: el.getAttribute('role') || '', label: masked ? '' : labelOf(el), text: text, masked: masked, src: sourceOf(el), dom: dom,
      rect: { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) },
      page: { x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY) }
    };
  }
  function browserName() {
    var ua = navigator.userAgent, m;
    if ((m = ua.match(/Edg\/([\d.]+)/))) return 'Edge ' + m[1].split('.')[0];
    if ((m = ua.match(/SamsungBrowser\/([\d.]+)/))) return 'Samsung Internet ' + m[1].split('.')[0];
    if ((m = ua.match(/Firefox\/([\d.]+)/))) return 'Firefox ' + m[1].split('.')[0];
    if ((m = ua.match(/Chrome\/([\d.]+)/))) return 'Chrome ' + m[1].split('.')[0];
    if ((m = ua.match(/Version\/([\d.]+).*Safari/))) return 'Safari ' + m[1].split('.')[0];
    return ua.slice(0, 60);
  }
  var SECRET_QS = /(token|code|key|secret|pass|pwd|auth|session|sig|signature|state|otp|jwt|access|refresh|nonce|ticket)/i;
  function pageUrl() {
    if (CFG.url === 'origin') return location.origin + '/';
    if (CFG.url === 'path') return location.origin + location.pathname;
    try {
      var u = new URL(location.href);
      u.pathname = maskPath(u.pathname, false, ':email');
      u.searchParams.forEach(function (v, k) { if (SECRET_QS.test(k)) u.searchParams.set(k, 'masked'); });
      if (SECRET_QS.test(u.hash) || /access_token|id_token|token=|code=/i.test(u.hash)) u.hash = '';
      return u.href;
    } catch (e) { return location.origin + location.pathname; }
  }
  function referrerOf() {
    try { var r = new URL(document.referrer); return r.origin + r.pathname; } catch (e) { return ''; }
  }
  function pageInfo() {
    var de = document.documentElement;
    return {
      url: pageUrl(), title: document.title, referrer: referrerOf(), lang: navigator.language, ua: navigator.userAgent,
      browser: browserName() + (/Mobi|Android/i.test(navigator.userAgent) ? ' (mobile)' : ''),
      viewport: { w: innerWidth, h: innerHeight }, doc: { w: de.scrollWidth, h: de.scrollHeight },
      dpr: window.devicePixelRatio || 1, scroll: { x: Math.round(scrollX), y: Math.round(scrollY) },
      theme: window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light',
      env: envInfo(), perf: perfInfo()
    };
  }
  function mq(q) { try { return !!(window.matchMedia && matchMedia(q).matches); } catch (e) { return false; } }
  function envInfo() {
    var tz = '';
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { tz = ''; }
    return { dark: mq('(prefers-color-scheme: dark)'), reducedMotion: mq('(prefers-reduced-motion: reduce)'), lang: navigator.language || '',
      tz: tz, online: navigator.onLine !== false, touch: (navigator.maxTouchPoints || 0) > 0 };
  }
  // only what this browser measures: Firefox has no CLS or long tasks, only Chrome has the heap
  function perfInfo() {
    var out = {}, k;
    for (k in vitals) out[k] = vitals[k];
    try {
      var nv = performance.getEntriesByType('navigation')[0];
      if (nv) { out.ttfb = Math.round(nv.responseStart); if (nv.loadEventEnd) out.load = Math.round(nv.loadEventEnd); }
    } catch (e) { /* old browser */ }
    if (performance.memory && performance.memory.usedJSHeapSize) out.heapMB = Math.round(performance.memory.usedJSHeapSize / 1048576);
    return out;
  }

  // ------------------------------------------------------------------ pictures
  var MAX_SIDE = 1920;
  function canvasToData(c) { return c.toDataURL('image/jpeg', 0.85); }
  function scaleCanvas(src, w, h) {
    var k = Math.min(1, MAX_SIDE / Math.max(w, h));
    var c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
    var g = c.getContext('2d');
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
    g.drawImage(src, 0, 0, c.width, c.height);
    return c;
  }
  function drawMarks(c, rects, pinRects) {
    var g = c.getContext('2d'), k = c.width / innerWidth;
    g.fillStyle = '#5f6368';
    rects.forEach(function (r) { g.fillRect(r.left * k, r.top * k, r.width * k, r.height * k); });
    pinRects.forEach(function (r, i) {
      g.strokeStyle = CFG.color; g.lineWidth = Math.max(2, 2 * k);
      g.strokeRect(r.left * k, r.top * k, r.width * k, r.height * k);
      var x = Math.max(12 * k, r.left * k), y = Math.max(12 * k, r.top * k);
      g.beginPath(); g.arc(x, y, 11 * k, 0, Math.PI * 2); g.fillStyle = CFG.color; g.fill();
      g.fillStyle = '#14161b'; g.font = 'bold ' + Math.round(12 * k) + 'px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(String(i + 1), x, y + 0.5);
      g.fillStyle = '#5f6368';
    });
  }
  function loadImg(url) {
    return new Promise(function (ok, bad) { var im = new Image(); im.onload = function () { ok(im); }; im.onerror = bad; im.src = url; });
  }
  // Limits for "Capture page": the whole capture, one picture, one font, all fonts, the page size, the drawing size.
  var SNAP = { ms: 3000, imgMs: 1500, fontMs: 2000, fontBytes: 3 * 1024 * 1024, maxImgs: 24, maxBg: 24,
    maxNodes: 150000, pruneOver: 3000, maxSvg: 8 * 1024 * 1024, imgBytes: 4 * 1024 * 1024, cssBytes: 2 * 1024 * 1024 };
  var GREY = '#c9ccd1';
  function within(p, ms) { return Promise.race([p, new Promise(function (_, bad) { setTimeout(function () { bad(new Error('timeout')); }, ms); })]); }
  function blobToData(b) { return new Promise(function (ok, bad) { var fr = new FileReader(); fr.onload = function () { ok(fr.result); }; fr.onerror = bad; fr.readAsDataURL(b); }); }
  // A download that stops: on time-out the request is aborted (not just ignored), and the body is read
  // piece by piece so a file bigger than maxBytes is cut off without being kept in memory.
  function fetchCapped(url, ms, maxBytes) {
    var ctl = typeof AbortController === 'function' ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctl) ctl.abort(); }, ms);
    var done = function (v) { clearTimeout(timer); return v; };
    var fail = function (e) { clearTimeout(timer); if (ctl) ctl.abort(); throw e; };
    var p = (rawFetch || window.fetch)(url, { mode: 'cors', credentials: 'omit', signal: ctl ? ctl.signal : undefined }).then(function (r) {
      if (!r.ok) throw new Error('http');
      var type = r.headers.get('content-type') || '';
      var len = +(r.headers.get('content-length') || 0);
      if (maxBytes && len > maxBytes) throw new Error('big');
      if (!r.body || !r.body.getReader) return r.blob().then(function (b) { if (maxBytes && b.size > maxBytes) throw new Error('big'); return b; });
      var reader = r.body.getReader(), parts = [], got = 0;
      function pump() {
        return reader.read().then(function (x) {
          if (x.done) return new Blob(parts, { type: type });
          got += x.value.byteLength;
          if (maxBytes && got > maxBytes) { try { reader.cancel(); } catch (e) { /* gone */ } throw new Error('big'); }
          parts.push(x.value);
          return pump();
        });
      }
      return pump();
    }).then(done, fail);
    return within(p, ms + 50);   // also covers a fetch that ignores the signal
  }
  function toDataUrl(url, ms, maxBytes) {
    return fetchCapped(url, ms || SNAP.imgMs, maxBytes || SNAP.imgBytes).then(blobToData);
  }
  function textOf(url, ms, maxBytes) { return fetchCapped(url, ms, maxBytes).then(function (b) { return b.text(); }); }
  // Web fonts: only the faces the page has actually loaded, as data URLs, up to SNAP.fontBytes in total.
  // Without them the picture is drawn in a fallback font and text wraps differently from the screen.
  var FACE_RE = /@font-face\s*\{[^}]*\}/gi;
  function faceDesc(text, name) { var m = new RegExp('(?:^|[;{\\s])' + name + '\\s*:\\s*([^;}]+)', 'i').exec(text); return m ? m[1].trim() : ''; }
  function faceKey(family, weight, style, range) {
    family = String(family || '').replace(/["']/g, '').trim().toLowerCase();
    weight = String(weight || '400').replace('normal', '400').replace('bold', '700');
    return family + '|' + weight + '|' + String(style || 'normal').toLowerCase() + '|' + String(range || 'U+0-10FFFF').replace(/\s+/g, '').toUpperCase();
  }
  function loadedFaces() {
    var keys = {}, families = {};
    try {
      document.fonts.forEach(function (f) {
        if (f.status !== 'loaded') return;
        keys[faceKey(f.family, f.weight, f.style, f.unicodeRange)] = 1;
        families[String(f.family).replace(/["']/g, '').trim().toLowerCase()] = 1;
      });
    } catch (e) { /* no FontFaceSet */ }
    return { keys: keys, families: families };
  }
  function embedFonts(faces, info) {
    var used = loadedFaces(), byFam = {}, pick = [];
    faces.forEach(function (f) {
      var fam = faceDesc(f.text, 'font-family').replace(/["']/g, '').trim().toLowerCase();
      if (!used.families[fam]) return;
      f.exact = !!used.keys[faceKey(fam, faceDesc(f.text, 'font-weight'), faceDesc(f.text, 'font-style'), faceDesc(f.text, 'unicode-range'))];
      (byFam[fam] = byFam[fam] || []).push(f);
    });
    Object.keys(byFam).forEach(function (fam) {
      var exact = byFam[fam].filter(function (f) { return f.exact; });
      pick = pick.concat(exact.length ? exact : byFam[fam]);   // names did not line up: take every face of the family
    });
    return Promise.all(pick.map(function (f) {
      var urls = [], m, re = /url\(\s*(['"]?)([^'")]+)\1\s*\)/g;
      while ((m = re.exec(faceDesc(f.text, 'src')))) urls.push(m[2]);
      var u = urls.filter(function (x) { return /woff2/i.test(x); })[0] || urls[0];
      if (!u || /^data:/.test(u)) return Promise.resolve(u ? f.text : '');
      var abs;
      try { abs = new URL(u, f.base).href; } catch (e) { return Promise.resolve(''); }
      return toDataUrl(abs, SNAP.fontMs, SNAP.fontBytes).then(function (d) { return f.text.replace(/src\s*:[^;}]+/i, 'src:url("' + d + '")'); }, function () { info.fontsMissed++; return ''; });
    })).then(function (texts) {
      var out = [], total = 0;
      texts.forEach(function (tx) {
        if (!tx) return;
        if (total + tx.length > SNAP.fontBytes * 1.4) { info.fontsMissed++; return; }   // base64 is 4/3 of the bytes
        total += tx.length; out.push(tx); info.fonts++;
      });
      info.fontKB = Math.round(total / 1024);
      return out.join('\n');
    });
  }
  // Style sheets: same-origin rules are read directly; cross-origin <link> sheets (e.g. a font CDN) are fetched as text.
  function sheetsText() {
    var css = [], faces = [], jobs = [];
    Array.prototype.forEach.call(document.styleSheets, function (s) {
      if (s.ownerNode && host.contains(s.ownerNode)) return;
      var base = s.href || location.href, text;
      try { text = Array.prototype.map.call(s.cssRules, function (r) { return r.cssText; }).join('\n'); } catch (e) { text = null; }
      if (text != null) { css.push(text); (text.match(FACE_RE) || []).forEach(function (f) { faces.push({ text: f, base: base }); }); return; }
      if (!s.href) return;
      var slot = css.length; css.push('');
      jobs.push(textOf(s.href, SNAP.imgMs, SNAP.cssBytes).then(function (tx) {
        css[slot] = tx;
        (tx.match(FACE_RE) || []).forEach(function (f) { faces.push({ text: f, base: s.href }); });
      }, function () { /* sheet stays out */ }));
    });
    return Promise.all(jobs).then(function () { return { css: css, faces: faces }; });
  }
  function greyBox(c, r) {
    var d = document.createElement('div');
    if (c.getAttribute('class')) d.setAttribute('class', c.getAttribute('class'));
    d.setAttribute('style', (c.getAttribute('style') || '') + ';display:inline-block;vertical-align:middle;width:' + r.width + 'px !important;height:' + r.height +
      'px !important;background:' + GREY + ' !important;border:0 !important;box-sizing:border-box;');
    c.replaceWith(d);
  }
  function frameOf(o, r, c) {   // a <canvas> or the current <video> frame → <img>; tainted or empty → grey box
    try {
      var src = o;
      if (o.tagName.toLowerCase() === 'video') {
        if (o.readyState < 2 || !o.videoWidth) throw new Error('no frame');
        src = document.createElement('canvas'); src.width = o.videoWidth; src.height = o.videoHeight;
        src.getContext('2d').drawImage(o, 0, 0, src.width, src.height);
      }
      var im = document.createElement('img');
      im.src = src.toDataURL();
      if (c.getAttribute('class')) im.setAttribute('class', c.getAttribute('class'));
      im.setAttribute('style', (c.getAttribute('style') || '') + ';width:' + r.width + 'px;height:' + r.height + 'px;object-fit:fill');
      c.replaceWith(im);
      return true;
    } catch (e) { greyBox(c, r); return false; }
  }
  // Almost one colour everywhere = the browser drew nothing (fonts not ready in Safari, a blocked page). Offer "Exact picture".
  function isBlank(canvas) {
    var c = document.createElement('canvas'); c.width = c.height = 16;
    var g = c.getContext('2d'); g.drawImage(canvas, 0, 0, 16, 16);
    var d = g.getImageData(0, 0, 16, 16).data, lo = [255, 255, 255], hi = [0, 0, 0];
    for (var i = 0; i < d.length; i += 4) for (var ch = 0; ch < 3; ch++) { lo[ch] = Math.min(lo[ch], d[i + ch]); hi[ch] = Math.max(hi[ch], d[i + ch]); }
    return hi[0] - lo[0] < 8 && hi[1] - lo[1] < 8 && hi[2] - lo[2] < 8;
  }
  // SVG foreignObject: no permission prompt, masked fields are blanked in the copy before drawing
  function snapPage(pinRects) {
    var t0 = msNow();
    var info = { ms: 0, nodes: 0, pruned: 0, imgs: 0, blocked: 0, bg: 0, video: 0, canvas: 0, fonts: 0, fontKB: 0, fontsMissed: 0, svgKB: 0, blank: false };
    S.snapInfo = info;
    return within(snapDraw(pinRects, info), SNAP.ms).then(function (d) { info.ms = msNow() - t0; return d; },
      function (e) { info.ms = msNow() - t0; info.fail = String(e && e.message || e); throw e; });
  }
  function snapDraw(pinRects, info) {
    var w = innerWidth, h = innerHeight, sx = scrollX, sy = scrollY, de = document.documentElement;
    var origAll = de.querySelectorAll('*'), n = origAll.length;
    info.nodes = n;
    if (n > SNAP.maxNodes) return Promise.reject(new Error('too-big'));
    // far above / below the screen (more than one screen away) becomes an empty box of the same size — big pages
    // otherwise cost a style read per element and a drawing of megabytes
    var skip = new Uint8Array(n), prune = new Uint8Array(n);
    if (n > SNAP.pruneOver) {
      for (var i = 0; i < n;) {
        var o0 = origAll[i], r0 = o0.getBoundingClientRect();
        if (r0.height > 0 && (r0.bottom < -h || r0.top > 2 * h) && o0 !== document.body && o0 !== host) {
          prune[i] = 1; info.pruned++;
          var dn = o0.getElementsByTagName('*').length;
          for (var j = i + 1; j <= i + dn && j < n; j++) skip[j] = 1;
          i += dn + 1;
        } else i++;
      }
    }
    var clone = de.cloneNode(true);
    var cloneAll = clone.querySelectorAll('*');
    var jobs = [], bgJobs = 0;
    for (var k = cloneAll.length - 1; k >= 0; k--) {
      var o = origAll[k], c = cloneAll[k];
      if (!o || !c || skip[k]) continue;
      var tag = c.tagName.toLowerCase();
      if (o === host) { c.remove(); continue; }
      if (tag === 'script' || tag === 'noscript' || (tag === 'link' && /stylesheet|preload|icon/i.test(c.rel)) || tag === 'style') { c.remove(); continue; }
      var r = o.getBoundingClientRect();
      if (prune[k]) {
        c.textContent = '';
        c.setAttribute('style', (c.getAttribute('style') || '') + ';height:' + r.height + 'px !important;min-height:0 !important;max-height:none !important;overflow:hidden !important;background-image:none !important');
        continue;
      }
      if (o.matches(EXCLUDE_SEL)) { c.setAttribute('style', (c.getAttribute('style') || '') + ';visibility:hidden !important'); continue; }
      if (o.matches(MASK_SEL) || isSensitiveField(o)) {
        c.textContent = '';
        c.removeAttribute('value');
        c.setAttribute('style', (c.getAttribute('style') || '') + ';background:#5f6368 !important;color:transparent !important;width:' + r.width + 'px;height:' + r.height + 'px;box-sizing:border-box;' + (getComputedStyle(o).display === 'inline' ? 'display:inline-block;vertical-align:middle;' : ''));
        continue;
      }
      var near = r.bottom > 0 && r.top < h && r.right > 0 && r.left < w;
      if (tag === 'input') {
        var type = (o.type || '').toLowerCase();
        if (type === 'checkbox' || type === 'radio') { if (o.checked) c.setAttribute('checked', ''); else c.removeAttribute('checked'); }
        else c.setAttribute('value', o.value);
      } else if (tag === 'textarea') c.textContent = o.value;
      else if (tag === 'select') { var opt = c.querySelectorAll('option')[o.selectedIndex]; if (opt) opt.setAttribute('selected', ''); }
      else if (tag === 'canvas' || tag === 'video') {
        if (near) { if (frameOf(o, r, c)) info[tag]++; else info.blocked++; }
        continue;
      } else if (tag === 'img' && o.currentSrc && !/^data:/.test(o.currentSrc)) {
        if (near && info.imgs < SNAP.maxImgs) {
          info.imgs++;
          (function (c, src, r) {
            jobs.push(toDataUrl(src).then(function (d) { c.setAttribute('src', d); c.removeAttribute('srcset'); },
              function () { info.blocked++; greyBox(c, r); }));   // cross-origin without CORS: keep the space, grey
          })(c, o.currentSrc, r);
        } else { c.removeAttribute('src'); c.removeAttribute('srcset'); }
      }
      var cs = getComputedStyle(o);
      if (near && cs.backgroundImage && cs.backgroundImage.indexOf('url(') >= 0 && bgJobs < SNAP.maxBg) {
        var bgUrls = [], bm, bre = /url\(\s*(['"]?)([^'")]+)\1\s*\)/g;
        while ((bm = bre.exec(cs.backgroundImage))) if (!/^data:/.test(bm[2])) bgUrls.push(bm[2]);
        if (bgUrls.length) {
          bgJobs++;
          (function (c, value, urls) {
            jobs.push(Promise.all(urls.map(function (u) { return toDataUrl(u).then(null, function () { return ''; }); })).then(function (ds) {
              var v = value;
              urls.forEach(function (u, i) { v = v.split(u).join(ds[i] || ''); });
              if (ds.some(Boolean)) { info.bg++; c.style.setProperty('background-image', v.replace(/url\(\s*(['"]?)\1\s*\)/g, 'none'), 'important'); }
              else info.blocked++;
            }));
          })(c, cs.backgroundImage, bgUrls);
        }
      }
      var pos = cs.position;
      if (pos === 'sticky') {
        // a sticky element keeps its place in the flow; drawn where it would sit without scrolling
        c.setAttribute('style', (c.getAttribute('style') || '') + ';position:relative !important;top:auto !important;bottom:auto !important;');
      } else if (pos === 'fixed') {
        c.setAttribute('style', (c.getAttribute('style') || '') + ';position:absolute !important;left:' + (r.left + sx) + 'px !important;top:' + (r.top + sy) + 'px !important;right:auto !important;bottom:auto !important;width:' + r.width + 'px !important;height:' + r.height + 'px !important;margin:0 !important;transform:none !important;');
      }
    }
    var sheets = sheetsText();
    return Promise.all([sheets.then(function (sh) { return embedFonts(sh.faces, info).then(function (fonts) { return { css: sh.css, fonts: fonts }; }); }), Promise.all(jobs)]).then(function (got) {
      var head = clone.querySelector('head') || clone.insertBefore(document.createElement('head'), clone.firstChild);
      var st = document.createElement('style');
      st.textContent = got[0].fonts + '\n' + got[0].css.join('\n');
      head.appendChild(st);
      var docW = Math.max(de.scrollWidth, w), docH = Math.max(de.scrollHeight, h);
      var html = new XMLSerializer().serializeToString(clone);
      var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '">' +
        '<foreignObject x="' + (-sx) + '" y="' + (-sy) + '" width="' + docW + '" height="' + docH + '">' + html + '</foreignObject></svg>';
      info.svgKB = Math.round(svg.length / 1024);
      if (svg.length > SNAP.maxSvg) throw new Error('too-big');
      return loadImg('data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg));
    }).then(function (im) {
      var c = scaleCanvas(im, w, h);
      if (isBlank(c)) { info.blank = true; throw new Error('blank'); }
      drawMarks(c, [], pinRects);
      return canvasToData(c);   // throws if the browser tainted the canvas
    });
  }
  // getDisplayMedia: real pixels, permission prompt; masked areas are painted over on the canvas
  function snapExact(pinRects) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) return Promise.reject(new Error('unsupported'));
    var stream;
    return navigator.mediaDevices.getDisplayMedia({ video: { displaySurface: 'browser' }, audio: false, preferCurrentTab: true, selfBrowserSurface: 'include' })
      .then(function (s) {
        stream = s;
        var st = s.getVideoTracks()[0] && s.getVideoTracks()[0].getSettings ? s.getVideoTracks()[0].getSettings() : {};
        if (st.displaySurface && st.displaySurface !== 'browser') throw new Error('surface');
        ui.root.hidden = true;
        var v = document.createElement('video');
        v.srcObject = s; v.muted = true;
        return v.play().then(function () { return new Promise(function (ok) { setTimeout(function () { ok(v); }, 350); }); });
      }).then(function (v) {
        // masks are placed by page coordinates — only accept a picture of this tab's viewport
        if (Math.abs(v.videoWidth / v.videoHeight - innerWidth / innerHeight) > 0.06) throw new Error('surface');
        var rects = maskedRects();
        var c = scaleCanvas(v, v.videoWidth, v.videoHeight);
        drawMarks(c, rects, pinRects);
        return canvasToData(c);
      }).finally(function () {
        if (stream) stream.getTracks().forEach(function (tr) { tr.stop(); });
        ui.root.hidden = false;
      });
  }
  function fileToData(file) {
    return new Promise(function (ok, bad) {
      if (!/^image\//.test(file.type)) return bad(new Error('type'));
      var url = URL.createObjectURL(file);
      loadImg(url).then(function (im) {
        URL.revokeObjectURL(url);
        ok(canvasToData(scaleCanvas(im, im.naturalWidth, im.naturalHeight)));
      }, function (e) { URL.revokeObjectURL(url); bad(e); });
    });
  }

  // ------------------------------------------------------------------ state
  var S = { open: false, mode: CFG.mode, picking: false, pins: [], images: [], view: 'edit', busy: false, hover: null, shown: [], shownId: '', statusUrl: '' };
  try { var saved = JSON.parse(localStorage.getItem('kokjip:contact') || '{}'); S.name = saved.name || ''; S.email = saved.email || ''; } catch (e) { S.name = S.email = ''; }

  // ------------------------------------------------------------------ DOM
  var host = document.createElement('kokjip-root');
  host.setAttribute('data-kj-exclude', '');
  host.style.cssText = 'all:initial;position:fixed;inset:0;pointer-events:none;z-index:2147483646;';
  var shadow = host.attachShadow({ mode: 'open' });
  var ICON = {
    pin: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"/></svg>',
    x: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.4 5 5 6.4 10.6 12 5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6L19 6.4 17.6 5 12 10.6z"/></svg>',
    cam: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3 7.2 5H4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3.2L15 3zm3 14a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9z"/></svg>'
  };
  var CSS_TEXT = [
    ':host{all:initial}',
    '*{box-sizing:border-box;font-family:"IBM Plex Sans KR",-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Segoe UI",sans-serif}',
    '.kj{--bg:#ffffff;--fg:#1d1f24;--mut:#5b606b;--line:#d9dbe0;--soft:#f3f4f6;--acc:' + CFG.color + ';--acc-fg:#14161b;--err:#b3261e;color:var(--fg);font-size:14px;line-height:1.5}',
    '@media (prefers-color-scheme:dark){.kj{--bg:#1b1e25;--fg:#e6e3dc;--mut:#8b8f9a;--line:#2b2f3a;--soft:#14161b;--err:#ff8a80}}',
    'button,input,textarea{font:inherit;color:inherit}',
    ':focus-visible{outline:3px solid var(--acc);outline-offset:2px}',
    '.launch{position:fixed;bottom:16px;' + CFG.position + ':16px;pointer-events:auto;display:flex;align-items:center;gap:6px;padding:10px 14px;border:0;border-radius:999px;background:var(--acc);color:var(--acc-fg);font-weight:600;box-shadow:0 4px 16px rgba(0,0,0,.25);cursor:pointer}',
    '.launch svg{width:18px;height:18px;fill:currentColor}',
    '.panel{position:fixed;bottom:72px;' + CFG.position + ':16px;width:min(380px,calc(100vw - 16px));max-height:min(78vh,680px);overflow:auto;pointer-events:auto;background:var(--bg);border:1px solid var(--line);border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.28);padding:14px}',
    '@media (max-width:480px){.panel{' + CFG.position + ':8px;bottom:64px}.launch{bottom:10px;' + CFG.position + ':10px}}',
    '.hd{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px}',
    'h2{font-size:15px;margin:0;font-weight:600}',
    '.icon{border:0;background:transparent;padding:6px;border-radius:8px;cursor:pointer;display:inline-flex}',
    '.icon svg{width:18px;height:18px;fill:var(--mut)}',
    '.seg{display:flex;border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-bottom:10px}',
    '.seg button{flex:1;border:0;background:transparent;padding:7px 8px;cursor:pointer;color:var(--mut)}',
    '.seg button[aria-checked="true"]{background:var(--acc);color:var(--acc-fg);font-weight:600}',
    '.row{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:8px 0}',
    '.btn{border:1px solid var(--line);background:var(--soft);border-radius:9px;padding:7px 11px;cursor:pointer;display:inline-flex;align-items:center;gap:5px;min-height:36px}',
    '.btn svg{width:16px;height:16px;fill:currentColor}',
    '.btn.pri{background:var(--acc);border-color:var(--acc);color:var(--acc-fg);font-weight:600}',
    '.btn[aria-pressed="true"]{outline:2px solid var(--acc)}',
    '.btn:disabled{opacity:.55;cursor:default}',
    '.pins{list-style:none;margin:6px 0;padding:0;display:grid;gap:8px}',
    '.pin{border:1px solid var(--line);border-radius:10px;padding:8px}',
    '.pin .top{display:flex;gap:8px;align-items:center;justify-content:space-between}',
    '.num{flex:none;width:22px;height:22px;border-radius:50%;background:var(--acc);color:var(--acc-fg);font-weight:700;font-size:12px;display:inline-flex;align-items:center;justify-content:center}',
    '.where{font-size:12px;color:var(--mut);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0}',
    'textarea,input[type=text],input[type=email]{width:100%;border:1px solid var(--line);background:var(--bg);border-radius:9px;padding:8px 10px;resize:vertical}',
    'textarea{min-height:64px}',
    'label{display:block;font-size:12px;color:var(--mut);margin:8px 0 3px}',
    '.hint{font-size:12px;color:var(--mut);margin:4px 0}',
    '.shots{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}',
    '.shot{position:relative;border:1px solid var(--line);border-radius:8px;padding:0;background:none;cursor:pointer;width:72px;height:54px;overflow:hidden}',
    '.shot img{width:100%;height:100%;object-fit:cover;display:block}',
    '.drop{border:1px dashed var(--line);border-radius:10px;padding:8px}',
    '.drop.over{border-color:var(--acc);background:var(--soft)}',
    'details{margin-top:8px}summary{cursor:pointer;color:var(--mut);font-size:13px}',
    '.err{color:var(--err);font-size:13px;margin:6px 0 0;min-height:0}',
    '.foot{display:flex;justify-content:flex-end;gap:8px;margin-top:12px}',
    '.pv{font-size:12px;white-space:pre-wrap;word-break:break-word;background:var(--soft);border:1px solid var(--line);border-radius:9px;padding:8px;max-height:220px;overflow:auto;margin:6px 0}',
    '.pvimgs img{max-width:100%;border:1px solid var(--line);border-radius:8px;margin-top:6px;display:block}',
    '.done{text-align:center;padding:12px 4px}.done .id{font-size:20px;font-weight:700;letter-spacing:.04em;margin:8px 0;user-select:all}',
    '.hl{position:fixed;pointer-events:none;border:2px solid var(--acc);background:color-mix(in srgb,var(--acc) 14%,transparent);border-radius:4px;transition:all .06s}',
    '.hl.no{border-color:var(--err);background:transparent}',
    '.mark{position:fixed;pointer-events:none;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:var(--acc);color:var(--acc-fg);font:700 12px/22px sans-serif;text-align:center;box-shadow:0 1px 4px rgba(0,0,0,.4)}',
    '.tip{position:fixed;top:10px;left:50%;transform:translateX(-50%);pointer-events:auto;border:0;cursor:pointer;background:#14161b;color:#e6e3dc;padding:8px 14px;border-radius:999px;font-size:13px;max-width:calc(100vw - 20px);box-shadow:0 2px 10px rgba(0,0,0,.35)}',
    '.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}',
    '.mark.shown{background:#14161b;color:#e6e3dc;border:2px solid var(--acc);box-sizing:border-box;line-height:18px}',
    '.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}'
  ].join('\n');
  shadow.innerHTML = '<style>' + CSS_TEXT + '</style><div class="kj" part="root"></div>';
  var ui = { root: shadow.querySelector('.kj') };

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function $(sel) { return ui.root.querySelector(sel); }

  function render() {
    var focusKey = shadow.activeElement && shadow.activeElement.getAttribute('data-k');
    // while picking, the panel and launcher step aside so they never cover the page (matters on phones)
    var html = S.picking ? '<button type="button" class="tip" data-k="pick">' + esc(t.picking) + '</button>' :
      '<button type="button" class="launch" data-k="launch" aria-expanded="' + S.open + '" aria-controls="kj-panel">' + ICON.pin + '<span>' + esc(t.launcher) + '</span></button>';
    html = '<div class="layer" aria-hidden="true"><div class="hl" hidden></div>' +
      S.pins.map(function (p, i) { return '<div class="mark" data-mark="' + i + '">' + (i + 1) + '</div>'; }).join('') +
      S.shown.map(function (p, i) { return '<div class="mark shown" data-shown="' + i + '">' + esc(p.n) + '</div>'; }).join('') + '</div>' + html;
    if (S.shown.length && !S.picking) html += '<button type="button" class="tip" data-k="hidepins">' + esc(t.shownPins.replace('{id}', S.shownId).replace('{n}', S.shown.length)) + '</button>';
    if (S.open && !S.picking) html += '<div class="panel" id="kj-panel" role="dialog" aria-modal="false" aria-labelledby="kj-title">' + panelHtml() + '</div>';
    html += '<div class="sr" aria-live="polite" data-live></div>';
    ui.root.innerHTML = html;
    placeMarks();
    if (focusKey) { var f = ui.root.querySelector('[data-k="' + focusKey + '"]'); if (f) f.focus(); }
    if (CFG.turnstile && S.open && S.view === 'edit' && !S.turnstileToken) setTimeout(mountTurnstile, 0);
  }
  function panelHtml() {
    var head = '<div class="hd"><h2 id="kj-title">' + esc(t.title) + '</h2><button type="button" class="icon" data-k="close" aria-label="' + esc(t.close) + '">' + ICON.x + '</button></div>';
    if (S.view === 'done') {
      return head + '<div class="done"><div>' + esc(t.doneTitle) + '</div><div class="hint">' + esc(t.doneId) + '</div><div class="id" data-ticket>' + esc(S.ticket) + '</div>' +
        (S.statusUrl ? '<p class="hint"><a data-status href="' + esc(S.statusUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(t.statusLink) + '</a></p>' : '') +
        '<div class="row" style="justify-content:center"><button type="button" class="btn" data-k="copy">' + esc(t.copy) + '</button><button type="button" class="btn pri" data-k="again">' + esc(t.again) + '</button></div></div>';
    }
    if (S.view === 'preview') {
      return head + '<p class="hint">' + esc(t.previewTitle) + '</p><div class="pv" data-preview>' + esc(previewText()) + '</div>' +
        '<p class="hint">' + esc(t.previewNote) + '</p><div class="pvimgs">' + S.images.map(function (src, i) { return '<img alt="' + esc(t.images + ' ' + (i + 1)) + '" src="' + src + '">'; }).join('') + '</div>' +
        '<p class="err" role="alert" data-err>' + esc(S.err || '') + '</p>' +
        '<div class="foot"><button type="button" class="btn" data-k="back">' + esc(t.back) + '</button><button type="button" class="btn pri" data-k="send"' + (S.busy ? ' disabled' : '') + '>' + esc(S.busy ? t.sending : t.send) + '</button></div>';
    }
    var q = S.mode === 'question';
    var h = head + '<div class="seg" role="radiogroup" aria-label="mode">' +
      '<button type="button" role="radio" data-k="mode-question" aria-checked="' + q + '">' + esc(t.modeQ) + '</button>' +
      '<button type="button" role="radio" data-k="mode-fix" aria-checked="' + !q + '">' + esc(t.modeF) + '</button></div>';
    h += '<div class="row"><button type="button" class="btn" data-k="pick" aria-pressed="' + S.picking + '" aria-describedby="kj-pickhelp">' + ICON.pin + esc(q && S.pins.length ? t.repick : t.pick) + '</button></div>';
    h += '<p class="hint" id="kj-pickhelp">' + esc(S.pins.length ? '' : t.noPins) + '</p>';
    if (q) {
      if (S.pins.length) h += '<p class="hint"><span class="num">1</span> ' + esc(pinWhere(S.pins[0])) + '</p>';
      h += '<label for="kj-msg">' + esc(t.ask) + '</label><input type="text" id="kj-msg" data-k="msg" maxlength="500" value="' + esc(S.msg || '') + '">';
    } else {
      h += '<ol class="pins">' + S.pins.map(function (p, i) {
        return '<li class="pin"><div class="top"><span class="num">' + (i + 1) + '</span><span class="where" title="' + esc(p.selector) + '">' + esc(pinWhere(p)) + '</span>' +
          '<button type="button" class="icon" data-k="rm-' + i + '" aria-label="' + esc(t.pinRemove + ' ' + (i + 1)) + '">' + ICON.x + '</button></div>' +
          '<label for="kj-note-' + i + '" class="sr">' + esc(t.pinNote + ' ' + (i + 1)) + '</label><textarea id="kj-note-' + i + '" data-k="note-' + i + '" rows="2" placeholder="' + esc(t.pinNote) + '" maxlength="2000">' + esc(p.note || '') + '</textarea></li>';
      }).join('') + '</ol>';
      h += '<label for="kj-msg">' + esc(t.message) + '</label><textarea id="kj-msg" data-k="msg" maxlength="5000">' + esc(S.msg || '') + '</textarea>';
      h += '<label>' + esc(t.images) + '</label><div class="drop" data-drop><div class="row" style="margin:0">' +
        '<button type="button" class="btn" data-k="snap">' + ICON.cam + esc(t.snap) + '</button>' +
        '<button type="button" class="btn" data-k="exact">' + esc(t.exact) + '</button>' +
        '<button type="button" class="btn" data-k="file">' + esc(t.file) + '</button><input type="file" accept="image/*" multiple hidden data-file></div>' +
        '<p class="hint">' + esc(t.dropHint) + '</p><div class="shots">' + S.images.map(function (src, i) {
          return '<button type="button" class="shot" data-k="img-' + i + '" aria-label="' + esc(t.removeImg + ' ' + (i + 1)) + '"><img alt="" src="' + src + '"></button>';
        }).join('') + '</div></div>';
    }
    h += '<details' + (S.name || S.email ? ' open' : '') + '><summary>' + esc(t.contact) + '</summary>' +
      '<label for="kj-name">' + esc(t.name) + '</label><input type="text" id="kj-name" data-k="name" autocomplete="name" maxlength="80" value="' + esc(S.name) + '">' +
      '<label for="kj-email">' + esc(t.email) + '</label><input type="email" id="kj-email" data-k="email" autocomplete="email" maxlength="254" value="' + esc(S.email) + '"></details>';
    h += '<div class="hp" aria-hidden="true"><label>Website<input type="text" tabindex="-1" autocomplete="off" data-hp name="website"></label></div>';
    if (CFG.turnstile) h += '<div data-turnstile style="margin-top:8px"></div>';
    h += '<p class="err" role="alert" data-err>' + esc(S.err || '') + '</p>';
    h += '<div class="foot"><button type="button" class="btn pri" data-k="next">' + esc(t.next) + '</button></div>';
    return h;
  }
  function pinWhere(p) { return (p.masked ? t.masked + ' ' : p.text ? '“' + squeeze(p.text, 40) + '” ' : '') + p.path; }
  function previewText() {
    var p = pageInfo(), lines = [];
    lines.push((S.mode === 'question' ? t.modeQ : t.modeF));
    if (S.msg) lines.push('', S.msg);
    if (S.pins.length) {
      lines.push('', t.pinLabel + ' (' + S.pins.length + ')');
      S.pins.forEach(function (pin, i) {
        lines.push((i + 1) + '. ' + (pin.note || t.noText));
        lines.push('   ' + pin.selector);
        lines.push('   x' + pin.rect.x + ' y' + pin.rect.y + ' ' + pin.rect.w + '×' + pin.rect.h + (pin.masked ? ' ' + t.masked : pin.text ? ' “' + squeeze(pin.text, 60) + '”' : ''));
      });
    }
    lines.push('', t.page + ': ' + p.url, t.viewport + ': ' + p.viewport.w + '×' + p.viewport.h + ' · ' + p.browser);
    var e = p.env;
    lines.push(t.env + ': ' + [e.dark ? 'dark' : 'light', e.lang, e.tz].filter(Boolean).join(' · '));
    if (S.name || S.email) lines.push(t.contact.replace(/\s*\(.*\)/, '') + ': ' + [S.name, S.email].filter(Boolean).join(' '));
    var tr = trailOut(), more = function (a) { return a.length > 10 ? ['  … +' + (a.length - 10)] : []; };
    if (tr.errors.length || tr.requests.length || tr.crumbs.length) {
      lines.push('', t.trailHead);
      if (tr.errors.length) lines.push(t.tErr + ' (' + tr.errors.length + ')'), lines.push.apply(lines, tr.errors.slice(-10).map(function (x) { return '  ' + x.k + ': ' + x.m; }).concat(more(tr.errors)));
      if (tr.requests.length) lines.push(t.tReq + ' (' + tr.requests.length + ')'), lines.push.apply(lines, tr.requests.slice(-10).map(function (x) { return '  ' + x.method + ' ' + x.url + ' → ' + x.status; }).concat(more(tr.requests)));
      if (tr.crumbs.length) lines.push(t.tCrumb + ' (' + tr.crumbs.length + ')'), lines.push.apply(lines, tr.crumbs.slice(-10).map(function (x) { return '  ' + x.k + ' ' + (x.el || x.url || ''); }).concat(more(tr.crumbs)));
    }
    return lines.join('\n');
  }
  function say(msg) { var l = ui.root.querySelector('[data-live]'); if (l) { l.textContent = ''; setTimeout(function () { l.textContent = msg; }, 30); } }
  function setErr(msg) { S.err = msg; var e = $('[data-err]'); if (e) e.textContent = msg || ''; if (msg) say(msg); }

  function placeMarks() {
    S.shown.forEach(function (p, i) {
      var m = ui.root.querySelector('[data-shown="' + i + '"]');
      if (!m) return;
      var el = p.selector || p.fp ? relocate(p) : null, r = el ? el.getBoundingClientRect() : null;
      // not found on this page any more: the saved page position (document coordinates)
      var x = r ? r.left : (p.page ? p.page.x : 0) - scrollX, y = r ? r.top : (p.page ? p.page.y : 0) - scrollY;
      m.style.left = Math.max(11, Math.min(innerWidth - 11, x)) + 'px';
      m.style.top = Math.max(11, Math.min(innerHeight - 11, y)) + 'px';
      m.setAttribute('data-found', el ? '1' : '0');
    });
    S.pins.forEach(function (p, i) {
      var m = ui.root.querySelector('[data-mark="' + i + '"]');
      if (!m) return;
      var el = relocate(p), r = el ? el.getBoundingClientRect() : null;
      var x = r ? r.left : p.rect.x - (scrollX - p.scroll.x), y = r ? r.top : p.rect.y - (scrollY - p.scroll.y);
      m.style.left = Math.max(11, Math.min(innerWidth - 11, x)) + 'px';
      m.style.top = Math.max(11, Math.min(innerHeight - 11, y)) + 'px';
    });
  }
  var rafPending = false;
  function onViewChange() { if (rafPending) return; rafPending = true; requestAnimationFrame(function () { rafPending = false; placeMarks(); if (S.hover) highlight(S.hover); }); }
  addEventListener('scroll', onViewChange, true);
  addEventListener('resize', onViewChange);

  // ------------------------------------------------------------------ picking
  function pickable(el) { return el && el.nodeType === 1 && el !== host && el !== document.documentElement && el !== document.body; }
  function highlight(el) {
    var hl = $('.hl');
    if (!hl) return;
    if (!el) { hl.hidden = true; return; }
    var r = el.getBoundingClientRect();
    hl.hidden = false;
    hl.classList.toggle('no', isExcluded(el));
    hl.style.left = r.left + 'px'; hl.style.top = r.top + 'px'; hl.style.width = r.width + 'px'; hl.style.height = r.height + 'px';
  }
  function targetAt(x, y) {
    host.style.display = 'none';
    var el = document.elementFromPoint(x, y);
    host.style.display = '';
    return pickable(el) ? el : null;
  }
  function startPick() { S.picking = true; S.err = ''; render(); say(t.pickHelp); }
  function stopPick(refocus) {
    S.picking = false; S.hover = null; render();
    if (refocus) { var b = $('[data-k="pick"]'); if (b) b.focus(); }
  }
  function addPin(el) {
    if (isExcluded(el)) { say(t.excluded); setErr(t.excluded); return; }
    var d = describe(el);
    d.el = el; d.note = ''; d.scroll = { x: scrollX, y: scrollY };
    if (S.mode === 'question') S.pins = [d]; else if (S.pins.length < 20) S.pins.push(d);
    S.picking = false; S.hover = null;
    render();
    var f = S.mode === 'question' ? $('[data-k="msg"]') : $('[data-k="note-' + (S.pins.length - 1) + '"]');
    if (f) f.focus();
    say((S.mode === 'question' ? 1 : S.pins.length) + ' · ' + pinWhere(d));
  }
  document.addEventListener('mousemove', function (e) {
    if (!S.picking) return;
    S.hover = targetAt(e.clientX, e.clientY); highlight(S.hover);
  }, true);
  function swallow(e) {
    if (!S.picking || e.composedPath().indexOf(host) >= 0) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
  }
  ['mousedown', 'mouseup', 'pointerdown', 'pointerup', 'touchstart', 'touchend'].forEach(function (n) { document.addEventListener(n, swallow, { capture: true, passive: false }); });
  document.addEventListener('click', function (e) {
    if (!S.picking || e.composedPath().indexOf(host) >= 0) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    var el = targetAt(e.clientX, e.clientY);
    if (el) addPin(el);
  }, true);
  document.addEventListener('focusin', function (e) {
    if (!S.picking || e.composedPath().indexOf(host) >= 0) return;
    S.hover = e.target; highlight(S.hover);
  }, true);
  document.addEventListener('keydown', function (e) {
    var inside = e.composedPath().indexOf(host) >= 0;
    if (e.key === 'Escape') {
      if (S.picking) { e.preventDefault(); e.stopPropagation(); stopPick(true); return; }
      if (S.open && (inside || !document.activeElement || document.activeElement === document.body)) { e.preventDefault(); close(); return; }
    }
    if (S.picking && !inside && (e.key === 'Enter' || e.key === ' ') && pickable(document.activeElement)) {
      e.preventDefault(); e.stopPropagation(); addPin(document.activeElement);
    }
  }, true);

  // ------------------------------------------------------------------ images in
  function addImage(dataUrl) {
    if (S.images.length >= 10) { setErr(t.tooMany); return; }
    S.images.push(dataUrl); S.err = ''; render();
  }
  function addFiles(files) {
    Array.prototype.slice.call(files || []).filter(function (f) { return /^image\//.test(f.type); }).forEach(function (f) {
      fileToData(f).then(addImage, function () { /* not an image we can read */ });
    });
  }
  document.addEventListener('paste', function (e) {
    if (!S.open || S.view !== 'edit' || S.mode !== 'fix') return;
    var items = (e.clipboardData && e.clipboardData.files) || [];
    var imgs = Array.prototype.filter.call(items, function (f) { return /^image\//.test(f.type); });
    if (!imgs.length) return;
    e.preventDefault();
    addFiles(imgs);
  }, true);
  shadow.addEventListener('dragover', function (e) { var d = e.target.closest && e.target.closest('[data-drop]'); if (d) { e.preventDefault(); d.classList.add('over'); } });
  shadow.addEventListener('dragleave', function (e) { var d = e.target.closest && e.target.closest('[data-drop]'); if (d) d.classList.remove('over'); });
  shadow.addEventListener('drop', function (e) {
    var d = e.target.closest && e.target.closest('[data-drop]');
    if (!d) return;
    e.preventDefault(); d.classList.remove('over');
    addFiles(e.dataTransfer && e.dataTransfer.files);
  });
  shadow.addEventListener('change', function (e) {
    if (e.target.matches('[data-file]')) { addFiles(e.target.files); e.target.value = ''; }
  });
  function pinRectsNow() { return S.pins.map(function (p) { var el = relocate(p); return el ? el.getBoundingClientRect() : { left: p.rect.x, top: p.rect.y, width: p.rect.w, height: p.rect.h }; }); }

  // ------------------------------------------------------------------ input + actions
  shadow.addEventListener('input', function (e) {
    var k = e.target.getAttribute('data-k') || '';
    if (k === 'msg') S.msg = e.target.value;
    else if (k === 'name') S.name = e.target.value;
    else if (k === 'email') S.email = e.target.value;
    else if (k.indexOf('note-') === 0) { var p = S.pins[+k.slice(5)]; if (p) p.note = e.target.value; }
    if (S.err) setErr('');
  });
  shadow.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-k]');
    if (!b) return;
    var k = b.getAttribute('data-k');
    if (k === 'launch') return S.open ? close() : open();
    if (k === 'close') return close();
    if (k === 'mode-question' || k === 'mode-fix') { S.mode = k.slice(5); if (S.mode === 'question') S.pins = S.pins.slice(0, 1); render(); return; }
    if (k === 'pick') return S.picking ? stopPick(true) : startPick();
    if (k.indexOf('rm-') === 0) { S.pins.splice(+k.slice(3), 1); render(); var pb = $('[data-k="pick"]'); if (pb) pb.focus(); return; }
    if (k.indexOf('img-') === 0) { S.images.splice(+k.slice(4), 1); render(); return; }
    if (k === 'file') { $('[data-file]').click(); return; }
    if (k === 'snap') {
      b.disabled = true;
      ui.root.hidden = true;
      var rects = pinRectsNow();
      snapPage(rects).then(function (d) { ui.root.hidden = false; addImage(d); }, function () {
        ui.root.hidden = false; render(); setErr(t.snapFail);   // blank, too big or too slow: offer the exact picture instead
        var ex = $('[data-k="exact"]'); if (ex) ex.focus();
      });
      return;
    }
    if (k === 'exact') {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) { setErr(t.exactNo); return; }
      snapExact(pinRectsNow()).then(addImage, function (e) { render(); if (e && e.message === 'surface') setErr(t.exactWrong); });
      return;
    }
    if (k === 'next') {
      if (!(S.msg || '').trim() && !S.pins.some(function (p) { return (p.note || '').trim(); })) { setErr(t.errEmpty); var m = $('[data-k="msg"]'); if (m) m.focus(); return; }
      S.view = 'preview'; S.err = ''; render(); var sb = $('[data-k="send"]'); if (sb) sb.focus(); return;
    }
    if (k === 'back') { S.view = 'edit'; S.err = ''; render(); return; }
    if (k === 'send') return submit();
    if (k === 'copy') { copyTicket(b); return; }
    if (k === 'hidepins') { S.shown = []; render(); return; }
    if (k === 'again') { S.view = 'edit'; S.pins = []; S.images = []; S.msg = ''; S.ticket = ''; render(); return; }
  });
  function copyTicket(b) {
    var done = function () { b.textContent = t.copied; say(t.copied); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(S.ticket).then(done, function () {});
  }

  function payload() {
    var hp = shadow.querySelector('[data-hp]');
    return {
      key: CFG.key, project: CFG.project, v: VERSION, mode: S.mode, message: (S.msg || '').trim(),
      pins: S.pins.map(function (p, i) {
        return { n: i + 1, note: (p.note || '').trim(), selector: p.selector, xpath: p.xpath, path: p.path, tag: p.tag, role: p.role, label: p.label,
          text: p.text, masked: p.masked, src: p.src, dom: p.dom, fp: p.fp, rect: p.rect, page: p.page };
      }),
      page: pageInfo(), trail: trailOut(), contact: { name: (S.name || '').trim(), email: (S.email || '').trim() },
      images: S.mode === 'fix' ? S.images.slice(0, 10) : [], website: hp ? hp.value : (S.hp || ''), turnstile: S.turnstileToken || ''
    };
  }
  function submit() {
    if (S.busy) return;
    if (!CFG.endpoint) { setErr(t.errNoEndpoint); return; }
    S.busy = true; S.err = ''; render();
    try { localStorage.setItem('kokjip:contact', JSON.stringify({ name: S.name || '', email: S.email || '' })); } catch (e) { /* private mode */ }
    (rawFetch || window.fetch)(CFG.endpoint + '/api/reports', { method: 'POST', mode: 'cors', credentials: 'omit', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload()) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { status: r.status, j: j }; }); })
      .then(function (res) {
        S.busy = false;
        if (CFG.turnstile) { S.turnstileToken = ''; try { if (window.turnstile) window.turnstile.reset(); } catch (e) { /* gone */ } }  // tokens are single-use
        if (res.status === 200 && res.j.ok) {
          S.statusUrl = /^https?:\/\//.test(res.j.status_url || '') ? res.j.status_url : '';
          S.ticket = res.j.id; S.view = 'done'; S.pins = []; S.images = []; S.msg = '';
          render(); say(t.doneTitle + ' · ' + t.doneId + ' ' + S.ticket);
          var c = $('[data-k="copy"]'); if (c) c.focus();
          return;
        }
        var msg = res.status === 429 ? t.errRate : res.status === 413 ? t.errLarge : res.status === 403 ? t.errForbidden : t.errNet;
        if (res.status === 400 && res.j.reason === 'empty') msg = t.errEmpty;
        if (res.status === 403 && res.j.reason === 'captcha') { msg = t.errCaptcha; S.view = 'edit'; }
        if (res.status === 403 && (res.j.reason === 'closed' || res.j.reason === 'not-open')) msg = t.closed;
        render(); setErr(msg);
      }, function () { S.busy = false; render(); setErr(t.errNet); });
  }

  function open() {
    S.open = true; render();
    var f = $('[data-k="pick"]') || $('[data-k="close"]'); if (f) f.focus();
  }
  function close() { S.open = false; S.picking = false; S.hover = null; render(); var l = $('[data-k="launch"]'); if (l) l.focus(); }
  function mountTurnstile() {
    var box = shadow.querySelector('[data-turnstile]');
    if (!box || box.childNodes.length) return;
    var go = function () { window.turnstile.render(box, { sitekey: CFG.turnstile, callback: function (tok) { S.turnstileToken = tok; } }); };
    if (window.turnstile) return go();
    var s = document.createElement('script');
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'; s.async = true; s.onload = go;
    document.head.appendChild(s);
  }

  // R2-12: draw the pins of an earlier report again. Saved selector + text fingerprint first, the saved page position
  // when the element is gone. The status page links here with #kokjip-pins=<ticket>.<expiry>.<signature> (a signature
  // that can only read pins); the address is cleaned at once so the signature is not copied around.
  function showPins(pins, id) {
    S.shown = (Array.isArray(pins) ? pins : []).slice(0, 50).map(function (p, i) {
      return { n: +p.n || i + 1, selector: String(p.selector || ''), fp: p.fp && typeof p.fp === 'object' ? p.fp : null,
        page: p.page && isFinite(p.page.x) && isFinite(p.page.y) ? { x: +p.page.x, y: +p.page.y } : null };
    });
    S.shownId = String(id || '');
    render();
    var first = S.shown[0] && S.shown[0].el;
    if (first && first.scrollIntoView) { first.scrollIntoView({ block: 'center' }); placeMarks(); }
    else if (S.shown[0] && S.shown[0].page) { scrollTo(0, Math.max(0, S.shown[0].page.y - innerHeight / 2)); placeMarks(); }
    return S.shown.map(function (p) { return !!p.el; });
  }
  function pinsFromHash() {
    var m = /(?:^#|&)kokjip-pins=(KJ-[0-9A-Z-]{6,20})\.(\d{1,12})\.([0-9a-f]{16,64})/.exec(location.hash || '');
    if (!m || !CFG.endpoint) return;
    try { history.replaceState(history.state, '', location.pathname + location.search); } catch (e) { /* sandboxed */ }
    (rawFetch || window.fetch)(CFG.endpoint + '/s/' + m[1] + '/pins?e=' + m[2] + '&s=' + m[3], { mode: 'cors', credentials: 'omit' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j && j.ok) showPins(j.pins, m[1]); }, function () { /* link expired or relay away */ });
  }
  function mount() { (document.body || document.documentElement).appendChild(host); render(); if (CFG.openOnLoad) open(); pinsFromHash(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
  window.kokjip = { version: VERSION, open: open, close: close, showPins: showPins, pick: function () { if (!S.open) open(); startPick(); }, _state: S,
    // for tests and support: no side effects beyond what the panel itself does
    _test: { describe: describe, relocate: relocate, placeMarks: placeMarks, addPin: addPin, trail: trailOut, pageInfo: pageInfo,
      snap: snapPage, isBlank: isBlank, selector: uniqueSelector, fingerprint: fingerprint } };
})();
