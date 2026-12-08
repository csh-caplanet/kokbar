// kokbar extension — injects the bar into local dev pages the user switched on.
// The bar runs in the page (MAIN world) so its requests carry the page's Origin:
// the receiver must be started with --allow-origin <that origin>.
const LOCAL = /^(localhost|127\.0\.0\.1|.+\.localhost|.+\.test)$/;
const DEFAULTS = { askUrl: 'http://127.0.0.1:8790', project: '', sites: [] };

const settings = () => chrome.storage.local.get(DEFAULTS);

function originOf(url) {
    try {
        const u = new URL(url);
        return (u.protocol === 'http:' || u.protocol === 'https:') && LOCAL.test(u.hostname) ? u.origin : '';
    } catch (e) { return ''; }
}

async function inject(tabId, s) {
    await chrome.scripting.executeScript({ target: { tabId }, world: 'MAIN', files: ['kokbar.js'] });
    await chrome.scripting.executeScript({
        target: { tabId }, world: 'MAIN',
        func: (o) => { if (window.Kokbar && window.Kokbar.mount) window.Kokbar.mount(o); },
        args: [{ askUrl: s.askUrl, project: s.project || undefined, preset: 'generic' }],
    });
}

async function maybeInject(tabId, url) {
    const origin = originOf(url);
    if (!origin) return;
    const s = await settings();
    if (!s.sites.includes(origin)) return;
    try { await inject(tabId, s); } catch (e) { console.warn('kokbar: inject failed', e); }
}

chrome.tabs.onUpdated.addListener((tabId, info, tab) => {
    if (info.status === 'complete' && tab.url) maybeInject(tabId, tab.url);
});

// popup → "turn on for this site" injects right away
chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    if (msg && msg.type === 'inject' && msg.tabId) {
        settings().then((s) => inject(msg.tabId, s)).then(() => reply({ ok: true }), (e) => reply({ ok: false, error: String(e) }));
        return true;
    }
    if (msg && msg.type === 'remove' && msg.tabId) {
        chrome.scripting.executeScript({ target: { tabId: msg.tabId }, world: 'MAIN',
            func: () => { const k = window.Kokbar && window.Kokbar.get && window.Kokbar.get(); if (k) k.destroy(); } })
            .then(() => reply({ ok: true }), (e) => reply({ ok: false, error: String(e) }));
        return true;
    }
    return false;
});
