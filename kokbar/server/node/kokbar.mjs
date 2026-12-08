#!/usr/bin/env node
/* kokbar — 콕바 1.0 수신기 CLI 의 Node 판 (node: 내장 모듈만, npm 의존 없음).
 *
 * 정본은 Python 판 server/kokbar_server/*.py 다. 이 파일은 그 동작을 그대로 옮긴 것 — 같은 인자 · 기본값 · 설정 출처
 * (인자 → 환경변수 KOKBAR_* → kokbar.toml → 기본값) · 같은 파일 · 같은 바이트(asks.md · notes.jsonl · receiver.log 의
 * READY / ASK 줄 · JSON 응답) · 같은 종료 코드(0 · 1 · 2 · 3). 고칠 때는 Python 판을 먼저 고치고 여기를 맞춘다.
 * bin/kokbar 가 python3 이 없을 때(또는 KOKBAR_RUNTIME=node) 부른다.
 *
 * 있는 명령: serve · say · wait · read · snippet · version · help.
 * Python 판에만 있는 명령: release · vendor · doctor · mcp — 「이 명령은 Python 판에만 있다」 를 찍고 1 로 끝난다.
 *   (release 는 Python 서버 스냅샷을 묶는 관리자 명령, vendor · doctor 는 그 체크섬 도구, mcp 는 Python MCP 서버)
 *
 * 잠금 — Python 판은 기록 파일 자체에 fcntl.flock 을 건다(Windows 에서는 잠그지 않는다). Node 에는 flock 이 없어서
 *   「세대 잠금」 을 쓴다(1.0.32, withLock 위 설명): <os.tmpdir()>/kokbar-locks/<파일 절대 경로의 sha1>.gen/ 에 세대 파일을
 *   link 로 하나씩 늘려 가며, 남의 잠금을 지우거나 빼앗지 않는다(1.0.31 까지는 10초 지난 잠금을 지워 살아 있는 주인과 겹칠 수 있었다).
 *   기록 폴더에 새 파일을 만들지 않으려고(Python 판과 같은 뜻) 잠금 폴더는 임시 폴더에 둔다.
 *   한계: Node 잠금과 Python flock 은 서로를 막지 않는다 — 한 기록 폴더에는 한 판만 쓴다(docs/attach.md 「수신기」 절).
 *   두 판 공통 잠금은 1.0.31 에서 시도했다가 오래된 잠금 치우기의 경합을 codex 가 세 번 짚어 되돌렸다.
 *
 * 텍스트 파일은 Python 의 텍스트 모드처럼 읽을 때 \r\n · \r → \n, 쓸 때 Windows 면 \n → \r\n 으로 바꾼다.
 */
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import net from 'node:net';
import http from 'node:http';
import crypto from 'node:crypto';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const NODE_MAJOR = Number(process.versions.node.split('.')[0]);
if (NODE_MAJOR < 16) {
    process.stderr.write(`kokbar Node 판은 node 16 이상이 필요하다 (지금 ${process.versions.node})\n`);
    process.exit(1);
}

const SELF = fs.realpathSync(fileURLToPath(import.meta.url));
const KOKBAR_ROOT = path.dirname(path.dirname(path.dirname(SELF)));    // server/node/kokbar.mjs → kokbar
const PY_DIR = path.join(KOKBAR_ROOT, 'server', 'kokbar_server');
const WIN = process.platform === 'win32';

// 버전은 Python 판 __init__.py 를 따른다 (둘이 어긋나지 않게). 없으면 이 판의 값.
let VERSION = '1.0.44', PROTOCOL = 1;
try {
    const init = fs.readFileSync(path.join(PY_DIR, '__init__.py'), 'utf8');
    const v = init.match(/^__version__\s*=\s*["']([^"']+)["']/m);
    const p = init.match(/^PROTOCOL\s*=\s*(\d+)/m);
    if (v) VERSION = v[1];
    if (p) PROTOCOL = Number(p[1]);
} catch { /* Node 판만 있는 자리 */ }

const PY_ONLY = new Set(['release', 'vendor', 'doctor', 'mcp']);
const PY_ONLY_MSG = '이 명령은 Python 판에만 있다 — python3 를 설치하거나 Python 판으로 실행 (KOKBAR_RUNTIME=python)';

// ── Python 흉내 도우미 ─────────────────────────────────────────────
// str.isspace / re \s 와 같은 문자들 (JS \s · trim 과 다르다: \x1c-\x1f · \x85 를 넣고 \ufeff 는 뺀다)
const WS = '\\t\\n\\x0b\\x0c\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
const S = `[${WS}]`, NS = `[^${WS}]`;
const W = '[\\p{L}\\p{N}_]';                               // re \w
const WB = `(?:(?<=${W})(?!${W})|(?<!${W})(?=${W}))`;       // re \b
const RE_WS_RUN = new RegExp(`${S}+`, 'u');
const RE_LSTRIP = new RegExp(`^${S}+`, 'u');
const RE_RSTRIP = new RegExp(`${S}+$`, 'u');
const BREAK_CHARS = '\\n\\r\\x0b\\x0c\\x1c\\x1d\\x1e\\x85\\u2028\\u2029';
const RE_SPLITLINES = new RegExp(`\\r\\n|[${BREAK_CHARS}]`, 'u');

function escRe(s) { return s.replace(/[\\^$.*+?()[\]{}|/]/g, '\\$&'); }
function charsRe(chars) { return [...chars].map((c) => escRe(c).replace(/-/g, '\\-')).join(''); }

function strip(s, chars) {
    if (chars === undefined) return s.replace(RE_LSTRIP, '').replace(RE_RSTRIP, '');
    return rstrip(lstrip(s, chars), chars);
}
function lstrip(s, chars) {
    if (chars === undefined) return s.replace(RE_LSTRIP, '');
    return s.replace(new RegExp(`^[${charsRe(chars)}]+`, 'u'), '');
}
function rstrip(s, chars) {
    if (chars === undefined) return s.replace(RE_RSTRIP, '');
    return s.replace(new RegExp(`[${charsRe(chars)}]+$`, 'u'), '');
}
function pySplit(s) { return s.split(RE_WS_RUN).filter((x) => x !== ''); }       // str.split()
function splitlines(s) {                                                          // str.splitlines()
    if (s === '') return [];
    const parts = s.split(RE_SPLITLINES);
    if (parts[parts.length - 1] === '') parts.pop();
    return parts;
}
function partition(s, sep) {
    const i = s.indexOf(sep);
    return i < 0 ? [s, '', ''] : [s.slice(0, i), sep, s.slice(i + sep.length)];
}
function rpartition(s, sep) {
    const i = s.lastIndexOf(sep);
    return i < 0 ? ['', '', s] : [s.slice(0, i), sep, s.slice(i + sep.length)];
}
function startsAny(s, list) { return list.some((p) => s.startsWith(p)); }
function cpSlice(s, n) {                     // s[:n] — 코드 포인트 기준
    if (s.length <= n) return s;
    const a = Array.from(s);
    return a.length <= n ? s : a.slice(0, n).join('');
}
function cmpStr(a, b) {                       // 코드 포인트 순 비교 (Python 문자열 비교)
    if (a === b) return 0;
    const ia = a[Symbol.iterator](), ib = b[Symbol.iterator]();
    for (;;) {
        const x = ia.next(), y = ib.next();
        if (x.done) return y.done ? 0 : -1;
        if (y.done) return 1;
        const cx = x.value.codePointAt(0), cy = y.value.codePointAt(0);
        if (cx !== cy) return cx < cy ? -1 : 1;
    }
}
function sortBy(list, key, reverse = false) {   // sorted(key=…) — 안정 정렬
    const keyed = list.map((v, i) => [key(v), i, v]);
    keyed.sort((a, b) => (reverse ? cmpStr(b[0], a[0]) : cmpStr(a[0], b[0])) || a[1] - b[1]);
    return keyed.map((x) => x[2]);
}
function isPlainObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v) && !(v instanceof Map); }
function isDict(v) { return v instanceof Map || isPlainObj(v); }
function dget(d, k, dflt) {
    if (d instanceof Map) return d.has(k) ? d.get(k) : dflt;
    return Object.prototype.hasOwnProperty.call(d, k) ? d[k] : dflt;
}
function dhas(d, k) { return d instanceof Map ? d.has(k) : Object.prototype.hasOwnProperty.call(d, k); }
function dentries(d) { return d instanceof Map ? [...d.entries()] : Object.keys(d).map((k) => [k, d[k]]); }
function truthy(v) {                          // bool(v)
    if (v === null || v === undefined || v === false || v === 0 || v === '') return false;
    if (Array.isArray(v)) return v.length > 0;
    if (v instanceof Map) return v.size > 0;
    if (typeof v === 'object') return Object.keys(v).length > 0;
    return true;
}
function floatRepr(n) {
    if (Number.isNaN(n)) return 'nan';
    if (n === Infinity) return 'inf';
    if (n === -Infinity) return '-inf';
    const [m, e] = n.toExponential().split('e');
    const exp = Number(e);
    if (exp < -4 || exp >= 16) return `${m}e${exp < 0 ? '-' : '+'}${String(Math.abs(exp)).padStart(2, '0')}`;
    const s = String(n);
    return s.includes('.') || s.includes('e') ? s : s + '.0';
}
function numRepr(n) { return Number.isInteger(n) && Math.abs(n) < 1e16 ? String(n) : floatRepr(n); }
function strRepr(s) {                         // repr(str)
    const q = s.includes("'") && !s.includes('"') ? '"' : "'";
    let out = q;
    for (const ch of s) {
        const c = ch.codePointAt(0);
        if (ch === q || ch === '\\') out += '\\' + ch;
        else if (ch === '\n') out += '\\n';
        else if (ch === '\r') out += '\\r';
        else if (ch === '\t') out += '\\t';
        else if (c < 0x20 || c === 0x7f) out += '\\x' + c.toString(16).padStart(2, '0');
        else if (c >= 0x80 && c <= 0xa0) out += '\\x' + c.toString(16).padStart(2, '0');
        else out += ch;
    }
    return out + q;
}
function pyRepr(v) {
    if (v === null || v === undefined) return 'None';
    if (v === true) return 'True';
    if (v === false) return 'False';
    if (typeof v === 'number') return numRepr(v);
    if (typeof v === 'string') return strRepr(v);
    if (Array.isArray(v)) return '[' + v.map(pyRepr).join(', ') + ']';
    if (isDict(v)) return '{' + dentries(v).map(([k, x]) => `${strRepr(k)}: ${pyRepr(x)}`).join(', ') + '}';
    return String(v);
}
function pyStr(v) { return typeof v === 'string' ? v : pyRepr(v); }   // str(v)

function pyInt(v) {                           // int(v) — 못 읽으면 null
    if (typeof v === 'number') return Number.isFinite(v) ? Math.trunc(v) : null;
    if (typeof v === 'boolean') return v ? 1 : 0;
    if (typeof v !== 'string') return null;
    const s = strip(v);
    if (!/^[+-]?\p{Nd}(?:_?\p{Nd})*$/u.test(s)) return null;
    return Number(digitsAscii(s.replace(/_/g, '')));
}
function pyFloat(v) {                         // float(v) — 못 읽으면 null
    if (typeof v === 'number') return v;
    const s = digitsAscii(strip(String(v)));
    const low = s.toLowerCase();
    const m = low.match(/^([+-]?)(inf|infinity|nan)$/);
    if (m) return m[2] === 'nan' ? NaN : (m[1] === '-' ? -Infinity : Infinity);
    const D = '\\d(?:_?\\d)*';
    if (!new RegExp(`^[+-]?(?:${D}(?:\\.(?:${D})?)?|\\.${D})(?:[eE][+-]?${D})?$`).test(s)) return null;
    return Number(s.replace(/_/g, ''));
}
function digitsAscii(s) {                     // 유니코드 숫자 → 0-9
    return s.replace(/\p{Nd}/gu, (d) => {
        if (d >= '0' && d <= '9') return d;
        const c = d.codePointAt(0);
        for (let z = c; z > c - 10; z--) {    // 같은 블록의 0 을 찾는다
            if (!/\p{Nd}/u.test(String.fromCodePoint(z - 1))) return String(c - z);
        }
        return d;
    });
}

// json.dumps — 사이 칸 ', ' · ': ' (Python 기본), indent=0 이면 줄마다
function dumps(v, opts = {}) {
    const ascii = !!opts.ascii, indent = opts.indent;
    const enc = (s) => {
        let j = JSON.stringify(s);
        if (ascii) j = j.replace(/[\u0080-\uffff]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
        return j;
    };
    const go = (x) => {
        if (x === null || x === undefined) return 'null';
        if (x === true) return 'true';
        if (x === false) return 'false';
        if (typeof x === 'number') {
            if (Number.isNaN(x)) return 'NaN';
            if (x === Infinity) return 'Infinity';
            if (x === -Infinity) return '-Infinity';
            return numRepr(x);
        }
        if (typeof x === 'string') return enc(x);
        if (Array.isArray(x)) {
            if (!x.length) return '[]';
            const parts = x.map(go);
            return indent === 0 ? '[\n' + parts.join(',\n') + '\n]' : '[' + parts.join(', ') + ']';
        }
        if (isDict(x)) {
            const ents = dentries(x).filter(([, val]) => val !== undefined);
            if (!ents.length) return '{}';
            const parts = ents.map(([k, val]) => enc(String(k)) + ': ' + go(val));
            return indent === 0 ? '{\n' + parts.join(',\n') + '\n}' : '{' + parts.join(', ') + '}';
        }
        return enc(String(x));
    };
    return go(v);
}

// json.loads — NaN · Infinity 도 받는다. ordered 면 객체를 Map 으로(열쇠 순서 그대로 — JS 객체는 숫자 열쇠를 앞으로 옮긴다)
class JsonError extends Error {}
function loads(text, ordered = false) {
    if (!ordered) {
        try { return JSON.parse(text); } catch { /* 아래 해석기로 (NaN 등) */ }
    }
    let i = 0;
    const n = text.length;
    const ws = () => { while (i < n && (text[i] === ' ' || text[i] === '\t' || text[i] === '\n' || text[i] === '\r')) i++; };
    const fail = () => { throw new JsonError(`json at ${i}`); };
    const value = () => {
        ws();
        const c = text[i];
        if (c === '{') {
            i++;
            const obj = ordered ? new Map() : {};
            ws();
            if (text[i] === '}') { i++; return obj; }
            for (;;) {
                ws();
                if (text[i] !== '"') fail();
                const k = str();
                ws();
                if (text[i] !== ':') fail();
                i++;
                const v = value();
                if (ordered) obj.set(k, v);
                else Object.defineProperty(obj, k, { value: v, enumerable: true, writable: true, configurable: true });
                ws();
                if (text[i] === ',') { i++; continue; }
                if (text[i] === '}') { i++; return obj; }
                fail();
            }
        }
        if (c === '[') {
            i++;
            const arr = [];
            ws();
            if (text[i] === ']') { i++; return arr; }
            for (;;) {
                arr.push(value());
                ws();
                if (text[i] === ',') { i++; continue; }
                if (text[i] === ']') { i++; return arr; }
                fail();
            }
        }
        if (c === '"') return str();
        if (text.startsWith('true', i)) { i += 4; return true; }
        if (text.startsWith('false', i)) { i += 5; return false; }
        if (text.startsWith('null', i)) { i += 4; return null; }
        if (text.startsWith('NaN', i)) { i += 3; return NaN; }
        if (text.startsWith('Infinity', i)) { i += 8; return Infinity; }
        if (text.startsWith('-Infinity', i)) { i += 9; return -Infinity; }
        const m = /^-?(?:0|[1-9]\d*)(\.\d+)?([eE][-+]?\d+)?/.exec(text.slice(i, i + 400));
        if (!m) fail();
        i += m[0].length;
        return Number(m[0]);
    };
    const str = () => {
        i++;
        let out = '';
        for (;;) {
            if (i >= n) fail();
            const c = text[i];
            if (c === '"') { i++; return out; }
            if (c === '\\') {
                const e = text[i + 1];
                const map = { '"': '"', '\\': '\\', '/': '/', b: '\b', f: '\f', n: '\n', r: '\r', t: '\t' };
                if (e in map) { out += map[e]; i += 2; continue; }
                if (e === 'u' && /^[0-9a-fA-F]{4}$/.test(text.slice(i + 2, i + 6))) {
                    out += String.fromCharCode(parseInt(text.slice(i + 2, i + 6), 16));
                    i += 6;
                    continue;
                }
                fail();
            }
            if (c.charCodeAt(0) < 0x20) fail();
            const j = text.slice(i).search(/["\\\u0000-\u001f]/);
            if (j < 0) fail();
            out += text.slice(i, i + j);
            i += j;
        }
    };
    const v = value();
    ws();
    if (i !== n) fail();
    return v;
}
// json.loads(bytes) — 인코딩 알아보기(BOM · UTF-16) 그대로
function loadsBytes(buf) {
    let enc = 'utf-8', b = buf;
    const s = (k) => buf.length >= k.length && k.every((x, j) => buf[j] === x);
    if (s([0, 0, 0xfe, 0xff]) || s([0xff, 0xfe, 0, 0])) throw new JsonError('utf-32');
    if (s([0xfe, 0xff])) { enc = 'utf-16be'; b = buf.subarray(2); }
    else if (s([0xff, 0xfe])) { enc = 'utf-16le'; b = buf.subarray(2); }
    else if (s([0xef, 0xbb, 0xbf])) { b = buf.subarray(3); }
    else if (buf.length >= 4) {
        if (!buf[0]) { if (buf[1]) enc = 'utf-16be'; else throw new JsonError('utf-32'); }
        else if (!buf[1]) { if (buf[2] || buf[3]) enc = 'utf-16le'; else throw new JsonError('utf-32'); }
    } else if (buf.length === 2) {
        if (!buf[0]) enc = 'utf-16be';
        else if (!buf[1]) enc = 'utf-16le';
    }
    let text;
    try {
        if (enc === 'utf-16be') {
            const sw = Buffer.from(b);
            if (sw.length % 2) throw new JsonError('odd');
            sw.swap16();
            text = new TextDecoder('utf-16le', { fatal: true }).decode(sw);
        } else text = new TextDecoder(enc, { fatal: true, ignoreBOM: true }).decode(b);
    } catch (e) { throw new JsonError(String(e)); }
    return wellFormed(loads(text));
}
// 홀로 선 서로게이트 → U+FFFD (r48 F213) — receiver.well_formed 와 같은 바이트. 열쇠 순서 그대로(객체는 defineProperty 로 다시)
const LONE_SURR = /[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g;
const toWF = (t) => (typeof t.toWellFormed === 'function' ? t.toWellFormed() : t.replace(LONE_SURR, '\ufffd'));   // node 16 · 18 은 toWellFormed 가 없다
function wellFormed(v) {
    if (typeof v === 'string') return toWF(v);
    if (Array.isArray(v)) return v.map(wellFormed);
    if (v instanceof Map) { const m = new Map(); for (const [k, x] of v) m.set(toWF(k), wellFormed(x)); return m; }
    if (v && typeof v === 'object') {
        const o = {};
        for (const k of Object.keys(v)) Object.defineProperty(o, toWF(k), { value: wellFormed(v[k]), enumerable: true, writable: true, configurable: true });
        return o;
    }
    return v;
}

// 텍스트 파일 — Python 텍스트 모드 (encoding='utf-8', newline=None)
const UTF8 = new TextDecoder('utf-8', { fatal: true });
function readText(p) { return UTF8.decode(fs.readFileSync(p)).replace(/\r\n?/g, '\n'); }
function toDisk(s) { return WIN ? s.replace(/\n/g, '\r\n') : s; }
function appendText(p, s) { fs.appendFileSync(p, toDisk(s)); }
function writeText(p, s) { fs.writeFileSync(p, toDisk(s)); }

function isFile(p) { try { return fs.statSync(p).isFile(); } catch { return false; } }
function isDir(p) { try { return fs.statSync(p).isDirectory(); } catch { return false; } }
function isLink(p) { try { return fs.lstatSync(p).isSymbolicLink(); } catch { return false; } }
function exists(p) { try { fs.statSync(p); return true; } catch { return false; } }

function expanduser(p) {
    p = String(p);
    if (!p.startsWith('~')) return p;
    const seps = WIN ? /[\\/]/ : /\//;
    let i = p.slice(1).search(seps);
    i = i < 0 ? p.length : i + 1;
    const name = p.slice(1, i);
    let home;
    if (!name) home = process.env[WIN ? 'USERPROFILE' : 'HOME'] || os.homedir();
    else {
        let me = '';
        try { me = os.userInfo().username; } catch { /* 없음 */ }
        if (name !== me) return p;
        home = os.homedir();
    }
    home = WIN ? home : home.replace(/\/+$/, '');
    return (home + p.slice(i)) || '/';
}
function isabs(p) { return path.isAbsolute(p); }
function pjoin(...parts) {                    // os.path.join — 정규화하지 않는다
    if (WIN) return path.join(...parts);
    let out = '';
    for (const b of parts) {
        if (b.startsWith('/')) out = b;
        else if (!out || out.endsWith('/')) out += b;
        else out += '/' + b;
    }
    return out;
}
function abspath(p) { return path.resolve(p); }
function pathStr(p) {                         // str(Path(p)) — 겹친 / · 끝 / · '.' 칸을 뗀다
    if (WIN) return path.normalize(p);
    if (!p) return '.';
    const lead = p.startsWith('//') && !p.startsWith('///') ? '//' : (p.startsWith('/') ? '/' : '');
    const parts = p.split('/').filter((x) => x && x !== '.');
    return lead + parts.join('/') || lead || '.';
}
function dirname(p) {                         // os.path.dirname
    if (WIN) return path.dirname(p);
    const i = p.lastIndexOf('/') + 1;
    let head = p.slice(0, i);
    if (head && head !== '/'.repeat(head.length)) head = head.replace(/\/+$/, '');
    return head;
}
function basename(p) { return WIN ? path.win32.basename(p) : p.slice(p.lastIndexOf('/') + 1); }
// os.path.realpath(strict=False) — 링크를 칸마다 풀고 '..' 는 푼 뒤에 적용한다
function realpath(p) {
    if (WIN) {
        const abs = path.resolve(p);
        let cur = abs, tail = [];
        for (;;) {
            try { return path.join(fs.realpathSync.native(cur), ...tail.reverse()); } catch { /* 위로 */ }
            const up = path.dirname(cur);
            if (up === cur) return abs;
            tail.push(path.basename(cur));
            cur = up;
        }
    }
    const seen = new Map();
    const join = (rest, start) => {
        let cur = start;
        if (rest.startsWith('/')) { rest = rest.slice(1); cur = '/'; }
        for (const name of rest.split('/')) {
            if (!name || name === '.') continue;
            if (name === '..') {
                if (cur) {
                    const [h, , t] = rpartition(cur, '/');
                    if (t === '..') cur = pjoin(cur, '..', '..');
                    else cur = h || (cur.startsWith('/') ? '/' : '');
                } else cur = '..';
                continue;
            }
            const np = pjoin(cur, name);
            let lst;
            try { lst = fs.lstatSync(np); } catch { lst = null; }
            if (!lst || !lst.isSymbolicLink()) { cur = np; continue; }
            if (seen.has(np)) {
                const r = seen.get(np);
                if (r !== null) { cur = r; continue; }
                cur = pjoin(cur, rest.split('/').slice(rest.split('/').indexOf(name)).join('/'));
                return [cur, false];
            }
            seen.set(np, null);
            const [res, ok] = join(fs.readlinkSync(np), cur);
            if (!ok) return [pjoin(res, rest), false];
            seen.set(np, res);
            cur = res;
        }
        return [cur, true];
    };
    const abs = p.startsWith('/') ? p : pjoin(process.cwd(), p);
    return join(abs, '')[0] || '/';
}

function sleepMs(ms) { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms); }
// 표준출력 — 동기로 바로 (READY · ASK 줄을 세션 · kokbar wait 가 줄 단위로 읽는다)
function writeFd(fd, s) {
    const b = Buffer.from(s, 'utf8');
    let off = 0;
    while (off < b.length) {
        try { off += fs.writeSync(fd, b, off); } catch (e) {
            if (e.code === 'EAGAIN') { sleepMs(5); continue; }
            throw e;
        }
    }
}
const out = (s) => writeFd(1, s);
const err = (s) => writeFd(2, s);
function pad2(n) { return String(n).padStart(2, '0'); }
function stamp(d, f) {
    const Y = d.getFullYear(), M = pad2(d.getMonth() + 1), D = pad2(d.getDate());
    const h = pad2(d.getHours()), m = pad2(d.getMinutes()), s = pad2(d.getSeconds());
    if (f === 'day-min') return `${Y}-${M}-${D} ${h}:${m}`;
    if (f === 'compact') return `${Y}${M}${D}-${h}${m}${s}`;
    if (f === 'iso') return `${Y}-${M}-${D}T${h}:${m}:${s}`;
    return `${Y}-${M}-${D} ${h}:${m}:${s}`;
}
function hex(n) { return crypto.randomBytes(Math.ceil(n / 2)).toString('hex').slice(0, n); }
const STRERROR = {
    ENOENT: 'No such file or directory', EACCES: 'Permission denied', EADDRINUSE: 'Address already in use',
    EADDRNOTAVAIL: "Can't assign requested address", EISDIR: 'Is a directory', ENOTDIR: 'Not a directory', EPERM: 'Operation not permitted',
};
const strerror = (e) => STRERROR[e && e.code] || (e && e.message) || String(e);
function pyErrRepr(e) {                       // {e!r} 비슷하게
    const names = { ENOENT: 'FileNotFoundError', EACCES: 'PermissionError', EPERM: 'PermissionError', EISDIR: 'IsADirectoryError', ENOTDIR: 'NotADirectoryError', EEXIST: 'FileExistsError' };
    if (e && e.code && names[e.code]) return `${names[e.code]}(${e.errno ? -e.errno : 0}, ${strRepr(STRERROR[e.code] || e.code)})`;
    if (e instanceof JsonError) return `JSONDecodeError(${strRepr(e.message)})`;
    return `${(e && e.name) || 'Error'}(${strRepr(String((e && e.message) || e))})`;
}

// ── 잠금 (머리말 참고) ───────────────────────────────────────────
const LOCK_ROOT = path.join(os.tmpdir(), 'kokbar-locks');
// 1.0.32 — 「세대 잠금」. 잠금 하나 = <LOCK_ROOT>/<sha1>.gen/ 폴더 안의 세대 파일 g<번호>. 지우거나 빼앗지 않는다.
//   잡기: 가장 큰 번호 g<n> 이 풀렸거나(g<n>.free 가 있다) 주인이 죽었으면 g<n+1> 을 「내용을 다 쓴 임시 파일 → link」 로 만든다.
//     link 는 이미 있으면 실패하는 원자 동작이라 g<n+1> 은 한 사람만 만든다. 만든 뒤 내 번호가 여전히 가장 큰지 다시 보고, 아니면 내 것만 거둔다.
//     임시 파일은 시도할 때마다 새로 만들고 곧바로 지운다(남이 지웠으면 다시 만든다).
//   풀기: g<n>.free 를 만든다(내 세대만). 지우는 것은 내가 잡은 뒤 두 세대 넘게 지난 옛 파일뿐 — 가장 큰 번호는 늘 남는다.
//   주인 확인 — 넘길지는 시계로 정하지 않는다(시작 시각 비교 없음): pid 가 없으면 죽음. 30초 넘게 잡혀 있으면 그 pid 의 명령 줄을 OS 에 물어 「kokbar」 가 없으면
//     pid 재사용(다른 프로그램)으로 본다. 모르면(ps 없음 등) 살아 있다고 본다. 살아 있는 주인의 잠금은 넘보지 않는다 —
//     대신 KOKBAR_LOCK_TIMEOUT(초, 기본 120) 넘게 못 잡으면 그 세대 파일 경로를 담은 오류로 끝낸다(쓰기 실패를 삼키지 않는다).
//   예전 판(1.0.31 이하 Node)의 <sha1>.lock 폴더와는 서로 막지 않는다 — 한 기록 폴더에는 한 판 · 한 버전만.
const LOCK_LONG_MS = 30000;
const LOCK_TMP_MS = 600000;
function lockDirOf(file) {
    let key = path.resolve(file);
    if (WIN || process.platform === 'darwin') key = key.toLowerCase();
    return path.join(LOCK_ROOT, crypto.createHash('sha1').update(key).digest('hex').slice(0, 32) + '.gen');
}
function lockGens(dir) {
    const out = [];
    for (const n of fs.readdirSync(dir)) { const m = /^g(\d+)$/.exec(n); if (m) out.push(Number(m[1])); }
    return out.sort((a, b) => a - b);
}
function commandOf(pid, timeoutMs = 10000) {   // 그 pid 의 명령 줄 — 모르면 null
    try {
        const r = WIN
            ? spawnSync('powershell', ['-NoProfile', '-Command', `(Get-CimInstance Win32_Process -Filter "ProcessId=${pid}").CommandLine`], { encoding: 'utf8', timeout: timeoutMs })
            : spawnSync('ps', ['-o', 'command=', '-p', String(pid)], { encoding: 'utf8', timeout: timeoutMs });
        if (r.error || r.status !== 0) return null;
        const t = (r.stdout || '').trim();
        return t || null;
    } catch { return null; }
}
function pidAlive(pid) {
    if (!(pid > 0)) return false;
    try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; }
}
// g<n> 을 넘겨받아도 되나 — 풀렸거나 · 주인이 죽었거나 · pid 가 다른 프로그램에 재사용됐을 때만
function genOpen(dir, n, deadline = 0) {   // deadline(ms) — 명령 줄 조회도 그 안에서만. 살아 있는 콕바 주인은 아무리 묵어도 넘겨받지 않는다 (codex 4차 P1)
    const f = path.join(dir, 'g' + n);
    if (fs.existsSync(f + '.free')) return true;
    let pid, age;
    try { pid = Number(fs.readFileSync(f, 'utf8').trim().split(' ')[0]); age = Date.now() - fs.statSync(f).mtimeMs; } catch (e) {
        if (e.code === 'ENOENT') return false;   // 방금 치운 옛 세대 — 다시 본다
        throw e;
    }
    if (!(pid > 0)) return age > LOCK_LONG_MS;   // 내용을 못 읽으면(쓰는 도중 · 깨짐) 바로 넘겨받지 않는다 (사내 LLM 3차 P2)
    if (!pidAlive(pid)) return true;
    if (age > LOCK_LONG_MS) {
        const left = deadline ? deadline - Date.now() : null;
        if (left !== null && left < 500) return false;
        const cmd = commandOf(pid, left === null ? 10000 : Math.min(10000, left));
        if (cmd != null && !/kokbar/i.test(cmd)) return true;
    }
    return false;
}
function lockAcquire(dir, { waitS = null, deadline = 0 } = {}) {
    fs.mkdirSync(dir, { recursive: true });
    const me = `${process.pid} ${crypto.randomBytes(12).toString('hex')}`;
    const tmp = path.join(dir, 'tmp-' + me.split(' ')[1]);
    waitS = deadline ? Math.max(0, (deadline - Date.now()) / 1000) : (waitS ?? Math.max(1, Number(process.env.KOKBAR_LOCK_TIMEOUT) || 120));
    const limit = deadline || Date.now() + waitS * 1000;
    const tryLink = (target) => {   // 임시 파일을 새로 쓰고 link — 임시 파일을 남이 지웠으면(ENOENT) 다시
        for (;;) {
            fs.writeFileSync(tmp, me);
            try { fs.linkSync(tmp, target); return true; } catch (e) {
                if (e.code === 'EEXIST') return false;
                if (e.code !== 'ENOENT') throw e;
            } finally { try { fs.unlinkSync(tmp); } catch { /* 없음 */ } }
        }
    };
    for (let k = 0; ; k++) {
        const gens = lockGens(dir), top = gens.length ? gens[gens.length - 1] : 0;
        if ((deadline || k > 0) && Date.now() > limit) {   // 마감이 이미 지났으면 비어 있어도 잡지 않는다 (codex 5차 P2)   // 어느 길로 돌아와도(남이 먼저 잡아 진 경우 포함) 제한을 본다 (codex 1.0.32)
            const e = new Error(top
                ? `잠금을 ${waitS}초 동안 못 잡았다 — ${path.join(dir, 'g' + top)} 의 주인이 아직 살아 있다. 그 프로세스가 콕바가 아니면 이 파일 옆에 g${top}.free 를 만들면 풀린다`
                : `잠금을 ${waitS}초 동안 못 잡았다 — ${dir} 에서 다른 프로세스들과 계속 겨뤄 졌다`);
            e.code = deadline ? 'EKOKBARBUSY' : 'EKOKBARLOCK';   // 요청 마감(cid 잠금)이면 503 busy
            throw e;
        }
        if (top === 0 || genOpen(dir, top, deadline)) {
            if (deadline && Date.now() > limit) continue;   // 주인 확인에 시간이 걸려 마감이 지났다 — 맨 위에서 EKOKBARBUSY (codex 6차 P2)
            const mine = top + 1;
            if (tryLink(path.join(dir, 'g' + mine))) {
                const now = lockGens(dir);
                if (now[now.length - 1] === mine) {
                    for (const g of now) if (g < mine - 1) for (const x of ['g' + g, 'g' + g + '.free']) { try { fs.unlinkSync(path.join(dir, x)); } catch { /* 남이 치움 */ } }
                    for (const x of fs.readdirSync(dir)) {   // 죽은 사람이 남긴 임시 파일 — 잠금이 아니고, 산 사람은 몇 ms 만 둔다
                        if (!x.startsWith('tmp-')) continue;
                        try { if (Date.now() - fs.statSync(path.join(dir, x)).mtimeMs > LOCK_TMP_MS) fs.unlinkSync(path.join(dir, x)); } catch { /* 남이 치움 */ }
                    }
                    return mine;
                }
                // 이미 치운 옛 번호를 다시 만든 것(오래된 시야) — 내 것만 거두고 다시
                try { fs.unlinkSync(path.join(dir, 'g' + mine)); } catch { /* 없음 */ }
            }
            continue;
        }
        sleepMs(Math.min(25, 2 + k));
    }
}
let reqDeadline = 0;   // 지금 처리 중인 문의 요청의 마감(ms) — saveOnce 안의 파일 잠금도 여기까지만 (records.request_deadline, codex 5차 P2)
function withLock(file, fn) {
    const dir = lockDirOf(file);
    const n = lockAcquire(dir, { deadline: reqDeadline });
    try { return fn(); } finally { fs.writeFileSync(path.join(dir, 'g' + n + '.free'), ''); }
}
// records.locked(path, 'a+') 처럼 — 폴더를 만들고 파일이 없으면 빈 파일로 연 다음 잠근다
function lockedFile(p, mode, fn) {
    fs.mkdirSync(path.dirname(path.resolve(p)), { recursive: true });
    if (mode !== 'r+') fs.closeSync(fs.openSync(p, 'a'));
    else fs.closeSync(fs.openSync(p, 'r+'));
    return withLock(p, fn);
}

// ── urllib.parse 흉내 ────────────────────────────────────────────
const SCHEME_CHARS = /^[A-Za-z0-9+\-.]+$/;
function urlsplit(url) {
    url = String(url).replace(/^[\x00-\x20]+/, '').replace(/[\t\r\n]/g, '');
    let scheme = '', netloc = '', query = '', fragment = '';
    const i = url.indexOf(':');
    if (i > 0 && /^[A-Za-z]/.test(url[0]) && SCHEME_CHARS.test(url.slice(0, i))) {
        scheme = url.slice(0, i).toLowerCase();
        url = url.slice(i + 1);
    }
    if (url.slice(0, 2) === '//') {
        let delim = url.length;
        for (const c of '/?#') { const w = url.indexOf(c, 2); if (w >= 0) delim = Math.min(delim, w); }
        netloc = url.slice(2, delim);
        url = url.slice(delim);
        if ((netloc.includes('[') && !netloc.includes(']')) || (netloc.includes(']') && !netloc.includes('['))) throw new Error('Invalid IPv6 URL');
    }
    if (url.includes('#')) [url, fragment] = [url.slice(0, url.indexOf('#')), url.slice(url.indexOf('#') + 1)];
    if (url.includes('?')) [url, query] = [url.slice(0, url.indexOf('?')), url.slice(url.indexOf('?') + 1)];
    if (/[^\x00-\x7f]/.test(netloc)) {
        const n = netloc.replace(/[@:#?]/g, '');
        const n2 = n.normalize('NFKC');
        if (n !== n2 && /[/?#@:]/.test(n2)) throw new Error('netloc contains invalid characters under NFKC normalization');
    }
    return { scheme, netloc, path: url, query, fragment };
}
function urlparse(url) {                       // + ;params 떼기
    const u = urlsplit(url);
    let p = u.path;
    if (p.includes(';')) {
        const i = p.includes('/') ? p.indexOf(';', p.lastIndexOf('/')) : p.indexOf(';');
        if (i >= 0) p = p.slice(0, i);
    }
    return { ...u, path: p };
}
function unquote(s) {
    if (!s.includes('%')) return s;
    return s.replace(/[\x00-\x7f]+/g, (run) => {
        if (!run.includes('%')) return run;
        const bytes = [];
        const bits = run.split('%');
        for (const ch of Buffer.from(bits[0], 'latin1')) bytes.push(ch);
        for (const item of bits.slice(1)) {
            if (/^[0-9a-fA-F]{2}/.test(item)) { bytes.push(parseInt(item.slice(0, 2), 16)); for (const ch of Buffer.from(item.slice(2), 'latin1')) bytes.push(ch); }
            else { bytes.push(0x25); for (const ch of Buffer.from(item, 'latin1')) bytes.push(ch); }
        }
        return new TextDecoder('utf-8').decode(Buffer.from(bytes));
    });
}
function parseQs(qs) {                         // parse_qs → 열쇠마다 첫 값
    const d = new Map();
    if (!qs) return d;
    for (const nv of qs.split('&')) {
        if (!nv) continue;
        const j = nv.indexOf('=');
        if (j < 0) continue;
        const v = nv.slice(j + 1);
        if (!v.length) continue;
        const name = unquote(nv.slice(0, j).replace(/\+/g, ' '));
        if (!d.has(name)) d.set(name, unquote(v.replace(/\+/g, ' ')));
    }
    return d;
}

// ── 설정 (config.py) ─────────────────────────────────────────────
function defaultReleases() {
    if (path.basename(path.dirname(KOKBAR_ROOT)) === 'releases') return path.dirname(KOKBAR_ROOT);
    return path.join(KOKBAR_ROOT, 'releases');
}
function defaultForgeDir() {   // <콕바 폴더>/inbox — 없으면(git clone 한 배포판) 'off' (config.py default_forge_dir 와 같다)
    const d = path.join(path.dirname(defaultReleases()), 'inbox');
    try { if (fs.statSync(d).isDirectory()) return d; } catch (e) { /* 없음 */ }
    return 'off';
}

function findToml(start) {
    const env = process.env.KOKBAR_CONFIG;
    if (env) {
        const p = expanduser(env);
        return isFile(p) ? p : null;
    }
    let d = realpath(start || process.cwd());
    for (;;) {
        const f = pjoin(d, 'kokbar.toml');
        if (isFile(f)) return f;
        const up = path.dirname(d);
        if (up === d) return null;
        d = up;
    }
}

// 작은 TOML 해석기 — kokbar.toml 이 쓰는 꼴: [표] · [가.나] · 열쇠 = 문자열 · 정수 · 실수 · 참거짓 · 목록(여러 줄) · 인라인 표 · 주석
class TomlError extends Error {}
function parseToml(src) {
    const root = {};
    let cur = root, i = 0;
    const n = src.length;
    const fail = (m) => { const line = src.slice(0, i).split('\n').length; throw new TomlError(`${m} (줄 ${line})`); };
    const skipWs = () => { while (i < n && (src[i] === ' ' || src[i] === '\t')) i++; };
    const skipComment = () => { if (src[i] === '#') while (i < n && src[i] !== '\n') i++; };
    const skipAll = () => { for (;;) { skipWs(); skipComment(); if (src[i] === '\n' || src[i] === '\r') { i++; continue; } break; } };
    const eol = () => { skipWs(); skipComment(); if (src[i] === '\r') i++; if (i < n && src[i] !== '\n') fail('줄 끝이 아니다'); i++; };
    const key = () => {
        const parts = [];
        for (;;) {
            skipWs();
            if (src[i] === '"') parts.push(basic());
            else if (src[i] === "'") parts.push(literal());
            else {
                const m = /^[A-Za-z0-9_-]+/.exec(src.slice(i, i + 200));
                if (!m) fail('열쇠가 없다');
                parts.push(m[0]);
                i += m[0].length;
            }
            skipWs();
            if (src[i] === '.') { i++; continue; }
            return parts;
        }
    };
    const basic = () => {
        if (src.startsWith('"""', i)) {
            i += 3;
            if (src[i] === '\n') i++; else if (src.startsWith('\r\n', i)) i += 2;
            let o = '';
            for (;;) {
                if (i >= n) fail('문자열이 안 닫혔다');
                if (src.startsWith('"""', i)) { i += 3; while (src[i] === '"') { o += '"'; i++; } return o; }
                if (src[i] === '\\') {
                    if (/^\\[ \t]*\r?\n/.test(src.slice(i, i + 100))) { i++; while (/[ \t\r\n]/.test(src[i] || '')) i++; continue; }
                    o += esc();
                    continue;
                }
                o += src[i++];
            }
        }
        i++;
        let o = '';
        for (;;) {
            if (i >= n || src[i] === '\n') fail('문자열이 안 닫혔다');
            if (src[i] === '"') { i++; return o; }
            if (src[i] === '\\') { o += esc(); continue; }
            o += src[i++];
        }
    };
    const esc = () => {
        const e = src[i + 1];
        const map = { b: '\b', t: '\t', n: '\n', f: '\f', r: '\r', '"': '"', '\\': '\\', e: '\x1b' };
        if (e in map) { i += 2; return map[e]; }
        if (e === 'u' || e === 'U') {
            const len = e === 'u' ? 4 : 8;
            const h = src.slice(i + 2, i + 2 + len);
            if (!new RegExp(`^[0-9a-fA-F]{${len}}$`).test(h)) fail('\\u 가 틀렸다');
            i += 2 + len;
            return String.fromCodePoint(parseInt(h, 16));
        }
        fail('모르는 \\ 꼴');
    };
    const literal = () => {
        if (src.startsWith("'''", i)) {
            i += 3;
            if (src[i] === '\n') i++; else if (src.startsWith('\r\n', i)) i += 2;
            const j = src.indexOf("'''", i);
            if (j < 0) fail('문자열이 안 닫혔다');
            let o = src.slice(i, j);
            i = j + 3;
            while (src[i] === "'") { o += "'"; i++; }
            return o;
        }
        i++;
        const j = src.indexOf("'", i);
        if (j < 0 || src.slice(i, j).includes('\n')) fail('문자열이 안 닫혔다');
        const o = src.slice(i, j);
        i = j + 1;
        return o;
    };
    const value = () => {
        skipWs();
        const c = src[i];
        if (c === '"') return basic();
        if (c === "'") return literal();
        if (c === '[') {
            i++;
            const arr = [];
            for (;;) {
                skipAll();
                if (src[i] === ']') { i++; return arr; }
                arr.push(value());
                skipAll();
                if (src[i] === ',') { i++; continue; }
                if (src[i] === ']') { i++; return arr; }
                fail('목록이 틀렸다');
            }
        }
        if (c === '{') {
            i++;
            const t = {};
            skipWs();
            if (src[i] === '}') { i++; return t; }
            for (;;) {
                const k = key();
                if (src[i] !== '=') fail('= 가 없다');
                i++;
                setPath(t, k, value());
                skipWs();
                if (src[i] === ',') { i++; continue; }
                if (src[i] === '}') { i++; return t; }
                fail('인라인 표가 틀렸다');
            }
        }
        const rest = src.slice(i, i + 200);
        let m;
        if ((m = /^(true|false)(?![A-Za-z0-9_-])/.exec(rest))) { i += m[0].length; return m[1] === 'true'; }
        if ((m = /^[+-]?(inf|nan)/.exec(rest))) { i += m[0].length; return m[1] === 'nan' ? NaN : (m[0][0] === '-' ? -Infinity : Infinity); }
        if ((m = /^0x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*/.exec(rest))) { i += m[0].length; return parseInt(m[0].slice(2).replace(/_/g, ''), 16); }
        if ((m = /^0o[0-7](?:_?[0-7])*/.exec(rest))) { i += m[0].length; return parseInt(m[0].slice(2).replace(/_/g, ''), 8); }
        if ((m = /^0b[01](?:_?[01])*/.exec(rest))) { i += m[0].length; return parseInt(m[0].slice(2).replace(/_/g, ''), 2); }
        if ((m = /^[+-]?(?:0|[1-9](?:_?\d)*)(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?/.exec(rest)) && m[0] && !/^[\d:T-]/.test(rest.slice(m[0].length))) {
            i += m[0].length;
            return Number(m[0].replace(/_/g, ''));
        }
        fail('값을 못 읽었다');
    };
    const setPath = (t, keys, v) => {
        let o = t;
        for (const k of keys.slice(0, -1)) {
            if (!Object.prototype.hasOwnProperty.call(o, k)) Object.defineProperty(o, k, { value: {}, enumerable: true, writable: true, configurable: true });
            o = o[k];
            if (!isPlainObj(o)) fail('표가 아닌 것에 열쇠');
        }
        const last = keys[keys.length - 1];
        if (Object.prototype.hasOwnProperty.call(o, last)) fail(`열쇠가 겹친다: ${last}`);
        Object.defineProperty(o, last, { value: v, enumerable: true, writable: true, configurable: true });
    };
    while (i < n) {
        skipAll();
        if (i >= n) break;
        if (src[i] === '[') {
            if (src[i + 1] === '[') fail('[[표 목록]] 은 읽지 않는다');
            i++;
            const k = key();
            if (src[i] !== ']') fail('] 가 없다');
            i++;
            let o = root;
            for (const part of k) {
                if (!Object.prototype.hasOwnProperty.call(o, part)) Object.defineProperty(o, part, { value: {}, enumerable: true, writable: true, configurable: true });
                o = o[part];
                if (!isPlainObj(o)) fail('표가 아닌 것');
            }
            cur = o;
            eol();
            continue;
        }
        const k = key();
        if (src[i] !== '=') fail('= 가 없다');
        i++;
        setPath(cur, k, value());
        eol();
    }
    return root;
}
function loadToml(p) {
    if (!p) return {};
    const raw = fs.readFileSync(p);
    return parseToml(UTF8.decode(raw));
}

class Settings {
    static ENV = {
        port: 'KOKBAR_PORT', origins: 'KOKBAR_ORIGINS', dir: 'KOKBAR_DIR', project: 'KOKBAR_PROJECT', mode: 'KOKBAR_MODE',
        version: 'KOKBAR_VERSION', releases: 'KOKBAR_RELEASES', also: 'KOKBAR_ALSO', on_ask: 'KOKBAR_ON_ASK', asks_dir: 'KOKBAR_ASKS_DIR',
        notes: 'KOKBAR_NOTES', hook: 'KOKBAR_HOOK', forge_dir: 'KOKBAR_FORGE_DIR', on_forge: 'KOKBAR_ON_FORGE', sources: 'KOKBAR_SOURCES',
        sources_file: 'KOKBAR_SOURCES_FILE', server_logs: 'KOKBAR_SERVER_LOGS', server_log_lines: 'KOKBAR_SERVER_LOG_LINES',
        activity: 'KOKBAR_ACTIVITY', link: 'KOKBAR_LINK',
    };
    static PATHS = new Set(['dir', 'releases', 'asks_dir', 'notes', 'sources_file']);

    constructor(start) {
        this.path = findToml(start);
        this.data = loadToml(this.path);
        this.base = this.path ? path.dirname(this.path) : (start || process.cwd());
    }

    _toml(name, section) {
        if (section && isPlainObj(this.data[section]) && Object.prototype.hasOwnProperty.call(this.data[section], name)) return this.data[section][name];
        const v = Object.prototype.hasOwnProperty.call(this.data, name) ? this.data[name] : undefined;
        return isPlainObj(v) ? undefined : v;
    }

    get(name, arg, section, dflt) {
        if (!(arg === null || arg === undefined || arg === '' || (Array.isArray(arg) && !arg.length))) return arg;
        const env = process.env[Settings.ENV[name] || '-'];
        if (env) {
            if (name === 'origins' || name === 'sources' || name === 'server_logs') return env.split(',').map((o) => strip(o)).filter(Boolean);
            if (name === 'also') return env.split(';').map((x) => strip(x)).filter(Boolean);
            return env;
        }
        const v = this._toml(name, section);
        if (v !== undefined) {
            if (Settings.PATHS.has(name) && typeof v === 'string') {
                const e = expanduser(v);
                return isabs(e) ? e : realpath(pjoin(this.base, e));
            }
            return v;
        }
        return dflt;
    }
}

// ── 기록 (records.py) ────────────────────────────────────────────
const KINDS = ['요청', '답변', '질문', '기타', '업무'];   // 업무 (1.0.38) — 화면에 안 묶인 문의. 글로 추정하지 않는다(고를 때만)
const SAY_KINDS = ['진행', '완료', '질문', '안 함'];   // 안 함 (1.0.39) — records.py SAY_KINDS 와 같다
const MBOL = '(?<![^\\n])', MEOL = '(?![^\\n])';            // (?m) ^ · $
const KIND_LINE = new RegExp(`${MBOL}종류:[^\\n]*${MEOL}`, 'u');
const ANSWER_RE = new RegExp(`대답|답변${S}?(해|좀|을|달)|답${S}?해${S}?(줘|주)|알려${S}?(줘|주)|설명${S}?해${S}?(줘|주)`, 'u');
const DO_RE = new RegExp(`(줘|주세요|주라)|해야${S}?(돼|되|해|지)|하자|바꿔|맞춰|고쳐|넣어|없애|지워|만들어|추가해|진행해|처리해`, 'u');
const QUESTION_RE = new RegExp(`[?？]${S}*\\n?$|(야|나|까|니|냐|지|나요|까요|어요|죠)${S}*[.。]?${S}*\\n?$`, 'u');

function guessKind(request) {
    const t = strip(pyStr(request ?? ''));
    if (!t) return '요청';
    if (ANSWER_RE.test(t)) return '답변';
    if (DO_RE.test(t)) return '요청';
    const lines = splitlines(t).filter((l) => strip(l));
    if (QUESTION_RE.test(strip(lines[lines.length - 1]))) return '질문';
    return '요청';
}
function splitRequest(text) {
    const lines = text.split('\n');
    for (let i = 0; i < lines.length; i++) if (lines[i].startsWith('요청:')) return [lines.slice(0, i).join('\n'), lines.slice(i).join('\n')];
    return [text, ''];
}
function withKindLine(text, kind) {
    let [head, rest] = splitRequest(text);
    const line = `종류: ${kind}`;
    head = KIND_LINE.test(head) ? head.replace(KIND_LINE, () => line) : (head ? head + '\n' + line : line);
    return head + (rest ? '\n' + rest : '');
}

const ASK_HEAD = new RegExp(`^- \\[( |x|X)\\] (\\p{Nd}{4}-\\p{Nd}{2}-\\p{Nd}{2}) (\\p{Nd}{2}:\\p{Nd}{2})(?: · (${NS}+))?${S}*\\n?$`, 'u');
const ASK_KEYS = { 화면: 'screen', 주소: 'url', 폭: 'width', '열린 창': 'modal', '선택한 글자': 'selected', 출처: 'source_line', '보낸 곳': 'from_line' };
const FOLLOW_RE = new RegExp(`^(?:\\[카드 [^\\]]+\\]${S}*)?\\[(?:이어서|취소|완료|나중에) ([0-9a-f]+)\\]`, 'u');
const URL_HOST = new RegExp(`^[a-z][a-z0-9+.\\-]*://([^/?#${WS}]+)`, 'iu');
const PIN_MARKS = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳';

function originHost(url) {
    const m = URL_HOST.exec(strip(pyStr(url ?? '')));
    return m ? m[1].toLowerCase() : '';
}
function portOf(host) {
    const m = /:(\p{Nd}{1,5})\n?$/u.exec(pyStr(host ?? ''));
    return m ? m[1] : '';
}
function sourceText(label, origin) { return label && label !== origin ? `${label} · ${origin}` : origin; }
function splitSource(val) {
    const [label, sep, origin] = rpartition(strip(pyStr(val ?? '')), ' · ');
    return sep ? [strip(label), strip(origin)] : ['', strip(origin)];
}
function parentOf(request) {
    const m = FOLLOW_RE.exec(lstrip(pyStr(request ?? '')));
    return m ? m[1] : '';
}
function withSourceLines(text, source, sentFrom = '') {
    let [head, rest] = splitRequest(text);
    const isSrc = (l) => l.startsWith('출처:') || l.startsWith('보낸 곳:');
    if (head.split('\n').some(isSrc)) head = head.split('\n').filter((l) => !isSrc(l)).join('\n');
    const lines = [`출처: ${source}`].concat(sentFrom ? [`보낸 곳: ${sentFrom}`] : []);
    head = (head ? head + '\n' : '') + lines.join('\n');
    return head + (rest ? '\n' + rest : '');
}
function parseAsks(text) {
    const items = [];
    let cur = null;
    for (const line of splitlines(text)) {
        const m = ASK_HEAD.exec(line);
        if (m) {
            cur = { done: m[1] !== ' ', date: m[2], time: m[3], id: m[4] || '', lines: [] };
            items.push(cur);
        } else if (cur) cur.lines.push(line.startsWith('    ') ? line.slice(4) : strip(line));
    }
    return items.map(askFields);
}
// 업무 머리 줄 (1.0.38) — records.py WORK_LINE · work_head 와 같다. 정해진 자리([..] 줄 바로 다음) · 정해진 글 그대로일 때만 업무
const WORK_LINE = '업무: 화면에 안 묶인 일 — 짚은 곳 · 화면 상황은 붙이지 않았다. 아래 화면 · 주소는 보낸 곳(기록 찾기용)일 뿐 고칠 화면이 아니다';
function workHead(lines) {
    let rows = lines.map((l) => strip(l)).filter(Boolean).slice(0, 2);
    if (rows.length && rows[0].startsWith('[') && rows[0].endsWith(']')) rows = rows.slice(1);
    return rows.length > 0 && rows[0] === WORK_LINE;
}
const OPEN_MAX = 2000;   // records.py OPEN_MAX 와 같다
const CANCEL_RE = /^(?:\[카드 [^\]]+\]\s*)?\[취소 ([0-9a-f]+)\]/;
function askFields(it) {
    const lines = it.lines;
    while (lines.length && !strip(lines[lines.length - 1])) lines.pop();
    const out = {
        done: it.done, date: it.date, time: it.time, id: it.id, at: `${it.date} ${it.time}`, screen: '', url: '', width: '', modal: '',
        selected: '', pins: [], request: '', result: '', images: [], raw: lines.join('\n'), kind: '', kind_guess: false,
    };
    if (!out.id) out.id = 'at-' + it.date.replace(/-/g, '') + '-' + it.time.replace(/:/g, '');
    const extra = { source_line: '', from_line: '' };
    let mode = null, pin = null, kindSeen = false;
    const req = [], res = [];
    for (const ln of lines) {
        const top = !ln.startsWith(' ');
        const [key, sep, val] = partition(ln, ':');
        if (mode === 'request' && !(top && startsAny(ln, ['화면 사진:', '결과:', '처리:']))) { req.push(ln); continue; }
        if (mode === 'result' && strip(ln)) { res.push(strip(ln)); continue; }
        if (top && startsAny(ln, ['결과:', '처리:'])) {
            mode = 'result';
            res.push(strip(ln.slice(3)));
        } else if (top && ln.startsWith('종류:') && !req.length && !kindSeen) {
            mode = null;
            kindSeen = true;
            out.kind = strip(val);
        } else if (top && ln.startsWith('요청:')) {
            mode = 'request';
            req.push(lstrip(ln.slice(3)));
        } else if (top && ln.startsWith('화면 사진:')) {
            mode = 'images';
        } else if (top && (ln.startsWith('짚은 곳') || ln.startsWith('찍은 곳'))) {
            mode = 'pins';
            pin = null;
        } else if (mode === 'images' && strip(ln)) {
            out.images.push(strip(ln));
        } else if (mode === 'pins' && strip(ln)) {
            let s = strip(ln);
            const first = String.fromCodePoint(s.codePointAt(0));
            if (pin === null || (PIN_MARKS + '(').includes(first)) {
                pin = [];
                out.pins.push(pin);
                s = first !== '(' ? strip(lstrip(s, PIN_MARKS)) : s;
            }
            pin.push(s);
        } else if (top && sep && Object.prototype.hasOwnProperty.call(ASK_KEYS, key)) {
            mode = null;
            const f = ASK_KEYS[key];
            if (f in extra) extra[f] = strip(val); else out[f] = strip(val);
            if (key === '선택한 글자') out.selected = strip(out.selected, '"');
        }
    }
    out.request = strip(req.join('\n'));
    out.result = strip(res.filter(Boolean).join('\n'));
    if (workHead(lines)) { out.kind = '업무'; out.kind_guess = false; }
    else if (!KINDS.includes(out.kind)) { out.kind = guessKind(out.request); out.kind_guess = true; }
    out.pins = out.pins.map((p) => p.join('\n'));
    const [label, origin] = splitSource(extra.source_line);
    const [flabel, forigin] = splitSource(extra.from_line);
    out.source_set = !!origin;
    out.origin = origin || originHost(out.url);
    out.source = label;
    out.from = forigin || out.origin;
    out.from_label = flabel;
    out.parent = parentOf(out.request);
    out.pin_summary = out.pins.map((p) => p.split('\n').filter((l) => !startsAny(l, ['크기:', '요소:', '줄:'])).join(' · '));
    return out;
}
const key2 = (src, id) => JSON.stringify([src ?? '', id]);

function inheritSources(items, labelOf) {
    const by = new Map(items.map((x) => [key2(x.src || '', x.id), x]));
    const root = (x, depth = 0) => {
        if (x.source_set || !x.parent || depth > 8) return x;
        const p = by.get(key2(x.src || '', x.parent));
        return p ? root(p, depth + 1) : x;
    };
    for (const x of items) {
        const r = root(x);
        if (r !== x) { x.origin = r.origin; x.source = r.source; }
        if (labelOf) {
            x.source = x.source || labelOf(x.origin);
            x.from_label = x.from_label || labelOf(x.from);
        }
    }
    return items;
}
function sourceMatch(x, want) {
    want = strip(pyStr(want ?? '')).toLowerCase();
    if (!want) return true;
    const o = pyStr(x.origin ?? '').toLowerCase();
    return [o, portOf(o), pyStr(x.source ?? '').toLowerCase()].includes(want);
}
const DETAIL = /^(\p{Nd}+|[0-9a-f]{12,}|[0-9a-f-]{32,36})\n?$/iu;
function menuKey(url) {
    const u = strip(pyStr(url ?? ''));
    if (!u) return '';
    const p = u.includes('://') ? urlsplit(u).path : u.split('?')[0].split('#')[0];
    return '/' + p.split('/').filter((x) => x && !DETAIL.test(x)).join('/');
}
const squash = (t) => pyStr(t ?? '').replace(new RegExp(`${S}+`, 'gu'), '').toLowerCase();
function menus(items) {
    const by = new Map(items.map((x) => [key2(x.src || '', x.id), x]));
    for (const x of items) {
        let r = x, depth = 0;
        while (r.parent && depth < 8) {
            const p = by.get(key2(r.src || '', r.parent));
            if (!p) break;
            r = p;
            depth++;
        }
        x.menu = menuKey(r.url || '');
    }
}
function readHistory(folder, limit = null, kind = null, also = [], { source = null, labelOf = null, path: mpath = null, q = null, star = false, openOnly = false, ids = null } = {}) {
    let items = readAsks(folder);
    for (const [label, adir] of also) items = items.concat(readAsks(adir).map((x) => ({ ...x, src: label })));
    inheritSources(items, labelOf);
    items = sortBy(items, (x) => x.at, true);
    const gone = new Set();
    if (openOnly || ids !== null) for (const x of items) { const m = String(x.request).match(CANCEL_RE); if (m) gone.add(key2(x.src || '', m[1])); }
    const sources = new Map();
    for (const x of items) {
        const k = portOf(x.origin) || x.origin;
        if (!k) continue;
        if (!sources.has(k)) sources.set(k, { label: x.source, origin: x.origin, total: 0, open: 0 });
        const s = sources.get(k);
        s.label = s.label || x.source;
        s.total += 1;
        s.open += x.done ? 0 : 1;
    }
    if (source) items = items.filter((x) => sourceMatch(x, source));
    reads(items, folder, also);
    if (star) items = items.filter((x) => x.star);
    menus(items);
    const ms = new Map();
    for (const x of items) {
        if (x.menu) {
            if (!ms.has(x.menu)) ms.set(x.menu, { total: 0, open: 0 });
            const m = ms.get(x.menu);
            m.total += 1;
            m.open += x.done ? 0 : 1;
        }
    }
    if (mpath) {
        const want = menuKey(mpath);
        items = items.filter((x) => x.menu === want);
    }
    const words = pySplit(pyStr(q || '')).filter((w) => strip(w)).map(squash);
    if (words.length) {
        const said = new Map();
        const add = (src, r) => { const k = key2(src, dget(r, 'ask', '')); said.set(k, (said.get(k) || '') + ' ' + pyStr(dget(r, 'text', ''))); };
        for (const r of readNoteRows(folder)) add('', r);
        for (const [label, , ndir] of also) for (const r of readNoteRows(ndir)) add(label, r);
        items = items.filter((x) => {
            const hay = squash([x.request, x.screen || '', x.url || '', x.id, x.result || '', said.get(key2(x.src || '', x.id)) || ''].join(' '));
            return words.every((w) => hay.includes(w));
        });
    }
    const kinds = {};
    for (const k of KINDS) kinds[k] = { total: items.filter((x) => x.kind === k).length, open: items.filter((x) => x.kind === k && !x.done).length };
    if (KINDS.includes(kind)) items = items.filter((x) => x.kind === kind);
    let cut = false;
    if (openOnly) {   // 열린 것 전부 (1.0.38) — records.py read_history 의 open_only 와 같다
        items = items.filter((x) => !x.done && !gone.has(key2(x.src || '', x.id)) && !CANCEL_RE.test(String(x.request)));
        limit = OPEN_MAX;
        cut = items.length > OPEN_MAX;
    }
    if (ids !== null) { const want = new Set(ids); items = items.filter((x) => want.has(x.id)).map((x) => ({ ...x, canceled: gone.has(key2(x.src || '', x.id)) })); limit = null; }
    const out = { total: items.length, open: items.filter((x) => !x.done).length, kinds, sources, menus: ms, items: limit ? items.slice(0, limit) : items };
    if (openOnly) { out.open_only = true; out.truncated = cut; }
    const links = readCardLinks(folder);
    if (links.size) {   // 카드 칩 (link 1) — records.py read_history 와 같다. 이 폴더 문의만
        for (const x of out.items) if (!x.src && x.id && links.has(x.id)) x.card = links.get(x.id);
    }
    return out;
}
// ── 카드 짝 (link 1, 2026-12-04) — records.py read_card_links 와 같다 ──
const CARD_LINKS = 'card-links.json';
const CARD_KEYS = [['card', 80], ['state', 40], ['title', 200], ['at', 40]];
function readCardLinks(folder) {
    let raw;
    try { raw = loads(readText(pjoin(folder, CARD_LINKS)), true); } catch { return new Map(); }
    const out = new Map();
    if (!(raw instanceof Map)) return out;
    for (const [k, v] of raw) {
        if (!(v instanceof Map) || typeof v.get('card') !== 'string' || !strip(v.get('card'))) continue;
        const row = {};
        for (const [c, n] of CARD_KEYS) row[c] = typeof v.get(c) === 'string' ? cpSlice(v.get(c), n) : '';
        out.set(k, row);
    }
    return out;
}
// ── 업무 사건 피드 (1.0.39) — records.py ended_work · sync_events · read_events 와 같다. 규칙표 docs/work-notify.md ──
const EVENTS = 'events.jsonl', EVENTS_PAGE = 500;
const HUMAN_BY = ['bar', 'inbox'];
const MARK_DONE_RE = new RegExp(`^(?:\\[카드 [^\\]]+\\]${S}*)?\\[완료 ([0-9a-f]+)\\]`, 'u');
const CTRL_RE = new RegExp(`^(?:\\[카드 [^\\]]+\\]${S}*)?\\[(완료|나중에|취소) [0-9a-f]+\\]`, 'u');
const WHAT_HEAD = new RegExp(`^무엇${S}*[:：]${S}*`, 'u');
function workWhat(request) {
    const line = splitlines(pyStr(request || '')).map((l) => strip(l)).find((l) => l) || '';
    return cpSlice(line.replace(WHAT_HEAD, ''), 80);
}
function endedWork(folder, have = new Set(), now = null) {
    const items = readAsks(folder);
    const canceled = new Map(), marks = new Map();
    for (const x of items) {
        let m = String(x.request).match(CANCEL_RE);
        if (m) canceled.set(m[1], x.at);
        m = String(x.request).match(MARK_DONE_RE);
        if (m) marks.set(m[1], x.at);
    }
    const lastEnd = new Map();   // 마지막 끝 답이 이긴다 (records.py 와 같다)
    for (const r of readNoteRows(folder)) {
        const a = pyStr(truthy(dget(r, 'ask')) ? dget(r, 'ask') : '');
        const k = dget(r, 'kind');
        if (a && (k === '완료' || k === '안 함')) lastEnd.set(a, r);
    }
    const st = now || stamp(new Date());
    const outEv = [];
    items.slice().reverse().forEach((x, i) => {   // 적힌 차례 — 같은 시각이면 이 차례로 (records.py 와 같다)
        if (x.kind !== '업무' || have.has(x.id) || CTRL_RE.test(String(x.request))) return;
        const n = lastEnd.get(x.id);
        let ev;
        if (canceled.has(x.id)) ev = [canceled.get(x.id), '취소', 'human', ''];
        else if (n !== undefined) {
            const by = pyStr(truthy(dget(n, 'by')) ? dget(n, 'by') : '');
            ev = [pyStr(truthy(dget(n, 'ts')) ? dget(n, 'ts') : st), dget(n, 'kind'), HUMAN_BY.includes(by) ? 'human' : 'session', by];
        } else if (x.done) ev = [st, '완료', 'unknown', ''];
        else if (marks.has(x.id)) ev = [marks.get(x.id), '완료', 'human', 'mark'];
        else return;
        outEv.push([ev[0], i, { ts: ev[0], ask: x.id, end: ev[1], who: ev[2], by: ev[3], what: workWhat(x.request) }]);
    });
    return outEv.map((e) => e[2]);   // asks.md 에 적힌 차례 (records.py 와 같다)
}
function syncEvents(folder, now = null) {
    const p = pjoin(folder, EVENTS);
    return lockedFile(p, 'a+', () => {
        const raw = readText(p);
        const lines = raw.split('\n');   // 줄 바꿈만 — records.py 와 같다
        let epoch = null, head = null;
        const rows = [];
        try { head = lines[0] ? loads(lines[0]) : null; } catch { head = null; }
        if (isPlainObj(head) && typeof head.epoch === 'string' && !('seq' in head)) {
            epoch = head.epoch;
            for (const line of lines.slice(1)) {
                let row;
                try { row = loads(line); } catch { continue; }
                if (isPlainObj(row) && Number.isInteger(row.seq)) rows.push(row);
            }
        }
        // 끝에 개행 없는 줄(쓰다 끊김) — 먼저 줄을 끊는다 (records.py 와 같다)
        let write = raw && !raw.endsWith('\n') ? '\n' : '';
        if (epoch === null) {
            epoch = hex(12);
            writeText(p, '');
            write = dumps({ epoch, v: 1 }) + '\n';
        }
        let last = rows.reduce((m, r) => Math.max(m, r.seq), 0);
        for (const ev of endedWork(folder, new Set(rows.map((r) => pyStr(r.ask))), now)) {
            last += 1;
            const row = { seq: last, ...ev };
            rows.push(row);
            write += dumps(row) + '\n';
        }
        if (write) appendText(p, write);
        return [epoch, rows];
    });
}
function readEvents(folder, since = null, limit = EVENTS_PAGE, now = null) {
    const [epoch, rows] = syncEvents(folder, now);
    const last = rows.reduce((m, r) => Math.max(m, r.seq), 0);
    const ev = since !== null ? rows.filter((r) => r.seq > since) : [];
    return { ok: true, epoch, last, events: ev.slice(0, limit), more: ev.length > limit };
}

function askChain(folder, askId, src = '', also = [], depth = 8) {
    let items = readAsks(folder).map((x) => ({ ...x, src: '' }));
    let notes = readNoteRows(folder).map((r) => ({ r, src: '' }));
    for (const [label, adir, ndir] of also) {
        items = items.concat(readAsks(adir).map((x) => ({ ...x, src: label })));
        notes = notes.concat(readNoteRows(ndir).map((r) => ({ r, src: label })));
    }
    const by = new Map(items.map((x) => [key2(x.src, x.id), x]));
    let cur = by.get(key2(src || '', askId));
    if (!cur) return null;
    const said = new Map();
    for (const { r, src: s } of notes) {
        const a = dget(r, 'ask', undefined);
        if (truthy(a)) {
            const k = key2(s, a);
            if (!said.has(k)) said.set(k, []);
            said.get(k).push(r);
        }
    }
    const chain = [], seen = new Set([cur.id]);
    while (cur.parent && chain.length < depth) {
        const p = by.get(key2(cur.src, cur.parent));
        if (!p || seen.has(p.id)) break;
        seen.add(p.id);
        const rows = sortBy(said.get(key2(p.src, p.id)) || [], (r) => pyStr(dget(r, 'ts', '')));
        const last = rows.length ? rows[rows.length - 1] : null;
        const answer = last ? { kind: pyStr(dget(last, 'kind', '')), text: pyStr(dget(last, 'text', '')), ts: pyStr(dget(last, 'ts', '')) }
            : (p.result ? { kind: '완료', text: p.result, ts: '' } : null);
        chain.push({ id: p.id, src: p.src, at: p.at, screen: p.screen, url: p.url, kind: p.kind, request: p.request, done: p.done, images: p.images, answer, notes: rows.length });
        cur = p;
    }
    chain.reverse();
    return chain;
}
function readAsks(folder) {
    let items;
    try { items = parseAsks(readText(pjoin(folder, 'asks.md'))); } catch (e) {
        if (e.code !== 'ENOENT') throw e;
        items = [];
    }
    return items.reverse();
}
function readNotes(folder, limit = 500, also = []) {
    let rows = readNoteRows(folder);
    for (const [label, , ndir] of also) rows = rows.concat(readNoteRows(ndir).map((r) => addKey(r, 'src', label)));
    if (also.length) rows = sortBy(rows, (r) => pyStr(dget(r, 'ts', '')));
    return rows.slice(-limit);
}
function addKey(r, k, v) {                    // dict(r, k=v)
    if (r instanceof Map) { const m = new Map(r); m.set(k, v); return m; }
    const o = {};
    for (const [a, b] of dentries(r)) Object.defineProperty(o, a, { value: b, enumerable: true, writable: true, configurable: true });
    Object.defineProperty(o, k, { value: v, enumerable: true, writable: true, configurable: true });
    return o;
}
function readNoteRows(folder) {
    const p = pyStr(folder).endsWith('.jsonl') ? folder : pjoin(folder, 'notes.jsonl');
    let text;
    try { text = readText(p); } catch (e) {
        if (e.code === 'ENOENT') return [];
        throw e;
    }
    const outRows = [];
    for (const line of text.split('\n')) {
        let row;
        try { row = loads(line); } catch { continue; }
        if (isDict(row)) outRows.push(row);
    }
    return outRows;
}

const READS = 'reads.json', STARS = 'stars.json';
function readJsonDict(p) {                    // 없거나 깨졌으면 null
    let t;
    try { t = withLock(p, () => readText(p)); } catch (e) { if (e.code === 'EKOKBARLOCK' || e.code === 'EKOKBARBUSY') throw e; return null; }   // 잠금 시간 초과는 삼키지 않는다 (claude 1.0.32)
    try { return loads(t, true); } catch { return null; }
}
function readMarks(folder) {
    const d = readJsonDict(pjoin(folder, READS));
    return d instanceof Map ? new Map([...d].map(([k, v]) => [k, pyStr(v)])) : new Map();
}
function updateJsonDict(p, fn) {               // locked(a+) → 읽고 → fn → 비우고 다시 쓰기
    return lockedFile(p, 'a+', () => {
        let d;
        try { d = loads(readText(p) || '{}', true); } catch { d = new Map(); }
        if (!(d instanceof Map)) d = new Map();
        const r = fn(d);
        if (r === false) return false;
        writeText(p, dumps(d, { indent: 0 }));
        return true;
    });
}
function markRead(folder, ids, now) {
    ids = ids.filter(truthy).map(pyStr);
    if (!ids.length) return [];
    now = now || stamp(new Date());
    let added = [];
    updateJsonDict(pjoin(folder, READS), (d) => {
        // kokbar_watch(Python MCP)가 남긴 「답 전」 표 — 다른 쪽이 읽으면 빼서, watch 가 취소돼도 되돌리지 않게 (records.py mark_read 와 같다, 1.0.39 게이트 3차)
        const hp = pjoin(folder, 'reads.hold.json');
        let h = null;
        try { h = loads(readText(hp), true); } catch { h = null; }
        if (h instanceof Map && ids.some((i) => h.has(i))) {
            for (const i of ids) h.delete(i);
            if (h.size) writeText(hp, dumps(h, { indent: 0 })); else { try { fs.unlinkSync(hp); } catch {} }
        }
        added = ids.filter((i) => !d.has(i));
        if (!added.length) return false;
        for (const i of added) d.set(i, now);
        return true;
    });
    return added;
}
function starMarks(folder) {
    const d = readJsonDict(pjoin(folder, STARS));
    return d instanceof Map ? new Map([...d].map(([k, v]) => [k, truthy(v)])) : new Map();
}
function setStar(folder, askId, on) { updateJsonDict(pjoin(folder, STARS), (d) => { d.set(pyStr(askId), !!on); }); }
function starOf(stars, item, depth = 0) {
    if (stars.has(item.id)) return stars.get(item.id);
    const parent = item.parent || parentOf(item.request || '');
    if (parent && depth < 5) return starOf(stars, { id: parent }, depth + 1);
    return false;
}
function reads(items, folder, also = []) {
    const marks = new Map([['', readMarks(folder)]]);
    const stars = new Map([['', starMarks(folder)]]);
    for (const [label, adir] of also) { marks.set(label, readMarks(adir)); stars.set(label, starMarks(adir)); }
    for (const x of items) {
        const t = (marks.get(x.src || '') || new Map()).get(x.id);
        if (t) x.read = t;
        if (starOf(stars.get(x.src || '') || new Map(), x)) x.star = true;
    }
}

function newAskId() { return hex(12); }
// 보낸 문의 한 건의 이름표 cid (1.0.37) — records.py 의 valid_cid · cid_ask · remember_cid 와 같은 cids.json 꼴([[cid, id], …], 최근 500)
const CIDS = 'cids.json', CID_RE = /^[A-Za-z0-9_-]{8,64}$/, CID_KEEP = 500;
function validCid(cid) { return typeof cid === 'string' && CID_RE.test(cid); }
// cids.lock/ (1.0.37, codex 검토 1~3차) — 기록 폴더 안의 세대 잠금 폴더. 위 lockAcquire 를 그대로 쓰고 records.py 의 _gen_acquire 가
//   같은 규칙 · 같은 파일(g<n> · g<n>.free)을 따라 두 판이 서로를 막는다. 「비교한 뒤 지우기」 가 없다 — 죽은 잠금도 다음 번호로 넘겨받는다
const CID_LOCK = 'cids.lock';
const REQ_BUDGET_MS = 12000;   // 문의 요청 하나의 마감(시작 + 12초) — 모든 대기가 여기까지만, 막대 fetch 15초 안 (records.REQ_BUDGET, codex 4차 P2)
function genMine(dir, n) {   // 내 세대가 아직 맨 위이고 풀리지 않았나
    const gens = lockGens(dir);
    return gens.length > 0 && gens[gens.length - 1] === n && !fs.existsSync(path.join(dir, 'g' + n + '.free'));
}
function cidLost(folder, cid, askId, where) {
    err(`cid 잠금 세대를 ${where} 남에게 넘겼다 — ${cid} (${askId}) 를 쓰지 않고 cid 표를 다시 본다\n`);
    const prev = cidAsk(folder, cid);
    if (prev) return { id: prev, dup: true };
    const e = new Error(`${cid}: 저장하는 사이 cids.lock 을 잃었고 cid 표에도 없다`);
    e.code = 'EKOKBARLOST';
    throw e;
}
function dropShots(ask) {   // asks.md 에 쓰기 전에 그만둔 문의의 사진 — 이번에 쓴 파일만 지운다 (claude P3)
    for (const p of [...((ask && ask.images) || []), ...(ask && ask.server_log ? [ask.server_log] : [])]) { try { fs.unlinkSync(p); } catch { /* 없음 */ } }   // 서버 로그 꼬리 txt (1.0.41) 도
}
// 같은 cid 는 한 번만 저장 — records.save_once 와 같다. prepare() → 문의(사진만 쓰고 asks.md 에 안 씀), commit(ask) → asks.md 에 씀,
// after(ask) → 별표 · 초안 지우기(실패해도 stderr 만). 모든 잠금은 deadline 까지만 — 넘으면 EKOKBARBUSY
function saveOnce(folder, cid, prepare, commit, deadline = 0, after = null) {
    deadline = deadline || Date.now() + REQ_BUDGET_MS;
    const before = reqDeadline;
    reqDeadline = deadline;
    let ask = null, done = false;
    try {
        try {
            if (!cid) {
                ask = prepare();
                commit(ask);
                done = true;
            } else {
                const dir = pjoin(folder, CID_LOCK);
                const n = lockAcquire(dir, { deadline });
                try {
                    const prev = cidAsk(folder, cid);
                    if (prev) return { id: prev, dup: true };
                    ask = prepare();
                    if (!genMine(dir, n)) return cidLost(folder, cid, ask.id, 'asks.md 에 쓰기 전에');
                    commit(ask);
                    done = true;
                    if (!genMine(dir, n)) return cidLost(folder, cid, ask.id, 'cid 기록 전에');
                    try { rememberCid(folder, cid, ask.id); } catch (e) {   // 문의는 이미 저장됐다 — 응답은 성공, 대신 삼키지 않고 알린다
                        err(`cid 이력을 쓰지 못했다(같은 cid 를 다시 보내면 또 저장된다) ${cid} → ${ask.id}: ${pyErrRepr(e)}\n`);
                    }
                } finally { fs.writeFileSync(path.join(dir, 'g' + n + '.free'), ''); }
            }
        } finally { if (!done) dropShots(ask); }
        if (after) {
            try { after(ask); } catch (e) {
                if (!e || !e.code) throw e;   // 파일 오류 · 잠금 마감(EKOKBARBUSY) 만 stderr — records 의 OSError · LockBusy 와 같다
                err(`문의 ${ask.id} 는 저장했지만 덧일(별표 · 초안 지우기)을 못 했다: ${pyErrRepr(e)}\n`);
            }
        }
        return ask;
    } finally { reqDeadline = before; }
}
function cidRows(folder) {   // 깨져 있으면 덮어쓰지 않게 cids.json.bad-<시각> 으로 옮겨 두고 stderr 에 한 줄
    const p = pjoin(folder, CIDS);
    let raw;
    try { raw = readText(p); } catch (e) {
        if (e.code === 'ENOENT') return [];
        err(`cid 이력 ${p} 을 읽지 못했다 — 이번 문의는 중복을 못 막는다: ${pyErrRepr(e)}\n`);
        return [];
    }
    if (!strip(raw)) return [];
    let rows;
    try { rows = loads(raw); } catch { rows = undefined; }
    if (!Array.isArray(rows)) {
        const t = stamp(new Date(), 'compact');
        let bad = `${p}.bad-${t}`;
        for (let n = 2; exists(bad); n++) bad = `${p}.bad-${t}-${n}`;
        fs.renameSync(p, bad);
        err(`cid 이력 ${p} 이 깨져 ${basename(bad)} 로 옮겨 두고 새로 시작한다\n`);
        return [];
    }
    return rows.filter((r) => Array.isArray(r) && r.length === 2 && r.every((x) => typeof x === 'string'));
}
function cidAsk(folder, cid) {   // saveOnce 의 cids.lock 안에서 부른다
    const hit = cidRows(folder).reverse().find((r) => r[0] === cid);
    return hit ? hit[1] : null;
}
function rememberCid(folder, cid, askId) {   // 임시 파일에 쓰고 rename — 반쯤 쓴 파일이 남지 않게 (saveOnce 의 cids.lock 안에서)
    const p = pjoin(folder, CIDS);
    const rows = cidRows(folder).filter((r) => r[0] !== cid);
    rows.push([cid, pyStr(askId)]);
    const tmp = `${p}.tmp-${hex(12)}`;
    try {
        writeText(tmp, dumps(rows.slice(-CID_KEEP)));
        fs.renameSync(tmp, p);
    } catch (e) {
        try { fs.unlinkSync(tmp); } catch { /* 없음 */ }
        throw e;
    }
}
// /about 의 forge_updates (1.0.37) — forge 폴더의 열린 「콕바 업데이트 해줘」 문의, 최신부터
const UPDATE_ASK = /^콕바 업데이트 해줘/, SCRIPT_LINE = /^스크립트:[ \t]*(.*)$/m, SCRIPT_TAIL = ' (뒤 ?·# 값 생략)';
function scriptKey(s) {   // 「 (뒤 ?·# 값 생략)」 꼬리를 떼고 첫 ? 또는 # 앞까지 (receiver.script_key 와 같다)
    s = strip(s || '');
    if (s.endsWith(SCRIPT_TAIL)) s = s.slice(0, -SCRIPT_TAIL.length);
    return strip(s.split(/[?#]/)[0]);
}
function forgeUpdates(folder, script = '') {   // 이 스크립트의 것만 — script 가 없으면 빈 목록(남의 프로젝트 요청을 보이지 않게, claude 검토 P3)
    const key = scriptKey(script);
    if (!folder || !key) return [];
    const out = [];
    for (const x of readAsks(folder)) {
        if (x.done || !UPDATE_ASK.test(x.request)) continue;
        const m = SCRIPT_LINE.exec(x.raw), val = m ? strip(m[1]) : '';
        if (scriptKey(val) === key) out.push({ id: x.id, at: x.at, script: val });
    }
    return out;
}
function saveShots(folder, decoded, now, askId = '') {
    const shots = [];
    const shotDir = pjoin(folder, 'asks');
    const st = stamp(now, 'compact') + (askId ? `-${askId}` : '');
    decoded.forEach(([ext, raw], i) => {
        fs.mkdirSync(shotDir, { recursive: true });
        let n = 1, fd, p;
        for (;;) {
            const name = n === 1 ? `${st}-${i + 1}.${ext}` : `${st}-${i + 1}-${n}.${ext}`;
            p = pjoin(shotDir, name);
            try { fd = fs.openSync(p, 'wx', 0o644); break; } catch (e) {
                if (e.code !== 'EEXIST') throw e;
                n++;
            }
        }
        try { fs.writeSync(fd, raw); } finally { fs.closeSync(fd); }
        shots.push(p);
    });
    return shots;
}
const RESERVED_HEADS = ['화면 사진:', '결과:', '처리:', '서버 로그:', '서버 로그 없음:'];   // 서버 로그 (1.0.41)
const LINE_BREAKS = /\r\n|[\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]/g;
const LINE_BREAK_RUNS = /(?:\r\n|[\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029])+/g;
function cleanText(text) { return pyStr(text || '').replace(LINE_BREAKS, '\n'); }
function oneLine(text) { return pyStr(text || '').replace(LINE_BREAK_RUNS, ' '); }
// ── 서버 로그 꼬리 (serverlog.py, 1.0.41) — 같은 바이트. 설명은 serverlog.py 머리
const SL = { MAX_READ: 256 * 1024, MAX_LINE: 2000, MAX_FILE_OUT: 64 * 1024, DEFAULT_LINES: 80, MAX_LINES: 400, BEFORE_MS: 60000, AFTER_MS: 10000 };
// 가림 (1.0.41 r4) — serverlog.py 와 같은 줄 전체 규칙 · 같은 바이트. 설명은 serverlog.py
const SL_SECRET_ANY = /token|secret|passw|pwd|auth|cookie|session|credential|signature|api[-_]?key|access[-_]?key|private[-_]?key|remember[-_]|-key[ \t]*[:=]|비밀번호|비번|암호|패스워드|토큰|인증키/i;   // 한국어 비밀 이름 (r45 F208)
const SL_OPEN_END = /(?:=>|[:=({[]|\bArray)[ \t]*$/;
const SL_MASKED = '*** (비밀 이름이 있어 줄을 가림)', SL_MASKED_CONT = '*** (앞 비밀 이름 줄에 이어진 값이라 가림)', SL_BLOCK_MAX = 20;
const SL_BLANK = /[^ \t\r\n\f\v]/;   // 덤프 블록의 빈 줄 판정 (r45 F205) — serverlog.BLANK 와 같은 집합, 이 글자 아닌 것이 하나라도 있으면 빈 줄 아님
const SL_SEP = '[ \\t.,_/\\-]{1,3}';   // 카드 묶음 사이 (r45 F206) — serverlog._SEP
const SL_SOFT = [   // serverlog.py SOFT 와 같은 차례 · 같은 식
    [/([?&](?:[\w-]*(?:token|key|secret|pass(?:word)?|auth|session|sig|code|email|phone|tel)[\w-]*))=([^&#"]*)/gi, '$1=***'],
    [/(Bearer[ \t]+)[\w.~+/=-]+/gi, '$1***'],
    [/\b([a-z][a-z0-9+.\-]*:\/\/[^ \t\r\n\f\v:/@]*:)[^ \t\r\n\f\v/@]+@/gi, '$1***@'],   // DSN 비밀번호 (r45 F208)
    [/[\w.+-]+(?:@|%40|＠)[\w-]+\.[\w.-]+/gi, '***@***'],
    // 1.0.42 F202 — 주민등록번호 · 카드(4-4-4-3 · 4-4-4-4 · 19자리 · 뒤 하이픈 · Amex 4-6-5, r45 F206) · 휴대전화(괄호 꼴, F207) · 긴 숫자(5자리 이상, 진짜 시각 뒤 9자리까지 소수 초만 남김, R1)
    [/(?<![\d-])\d{6}-\d{7}(?![\d-])/g, '***'],
    [/(?<!\d)(?:\+?82[-. ]?(?:\(0\)[-. ]?)?|\(0(?=1[016789]\))|0)1[016789]\)?[-. ]?\d{3,4}[-. ]?\d{4}(?!\d)/g, '***'],   // 휴대전화 — 카드보다 먼저 (r45)
    [new RegExp('(?<!\\d)\\d{4}(?:' + SL_SEP + '\\d{4}){2}' + SL_SEP + '\\d{3,4}(?:-\\d{1,3})?(?!\\d)', 'g'), '***'],
    [new RegExp('(?<!\\d)\\d{4}' + SL_SEP + '\\d{6}' + SL_SEP + '\\d{5}(?!\\d)', 'g'), '***'],
    [/(?<!\d)(?!(?<=(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d[.,:])\d{5,9}(?!\d))\d{5,}/g, '***'],
];
const SL_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const SL_ISO = /(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})/, SL_CLF = /(\d{2})\/(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\/(\d{4}):(\d{2}):(\d{2}):(\d{2})/;
function slSoft(t) { for (const [rx, to] of SL_SOFT) t = t.replace(rx, to); return t; }
const slIndent = (line) => line.length - line.replace(/^[ \t]+/, '').length;
function slMask(line) {   // serverlog.mask
    if (SL_SECRET_ANY.test(line)) return line.slice(0, slIndent(line)) + SL_MASKED;
    return slSoft(line);
}
function slMaskLines(lines) {   // serverlog.mask_lines
    const out = [];
    let base = null, left = 0;
    for (const line of lines) {
        if (base !== null && left > 0 && SL_BLANK.test(line) && slIndent(line) > base) { out.push(line.slice(0, slIndent(line)) + SL_MASKED_CONT); left--; continue; }
        base = null;
        if (SL_SECRET_ANY.test(line)) {
            out.push(line.slice(0, slIndent(line)) + SL_MASKED);
            if (SL_OPEN_END.test(line)) { base = slIndent(line); left = SL_BLOCK_MAX; }
            continue;
        }
        out.push(slSoft(line));
    }
    return out;
}
function slClampLines(n) {
    const v = typeof n === 'number' ? (Number.isFinite(n) ? Math.trunc(n) : null) : pyInt(n);
    if (v === null || v === undefined) return SL.DEFAULT_LINES;
    return Math.max(1, Math.min(SL.MAX_LINES, v));
}
function slProjectRoot(asksDir, tomlDir) {
    const d = realpath(abspath(expanduser(asksDir)));
    if (tomlDir) { const t = realpath(pyStr(tomlDir)); if (d === t || d.startsWith(t + '/')) return t; }
    let p = d;
    for (;;) {
        if (exists(pjoin(p, '.git'))) return p;
        const up = dirname(p);
        if (up === p) break;
        p = up;
    }
    return dirname(d);
}
const slInside = (p, root) => p === root || p.startsWith(root + '/');
function slGlobRe(name) {
    let out = '';
    for (const ch of name) out += ch === '*' ? '[^/]*' : ch === '?' ? '[^/]' : ch.replace(/[\\^$.*+?()[\]{}|\/]/g, '\\$&');
    return new RegExp('^' + out + '$', 'u');
}
function slResolve(spec, root) {
    let p = expanduser(pyStr(spec));
    if (!isabs(p)) p = pjoin(root, p);
    p = path.normalize(p);
    if (p.length > 1 && p.endsWith('/')) p = p.slice(0, -1);
    const folder = dirname(p), name = basename(p);
    if (name.includes('*') || name.includes('?')) {
        if (!slInside(realpath(folder), root)) return [null, '프로젝트 폴더 밖'];
        let cands = [];
        try { const rx = slGlobRe(name); cands = fs.readdirSync(folder).filter((n) => rx.test(n)).map((n) => pjoin(folder, n)); } catch { cands = []; }
        cands = cands.filter((c) => isFile(c));
        if (!cands.length) return [null, '파일 없음'];
        const key = (c) => fs.statSync(c, { bigint: true }).mtimeNs;
        p = cands.reduce((a, b) => { const ka = key(a), kb = key(b); return kb > ka || (kb === ka && b > a) ? b : a; });
    }
    const real = realpath(p);
    if (!slInside(real, root)) return [null, '프로젝트 폴더 밖'];
    if (!isFile(real)) return [null, '파일 없음'];
    if (fs.statSync(real).size === 0) return [null, '비어 있음(회전된 듯)'];
    return [real, ''];
}
function slCheck(specs, root) { return specs.map((s) => [s, ...slResolve(s, root)]); }
function slStampMs(line) {
    let y, mo, d, h, mi, s, m = SL_ISO.exec(line);
    if (m) [y, mo, d, h, mi, s] = m.slice(1).map(Number);
    else {
        m = SL_CLF.exec(line);
        if (!m) return null;
        d = +m[1]; mo = SL_MONTHS.indexOf(m[2]) + 1; y = +m[3]; h = +m[4]; mi = +m[5]; s = +m[6];
    }
    if (y < 1 || mo < 1 || mo > 12 || h > 23 || mi > 59 || s > 59 || d < 1) return null;   // datetime(...) 의 ValueError 와 같은 칸
    const t = new Date(2000, 0, 1, 0, 0, 0, 0);
    t.setFullYear(y, mo - 1, d);
    if (t.getFullYear() !== y || t.getMonth() !== mo - 1 || t.getDate() !== d) return null;
    t.setHours(h, mi, s, 0);
    return t.getTime();
}
function slIsBinary(data) {   // serverlog._is_binary
    if (!data.length) return false;
    if (data.includes(0)) return true;
    let bad = 0;
    for (const c of data) if ((c < 32 && c !== 9 && c !== 10 && c !== 13 && c !== 27) || c === 127) bad++;
    return bad * 10 > data.length;
}
class SlBinary extends Error {}
function slReadTail(p) {   // → [줄, 긴 줄 여부]
    const size = fs.statSync(p).size, start = Math.max(0, size - SL.MAX_READ);
    const fd = fs.openSync(p, 'r');
    let data;
    try { const buf = Buffer.alloc(Math.min(SL.MAX_READ, size - start)); const n = fs.readSync(fd, buf, 0, buf.length, start); data = buf.subarray(0, n); } finally { fs.closeSync(fd); }
    if (slIsBinary(data)) throw new SlBinary();
    let longLine = false;
    if (start > 0) {
        const i = data.indexOf(0x0a);
        const rest = i >= 0 ? data.subarray(i + 1) : Buffer.alloc(0);
        let k = rest.length;   // rest.strip(b'\r\n') 가 비었나
        let has = false;
        for (let q = 0; q < k; q++) if (rest[q] !== 0x0a && rest[q] !== 0x0d) { has = true; break; }
        if (has) data = rest; else longLine = true;
    }
    const lines = data.toString('utf8').split('\n');
    if (lines.length && lines[lines.length - 1] === '') lines.pop();
    return [lines.map((l) => (l.endsWith('\r') ? l.slice(0, -1) : l)), longLine];
}
function slPick(lines, fails, n) {
    if (fails.length) {
        const lo = Math.min(...fails) - SL.BEFORE_MS, hi = Math.max(...fails) + SL.AFTER_MS;
        let cur = null, anyTs = false;
        const hit = [];
        for (const l of lines) {
            const t = slStampMs(l);
            if (t !== null) { cur = t; anyTs = true; }
            if (cur !== null && lo <= cur && cur <= hi) hit.push(l);
        }
        if (hit.length) return [hit.slice(-n), `실패 시각 근처(−${SL.BEFORE_MS / 1000}초 ~ +${SL.AFTER_MS / 1000}초) ${Math.min(hit.length, n)}줄`];
        return [lines.slice(-n), `마지막 ${Math.min(lines.length, n)}줄(${anyTs ? '그 시각 줄 없음' : '시각을 못 읽음'})`];
    }
    return [lines.slice(-n), `마지막 ${Math.min(lines.length, n)}줄(실패한 요청 없음)`];
}
function slClip(lines) {
    const out = slMaskLines(lines.map((l) => Array.from(l).slice(0, SL.MAX_LINE).join('')));
    while (out.length > 1 && Buffer.byteLength(out.join('\n'), 'utf8') > SL.MAX_FILE_OUT) out.shift();
    return out;
}
function slValidFails(v) {
    if (!Array.isArray(v)) return [];
    return v.slice(0, 5).filter((x) => typeof x === 'number' && Number.isFinite(x) && x > 0 && x < 1e14);
}
function slHms(ms) { const d = new Date(ms); return `${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`; }
function slAttach(specs, root, n, folder, askId, now, fails) {
    n = slClampLines(n);
    const parts = [], skipped = [];
    let total = 0;
    for (const spec of specs) {
        const [p, why] = slResolve(spec, root);
        if (!p) { skipped.push(`${spec} ${why}`); continue; }
        let lines, longLine;
        try { [lines, longLine] = slReadTail(p); } catch (e) {
            if (e instanceof SlBinary) { skipped.push(`${spec} 이진 파일이라 건너뜀`); continue; }
            skipped.push(`${spec} 못 읽음(${e && e.code === 'EACCES' ? 'PermissionError' : 'OSError'})`); continue;
        }
        if (!lines.length) { skipped.push(`${spec} 비어 있음(회전된 듯)`); continue; }
        let [got, how] = slPick(lines, fails, n);
        if (longLine) how += ` · 줄이 너무 김(끝 ${SL.MAX_READ / 1024}KB · 한 줄 ${SL.MAX_LINE}자까지)`;
        got = slClip(got);
        total += got.length;
        parts.push([spec, how, got]);
    }
    if (!parts.length) return ['서버 로그 없음: ' + (skipped.length ? skipped.join(' · ') : '설정 없음'), null];
    const head = ['콕바 서버 로그 꼬리 — 문의 ' + askId, '만든 때: ' + stamp(now),
        '실패한 요청 시각: ' + (fails.length ? fails.slice().sort((a, b) => a - b).map(slHms).join(', ') : '없음'),
        '가림: 이메일 · 전화 · 토큰 · Authorization · 비밀 이름 값 · 주민 · 카드 번호 · 5자리 이상 숫자', ''];
    const body = [];
    for (const [spec, how, got] of parts) body.push(`== ${spec} — ${how} ==`, ...got, '');
    const shotDir = pjoin(folder, 'asks');
    fs.mkdirSync(shotDir, { recursive: true });
    const outp = pjoin(shotDir, stamp(now, 'compact') + `-${askId}-server-log.txt`);
    fs.writeFileSync(outp, head.concat(body).join('\n'));
    let line = `서버 로그: ${outp} (${total}줄 · ${parts.map(([s]) => basename(pyStr(s))).join(', ')})`;
    if (skipped.length) line += ' · 건너뜀: ' + skipped.join(' · ');
    return [line, outp];
}
function defang(text) { return cleanText(text).split('\n').map((l) => (startsAny(l, RESERVED_HEADS) ? ' ' + l : l)).join('\n'); }
function appendAsk(folder, askId, text, now) {
    const p = pjoin(folder, 'asks.md');
    lockedFile(p, 'a', () => appendText(p, `\n- [ ] ${stamp(now, 'day-min')} · ${askId}\n` + splitlines(text).map((l) => '    ' + l).join('\n') + '\n'));
}
function noteRow(text, kind = '진행', ask = '', card = '', by = '', need = false) {
    const row = { id: hex(16), ts: stamp(new Date()), kind: oneLine(kind), ask: oneLine(ask), card: oneLine(card), text: cleanText(text) };
    if (by) row.by = by;
    if (need) row.need = true;
    return row;
}
// 세션 답 사진 (1.0.39) — records.py answer_images 와 같다
const ANSWER_IMG_MAX = 5 * 1024 * 1024, ANSWER_IMG_N = 4;
const ANSWER_IMG_TAG = /^(전|후)=([\s\S]+)$/u;
class ImgError extends Error {}
function answerImages(specs, asksDir, noteId) {
    specs = (specs || []).map((x) => pyStr(x));
    if (specs.length > ANSWER_IMG_N) throw new ImgError(`사진은 ${ANSWER_IMG_N}장까지`);
    const got = [];
    for (const spec of specs) {
        const m = spec.match(ANSWER_IMG_TAG);
        const tag = m ? m[1] : '', p = expanduser(m ? m[2] : spec);
        let data;
        try {
            const fd = fs.openSync(p, 'r');
            try { const buf = Buffer.alloc(ANSWER_IMG_MAX + 1); const n = fs.readSync(fd, buf, 0, buf.length, 0); data = buf.subarray(0, n); } finally { fs.closeSync(fd); }
        } catch { throw new ImgError(`사진을 못 읽었다: ${p}`); }
        if (data.length > ANSWER_IMG_MAX) throw new ImgError(`사진이 너무 크다(5MB 넘음): ${p}`);
        const ext = data.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])) ? 'png' : data.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff])) ? 'jpg' : '';
        if (!ext) throw new ImgError(`사진은 PNG · JPEG 만: ${p}`);
        got.push([tag, ext, data]);
    }
    const res = [];
    if (got.length) {
        const folder = pjoin(asksDir, 'asks');
        fs.mkdirSync(folder, { recursive: true });
        const st = stamp(new Date(), 'compact');
        got.forEach(([tag, ext, data], i) => {
            const name = `say-${st}-${noteId.slice(0, 12)}-${i + 1}.${ext}`;
            fs.writeFileSync(pjoin(folder, name), data);
            res.push(tag ? { name, tag } : { name });
        });
    }
    return res;
}
const ASKING_RE = new RegExp(`([?？]|까요|할까|될까|을까|어떨까|괜찮을까|좋을까|정해${S}?주세요|골라${S}?주세요|알려${S}?주세요|확인해${S}?주세요)${S}*[.。!]?${S}*\\n?$`, 'u');
function asksBack(text) {
    const lines = splitlines(text || '').filter((l) => strip(l));
    return !!lines.length && ASKING_RE.test(strip(lines[lines.length - 1]));
}
function appendNote(p, row) { lockedFile(p, 'a', () => appendText(p, dumps(row) + '\n')); }
function setResult(asksMd, askId, text, done) {
    if (!isFile(asksMd)) return false;
    return lockedFile(asksMd, 'r+', () => {
        const blocks = readText(asksMd).split(/(?<![^\n])(?=- \[[ x]\] )/u);
        const head = new RegExp(`^- \\[[ x]\\] ${NS}+ ${NS}+ · ${escRe(askId)}${WB}`, 'u');
        const resLine = new RegExp(`${MBOL}${S}+결과:[^\\n]*\\n?`, 'gu');
        let hit = false;
        blocks.forEach((b, i) => {
            if (head.test(b)) {
                hit = true;
                b = b.replace(resLine, '');
                b = rstrip(b, '\n') + '\n    결과: ' + oneLine(text) + '\n\n';
                if (done) b = b.replace('- [ ] ', '- [x] ');
                blocks[i] = b;
            }
        });
        if (hit) writeText(asksMd, blocks.join(''));
        return hit;
    });
}

// ── say (say.py) ─────────────────────────────────────────────────
class SayError extends Error { constructor(msg, code = 1) { super(msg); this.code = code; } }
function notesPath(notes, asksDir) {
    if (!notes) return pjoin(asksDir, 'notes.jsonl');
    notes = expanduser(notes);
    return notes.endsWith('.jsonl') ? notes : pjoin(notes, 'notes.jsonl');
}
function pythonExe() {
    for (const c of WIN ? ['python', 'python3'] : ['python3']) {
        const r = spawnSync(c, ['-c', ''], { stdio: 'ignore' });
        if (!r.error && r.status === 0) return c;
    }
    return null;
}
function say(text, { ask = '', kind = '진행', asksDir = '.', notes = '', card = '', state = '', label = '', hook = '', by = '', need = false, images = [] } = {}) {
    text = strip(text || '');
    kind = kind || '진행';
    if (!SAY_KINDS.includes(kind)) throw new SayError('--kind 는 진행 · 완료 · 질문 · 안 함');
    if (!text && !state && !label) throw new SayError('사용법: kokbar say "말" [--ask id] [--kind 진행|완료|질문] [--card id --state 상태] [--label 이름]');
    if (images && images.length && !text) throw new SayError('사진(--img)은 답 글과 같이 — 무엇을 보여 주는지 한 줄을 적는다');
    asksDir = expanduser(asksDir || '.');
    const npath = notesPath(notes, asksDir);
    const res = { row: null, marked: null, hook: null };
    if (text) {
        const row = noteRow(text, kind, ask, card, by, need);
        if (images && images.length) {   // 세션 답 사진 (1.0.39)
            try { row.images = answerImages(images, asksDir, row.id); } catch (e) { if (e instanceof ImgError) throw new SayError(`--img: ${e.message}`); throw e; }
        }
        appendNote(npath, row);
        res.row = row;
    }
    if (ask && label) {
        updateJsonDict(pjoin(dirname(abspath(npath)), 'labels.json'), (d) => { d.set(ask, label); });
    }
    if (hook) {
        const payload = {
            text, ask, kind, card, state, label, ts: res.row ? res.row.ts : '', note_id: res.row ? res.row.id : '',
            asks_dir: abspath(asksDir), notes: abspath(npath),
        };
        const r = spawnSync(hook, { shell: true, input: Buffer.from(dumps(payload), 'utf8'), stdio: ['pipe', 'inherit', 'inherit'], timeout: 60000 });
        if (r.error && r.error.code === 'ETIMEDOUT') throw new SayError(`hook 이 60초 안에 끝나지 않았다: ${hook}`, 1);
        if (r.error) throw new SayError(`hook 을 띄우지 못했다: ${pyErrRepr(r.error)}`, 1);
        const code = r.status === null ? -(os.constants.signals[r.signal] || 1) : r.status;
        res.hook = code;
        if (code) throw new SayError(`hook 이 ${code} 로 끝났다 — asks.md 는 고치지 않았다`, code);
    }
    if (ask && (kind === '완료' || kind === '질문' || kind === '안 함') && text) res.marked = setResult(pjoin(asksDir, 'asks.md'), ask, kind === '안 함' ? '안 함: ' + text : text, kind !== '질문');
    const page = pjoin(asksDir, 'asks_history.py');
    if (isFile(page)) {
        const py = pythonExe();
        if (py) spawnSync(py, [page, '--dir', abspath(asksDir)], { cwd: abspath(asksDir), stdio: 'ignore', timeout: 20000 });
    }
    return res;
}

// ── 임시 저장 사진 (drafts.py) ───────────────────────────────────
const DRAFTS = {
    MAX_IMAGES: 20,
    valid: (w) => typeof w === 'string' && (w === 'ask' || w === 'chat' || /^fu-[0-9a-f]{1,64}$/.test(w)),
    slug: (origin) => cpSlice(strip(origin.split('://').slice(-1)[0].replace(/[^A-Za-z0-9]+/g, '_'), '_'), 80) || 'site',
    folder: (base, origin, where) => path.join(base, 'drafts', `${DRAFTS.slug(origin)}-${where}`),
    load(base, origin, where) {
        const d = DRAFTS.folder(base, origin, where);
        if (!isDir(d) || isLink(d)) return [];
        const key = (name) => { const stem = name.slice(0, name.length - path.extname(name).length); return /^\p{Nd}+$/u.test(stem) ? Number(digitsAscii(stem)) : 0; };
        const names = fs.readdirSync(d).filter((x) => ['.jpg', '.png'].includes(path.extname(x)) && isFile(path.join(d, x)) && !isLink(path.join(d, x)));
        const keyed = names.map((x, i) => [key(x), i, x]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((x) => x[2]);
        return keyed.map((x) => `data:${path.extname(x) === '.png' ? 'image/png' : 'image/jpeg'};base64,` + fs.readFileSync(path.join(d, x)).toString('base64'));
    },
    save(base, origin, where, decoded) {
        const d = DRAFTS.folder(base, origin, where);
        if (!decoded.length) { fs.rmSync(d, { recursive: true, force: true }); return 0; }
        const tmp = d + '.tmp';
        fs.rmSync(tmp, { recursive: true, force: true });
        fs.mkdirSync(tmp, { recursive: true });
        decoded.forEach(([ext, data], i) => fs.writeFileSync(path.join(tmp, `${i + 1}.${ext}`), data));
        const old = d + '.old';
        fs.rmSync(old, { recursive: true, force: true });
        if (exists(d)) fs.renameSync(d, old);
        fs.renameSync(tmp, d);
        fs.rmSync(old, { recursive: true, force: true });
        return decoded.length;
    },
};

// ── 릴리스 찾기 (releases.py 의 versions · resolve) ──────────────
const SEMVER = /^(\p{Nd}+)\.(\p{Nd}+)\.(\p{Nd}+)\n?$/u;
const BROWSER_FILES = ['kokbar.js', 'kokbar.mjs', 'kokbar.d.ts', 'early.js'];
function vkey(v) { const m = SEMVER.exec(v); return m ? m.slice(1, 4).map((x) => Number(digitsAscii(x))) : [-1]; }
function cmpTuple(a, b) { for (let i = 0; i < Math.max(a.length, b.length); i++) { if (i >= a.length) return -1; if (i >= b.length) return 1; if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1; } return 0; }
function versions(releases) {
    let names;
    try { names = fs.readdirSync(releases); } catch (e) {
        if (e.code === 'ENOENT') return [];
        throw e;
    }
    names = names.filter((x) => SEMVER.test(x) && isFile(path.join(releases, x, 'kokbar.js')));
    return names.map((x, i) => [vkey(x), i, x]).sort((a, b) => cmpTuple(a[0], b[0]) || a[1] - b[1]).map((x) => x[2]);
}
function inside(p, root) { return realpath(p).startsWith(realpath(root) + path.sep); }
function resolveRelease(releases, version, name) {
    if (!BROWSER_FILES.includes(name)) return null;
    if (version === 'latest') {
        const vs = versions(releases);
        if (!vs.length) return null;
        version = vs[vs.length - 1];
    }
    if (!SEMVER.test(version || '')) return null;
    const p = path.join(releases, version, name);
    if (!isFile(p) || isLink(p) || !inside(p, path.join(releases, version)) || !inside(p, releases)) return null;
    return p;
}

// ── /inbox (inbox.py) ────────────────────────────────────────────
function inboxData(rx, limit = 200) {
    const h = readHistory(rx.dir, limit, null, rx.also, { labelOf: (o) => rx.labelOf(o) });
    const notes = readNotes(rx.dir, 10 ** 6, rx.also);
    const byAsk = new Map();
    for (const nt of notes) {
        const a = dget(nt, 'ask', undefined);
        if (truthy(a)) {
            const k = key2(dget(nt, 'src', ''), a);
            if (!byAsk.has(k)) byAsk.set(k, []);
            byAsk.get(k).push(nt);
        }
    }
    const items = h.items.map((it) => ({
        id: it.id, at: it.at, done: it.done, kind: it.kind, src: it.src || '', readonly: !!it.src, screen: it.screen,
        source: it.source || it.origin || '', origin: it.origin || '', url: it.url, request: it.request, result: it.result, pins: it.pin_summary,
        images: it.images.map((p) => p.slice(p.lastIndexOf('/') + 1)),
        notes: (byAsk.get(key2(it.src || '', it.id)) || []).map((nt) => ({ ts: dget(nt, 'ts', ''), kind: dget(nt, 'kind', ''), text: dget(nt, 'text', ''), by: dget(nt, 'by', '') })),
    }));
    return { ok: true, project: rx.project, server: VERSION, total: h.total, open: h.open, items };
}
const PAGE_CACHE = {};
function pageTemplate(file) {   // inbox.py · activity.py 의 PAGE = r'''…''' 틀 — 두 판이 같은 HTML 을 쓴다
    if (PAGE_CACHE[file]) return PAGE_CACHE[file];
    const src = fs.readFileSync(path.join(PY_DIR, file), 'utf8');
    const a = src.indexOf("PAGE = r'''");
    const b = src.lastIndexOf("'''");
    if (a < 0 || b <= a) throw new Error(`${file} 에서 PAGE 틀을 찾지 못했다`);
    PAGE_CACHE[file] = src.slice(a + "PAGE = r'''".length, b);
    return PAGE_CACHE[file];
}
function inboxTemplate() { return pageTemplate('inbox.py'); }

// ── 활동 기록 (activity.py, 1.0.43) — 같은 칸 · 같은 차례 · 같은 바이트 ──────────
const ACT = { MAX_BODY: 256 * 1024, MAX_EVENTS: 1000, DAY_MAX: 20 * 1024 * 1024, PAGE_SIZE: 100, TOP_N: 50, PATHS_N: 100, BIDS_N: 2000 };
const ACT_BID = /^[A-Za-z0-9_-]{8,64}$/;
const ACT_KINDS = ['click', 'route', 'key', 'scroll', 'visible', 'hidden'];
const ACT_COUNTED = ['key', 'scroll'];
const ACT_CTRL = /[\x00-\x1f\x7f]|\p{Cs}/gu;
const ACT_EMAIL = /[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]+/g;
const ACT_DIGITS = /[0-9]{5,}/g;
class ActBodyError extends Error { constructor(code, reason) { super(reason); this.code = code; this.reason = reason; } }
function actFolder(base) { return pjoin(base, 'activity'); }
function actClean(v, n) {
    if (typeof v !== 'string') return '';
    return cpSlice(cpSlice(v.replace(ACT_CTRL, ''), n + 200).replace(ACT_EMAIL, '***@***').replace(ACT_DIGITS, '***'), n);   // 가리기 전에 자른다 (r48 R10)
}
function actCleanPage(v) {
    if (typeof v !== 'string' || !v.startsWith('/')) return '';
    v = partition(v, '#')[0];
    const [p, q, query] = partition(v, '?');
    if (q) {
        const keys = [];
        for (let x of query.split('&')) { x = partition(x, '=')[0]; if (x && !keys.includes(x)) keys.push(x); }   // 겹친 키는 한 번 (r48 R12)
        v = p + (keys.length ? '?' + keys.join('&') : '');
    }
    return actClean(v, 300);
}
function actNum(v) { return typeof v === 'number' && Number.isFinite(v) ? v : null; }
function actRatio(v) {
    v = actNum(v);
    if (v === null || v < 0 || v > 1) return null;
    const q = Math.floor(v * 1000 + 0.5);
    return q % 1000 === 0 ? q / 1000 : q / 1000;
}
function actCount(v, lo, hi) { v = actNum(v); return v !== null && lo <= v && v <= hi ? Math.trunc(v) : null; }
function actEvent(e, rt, origin) {
    if (!isPlainObj(e) || !ACT_KINDS.includes(g0(e, 'k'))) return null;
    const t = actCount(g0(e, 't'), 0, 1e13);
    if (t === null) return null;
    const k = e.k;
    const row = { rt, t, k, page: actCleanPage(g0(e, 'page')) };
    if (k === 'click') {
        const el = isPlainObj(g0(e, 'el')) ? e.el : {};
        row.el = { tag: actClean(g0(el, 'tag'), 40).replace(/[^A-Za-z0-9-]/g, '').toLowerCase().slice(0, 20), id: actClean(g0(el, 'id'), 60), role: actClean(g0(el, 'role'), 30),
            name: actClean(g0(el, 'name'), 40), sel: actClean(g0(el, 'sel'), 200) };
        const x = actRatio(g0(e, 'x')), y = actRatio(g0(e, 'y'));
        if (x !== null && y !== null) { row.x = x; row.y = y; }
    }
    if (ACT_COUNTED.includes(k)) row.n = actCount(g0(e, 'n'), 1, 100000) || 1;
    row.o = origin;
    return row;
}
function g0(o, k) { return Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined; }
function actRows(body, project, now, origin) {
    if (!isPlainObj(body)) throw new ActBodyError(400, 'shape');
    const p = g0(body, 'project');
    if (project && typeof p === 'string' && p && p !== project) throw new ActBodyError(409, 'project');
    const events = g0(body, 'events');
    if (!Array.isArray(events)) throw new ActBodyError(400, 'shape');
    if (events.length > ACT.MAX_EVENTS) throw new ActBodyError(413, 'too-many');
    const rt = stamp(now);
    const rows = [];
    let bad = 0;
    for (const e of events) { const r = actEvent(e, rt, origin); if (r === null) bad += 1; else rows.push(r); }
    const good = rows.length;
    const dropped = actCount(g0(body, 'dropped'), 1, 1e9);
    if (dropped) rows.push({ rt, k: 'dropped', n: dropped, o: origin });
    return [rows, good, bad];
}
function actBidOf(body) {   // activity.bid_of
    const b = isPlainObj(body) ? g0(body, 'bid') : null;
    return typeof b === 'string' && ACT_BID.test(b) ? b : null;
}
class ActRecent {   // activity.Recent — 최근 묶음 id BIDS_N 개
    constructor(n = ACT.BIDS_N) { this.n = n; this.order = []; this.seen = new Set(); }
    has(b) { return this.seen.has(b); }
    add(b) { if (this.seen.has(b)) return; this.order.push(b); this.seen.add(b); if (this.order.length > this.n) this.seen.delete(this.order.shift()); }
}
function actCountLost(base, day, full, bar) {   // activity.count_lost
    const dp = pjoin(actFolder(base), 'dropped.json');
    let got;
    try { got = loads(readText(dp), true); if (!(got instanceof Map)) got = new Map(); } catch { got = new Map(); }
    const cur = got.get(day) instanceof Map ? got.get(day) : new Map();
    got.set(day, { full: (actInt(cur.get('full')) || 0) + full, bar: (actInt(cur.get('bar')) || 0) + bar });
    fs.writeFileSync(dp + '.tmp', dumps(got));
    fs.renameSync(dp + '.tmp', dp);
}
function actSave(base, rows, good, now) {   // activity.save — 20MB 를 넘기지 않게 앞부분만 (r48 R7 · R9)
    if (!rows.length) return 0;
    const d = actFolder(base);
    fs.mkdirSync(d, { recursive: true });
    const day = stamp(now).slice(0, 10);
    const fp = pjoin(d, day + '.jsonl');
    let size = 0;
    try { size = fs.statSync(fp).size; } catch { size = 0; }
    const out = [];
    let lost = 0, lostBar = 0;
    for (const r of rows) {
        const line = dumps(r) + '\n';
        const b = Buffer.byteLength(line, 'utf8');
        if (!(lost || lostBar) && size + b <= ACT.DAY_MAX) { out.push(line); size += b; }
        else if (r.k === 'dropped') lostBar += r.n;
        else lost += 1;
    }
    if (out.length) fs.appendFileSync(fp, out.join(''));
    if (lost || lostBar) actCountLost(base, day, lost, lostBar);
    return lost;
}
function actDays(base) {
    let names;
    try { names = fs.readdirSync(actFolder(base)); } catch { return []; }
    return names.map((n) => /^([0-9]{4}-[0-9]{2}-[0-9]{2})\.jsonl$/.exec(n)).filter(Boolean).map((m) => m[1]).sort().reverse().slice(0, 60);
}
function actReadRows(base, day) {
    let data;
    try { data = fs.readFileSync(pjoin(actFolder(base), day + '.jsonl')); } catch { return []; }
    const out = [];
    let i = 0;
    while (i <= data.length) {
        let j = data.indexOf(0x0a, i);
        if (j < 0) j = data.length;
        const line = data.subarray(i, j);
        i = j + 1;
        if (!line.toString('latin1').trim()) continue;
        let r;
        try { r = loads(UTF8.decode(line), true); } catch { continue; }
        if (r instanceof Map) out.push(r);
    }
    return out;
}
const actInt = (v) => (typeof v === 'number' && Number.isInteger(v) ? v : null);
const actStr = (v) => (typeof v === 'string' ? v : '');
function actHhmm(r, day) {
    const t = actInt(r.get('t'));
    if (t !== null && t >= 0 && t <= 1e13) {
        const d = new Date(Math.floor(t / 1000) * 1000);
        if (stamp(d).slice(0, 10) === day) return [d.getHours(), d.getMinutes()];
    }
    const rt = actStr(r.get('rt'));
    const h = pyInt(rt.slice(11, 13)), m = pyInt(rt.slice(14, 16));
    return h === null || m === null ? null : [h, m];
}
function actSortNum(list, key) {   // sort(key, reverse=True) — 안정 정렬, 같으면 원래 차례
    return list.map((v, i) => [v, i]).sort((a, b) => (key(b[0]) - key(a[0])) || a[1] - b[1]).map((x) => x[0]);
}
function actData(rx, day = '', mpath = '', page = 1, n = null) {
    const base = rx.dir;
    const have = actDays(base);
    const today = stamp(new Date()).slice(0, 10);
    if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(day || '')) day = have.includes(today) || !have.length ? today : have[0];
    const rows = actReadRows(base, day);
    const totals = { events: 0, click: 0, key: 0, scroll: 0, route: 0, visible: 0, hidden: 0 };
    const buckets = Array.from({ length: 144 }, (_, i) => ({ at: `${pad2(Math.floor(i / 6))}:${pad2((i % 6) * 10)}`, click: 0, key: 0, scroll: 0, route: 0, minutes: 0 }));
    const minutes = buckets.map(() => new Set());
    const paths = new Map(), top = new Map(), items = [];
    let barDropped = 0;
    for (const r of rows) {
        const k = r.get('k');
        if (k === 'dropped') { barDropped += actInt(r.get('n')) || 0; if (!mpath) items.push(r); continue; }   // 페이지로 걸러도 그날 전체 (r48 R11)
        const pg = actStr(r.get('page'));
        if (mpath && pg !== mpath) continue;
        items.push(r);
        if (!ACT_KINDS.includes(k)) continue;
        const amount = ACT_COUNTED.includes(k) ? actInt(r.get('n')) || 1 : 1;
        totals.events += 1;
        totals[k] += amount;
        paths.set(pg, (paths.get(pg) || 0) + 1);
        const hm = actHhmm(r, day);
        if (hm && hm[0] >= 0 && hm[0] < 24 && hm[1] >= 0 && hm[1] < 60) {
            const b = hm[0] * 6 + Math.floor(hm[1] / 10);
            if (k in buckets[b] && k !== 'at' && k !== 'minutes') buckets[b][k] += amount;
            minutes[b].add(hm[0] * 60 + hm[1]);
        }
        if (k === 'click') {
            const el = r.get('el') instanceof Map ? r.get('el') : new Map();
            const s = (name) => actStr(el.get(name));
            const key = JSON.stringify([pg, s('sel'), s('name'), s('tag')]);
            const rt = actStr(r.get('rt'));
            const x = top.get(key);
            if (!x) top.set(key, { name: s('name'), sel: s('sel'), tag: s('tag'), role: s('role'), id: s('id'), page: pg, n: 1, last: rt });
            else { x.n += 1; if (cmpStr(rt, x.last) > 0) x.last = rt; }
        }
    }
    buckets.forEach((b, i) => { b.minutes = minutes[i].size; });
    let tops = sortBy([...top.values()], (e) => e.sel);
    tops = sortBy(tops, (e) => e.last, true);
    tops = actSortNum(tops, (e) => e.n);
    let plist = sortBy([...paths.entries()].map(([p, n]) => ({ page: p, n })), (e) => e.page);
    plist = actSortNum(plist, (e) => e.n);
    if (n !== null && n >= 1) items.length = Math.min(items.length, n);   // 「더 보기」 기준점 (r48 R8)
    const total = items.length;
    const pageCount = Math.max(1, Math.ceil(total / ACT.PAGE_SIZE));
    page = Math.min(Math.max(1, page), pageCount);
    items.reverse();
    let full = 0;
    try {
        const got = loads(readText(pjoin(actFolder(base), 'dropped.json')), true);
        const dd = got instanceof Map ? got.get(day) : null;
        if (dd instanceof Map) { full = actInt(dd.get('full')) || 0; barDropped += actInt(dd.get('bar')) || 0; }
    } catch { full = 0; }
    return {
        ok: true, project: rx.project, server: VERSION, activity: !!rx.activity, day, days: have, path: mpath,
        paths: plist.slice(0, ACT.PATHS_N), totals, dropped: { full, bar: barDropped }, top: tops.slice(0, ACT.TOP_N), buckets,
        total, page, page_count: pageCount, size: ACT.PAGE_SIZE, items: items.slice((page - 1) * ACT.PAGE_SIZE, page * ACT.PAGE_SIZE),
    };
}
function actPage(rx) {
    const title = rx.project ? `콕바 활동 기록 — ${rx.project}` : '콕바 활동 기록';
    const rep = (s, a, b) => s.split(a).join(b);
    return rep(rep(pageTemplate('activity.py'), '__TITLE__', htmlEscape(title)), '__VERSION__', VERSION);
}
function htmlEscape(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;'); }
function inboxPage(rx) {
    const title = rx.project ? `콕바 받은 문의 — ${rx.project}` : '콕바 받은 문의';
    const boot = dumps(inboxData(rx)).replace(/</g, '\\u003c').replace(/>/g, '\\u003e').replace(/&/g, '\\u0026').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
    const fmt = readText(path.join(PY_DIR, 'fmt.js'));
    const rep = (s, a, b) => s.split(a).join(b);
    return rep(rep(rep(rep(inboxTemplate(), '__FMT__', fmt), '__TITLE__', htmlEscape(title)), '__BOOT__', boot), '__VERSION__', VERSION);
}

// ── 수신기 (receiver.py) ─────────────────────────────────────────
const MAX_BODY = 20 * 1024 * 1024;
const LOCAL_ORIGIN = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\]|[a-z0-9-]+(\.[a-z0-9-]+)*\.(localhost|test))(:\p{Nd}{1,5})?\n?$/u;
const JS_TYPES = {
    'kokbar.js': 'text/javascript; charset=utf-8', 'kokbar.mjs': 'text/javascript; charset=utf-8', 'early.js': 'text/javascript; charset=utf-8',
    'kokbar.d.ts': 'text/plain; charset=utf-8',
};
const FU_ASK = new RegExp(`^(?:\\[카드 [^\\]]+\\]${S}*)?\\[이어서 ([0-9a-f]+)\\]`, 'u');
class AskError extends Error { constructor(code, reason) { super(reason); this.code = code; this.reason = reason; } }
class ExitError extends Error { constructor(msg, code = 1) { super(msg); this.code = code; } }

function decodeImages(images) {
    if (!Array.isArray(images) || !images.every((x) => typeof x === 'string' && x.startsWith('data:image/'))) throw new AskError(400, 'images');
    return images.map((u) => {
        const [head, , data] = partition(u, ',');
        // base64.b64decode(validate=True)
        if (!/^[A-Za-z0-9+/]*={0,2}$/.test(data)) throw new AskError(400, 'image-data');
        const body = data.replace(/=+$/, ''), pads = data.length - body.length, r = body.length % 4;
        if (r === 1 || (r === 2 && pads < 2) || (r === 3 && pads < 1)) throw new AskError(400, 'image-data');
        return [head.includes('image/png') ? 'png' : 'jpg', Buffer.from(body, 'base64')];
    });
}
function sourceSpec(spec) {
    const [k, , label] = partition(pyStr(spec), '=');
    if (!strip(k) || !strip(label)) throw new ExitError(`--source 는 포트=이름 꼴이다: ${spec}`);
    return [strip(k).toLowerCase(), strip(label)];
}
function alsoSpec(spec) {
    spec = pyStr(spec);
    const [label, , dirs] = partition(spec, '=');
    const [asks, , notes] = partition(dirs, ':');
    if (!label || !asks) throw new ExitError(`--also 는 이름=문의폴더[:답폴더] 꼴이다: ${spec}`);
    return [strip(label), expanduser(asks), expanduser(notes || asks)];
}

// 연동 (link 1, 2026-12-04) — receiver.py CAPS · LINK · LINK_EVERY · atelier_probe 와 같다
const CAPS = ['ask', 'history', 'notes', 'events', 'activity', 'inbox', 'cards'];
const LINK = 1, LINK_EVERY = 2000;
function httpPing(port, timeout = 1000) {
    return new Promise((resolve) => {
        let done = false;
        const fin = (v) => { if (!done) { done = true; resolve(v); } };
        const rq = http.get({ host: '127.0.0.1', port, path: '/__at/ping', timeout, agent: false }, (res) => {
            const bufs = [];
            let n = 0;
            res.on('data', (b) => { if (n < 65536) { bufs.push(b); n += b.length; } });
            res.on('end', () => {
                if (res.statusCode !== 200) { fin(null); return; }
                try { fin(loads(UTF8.decode(Buffer.concat(bufs).subarray(0, 65536)))); } catch { fin(null); }
            });
            res.on('error', () => fin(null));
        });
        rq.on('timeout', () => { rq.destroy(); fin(null); });
        rq.on('error', () => fin(null));
    });
}
async function atelierProbe(root, project) {
    let run;
    try { run = loads(readText(pjoin(root, '.devtools', 'data', 'run.json'))); } catch { return ''; }
    if (!isPlainObj(run) || run.tool !== 'atelier') return '';
    const { port, pid } = run;
    const proj = run.project === undefined ? '' : run.project;
    if (![port, pid].every((v) => Number.isInteger(v)) || !(port > 0 && port < 65536)) return '';
    if (typeof proj !== 'string' || proj !== project || !pidAlive(pid)) return '';
    const ping = await httpPing(port);
    if (!isPlainObj(ping) || ping.tool !== 'atelier' || ping.project !== proj) return '';
    if (Object.prototype.hasOwnProperty.call(ping, 'nonce') && ping.nonce !== run.nonce) return '';
    return `http://127.0.0.1:${port}`;
}

class Receiver {
    constructor({ port, origins, folder, project = '', keep = false, also = [], version = '', releasesDir = null, onAsk = '', forgeDir = '', onForge = '', sources = [], sourcesFile = null, serverLogs = [], serverLogLines = null, logRoot = null, activity = true, link = false, linkRoot = null }) {
        this.port = port;
        this.activity = !!activity;   // 활동 기록 (1.0.43) — receiver.py 와 같다
        this.activityBids = new ActRecent();   // 최근 받은 묶음 id (r48 R3) — 메모리만
        // 서버 로그 꼬리 (1.0.41) — receiver.py 와 같다
        this.serverLogs = serverLogs.map(pyStr).filter((x) => strip(x));
        this.serverLogLines = slClampLines(serverLogLines === null || serverLogLines === undefined ? SL.DEFAULT_LINES : serverLogLines);
        this.logRoot = logRoot || slProjectRoot(folder);
        this.sources = new Map(sources);
        this.sourcesFile = sourcesFile ? expanduser(sourcesFile) : pjoin(folder, 'sources.json');
        this.sf = [null, new Map()];
        this.anyLocal = origins.some((o) => strip(o).toLowerCase() === 'local');
        this.origins = origins.filter((o) => strip(o).toLowerCase() !== 'local').map((o) => rstrip(o, '/'));
        this.dir = folder;
        this.project = project;
        this.keep = keep;
        this.also = also.slice();
        this.version = version || '';
        this.releases = pyStr(releasesDir);
        this.onAsk = onAsk || '';
        this.forgeDir = forgeDir ? expanduser(forgeDir) : '';
        this.onForge = onForge || '';
        if (this.forgeDir && !this.also.some((a) => abspath(a[1]) === abspath(this.forgeDir))) this.also.push(['forge', this.forgeDir, this.forgeDir]);
        this.taken = false;
        this.draftSeq = new Map();
        // 연동 (link 1) — receiver.py 와 같다
        this.link = !!link;
        this.linkRoot = linkRoot || this.logRoot;
        this.caps = CAPS.filter((c) => c !== 'activity' || this.activity);
        this.nonce = hex(16);
        this.started = stamp(new Date(), 'iso');
        this.atelier = '';
        this.linkOrigins = [];
        this.linkHosts = [];
        this.setPing();
        this.selfOrigins = [`http://127.0.0.1:${port}`, `http://localhost:${port}`];
        this.shotRoots = [folder, ...this.also.map((a) => a[1])].map((d) => realpath(pjoin(d, 'asks')));
    }

    setPing() {
        this.pingObj = { ok: true, tool: 'kokbar', v: PROTOCOL, project: this.project, server: VERSION, activity: this.activity, caps: this.caps, atelier: !!this.atelier, nonce: this.nonce };
        this.ping = Buffer.from(dumps(this.pingObj), 'utf8');
    }

    setAtelier(origin) {
        if (origin === this.atelier) return;
        this.atelier = origin;
        this.linkOrigins = origin ? [origin, origin.replace('://127.0.0.1:', '://localhost:')] : [];
        this.linkHosts = this.linkOrigins.map((o) => o.split('://')[1]);
        this.setPing();
    }

    runFile() { return pjoin(this.dir, '.run', 'kokbar.json'); }

    writeRun() {   // receiver.py write_run 과 같다
        const p = this.runFile();
        const obj = { tool: 'kokbar', version: VERSION, link: LINK, port: this.port, pid: process.pid, project: this.project, nonce: this.nonce, started: this.started, caps: this.caps };
        try {
            fs.mkdirSync(path.dirname(p), { recursive: true });
            const ign = pjoin(path.dirname(p), '.gitignore');
            if (!fs.existsSync(ign)) writeText(ign, '*\n');
            const tmp = `${p}.${process.pid}.tmp`;
            writeText(tmp, dumps(obj) + '\n');
            fs.renameSync(tmp, p);
        } catch {
            err(`실행 파일 ${p} 를 쓰지 못했다 — 받기는 그대로, Atelier 가 이 수신기를 못 찾는다\n`);
        }
    }

    removeRun() {   // 내 nonce 일 때만
        const p = this.runFile();
        try {
            const cur = loads(readText(p));
            if (isPlainObj(cur) && cur.nonce === this.nonce) fs.unlinkSync(p);
        } catch { /* 없음 · 깨짐 */ }
    }

    async probeLink() {
        if (this.link) this.setAtelier(await atelierProbe(this.linkRoot, this.project));
    }

    sourceMap() {
        let mt;
        try { mt = fs.statSync(this.sourcesFile, { bigint: true }).mtimeNs; } catch { return this.sources; }
        if (this.sf[0] !== mt) {
            let got = new Map();
            try {
                const raw = loads(readText(this.sourcesFile), true);
                if (raw instanceof Map) {
                    for (const [k, v] of raw) if (!pyStr(k).startsWith('_') && strip(pyStr(v))) got.set(strip(pyStr(k)).toLowerCase(), strip(pyStr(v)));
                }
            } catch (e) {
                err(`sources.json 을 읽지 못했다 (${pyErrRepr(e)}) — 인자로 준 이름표만 쓴다\n`);
                got = new Map();
            }
            this.sf = [mt, got];
        }
        return new Map([...this.sf[1], ...this.sources]);
    }

    labelOf(origin) {
        if (!origin) return '';
        const m = this.sourceMap();
        return m.get(origin.toLowerCase()) || m.get(portOf(origin)) || (this.linkHosts.includes(origin.toLowerCase()) ? 'Atelier' : '');   // receiver.py 와 같다
    }

    originOk(origin) { return this.origins.includes(origin) || this.linkOrigins.includes(origin) || (this.anyLocal && LOCAL_ORIGIN.test(origin || '')); }
    mode() { return this.keep ? 'continuous' : 'once'; }

    runOnAsk(ask, cmd = null, folder = null) {
        cmd = cmd === null ? this.onAsk : cmd;
        folder = folder || this.dir;
        if (!cmd) return;
        const payload = { ...ask, project: this.project, dir: abspath(folder), at: stamp(new Date(), 'iso') };
        const what = folder !== this.dir ? '--on-forge' : '--on-ask';
        try {
            const p = spawn(cmd, { shell: true, cwd: abspath(folder), stdio: ['pipe', 'ignore', 'inherit'], detached: !WIN, windowsHide: true });
            p.on('error', (e) => err(`${what} 를 띄우지 못했다: ${pyErrRepr(e)}\n`));
            p.stdin.on('error', () => { /* 명령이 먼저 끝남 */ });
            p.stdin.end(Buffer.from(dumps(payload) + '\n', 'utf8'));
            p.unref();
        } catch (e) {
            err(`${what} 를 띄우지 못했다: ${pyErrRepr(e)}\n`);
        }
    }

    rebuildPage() {
        const script = pjoin(this.dir, 'asks_history.py');
        if (!isFile(script)) return Promise.resolve();
        const py = pythonExe();
        if (!py) { err('asks.html 을 다시 만들지 못했다: python3 가 없다 (asks_history.py 는 Python 이다)\n'); return Promise.resolve(); }
        return new Promise((resolve) => {
            const p = spawn(py, [script, '--dir', abspath(this.dir)], { cwd: abspath(this.dir), stdio: ['ignore', 'ignore', 'pipe'], windowsHide: true });
            let e2 = '';
            const t = setTimeout(() => { p.kill('SIGKILL'); err(`asks.html 을 다시 만들지 못했다: TimeoutExpired(${strRepr(script)}, 20)\n`); }, 20000);
            p.stderr.on('data', (c) => { e2 += c; });
            p.on('error', (e) => { clearTimeout(t); err(`asks.html 을 다시 만들지 못했다: ${pyErrRepr(e)}\n`); resolve(); });
            p.on('close', (code) => {
                clearTimeout(t);
                if (code) err(`asks.html 을 다시 만들지 못했다: CalledProcessError(${code}, ${strRepr(script)})\n`);
                resolve();
            });
        });
    }
}

const RESPONSES = {
    200: ['OK', 'Request fulfilled, document follows'], 204: ['No Content', 'Request fulfilled, nothing follows'],
    304: ['Not Modified', 'Document has not changed since given time'], 400: ['Bad Request', 'Bad request syntax or unsupported method'],
    403: ['Forbidden', 'Request forbidden -- authorization will not help'], 404: ['Not Found', 'Nothing matches the given URI'],
    413: ['Request Entity Too Large', 'Entity is too large'], 414: ['Request-URI Too Long', 'URI is too long'],
    431: ['Request Header Fields Too Large', 'The server is unwilling to process the request because its header fields are too large'],
    500: ['Internal Server Error', 'Server got itself in trouble'], 501: ['Not Implemented', 'Server does not support this operation'],
    503: ['Service Unavailable', 'The server cannot process the request due to a high load'], 505: ['HTTP Version Not Supported', 'Cannot fulfill request'],
};
const ERROR_PAGE = '<!DOCTYPE HTML>\n<html lang="en">\n    <head>\n        <meta charset="utf-8">\n        <title>Error response</title>\n    </head>\n    <body>\n        <h1>Error response</h1>\n        <p>Error code: %CODE%</p>\n        <p>Message: %MSG%.</p>\n        <p>Error code explanation: %CODE% - %EXPLAIN%.</p>\n    </body>\n</html>\n';
const SERVER_HEADER = `kokbar/${VERSION} Node/${process.versions.node}`;

// 한 연결 = 한 요청 (Python BaseHTTPRequestHandler · HTTP/1.0 과 같다). 머리 · 본문을 직접 읽어 음수 Content-Length 같은 것도 처리기에 넘긴다
class Conn {
    constructor(sock, onRequest) {
        this.sock = sock;
        this.buf = Buffer.alloc(0);
        this.eof = false;
        this.waiter = null;
        this.headerDone = false;
        this.out = [];
        this.onRequest = onRequest;
        sock.setTimeout(30000);
        sock.on('timeout', () => {
            if (this.waiter) { const w = this.waiter; this.waiter = null; w.reject(Object.assign(new Error('timed out'), { name: 'TimeoutError' })); }
            else if (!this.headerDone) sock.destroy();
        });
        sock.on('data', (c) => { this.buf = this.buf.length ? Buffer.concat([this.buf, c]) : c; this.poke(); });
        sock.on('end', () => { this.eof = true; this.poke(); });
        sock.on('error', () => { this.eof = true; this.poke(); });
        sock.on('close', () => { this.eof = true; this.poke(); });
        this.start();
    }

    poke() { if (this.waiter) { const w = this.waiter; this.waiter = null; w.check(); } }

    wait(check) {
        return new Promise((resolve, reject) => {
            const tryIt = () => { const r = check(); if (r !== undefined) resolve(r); else this.waiter = { check: tryIt, reject }; };
            tryIt();
        });
    }

    readline(limit) {                          // rfile.readline(limit) — '\n' 까지(포함) 또는 limit 바이트 또는 끝
        return this.wait(() => {
            const i = this.buf.indexOf(10);
            if (i >= 0 && i < limit) { const l = this.buf.subarray(0, i + 1); this.buf = this.buf.subarray(i + 1); return l; }
            if (this.buf.length >= limit) { const l = this.buf.subarray(0, limit); this.buf = this.buf.subarray(limit); return l; }
            if (this.eof) { const l = this.buf; this.buf = Buffer.alloc(0); return l; }
            return undefined;
        });
    }

    read(n) {                                  // rfile.read(n)
        return this.wait(() => {
            if (this.buf.length >= n || this.eof) { const l = this.buf.subarray(0, n); this.buf = this.buf.subarray(l.length); return Buffer.from(l); }
            return undefined;
        });
    }

    async start() {
        try {
            const raw = await this.readline(65537);
            if (raw.length > 65536) {
                this.version = '';
                this.command = null;
                this.sendError(414);
                return this.finish();
            }
            if (!raw.length) return this.finish();
            if (!this.parseRequest(raw)) return this.finish();
            const headers = [];
            const lines = [];
            for (;;) {
                const line = await this.readline(65537);
                if (line.length > 65536) { this.sendError(431, 'Line too long', 'got more than 65536 bytes when reading header line'); return this.finish(); }
                lines.push(line);
                if (lines.length > 100) { this.sendError(431, 'Too many headers', 'got more than 100 headers'); return this.finish(); }
                const s = line.toString('latin1');
                if (s === '\r\n' || s === '\n' || s === '') break;
            }
            // email.parser — 이름: 값 · 이어지는 줄(공백 · 탭) · 머리 꼴이 아닌 줄에서 멈춘다
            for (const l of lines) {
                const s = l.toString('latin1');
                if (s === '\r\n' || s === '\n' || s === '') break;
                if ((s[0] === ' ' || s[0] === '\t') && headers.length) { headers[headers.length - 1][1] += s; continue; }
                if (!/^[\x21-\x39\x3b-\x7e]*:/.test(s)) break;
                const j = s.indexOf(':');
                headers.push([s.slice(0, j), s.slice(j + 1).replace(/^[ \t]+/, '')]);
            }
            for (const h of headers) h[1] = h[1].replace(/[\r\n]+$/, '');
            this.headers = headers;
            this.headerDone = true;
            await this.onRequest(this);
        } catch (e) {
            err('----------------------------------------\nException occurred during processing of request\n' + ((e && e.stack) || e) + '\n----------------------------------------\n');
            this.out = [];
            this.sock.destroy();
            return;
        }
        this.finish();
    }

    parseRequest(raw) {
        this.command = null;
        this.version = 'HTTP/0.9';
        const line = raw.toString('latin1').replace(/[\r\n]+$/, '');
        const words = pySplit(line);
        if (!words.length) return false;
        if (words.length >= 3) {
            const v = words[words.length - 1];
            const bad = () => { this.sendError(400, `Bad request version (${strRepr(v)})`); return false; };
            if (!v.startsWith('HTTP/')) return bad();
            const nums = v.split('/').slice(1).join('/').split('.');
            if (nums.length !== 2 || nums.some((c) => !/^\p{Nd}+$/u.test(c) || c.length > 10)) return bad();
            if (Number(digitsAscii(nums[0])) >= 2) { this.sendError(505, `Invalid HTTP version (${nums.join('.')})`); return false; }
            this.version = v;
        }
        if (words.length < 2 || words.length > 3) { this.sendError(400, `Bad request syntax (${strRepr(line)})`); return false; }
        const [command, p] = words;
        if (words.length === 2 && command !== 'GET') { this.sendError(400, `Bad HTTP/0.9 request type (${strRepr(command)})`); return false; }
        this.command = command;
        this.path = p.startsWith('//') ? '/' + p.replace(/^\/+/, '') : p;
        return true;
    }

    header(name, dflt = undefined) {
        const low = name.toLowerCase();
        const h = (this.headers || []).find((x) => x[0].toLowerCase() === low);
        return h ? h[1] : dflt;
    }

    sendResponse(code, message) {
        if (this.version !== 'HTTP/0.9') {
            const msg = message === undefined ? (RESPONSES[code] || [''])[0] : message;
            this.out.push(Buffer.from(`HTTP/1.0 ${code} ${msg}\r\n`, 'latin1'));
            this.sendHeader('Server', SERVER_HEADER);
            this.sendHeader('Date', new Date().toUTCString());
        }
    }

    sendHeader(k, v) { if (this.version !== 'HTTP/0.9') this.out.push(Buffer.from(`${k}: ${v}\r\n`, 'latin1')); }
    endHeaders() { if (this.version !== 'HTTP/0.9') this.out.push(Buffer.from('\r\n')); }
    write(b) { this.out.push(b); }

    sendError(code, message, explain) {
        const [short, long] = RESPONSES[code] || ['???', '???'];
        message = message === undefined ? short : message;
        explain = explain === undefined ? long : explain;
        this.sendResponse(code, message);
        this.sendHeader('Connection', 'close');
        let body = null;
        if (code >= 200 && ![204, 205, 304].includes(code)) {
            const e = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
            body = Buffer.from(ERROR_PAGE.replace(/%CODE%/g, String(code)).replace('%MSG%', e(message)).replace('%EXPLAIN%', e(explain)), 'utf8');
            this.sendHeader('Content-Type', 'text/html;charset=utf-8');
            this.sendHeader('Content-Length', String(body.length));
        }
        this.endHeaders();
        if (this.command !== 'HEAD' && body) this.write(body);
    }

    flush() {
        if (!this.out.length) return Promise.resolve();
        const data = Buffer.concat(this.out);
        this.out = [];
        return new Promise((resolve) => {
            if (this.sock.destroyed) return resolve();
            this.sock.write(data, () => resolve());
        });
    }

    finish(after) {
        const data = this.out.length ? Buffer.concat(this.out) : null;
        this.out = [];
        if (this.sock.destroyed) { if (after) after(); return; }
        const kill = setTimeout(() => this.sock.destroy(), 5000);
        this.sock.on('close', () => clearTimeout(kill));
        this.sock.resume();
        this.sock.end(data || undefined, () => { if (after) after(); });
    }
}

function makeHandler(rx, server) {
    const allowed = (c) => rx.originOk(c.header('Origin', ''));
    const cors = (c) => {
        if (allowed(c)) {
            c.sendHeader('Access-Control-Allow-Origin', c.header('Origin'));
            c.sendHeader('Access-Control-Allow-Private-Network', 'true');
            c.sendHeader('Vary', 'Origin');
            if (rx.project) {   // 1.0.41 — 막대가 ping 사이에 바뀐 다른 프로젝트 수신기의 응답을 쓰지 않게 (F152). Python urllib.parse.quote(safe='') 와 같은 %-인코딩
                c.sendHeader('X-Kokbar-Project', encodeURIComponent(rx.project).replace(/[!'()*]/g, (ch) => '%' + ch.charCodeAt(0).toString(16).toUpperCase()));
                c.sendHeader('Access-Control-Expose-Headers', 'X-Kokbar-Project');
            }
        }
    };
    const reply = (c, code, body = Buffer.from('{"ok":true}'), ctype = 'application/json', extra = []) => {
        if (typeof body === 'string') body = Buffer.from(body, 'utf8');
        c.sendResponse(code);
        cors(c);
        c.sendHeader('Content-Type', ctype);
        c.sendHeader('Content-Length', String(body.length));
        for (const [k, v] of extra) c.sendHeader(k, v);
        c.endHeaders();
        if (c.command !== 'HEAD') c.write(body);
    };
    const json = (c, code, obj) => reply(c, code, dumps(obj));
    const contentLength = (c) => pyInt(c.header('Content-Length') || 0);

    async function readBody(c) {               // read_body — AskError
        const length = contentLength(c);
        if (length === null || length < 0) throw new AskError(400, 'length');
        if (length > MAX_BODY) throw new AskError(413, 'too-large');
        const raw = await c.read(length);
        let body;
        try { body = loadsBytes(raw.length ? raw : Buffer.from('{}')); } catch (e) {
            if (e instanceof JsonError) throw new AskError(400, 'json');
            throw e;
        }
        if (!isPlainObj(body)) throw new AskError(400, 'shape');
        return body;
    }
    async function smallBody(c, max) {         // bar_done · inbox_say — 길이가 틀리거나 크면 null
        const length = contentLength(c);
        if (length === null) return null;
        if (!(length >= 0 && length <= max)) return null;
        const raw = await c.read(length);
        try { return loadsBytes(raw.length ? raw : Buffer.from('{}')); } catch (e) {
            if (e instanceof JsonError) return null;
            throw e;
        }
    }
    const g = (o, k, d) => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : d);

    const localPage = (c, navigate = false) => {
        const host = c.header('Host', '');
        if (!rx.selfOrigins.includes(`http://${host}`)) { c.sendError(403); return false; }
        const sfs = c.header('Sec-Fetch-Site');
        const nav = navigate && c.header('Sec-Fetch-Mode') === 'navigate' && c.header('Sec-Fetch-Dest') === 'document';   // 화면 HTML 은 다른 화면 링크의 탐색도 (1.0.43)
        if (!nav && !(sfs === undefined || sfs === 'same-origin' || sfs === 'none')) { c.sendError(403); return false; }
        return true;
    };

    function shot(c, p) {
        const name = basename(unquote(p.slice('/shot/'.length)));
        const ref = c.header('Referer', '');
        const dirs = [rx.dir, ...rx.also.map((a) => a[1])];
        const cand = dirs.map((d) => pjoin(d, 'asks', name)).find((x) => isFile(x));
        const fpath = cand || pjoin(rx.dir, 'asks', name);
        const u = urlparse(ref);
        const okRef = rx.origins.concat(rx.linkOrigins).some((o) => ref === o || ref.startsWith(o + '/'))
            || (rx.anyLocal && !!(u.scheme && u.netloc) && rx.originOk(`${u.scheme}://${u.netloc}`))
            || rx.selfOrigins.some((o) => ref.startsWith(o + '/inbox'));
        if (!okRef || !name || !isFile(fpath)) { c.sendError(name && isFile(fpath) ? 403 : 404); return; }
        const real = realpath(fpath);
        if (isLink(fpath) || !rx.shotRoots.some((r) => real.startsWith(r + path.sep))) { c.sendError(403); return; }
        const data = fs.readFileSync(fpath);
        c.sendResponse(200);
        c.sendHeader('Content-Type', name.toLowerCase().endsWith('.png') ? 'image/png' : 'image/jpeg');
        c.sendHeader('Content-Length', String(data.length));
        c.sendHeader('Cache-Control', 'private, max-age=3600');
        c.endHeaders();
        c.write(data);
    }

    function about(script = '') {
        const vs = versions(rx.releases);
        return {
            ok: true, project: rx.project, dir: abspath(rx.dir), server: VERSION, v: PROTOCOL, version: rx.version, latest: vs.length ? vs[vs.length - 1] : '',
            releases: vs, also: rx.also.filter((a) => a[0] !== 'forge' || !rx.forgeDir).map((a) => ({ name: a[0], dir: abspath(a[1]) })),
            forge: rx.forgeDir ? abspath(rx.forgeDir) : '',
            forge_handler: !!rx.onForge, forge_updates: forgeUpdates(rx.forgeDir, script),   // 1.0.37
            links: { atelier: rx.atelier },   // 연동 (link 1)
        };
    }

    function script(c, p) {
        let version, name;
        if (p.startsWith('/v/')) {
            const parts = p.slice(3).split('/');
            if (parts.length !== 2) { c.sendError(404); return; }
            [version, name] = parts;
        } else {
            version = rx.version;
            name = p.replace(/^\/+/, '');
            if (!version) {
                reply(c, 404, dumps({ ok: false, reason: 'no-version', message: '고정 버전이 없다 — kokbar serve --version 1.0.0 (또는 /v/<버전>/kokbar.js)' }));
                return;
            }
        }
        const fp = resolveRelease(rx.releases, version, name);
        if (!fp) { c.sendError(404); return; }
        const data = fs.readFileSync(fp);
        const etag = '"' + crypto.createHash('sha256').update(data).digest('hex').slice(0, 32) + '"';
        const cache = version === 'latest' || !p.startsWith('/v/') ? 'no-cache' : 'public, max-age=31536000, immutable';
        const extra = [['ETag', etag], ['Cache-Control', cache], ['X-Kokbar-Version', path.basename(path.dirname(fp))], ['Cross-Origin-Resource-Policy', 'cross-origin']];
        if (c.header('If-None-Match') === etag) {
            c.sendResponse(304);
            for (const [k, v] of extra) c.sendHeader(k, v);
            c.endHeaders();
            return;
        }
        if (!(name in JS_TYPES)) throw new Error(`KeyError: ${strRepr(name)}`);
        reply(c, 200, data, JS_TYPES[name], extra);
    }

    async function doGet(c) {
        const u = urlparse(c.path);
        const p = u.path;
        const qs = parseQs(u.query);
        const q1 = (k) => (qs.has(k) ? qs.get(k) : '');
        if (p === '/history') {
            if (!allowed(c)) { c.sendError(403); return; }
            let limit = pyInt(qs.has('limit') ? qs.get('limit') : '30');
            limit = limit === null ? 30 : Math.max(1, Math.min(500, limit));
            const kind = q1('kind');
            const source = strip(q1('source'));
            const mp = cpSlice(strip(q1('path')), 300);
            const q = cpSlice(strip(q1('q')), 200);
            const star = q1('star') === '1';
            if (star) limit = null;
            const h = readHistory(rx.dir, limit, KINDS.includes(kind) ? kind : null, q1('own') === '1' ? [] : rx.also, {   // own=1 — --also 를 자르기 전에 뺀다 (화면 표시 1.0.34)
                source: source || null, labelOf: (o) => rx.labelOf(o), path: mp || null, q: q || null, star,
                openOnly: q1('open') === '1',   // 열린 것 전부 (1.0.38 업무 칩)
                ids: q1('ids') ? q1('ids').split(',').filter((x) => /^[0-9a-z-]{1,40}$/.test(x)).slice(0, 200) : null,
            });
            reply(c, 200, dumps({ ...h, ok: true }));
            return;
        }
        if (p === '/context') {
            if (!allowed(c)) { c.sendError(403); return; }
            const ask = strip(q1('id'));
            if (!ask) { json(c, 400, { ok: false, reason: 'id' }); return; }
            const chain = askChain(rx.dir, ask, strip(q1('src')), rx.also);
            if (chain === null) { json(c, 404, { ok: false, reason: 'not-found' }); return; }
            json(c, 200, { ok: true, id: ask, chain });
            return;
        }
        if (p === '/draft') {
            if (!allowed(c)) { c.sendError(403); return; }
            const w = q1('w');
            if (!DRAFTS.valid(w)) { json(c, 400, { ok: false, reason: 'where' }); return; }
            json(c, 200, { ok: true, images: DRAFTS.load(rx.dir, c.header('Origin', ''), w) });
            return;
        }
        if (p.startsWith('/shot/')) { shot(c, p); return; }
        if (p === '/notes') {
            if (!allowed(c)) { c.sendError(403); return; }
            reply(c, 200, dumps({ ok: true, notes: readNotes(rx.dir, 500, rx.also) }));
            return;
        }
        if (p === '/ping') {   // 되돌림 번호 (1.0.42 F154) — receiver.py 와 같다
            const n = q1('n');
            if (/^[A-Za-z0-9]{1,40}$/.test(n)) { reply(c, 200, dumps({ ...rx.pingObj, n })); return; }
            reply(c, 200, rx.ping); return;
        }
        if (p === '/events') {   // 업무 사건 피드 (1.0.39) — receiver.py 와 같다
            if (!allowed(c)) { c.sendError(403); return; }
            const sv = q1('since');
            json(c, 200, readEvents(rx.dir, /^[0-9]{1,12}$/.test(sv) ? Number(sv) : null));
            return;
        }
        if (p === '/about') {
            if (!allowed(c)) { c.sendError(403); return; }
            json(c, 200, about(q1('script')));
            return;
        }
        if (p.startsWith('/v/') || ['/kokbar.js', '/kokbar.mjs', '/kokbar.d.ts', '/early.js'].includes(p)) { script(c, p); return; }
        if (p === '/inbox' || p === '/inbox/') {
            if (!localPage(c)) return;
            reply(c, 200, inboxPage(rx), 'text/html; charset=utf-8', [['Cache-Control', 'no-store'], ['X-Frame-Options', 'DENY'],
                ['Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'"]]);
            return;
        }
        if (p === '/inbox/data') {
            if (!localPage(c)) return;
            reply(c, 200, dumps(inboxData(rx)), 'application/json; charset=utf-8', [['Cache-Control', 'no-store']]);
            return;
        }
        if (p === '/activity' || p === '/activity/') {   // 활동 기록 화면 (1.0.43) — receiver.py 와 같다
            if (!localPage(c, true)) return;
            reply(c, 200, actPage(rx), 'text/html; charset=utf-8', [['Cache-Control', 'no-store'], ['X-Frame-Options', 'DENY'],
                ['Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'"]]);
            return;
        }
        if (p === '/activity/data') {
            if (!localPage(c)) return;
            const pg = q1('page'), an = q1('n');   // n — 「더 보기」 기준점 (r48 R8)
            reply(c, 200, dumps(actData(rx, q1('day'), cpSlice(q1('path'), 300), /^[0-9]{1,7}$/.test(pg) ? Number(pg) : 1, /^[0-9]{1,9}$/.test(an) ? Number(an) : null)), 'application/json; charset=utf-8', [['Cache-Control', 'no-store']]);
            return;
        }
        c.sendError(404);
    }

    function doOptions(c) {
        c.sendResponse(204);
        cors(c);
        c.sendHeader('Access-Control-Allow-Methods', 'GET, POST');
        c.sendHeader('Access-Control-Allow-Headers', 'Content-Type');
        c.endHeaders();
    }

    function askSource(c, folder, request, url) {
        const typed = originHost(c.header('Origin', '')) || originHost(url);
        const parent = parentOf(request);
        let origin = typed, label = '';
        if (parent) {
            const items = inheritSources(readAsks(folder));
            const p = items.find((x) => x.id === parent);
            if (p && p.origin) { origin = p.origin; label = p.source; }
        }
        return { origin, source: label || rx.labelOf(origin), from: typed, from_label: rx.labelOf(typed), parent };
    }

    function clearSentDraft(c, body, request) {
        const origin = c.header('Origin', '');
        if (!origin) return;
        const m = FU_ASK.exec(request || '');
        const where = m ? `fu-${m[1]}` : g(body, 'draft', undefined);
        if (!DRAFTS.valid(where)) return;
        const seq = g(body, 'draft_seq', undefined);
        if (typeof seq !== 'number') return;
        const key = `${DRAFTS.slug(origin)}\u0000${where}`;
        const prev = rx.draftSeq.has(key) ? rx.draftSeq.get(key) : -Infinity;
        if (prev > seq) return;   // 보낸 뒤 그 칸에 새로 붙인 사진이 먼저 도착했다 — 이 문의의 것이 아니라 지우지 않는다 (1.0.37)
        rx.draftSeq.set(key, seq);
        try { DRAFTS.save(rx.dir, origin, where, []); } catch (e) {
            err(`보낸 문의의 사진 초안을 지우지 못했다: ${pyErrRepr(e)}\n`);
        }
    }

    async function readAsk(c, folder = null) {
        folder = folder || rx.dir;
        const deadline = Date.now() + REQ_BUDGET_MS;
        const length = contentLength(c);
        if (length === null || length < 0) throw new AskError(400, 'length');
        if (length > MAX_BODY) throw new AskError(413, 'too-large');
        const raw = await c.read(length);
        let body;
        try { body = loadsBytes(raw.length ? raw : Buffer.from('{}')); } catch (e) {
            if (e instanceof JsonError) throw new AskError(400, 'json');
            throw e;
        }
        if (!isPlainObj(body)) throw new AskError(400, 'shape');
        if (typeof g(body, 'text', '') !== 'string') throw new AskError(400, 'empty');   // receiver.py 와 같다 (퍼징 1.0.38)
        let text = defang(strip(pyStr(g(body, 'text', ''))));
        if (!strip(text)) throw new AskError(400, 'empty');
        const imgs = g(body, 'images', undefined);
        const decoded = decodeImages(truthy(imgs) ? imgs : []);
        const probe = askFields({ done: false, date: '', time: '', id: '-', lines: text.split('\n') });
        const bk = g(body, 'kind', undefined);
        const kind = probe.kind_guess && KINDS.includes(bk) ? bk : probe.kind;
        text = withKindLine(text, kind);
        const now = new Date();
        const url = pyStr(g(body, 'url', ''));
        // 같은 문의를 두 번 받으면 쓰지 않고 앞 id 를 돌려준다 (1.0.37)
        const cid = validCid(g(body, 'cid', undefined)) ? g(body, 'cid', undefined) : null;
        const prepare = () => {
            const src = askSource(c, folder, probe.request, url);
            if (src.origin) text = withSourceLines(text, sourceText(src.source, src.origin), src.from !== src.origin ? sourceText(src.from_label, src.from) : '');
            const askId = newAskId();
            const shots = saveShots(folder, decoded, now, askId);
            if (shots.length) text += '\n화면 사진:\n' + shots.map((x) => '  ' + x).join('\n');
            let log = null;
            if (rx.serverLogs.length && folder === rx.dir) {   // 서버 로그 꼬리 (1.0.41) — forge 문의에는 안 붙인다
                let line;
                try { [line, log] = slAttach(rx.serverLogs, rx.logRoot, rx.serverLogLines, folder, askId, now, slValidFails(g(body, 'fails', undefined))); } catch (e) { line = `서버 로그 없음: 오류(${e && e.code ? 'OSError' : (e && e.name) || 'Error'})`; }
                text += '\n' + line;
            }
            const ask = { id: askId, kind, text, url, images: shots, source: src.source || src.origin, origin: src.origin, from: src.from, parent: src.parent };
            if (log) ask.server_log = log;
            return ask;
        };
        const commit = (ask) => {
            fs.mkdirSync(folder, { recursive: true });
            appendAsk(folder, ask.id, ask.text, now);
        };
        const after = (ask) => {
            if (g(body, 'star', undefined) === true) setStar(folder, ask.id, true);
            clearSentDraft(c, body, probe.request);
        };
        // 같은 cid 는 cids.lock 안에서 한 번만 (codex 검토 1~4차). 요청 마감까지 못 잡으면 503 busy (codex 4차 P2)
        let ask;
        try { ask = saveOnce(folder, cid, prepare, commit, deadline, after); } catch (e) {
            if (e.code !== 'EKOKBARBUSY') throw e;
            err(`문의를 받지 못했다 — ${e.message}\n`);
            throw new AskError(503, 'busy');
        }
        if (ask.dup) return ask;
        if (folder === rx.dir) await rx.rebuildPage();
        return ask;
    }

    async function saveDraft(c) {
        let body, decoded, w;
        try {
            body = await readBody(c);
            w = g(body, 'w', undefined);
            const im = g(body, 'images', undefined);
            const images = truthy(im) ? im : [];
            if (!DRAFTS.valid(w) || !Array.isArray(images) || images.length > DRAFTS.MAX_IMAGES) throw new AskError(400, 'shape');
            decoded = decodeImages(images);
        } catch (e) {
            if (e instanceof AskError) { json(c, e.code, { ok: false, reason: e.reason }); return; }
            throw e;
        }
        let seq = g(body, 'seq', undefined);
        seq = typeof seq === 'number' ? seq : null;
        let n;
        try {
            const key = `${DRAFTS.slug(c.header('Origin', ''))}\u0000${w}`;
            if (seq !== null && seq <= (rx.draftSeq.has(key) ? rx.draftSeq.get(key) : -Infinity)) { json(c, 200, { ok: true, stale: true }); return; }
            if (seq !== null) rx.draftSeq.set(key, seq);
            n = DRAFTS.save(rx.dir, c.header('Origin', ''), w, decoded);
        } catch (e) {
            if (!e.code) throw e;
            err(`임시 저장 사진을 쓰지 못했다: ${pyErrRepr(e)}\n`);
            json(c, 500, { ok: false, reason: 'save' });
            return;
        }
        json(c, 200, { ok: true, images: n });
    }

    const findFolder = (ask) => [rx.dir, rx.forgeDir].find((d) => d && readAsks(d).some((x) => x.id === ask)) || '';
    const otherHas = (ask) => rx.also.some((a) => readAsks(a[1]).some((x) => x.id === ask));

    async function barDone(c) {
        const body = await smallBody(c, 64 * 1024);
        if (!isPlainObj(body) || !pyStr(g(body, 'ask', ''))) { json(c, 400, { ok: false, reason: 'shape' }); return; }
        const ask = pyStr(body.ask);
        const tx = g(body, 'text', '');   // null 은 빈 글 (r48 F214 — 「None」 으로 남았다)
        const text = cpSlice(strip(tx === null ? '' : pyStr(tx)), 2000) || '화면에서 완료 처리';
        const folder = findFolder(ask);
        if (!folder) {
            const other = otherHas(ask);
            json(c, other ? 403 : 404, { ok: false, reason: other ? 'read-only' : 'not-found' });
            return;
        }
        const r = say(text, { ask, kind: '완료', asksDir: folder, notes: pjoin(folder, 'notes.jsonl'), by: 'bar' });
        json(c, 200, { ok: true, marked: r.marked });
    }

    async function barStar(c) {
        let body;
        try { body = await readBody(c); } catch (e) {
            if (e instanceof AskError) { json(c, e.code, { ok: false, reason: e.reason }); return; }
            throw e;
        }
        const a = g(body, 'ask', undefined);
        const ask = truthy(a) ? pyStr(a) : '';
        if (!ask) { json(c, 400, { ok: false, reason: 'shape' }); return; }
        const folder = findFolder(ask);
        if (!folder) {
            const other = otherHas(ask);
            json(c, other ? 403 : 404, { ok: false, reason: other ? 'read-only' : 'not-found' });
            return;
        }
        const on = truthy(g(body, 'on', undefined));
        setStar(folder, ask, on);
        json(c, 200, { ok: true, star: on });
    }

    async function forgeAsk(c) {
        if (!rx.forgeDir) { json(c, 404, { ok: false, reason: 'no-forge' }); return; }
        let ask;
        try { ask = await readAsk(c, rx.forgeDir); } catch (e) {
            if (e instanceof AskError) { json(c, e.code, { ok: false, reason: e.reason }); return; }
            err(`forge 문의를 저장하지 못했다: ${pyErrRepr(e)}\n`);
            json(c, 500, { ok: false, reason: 'save' });
            return;
        }
        if (ask.dup) { json(c, 200, { ok: true, id: ask.id, dup: true }); return; }
        rx.runOnAsk(ask, rx.onForge, rx.forgeDir);
        json(c, 200, { ok: true, id: ask.id });
    }

    async function postActivity(c) {   // POST /activity (1.0.43) — receiver.post_activity 와 같다
        if (!rx.activity) { json(c, 404, { ok: false, reason: 'off' }); return; }
        const length = contentLength(c);
        if (length === null || length < 0) { json(c, 400, { ok: false, reason: 'length' }); return; }
        if (length > ACT.MAX_BODY) { json(c, 413, { ok: false, reason: 'too-large' }); return; }
        const raw = await c.read(length);
        let body;
        try { body = loadsBytes(raw.length ? raw : Buffer.from('{}')); } catch (e) {
            if (e instanceof JsonError) { json(c, 400, { ok: false, reason: 'json' }); return; }
            throw e;
        }
        const now = new Date();
        let rows, good, bad;
        try { [rows, good, bad] = actRows(body, rx.project, now, originHost(c.header('Origin', ''))); } catch (e) {
            if (e instanceof ActBodyError) { json(c, e.code, { ok: false, reason: e.reason }); return; }
            throw e;
        }
        const bid = actBidOf(body);
        if (bid && rx.activityBids.has(bid)) { json(c, 200, { ok: true, saved: 0, bad: 0, dropped: 0, dup: true }); return; }   // 같은 묶음 다시 (r48 R3)
        let dropped;
        try { dropped = actSave(rx.dir, rows, good, now); if (bid) rx.activityBids.add(bid); } catch (e) {
            err(`활동 기록을 쓰지 못했다: ${pyErrRepr(e)}\n`);
            json(c, 500, { ok: false, reason: 'save' });
            return;
        }
        json(c, 200, { ok: true, saved: good - dropped, bad, dropped });
    }

    async function inboxSay(c) {
        if (!rx.selfOrigins.includes(c.header('Origin', '')) || !rx.selfOrigins.includes(`http://${c.header('Host', '')}`)) { c.sendError(403); return; }
        const body = await smallBody(c, 1024 * 1024);
        if (!isPlainObj(body)) { json(c, 400, { ok: false, reason: 'json' }); return; }
        const tx = g(body, 'text', '');   // null 은 빈 글 (r48 F214)
        const ask = pyStr(g(body, 'ask', '')), text = strip(tx === null ? '' : pyStr(tx)), kind = pyStr(g(body, 'kind', '진행'));
        if (!SAY_KINDS.includes(kind) || !text || !ask) { json(c, 400, { ok: false, reason: 'shape' }); return; }
        if (!readAsks(rx.dir).some((x) => x.id === ask)) {
            const other = otherHas(ask);
            json(c, other ? 403 : 404, { ok: false, reason: other ? 'read-only' : 'not-found' });
            return;
        }
        const r = say(text, { ask, kind, asksDir: rx.dir, notes: pjoin(rx.dir, 'notes.jsonl'), by: 'inbox' });
        json(c, 200, { ok: true, note: r.row, marked: r.marked });
    }

    async function doPost(c) {
        if (c.path === '/inbox/say') return inboxSay(c);
        if (c.path === '/forge' && allowed(c)) return forgeAsk(c);
        if (c.path === '/draft' && allowed(c)) return saveDraft(c);
        if (c.path === '/done' && allowed(c)) return barDone(c);
        if (c.path === '/star' && allowed(c)) return barStar(c);
        if (c.path === '/activity' && allowed(c)) return postActivity(c);
        if (c.path !== '/ask' || !allowed(c)) { c.sendError(403); return; }
        if (!rx.keep) {
            if (rx.taken) { reply(c, 503, '{"ok":false,"reason":"busy"}'); return; }
            rx.taken = true;
        }
        let ask;
        try { ask = await readAsk(c); } catch (e) {
            if (!rx.keep) rx.taken = false;
            if (e instanceof AskError) { reply(c, e.code, dumps({ ok: false, reason: e.reason }, { ascii: true })); return; }
            err(`문의를 저장하지 못했다: ${pyErrRepr(e)}\n`);
            reply(c, 500, '{"ok":false,"reason":"save"}');
            return;
        }
        if (ask.dup) {   // 이미 받은 문의 — ASK 줄 · on-ask 를 다시 내지 않고 once 모드도 끝내지 않는다 (1.0.37)
            if (!rx.keep) rx.taken = false;
            json(c, 200, { ok: true, id: ask.id, dup: true });
            return;
        }
        // 기록이 끝났으면 세션에 먼저 알린다 — 브라우저 응답이 실패해도 ASK 는 나가고 once 모드는 끝난다
        out('ASK ' + dumps(ask) + '\n');
        rx.runOnAsk(ask);
        json(c, 200, { ok: true, id: ask.id });   // 1.0.37 — 막대 알림 「접수 <id 앞 6>」
        if (!rx.keep) c.after = () => server.shutdown();
    }

    return async (c) => {
        const m = { GET: doGet, POST: doPost, OPTIONS: doOptions }[c.command];
        if (!m) { c.sendError(501, `Unsupported method (${strRepr(c.command)})`); return; }
        await m(c);
        if (c.after) {
            const after = c.after;
            c.after = null;
            await c.flush();
            await new Promise((r) => { if (c.sock.destroyed) r(); else c.sock.end(r); });
            after();
        }
    };
}

async function serve(rx) {
    await rx.probeLink();   // 켜기 전에 한 번 (receiver.serve 와 같다)
    return new Promise((res) => {
        let timer = null, busy = false;
        const resolve = (code) => {   // 끝날 때 — 찾기를 멈추고 내 실행 파일을 지운다
            if (timer) clearInterval(timer);
            rx.removeRun();
            res(code);
        };
        const srv = net.createServer();
        const state = { srv, shutdown: () => { srv.close(); for (const s of socks) s.destroy(); resolve(0); } };
        const socks = new Set();
        const handler = makeHandler(rx, state);
        srv.on('connection', (sock) => {
            socks.add(sock);
            sock.on('close', () => socks.delete(sock));
            new Conn(sock, handler);   // eslint-disable-line no-new
        });
        srv.on('error', (e) => {
            err(`포트 ${rx.port} 를 잡지 못했다 (${strerror(e)}) — 누가 쓰고 있다. 다른 번호로 옮기지 않는다 · lsof -nP -iTCP:${rx.port} -sTCP:LISTEN\n`);
            resolve(2);
        });
        srv.on('listening', () => {
            const al = rx.origins.concat(rx.anyLocal ? ['local(이 컴퓨터 전부)'] : []);
            rx.writeRun();
            if (rx.link) {
                timer = setInterval(async () => {
                    if (busy) return;
                    busy = true;
                    try { await rx.probeLink(); } catch (e) { err(`Atelier 찾기 오류: ${pyErrRepr(e)}\n`); } finally { busy = false; }
                }, LINK_EVERY);
                timer.unref();
            }
            out(`READY http://127.0.0.1:${rx.port} · 허용 ${al.join(', ')} · 기록 ${rx.dir} · 프로젝트 ${rx.project || '-'} · ${rx.mode()}\n`);
        });
        process.on('SIGINT', () => { srv.close(); resolve(0); });
        process.on('SIGTERM', () => { srv.close(); resolve(0); });   // receiver.serve 와 같다 — 깨끗이 끝내고 0
        try { srv.listen({ port: rx.port, host: '127.0.0.1', exclusive: true }); } catch (e) {
            err(`포트 ${rx.port} 를 잡지 못했다: ${e.message}\n`);
            resolve(1);
        }
    });
}

// ── 명령 (cli.py) ────────────────────────────────────────────────
function offValue(v) { return ['off', 'none', '-', ''].includes(strip(pyStr(v)).toLowerCase()) ? '' : v; }

function actOn(v) {   // cli._on (1.0.43) — off · false · no · 0 · none · - 면 끔
    if (typeof v === 'boolean') return v;
    return !['off', 'false', 'no', '0', 'none', '-'].includes(strip(pyStr(v)).toLowerCase());
}

function serverLogOpts(a, st, folder) {   // cli._server_logs (1.0.41)
    let logs = st.get('server_logs', a.server_log, 'serve', []);
    if (typeof logs === 'string') logs = logs.split(',').map((x) => strip(x)).filter(Boolean);
    const lines = st.get('server_log_lines', a.server_log_lines, 'serve', SL.DEFAULT_LINES);
    return { serverLogs: (logs || []).slice(), serverLogLines: lines, logRoot: slProjectRoot(expanduser(folder), st.path ? path.dirname(st.path) : null) };
}

async function cmdServe(a, st) {
    let port = st.get('port', a.port, 'serve');
    if (port === null || port === undefined || port === '') {
        err('포트가 없다 — kokbar serve <포트> (또는 KOKBAR_PORT · kokbar.toml [serve] port). 기본 포트는 두지 않는다\n');
        return 1;
    }
    const pn = pyInt(port);
    if (pn === null) { err(`포트는 숫자다: ${pyStr(port)}\n`); return 1; }
    port = pn;
    let origins = st.get('origins', a.origin, 'serve', []);
    if (typeof origins === 'string') origins = origins.split(',').map((o) => strip(o)).filter(Boolean);
    const folder = st.get('dir', a.dir, 'serve', process.cwd());
    const mode = st.get('mode', a.mode, 'serve', 'once');
    if (mode !== 'once' && mode !== 'continuous') { err('--mode 는 once · continuous\n'); return 1; }
    let also = st.get('also', a.also, 'serve', []);
    if (typeof also === 'string') also = [also];
    let sources = st.get('sources', a.source, 'serve', []);
    if (typeof sources === 'string') sources = sources.split(',').map((x) => strip(x)).filter(Boolean);
    else if (isPlainObj(sources)) sources = Object.entries(sources).map(([k, v]) => `${k}=${pyStr(v)}`);
    const rx = new Receiver({
        port, origins: origins.map(pyStr), folder: expanduser(folder), project: st.get('project', a.project, 'serve', ''), keep: a.keep || mode === 'continuous',
        also: also.map(alsoSpec), version: st.get('version', a.version, 'serve', ''),
        releasesDir: st.get('releases', a.releases, 'serve', defaultReleases()), onAsk: st.get('on_ask', a.on_ask, 'serve', ''),
        forgeDir: offValue(st.get('forge_dir', a.forge_dir, 'serve', defaultForgeDir())), onForge: st.get('on_forge', a.on_forge, 'serve', ''),
        sources: sources.map(sourceSpec), sourcesFile: st.get('sources_file', a.sources_file, 'serve', null),
        activity: actOn(st.get('activity', a.activity, 'serve', true)),
        link: actOn(st.get('link', null, 'serve', 'auto')),   // Atelier 연동 (link 1) — cli.py 와 같다
        ...serverLogOpts(a, st, folder),
    });
    for (const [spec, , why] of slCheck(rx.serverLogs, rx.logRoot)) {
        if (why === '프로젝트 폴더 밖') err(`서버 로그 ${spec} 는 프로젝트 폴더 ${rx.logRoot} 밖이라 읽지 않는다\n`);
        else if (why) err(`서버 로그 ${spec} — ${why} (문의마다 다시 본다)\n`);
    }
    if (!rx.origins.length && !rx.anyLocal) err('허용 origin 이 없다 — 화면에서 보내기 · 기록은 403. /ping · /v/ · /inbox 만 된다 (--allow-origin 으로 준다)\n');
    return serve(rx);
}

function cmdSay(a, st) {
    const base = st.get('dir', a.dir, 'say', process.cwd());
    const asksDir = st.get('asks_dir', a.asks_dir, 'say', base);
    let notes = st.get('notes', a.notes, 'say', '');
    if (!notes && a.dir) notes = pjoin(base, 'notes.jsonl');
    const text = a.text.join(' ');
    let r;
    try {
        r = say(text, { ask: a.ask, kind: a.kind, asksDir, notes, card: a.card, state: a.state, label: a.label, hook: st.get('hook', a.hook, 'say', ''), need: a.need, images: a.img || [] });
    } catch (e) {
        if (e instanceof SayError) { err(e.message + '\n'); return e.code; }
        throw e;
    }
    if (a.kind === '진행' && !a.need && asksBack(text)) {
        err('경고: 「진행」 인데 되묻는 말로 끝난다 — 사용자 결정을 기다리면 --need (또는 --kind 질문) 를 붙인다. 막대의 「확인 필요」 에 뜬다\n');
    }
    if (a.ask && r.marked === false) out(`asks.md 에 그 문의 id 가 없다: ${a.ask}\n`);
    else if (a.ask) {
        try { markRead(expanduser(asksDir), [a.ask]); } catch (e) { if (!e.code) throw e; }
    }
    const ts = r.row ? r.row.ts : '-';
    out(['남김', ts, a.kind, a.ask || '-', ...(a.card ? [`${a.card}→${a.state || '-'}`] : [])].join(' ') + '\n');
    return 0;
}

function askMatches(ask, wants) {
    if (!wants || !wants.length) return true;
    const o = dget(ask, 'origin', undefined);
    const origin = pyStr(truthy(o) ? o : originHost(dget(ask, 'url', ''))).toLowerCase();
    const have = new Set([origin, portOf(origin), pyStr(dget(ask, 'source', '')).toLowerCase()]);
    have.delete('');
    return wants.some((w) => have.has(strip(w).toLowerCase()));
}

async function cmdWait(a, st) {
    const log = a.log || pjoin(st.get('dir', a.dir, 'serve', process.cwd()), 'receiver.log');
    let fd;
    try { fd = fs.openSync(log, 'r'); } catch (e) {
        err(`기록을 열지 못했다: ${log} (${strerror(e)})\n`);
        return 1;
    }
    try {
        let pos = fs.fstatSync(fd).size;
        const readFrom = (start) => {
            const size = fs.fstatSync(fd).size;
            if (size <= start) return Buffer.alloc(0);
            const b = Buffer.alloc(size - start);
            const n = fs.readSync(fd, b, 0, b.length, start);
            return b.subarray(0, n);
        };
        if (a.after) {
            const all = readFrom(0);
            const needle = Buffer.from(`"id": "${a.after}"`, 'utf8');
            let off = 0;
            while (off < all.length) {
                const j = all.indexOf(10, off);
                const end = j < 0 ? all.length : j + 1;
                const line = all.subarray(off, end);
                if (line.subarray(0, 4).toString('latin1') === 'ASK ' && line.indexOf(needle) >= 0) pos = end;
                off = end;
            }
        }
        const endAt = a.timeout ? Date.now() / 1000 + a.timeout : null;
        let got = 0, buf = Buffer.alloc(0);
        const dec = new TextDecoder('utf-8');
        for (;;) {
            const chunk = readFrom(pos);
            if (chunk.length) {
                pos += chunk.length;
                buf = Buffer.concat([buf, chunk]);
                let j;
                while ((j = buf.indexOf(10)) >= 0) {
                    const line = buf.subarray(0, j);
                    buf = buf.subarray(j + 1);
                    if (line.subarray(0, 4).toString('latin1') !== 'ASK ') continue;
                    let ask;
                    try { ask = loadsBytes(line.subarray(4)); } catch { continue; }
                    if (isPlainObj(ask) && askMatches(ask, a.source)) {
                        out(dec.decode(line) + '\n');
                        try { markRead(dirname(abspath(log)), [dget(ask, 'id', '')]); } catch (e) { if (!e.code) throw e; }
                        got += 1;
                        if (got >= a.count) return 0;
                    }
                }
            } else {
                try {
                    if (fs.statSync(log).size < pos) { pos = 0; buf = Buffer.alloc(0); }
                } catch { /* 지워짐 */ }
                if (endAt && Date.now() / 1000 > endAt) return 3;
                await new Promise((r) => setTimeout(r, Math.max(0, a.interval * 1000)));
            }
        }
    } finally {
        fs.closeSync(fd);
    }
}

function cmdRead(a, st) {
    const d = expanduser(st.get('dir', a.dir, 'say', process.cwd()));
    const have = new Set(readAsks(d).map((x) => x.id));
    const bad = a.ids.filter((i) => !have.has(i));
    if (bad.length) err('asks.md 에 없는 문의 id: ' + bad.join(' ') + '\n');
    const added = markRead(d, a.ids.filter((i) => have.has(i)));
    const already = a.ids.length - bad.length - added.length;
    out(['읽음', added.join(' ') || '-', already ? `(이미 ${already}건)` : ''].join(' ') + '\n');
    return bad.length ? 1 : 0;
}

const REACT = `import { useEffect } from 'react';

// 콕바 — 개발 중에만. 전역 window.Kokbar.mount 를 쓴다 (스크립트는 한 번만 불러온다)
// 허용 호스트는 막대 쪽 고정 목록과 같다: localhost · 127.0.0.1 · ::1 · *.localhost · *.test
export default function Kokbar() {
  useEffect(() => {
    if (!/^(localhost|127\\.0\\.0\\.1|\\[::1\\]|.+\\.localhost|.+\\.test)$/.test(location.hostname)) return;
    let k, gone = false, s = document.querySelector('script[data-kokbar-loader]');
    const go = () => { if (!gone && window.Kokbar) k = window.Kokbar.mount({ askUrl: '{ask}', project: '{project}', preset: '{preset}' }); };
    if (window.Kokbar) go();
    else {
      if (!s) { s = document.createElement('script'); s.src = '{src}'; s.dataset.kokbarLoader = '1'; document.head.appendChild(s); }
      s.addEventListener('load', go, { once: true });
    }
    return () => {                       // 언마운트 — 늦게 끝난 load 가 막대를 다시 만들지 않게
      gone = true;
      if (s) s.removeEventListener('load', go);
      if (k) k.destroy();
    };
  }, []);
  return null;
}`;
function fill(t, vals) { return t.replace(/\{(ask|project|preset|src)\}/g, (m, k) => vals[k]); }

function cmdSnippet(a, st) {
    const port = a.port || st.get('port', null, 'serve');
    if (!truthy(port)) { err('포트가 없다 — kokbar snippet --port <수신기 포트>\n'); return 1; }
    const v = a.version || st.get('version', null, 'serve') || VERSION;
    const project = a.project || st.get('project', null, 'serve', '') || 'my-app';
    const base = a.src || `http://127.0.0.1:${pyStr(port)}/v/${pyStr(v)}/kokbar.js`;
    const ask = `http://127.0.0.1:${pyStr(port)}`;
    const vals = { src: base, ask, project: pyStr(project), preset: a.preset };
    if (a.kind === 'html') {
        const extra = a.src ? ` data-ask-url="${ask}"` : '';
        out(`<script src="${base}"${extra} data-enabled="true" data-project="${pyStr(project)}" data-preset="${a.preset}" defer></script>\n`);
    } else if (a.kind === 'react') out(fill(REACT, vals) + '\n');
    else if (a.kind === 'next') out("'use client';\n" + fill(REACT, vals) + '\n');
    return 0;
}

function cmdVersion(a, st) {
    const rel = pathStr(pyStr(st.get('releases', null, 'serve', defaultReleases())));
    out(`kokbar ${VERSION} (프로토콜 v${PROTOCOL}) · 릴리스 ${versions(rel).join(', ') || '없음'} · ${rel}\n`);
    return 0;
}

// ── 인자 (argparse 흉내 — 같은 받아들임 · 같은 오류 · 종료 코드 2) ──
// argparse 가 COLUMNS=80 으로 찍는 도움말 그대로 (Python 판 --help 출력)
const HELP = {
    top: "usage: kokbar [-h]\n              {serve,say,wait,read,mcp,release,vendor,doctor,snippet,version}\n              ...\n\n콕바 1.0 — 수신기 · say · release · vendor · doctor · snippet\n\npositional arguments:\n  {serve,say,wait,read,mcp,release,vendor,doctor,snippet,version}\n    serve               수신기 (옛 serve_ask.py 와 같은 인자)\n    say                 채팅에 말 남기기 · 완료 처리\n    wait                receiver.log 에 새 ASK 줄이 올 때까지 기다린다 (--source 로 출처 거르기)\n    read                문의를 읽었다고 남긴다 — 막대 기록에 「읽음」 (wait 로 받으면 저절로)\n    mcp                 MCP 서버 (stdio) — kokbar_pending · kokbar_get ·\n                        kokbar_reply\n    release             build/kokbar.js + 서버 스냅샷 → releases/<버전>/ (덮어쓰기 거절)\n    vendor              releases/<버전> 을 <폴더>/<버전>/ 에 풀고 체크섬 검사\n    doctor              릴리스 · vendor 폴더 · 수신기 점검\n    snippet             붙이는 코드 한 토막\n    version             프로그램 버전 · 있는 릴리스\n\noptions:\n  -h, --help            show this help message and exit\n",
    serve: "usage: kokbar serve [-h] [--origin ORIGIN] [--dir DIR] [--project PROJECT]\n                    [--mode {once,continuous}] [--keep] [--also 이름=문의폴더[:답폴더]]\n                    [--version VERSION] [--releases RELEASES]\n                    [--on-ask ON_ASK] [--forge-dir FORGE_DIR]\n                    [--on-forge ON_FORGE] [--source 포트=이름]\n                    [--sources-file SOURCES_FILE] [--server-log 파일]\n                    [--server-log-lines N] [--activity on|off]\n                    [port]\n\npositional arguments:\n  port                  묶을 포트 (KOKBAR_PORT · [serve] port). 기본값 없음\n\noptions:\n  -h, --help            show this help message and exit\n  --origin ORIGIN, --allow-origin ORIGIN\n                        받아 줄 화면 주소, 스킴 · 호스트 · 포트까지 (여러 번). local = 이 컴퓨터 화면\n                        전부(포트 무관). 없으면 KOKBAR_ORIGINS(콤마) → [serve] origins\n  --dir DIR, --output-dir DIR\n                        asks.md · asks/ 를 남길 폴더 (KOKBAR_DIR · dir · 기본: 지금 폴더)\n  --project PROJECT     /ping 에 실을 프로젝트 이름 (막대의 data-project 와 같게)\n  --mode {once,continuous}\n                        once = 한 건 받고 끝(기본) · continuous = 계속\n  --keep                --mode continuous 와 같다 (옛 이름)\n  --also 이름=문의폴더[:답폴더]  다른 기록을 읽기 전용으로 섞는다\n  --version VERSION     GET /kokbar.js 가 내줄 고정 버전 (예 1.0.0)\n  --releases RELEASES   릴리스 폴더 (기본 <콕바 폴더>/releases)\n  --on-ask ON_ASK       새 문의마다 띄울 셸 명령 — 표준입력에 문의 JSON\n  --forge-dir FORGE_DIR\n                        막대 「!」 문의(콕바 자체)를 남길 폴더 (KOKBAR_FORGE_DIR · 기본: <콕바\n                        폴더>/inbox 가 있으면 그것 · off 면 끔)\n  --on-forge ON_FORGE   「!」 문의마다 띄울 셸 명령 — 표준입력에 문의 JSON (예: forge 세션 깨우기)\n  --source 포트=이름        출처 이름표 — 그 포트(또는 호스트:포트) 화면에서 온 문의에 붙일 이름 (여러 번). 예\n                        15127=feat-newsletter\n  --sources-file SOURCES_FILE\n                        출처 이름표 JSON {\"15127\": \"feat-newsletter\"} — 바뀌면 다시 읽는다\n                        (기본 <문의폴더>/sources.json)\n  --server-log 파일       서버 로그 꼬리 (1.0.41) — 문의마다 이 파일에서 실패 시각 근처 줄(못 읽으면 마지막\n                        N줄)을 가려 붙인다. 프로젝트 폴더 기준 · 그 밖은 거절 · 이름 칸 * 는 회전 파일 (여러\n                        번)\n  --server-log-lines N  서버 로그 꼬리 줄 수 (기본 80, 1~400)\n  --activity on|off     활동 기록 받기 (기본 on · KOKBAR_ACTIVITY · [serve] activity)\n",
    say: "usage: kokbar say [-h] [--ask ASK] [--kind {진행,완료,질문,안 함}] [--dir DIR]\n                  [--asks-dir ASKS_DIR] [--notes NOTES] [--label LABEL]\n                  [--card CARD] [--state STATE] [--hook HOOK] [--need]\n                  [--img FILE]\n                  [text ...]\n\npositional arguments:\n  text\n\noptions:\n  -h, --help            show this help message and exit\n  --ask ASK\n  --kind {진행,완료,질문,안 함}\n  --dir DIR             기록 폴더 — 문의(asks.md)와 답(notes.jsonl)이 같은 폴더일 때\n  --asks-dir ASKS_DIR   asks.md 가 있는 폴더\n  --notes NOTES         답 파일(.jsonl) 또는 그 폴더\n  --label LABEL         그 문의에 붙일 이름 (labels.json)\n  --card CARD           카드 id (hook 에 넘긴다 · notes 의 card)\n  --state STATE         카드 상태 (hook 에 넘긴다)\n  --hook HOOK           프로젝트 특유 동작 — 셸 명령, 표준입력에 JSON\n  --need                사용자 결정을 기다린다 — 막대 · 기록의 「확인 필요」 에 뜬다\n  --img FILE            답에 붙일 사진 (PNG · JPEG, 한 장 5MB · 4장까지) — 앞에 전= · 후= 를\n                        붙이면 꼬리표 (예 --img 후=after.png)\n",
    wait: "usage: kokbar wait [-h] [--log LOG] [--dir DIR] [--source 이름|포트|호스트:포트]\n                   [--after 문의 id] [--count COUNT] [--timeout TIMEOUT]\n\noptions:\n  -h, --help            show this help message and exit\n  --log LOG             수신기 표준출력을 받는 파일 (기본 <--dir>/receiver.log)\n  --dir DIR             기록 폴더 — --log 가 없으면 그 안의 receiver.log\n  --source 이름|포트|호스트:포트\n                        이 출처의 문의만 (여러 번). 이어 묻기는 처음 문의의 출처로 본다 — 어느 화면에서 쳤든 그\n                        세션이 받는다\n  --after 문의 id         그 문의 줄 다음부터 본다 (다시 걸 때 그 사이 온 것을 놓치지 않게). 없으면 지금 끝부터\n  --count COUNT         몇 건 받고 끝낼까 (기본 1)\n  --timeout TIMEOUT     초. 지나면 종료 코드 3 (기본 없음)\n",
    read: "usage: kokbar read [-h] [--dir DIR] 문의 id [문의 id ...]\n\npositional arguments:\n  문의 id\n\noptions:\n  -h, --help  show this help message and exit\n  --dir DIR   기록 폴더 (asks.md · reads.json)\n",
    snippet: "usage: kokbar snippet [-h] [--port PORT] [--version VERSION]\n                      [--project PROJECT] [--preset PRESET] [--src SRC]\n                      [{html,react,next}]\n\npositional arguments:\n  {html,react,next}\n\noptions:\n  -h, --help         show this help message and exit\n  --port PORT\n  --version VERSION\n  --project PROJECT\n  --preset PRESET\n  --src SRC          vendor 로 푼 파일 주소 (예 /kokbar/1.0.0/kokbar.js)\n",
    version: "usage: kokbar version [-h]\n\noptions:\n  -h, --help  show this help message and exit\n",
};
const usageOf = (name) => HELP[name].split('\n\n')[0] + '\n';
class ArgError extends Error { constructor(parser, msg) { super(msg); this.parser = parser; } }
class HelpExit extends Error { constructor(parser) { super('help'); this.parser = parser; } }

const opt = (names, dest, kind = 'store', extra = {}) => ({ names, dest, kind, ...extra });
const PARSERS = {
    serve: {
        options: [
            opt(['--origin', '--allow-origin'], 'origin', 'append'), opt(['--dir', '--output-dir'], 'dir'), opt(['--project'], 'project'),
            opt(['--mode'], 'mode', 'store', { choices: ['once', 'continuous'] }), opt(['--keep'], 'keep', 'true'), opt(['--also'], 'also', 'append'),
            opt(['--version'], 'version'), opt(['--releases'], 'releases'), opt(['--on-ask'], 'on_ask'), opt(['--forge-dir'], 'forge_dir'),
            opt(['--on-forge'], 'on_forge'), opt(['--source'], 'source', 'append'), opt(['--sources-file'], 'sources_file'),
            opt(['--server-log'], 'server_log', 'append'), opt(['--server-log-lines'], 'server_log_lines'), opt(['--activity'], 'activity'),
        ],
        positional: { dest: 'port', name: 'port', nargs: '?', dflt: null },
    },
    say: {
        options: [
            opt(['--ask'], 'ask', 'store', { dflt: '' }), opt(['--kind'], 'kind', 'store', { dflt: '진행', choices: SAY_KINDS }),
            opt(['--dir'], 'dir'), opt(['--asks-dir'], 'asks_dir'), opt(['--notes'], 'notes'), opt(['--label'], 'label', 'store', { dflt: '' }),
            opt(['--card'], 'card', 'store', { dflt: '' }), opt(['--state'], 'state', 'store', { dflt: '' }), opt(['--hook'], 'hook'), opt(['--need'], 'need', 'true'), opt(['--img'], 'img', 'append'),
        ],
        positional: { dest: 'text', name: 'text', nargs: '*', dflt: null },
    },
    wait: {
        options: [
            opt(['--log'], 'log'), opt(['--dir'], 'dir'), opt(['--source'], 'source', 'append'), opt(['--after'], 'after', 'store', { dflt: '' }),
            opt(['--count'], 'count', 'store', { dflt: 1, type: 'int' }), opt(['--timeout'], 'timeout', 'store', { dflt: 0, type: 'float' }),
            opt(['--interval'], 'interval', 'store', { dflt: 0.5, type: 'float' }),
        ],
        positional: null,
    },
    read: { options: [opt(['--dir'], 'dir')], positional: { dest: 'ids', name: '문의 id', nargs: '+', dflt: null } },
    snippet: {
        options: [
            opt(['--port'], 'port'), opt(['--version'], 'version'), opt(['--project'], 'project'), opt(['--preset'], 'preset', 'store', { dflt: 'generic' }), opt(['--src'], 'src'),
        ],
        positional: { dest: 'kind', name: 'kind', nargs: '?', dflt: 'html', choices: ['html', 'react', 'next'] },
    },
    version: { options: [], positional: null },
};
const COMMANDS = ['serve', 'say', 'wait', 'read', 'mcp', 'release', 'vendor', 'doctor', 'snippet', 'version'];

function convert(pname, spec, value, label) {
    let v = value;
    if (spec.type === 'int') { v = pyInt(value); if (v === null) throw new ArgError(pname, `argument ${label}: invalid int value: ${strRepr(value)}`); }
    if (spec.type === 'float') { v = pyFloat(value); if (v === null) throw new ArgError(pname, `argument ${label}: invalid float value: ${strRepr(value)}`); }
    if (spec.choices && !spec.choices.includes(v)) throw new ArgError(pname, `argument ${label}: invalid choice: ${strRepr(v)} (choose from ${spec.choices.join(', ')})`);
    return v;
}

function parseSub(pname, args) {
    const P = PARSERS[pname];
    const help = opt(['-h', '--help'], 'help', 'help');
    const actions = [help, ...P.options];
    const table = new Map();
    for (const a of actions) for (const nm of a.names) table.set(nm, a);
    const ns = {};
    for (const a of P.options) ns[a.dest] = a.kind === 'true' ? false : (a.dflt === undefined ? null : a.dflt);
    // 1) 모양 나누기 — O(옵션) · A(값) · -(--)
    const cls = [];
    let dd = false;
    for (const t of args) {
        if (dd) { cls.push({ t: 'A' }); continue; }
        if (t === '--') { dd = true; cls.push({ t: '-' }); continue; }
        if (!t || t[0] !== '-' || t === '-') { cls.push({ t: 'A' }); continue; }
        if (table.has(t)) { cls.push({ t: 'O', a: table.get(t), name: t, explicit: null }); continue; }
        if (t.includes('=')) {
            const [nm, , val] = partition(t, '=');
            if (table.has(nm)) { cls.push({ t: 'O', a: table.get(nm), name: nm, explicit: val }); continue; }
        }
        const tuples = [];
        if (t.startsWith('--')) {
            const [pre, sep, val] = partition(t, '=');
            for (const [nm, a] of table) if (nm.startsWith(pre)) tuples.push({ a, name: nm, explicit: sep ? val : null });
        } else if (t[1] !== '-') {
            const short = t.slice(0, 2), rest = t.slice(2);
            for (const [nm, a] of table) {
                if (nm === short) tuples.push({ a, name: nm, explicit: rest });
                else if (nm.startsWith(t)) tuples.push({ a, name: nm, explicit: null });
            }
        }
        if (tuples.length > 1) throw new ArgError(pname, `ambiguous option: ${t} could match ${tuples.map((x) => x.name).join(', ')}`);
        if (tuples.length === 1) { cls.push({ t: 'O', ...tuples[0] }); continue; }
        if (/^-\d+$|^-\d*\.\d+$/.test(t)) { cls.push({ t: 'A' }); continue; }
        if (t.includes(' ')) { cls.push({ t: 'A' }); continue; }
        cls.push({ t: 'O', a: null, name: t, explicit: null });
    }
    // 2) 차례로 먹기
    const extras = [];
    let pos = P.positional, i = 0;
    const takePositional = (start) => {          // 같은 자리부터 이어지는 A · - 를 위치 인자에
        if (!pos) return start;
        let j = start;
        while (j < args.length && cls[j].t !== 'O') j++;
        const run = [];
        for (let k = start; k < j; k++) run.push(k);
        const aIdx = run.filter((k) => cls[k].t === 'A');
        let take;
        if (pos.nargs === '*') take = run;
        else {
            const need = pos.nargs === '+' ? 1 : (pos.nargs === '?' ? 0 : 1);
            if (aIdx.length < need) return start;
            const count = pos.nargs === '+' ? aIdx.length : Math.min(1, aIdx.length);
            const lastA = count ? aIdx[count - 1] : start - 1;
            let end = lastA + 1;
            while (end < j && cls[end].t === '-') end++;
            take = run.filter((k) => k < end);
        }
        let vals = take.map((k) => args[k]);
        const dashAt = take.findIndex((k) => cls[k].t === '-');
        if (dashAt >= 0) vals.splice(dashAt, 1);
        const label = pos.name;
        if (pos.nargs === '?') ns[pos.dest] = vals.length ? convert(pname, pos, vals[0], label) : (typeof pos.dflt === 'string' ? convert(pname, pos, pos.dflt, label) : pos.dflt);
        else if (pos.nargs === '*') ns[pos.dest] = vals.length ? vals.map((v) => convert(pname, pos, v, label)) : (pos.dflt !== null ? pos.dflt : []);
        else if (pos.nargs === '+') ns[pos.dest] = vals.map((v) => convert(pname, pos, v, label));
        else ns[pos.dest] = convert(pname, pos, vals[0], label);
        pos = null;
        return take.length ? take[take.length - 1] + 1 : start;
    };
    const hasO = (from) => cls.slice(from).some((c) => c.t === 'O');
    while (i < args.length && hasO(i)) {
        if (cls[i].t !== 'O') {
            const e = takePositional(i);
            if (e > i) { i = e; continue; }
            while (i < args.length && cls[i].t !== 'O') extras.push(args[i++]);
            continue;
        }
        const c = cls[i];
        if (!c.a) { extras.push(args[i]); i++; continue; }
        const label = c.a.names.join('/');
        if (c.a.kind === 'help') {
            // -hx 는 도움말이 먼저 돈다(argparse 는 붙은 글자를 보기 전에 -h 를 실행한다) · --help=x 는 오류
            if (c.explicit !== null && c.explicit !== undefined && c.name === '--help') throw new ArgError(pname, `argument ${label}: ignored explicit argument ${strRepr(c.explicit)}`);
            throw new HelpExit(pname);
        }
        if (c.a.kind === 'true') {
            if (c.explicit !== null && c.explicit !== undefined) throw new ArgError(pname, `argument ${label}: ignored explicit argument ${strRepr(c.explicit)}`);
            ns[c.a.dest] = true;
            i++;
            continue;
        }
        let val;
        if (c.explicit !== null && c.explicit !== undefined) { val = c.explicit; i++; }
        else {
            if (i + 1 >= args.length || cls[i + 1].t !== 'A') throw new ArgError(pname, `argument ${label}: expected one argument`);
            val = args[i + 1];
            i += 2;
        }
        val = convert(pname, c.a, val, label);
        if (c.a.kind === 'append') ns[c.a.dest] = (ns[c.a.dest] || []).concat([val]);
        else ns[c.a.dest] = val;
    }
    const stop = takePositional(i);
    for (let k = stop; k < args.length; k++) extras.push(args[k]);
    if (pos) {
        if (pos.nargs === '?' || pos.nargs === '*') takePositional(args.length);
        else throw new ArgError(pname, `the following arguments are required: ${pos.name}`);
    }
    return { ns, extras };
}

function parseArgs(argv) {
    let i = 0;
    const topExtras = [];
    while (i < argv.length && argv[i].startsWith('-') && argv[i] !== '-' && argv[i] !== '--') {
        const t = argv[i];
        if (t.startsWith('-h') || (t.startsWith('--h') && '--help'.startsWith(partition(t, '=')[0]))) {
            if (t.startsWith('--') && t.includes('=')) throw new ArgError('top', `argument -h/--help: ignored explicit argument ${strRepr(partition(t, '=')[2])}`);
            throw new HelpExit('top');
        }
        topExtras.push(t);
        i++;
    }
    if (argv[i] === '--') i++;
    if (i >= argv.length) {
        if (topExtras.length) throw new ArgError('top', `unrecognized arguments: ${topExtras.join(' ')}`);
        return { cmd: null };
    }
    const cmd = argv[i];
    if (!COMMANDS.includes(cmd)) throw new ArgError('top', `argument cmd: invalid choice: ${strRepr(cmd)} (choose from ${COMMANDS.join(', ')})`);
    if (PY_ONLY.has(cmd)) return { cmd, pyOnly: true };
    const { ns, extras } = parseSub(cmd, argv.slice(i + 1));
    const all = topExtras.concat(extras);
    if (all.length) throw new ArgError('top', `unrecognized arguments: ${all.join(' ')}`);
    return { cmd, ns };
}

async function main(argv) {
    let parsed;
    try { parsed = parseArgs(argv); } catch (e) {
        if (e instanceof HelpExit) { out(HELP[e.parser]); return 0; }
        if (e instanceof ArgError) {
            const prog = e.parser === 'top' ? 'kokbar' : `kokbar ${e.parser}`;
            err(usageOf(e.parser) + `${prog}: error: ${e.message}\n`);
            return 2;
        }
        throw e;
    }
    if (!parsed.cmd) { out(HELP.top); return 1; }
    if (parsed.pyOnly) { err(`kokbar ${parsed.cmd}: ${PY_ONLY_MSG}\n`); return 1; }
    let st;
    try { st = new Settings(); } catch (e) {
        if (e instanceof TomlError || e instanceof SyntaxError || e.code) { err(`kokbar.toml 을 읽지 못했다: ${e.message}\n`); return 1; }
        throw e;
    }
    const a = parsed.ns;
    try {
        switch (parsed.cmd) {
            case 'serve': return await cmdServe(a, st);
            case 'say': return cmdSay(a, st);
            case 'wait': return await cmdWait(a, st);
            case 'read': return cmdRead(a, st);
            case 'snippet': return cmdSnippet(a, st);
            case 'version': return cmdVersion(a, st);
            default: return 1;
        }
    } catch (e) {
        if (e instanceof ExitError) { err(e.message + '\n'); return e.code; }
        throw e;
    }
}

main(process.argv.slice(2)).then((code) => process.exit(code), (e) => {
    err(`Traceback (Node 판): ${(e && e.stack) || e}\n`);
    process.exit(1);
});
