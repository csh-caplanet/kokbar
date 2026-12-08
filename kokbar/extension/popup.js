const LOCAL = /^(localhost|127\.0\.0\.1|.+\.localhost|.+\.test)$/;
const DEFAULTS = { askUrl: 'http://127.0.0.1:8790', project: '', sites: [] };
const $ = (id) => document.getElementById(id);

async function ping(askUrl) {
    try {
        const r = await fetch(askUrl.replace(/\/+$/, '') + '/ping', { signal: AbortSignal.timeout(2000) });
        const j = await r.json();
        return j && j.tool === 'kokbar' ? j : null;
    } catch (e) { return null; }
}

async function main() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    let s = await chrome.storage.local.get(DEFAULTS);
    $('askUrl').value = s.askUrl;
    $('project').value = s.project;

    let origin = '';
    try { const u = new URL(tab.url); if (LOCAL.test(u.hostname) && /^https?:$/.test(u.protocol)) origin = u.origin; } catch (e) {}
    $('site').textContent = origin || (tab.url || '—');
    $('notlocal').hidden = !!origin;
    $('local').hidden = !origin;

    const paint = async () => {
        const on = s.sites.includes(origin);
        $('toggle').textContent = on ? '이 사이트에서 끄기' : '이 사이트에서 켜기';
        $('toggle').classList.toggle('off', on);
        const port = (() => { try { return new URL(s.askUrl).port || '80'; } catch (e) { return '8790'; } })();
        $('cmd').textContent = `kokbar serve ${port} --mode continuous --allow-origin local --dir ./.kokbar` + (s.project ? ` --project ${s.project}` : '');
        const p = await ping(s.askUrl);
        $('dot').className = p ? 'ok' : 'bad';
        $('status').textContent = p ? `수신기 연결됨 · 프로젝트 ${p.project || '-'} · 서버 ${p.server || '-'}` : '수신기에 닿지 않습니다 — 아래 명령으로 켜세요';
    };

    $('toggle').addEventListener('click', async () => {
        const on = s.sites.includes(origin);
        s.sites = on ? s.sites.filter((x) => x !== origin) : [...s.sites, origin];
        await chrome.storage.local.set({ sites: s.sites });
        await chrome.runtime.sendMessage({ type: on ? 'remove' : 'inject', tabId: tab.id });
        paint();
    });
    for (const id of ['askUrl', 'project']) {
        $(id).addEventListener('change', async () => {
            s[id] = $(id).value.trim() || DEFAULTS[id];
            await chrome.storage.local.set({ [id]: s[id] });
            paint();
        });
    }
    paint();
}
main();
