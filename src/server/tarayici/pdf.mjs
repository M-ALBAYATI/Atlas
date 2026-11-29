// Atlas tarayıcı konteyneri: kılavuz PDF'i. Sunucuda tarayıcı yoktur; `codemap.py guides --pdf` HTML'i buraya gönderir, PDF'i geri alır.
//   POST /pdf   gövde: HTML (en çok 20 MB)   →   application/pdf
// Sayfa yalnız dosya okur (görseller: kılavuz kaynak klasörü konteynere aynı yolla, salt okunur bağlanır); ağa çıkmaz. İstekler sırayla işlenir.
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const require = createRequire(process.env.ATLAS_APP || '/app/');   // yerel denemede Playwright MCP'nin kurulu olduğu klasör
const SINIR = 20 * 1024 * 1024;

async function bas(html) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'pdf-'));
  const browser = await require('playwright').chromium.launch({ channel: process.env.ATLAS_KANAL || 'chromium', headless: true, args: ['--no-sandbox'] });
  try {
    const f = path.join(d, 'k.html');
    fs.writeFileSync(f, html);
    const page = await (await browser.newContext()).newPage();
    await page.route('**/*', (r) => (/^(file|data|blob):/.test(r.request().url()) ? r.fallback() : r.abort()));
    await page.goto(pathToFileURL(f).href, { waitUntil: 'load', timeout: 120_000 });
    return await page.pdf({ format: 'A4', printBackground: true, preferCSSPageSize: true, timeout: 120_000 });
  } finally {
    await browser.close().catch(() => {});
    fs.rmSync(d, { recursive: true, force: true });
  }
}

// POST /gif   gövde: gif.js'li HTML (karelerin görselleri içinde)   →   JSON {gif, ilk} (test tekrarı; 21.11.2026, codemap_server.py html_gif)
async function gif(html) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'gif-'));
  const browser = await require('playwright').chromium.launch({ channel: process.env.ATLAS_KANAL || 'chromium', headless: true, args: ['--no-sandbox'] });
  try {
    const f = path.join(d, 'g.html');
    fs.writeFileSync(f, html);
    const page = await (await browser.newContext()).newPage();
    await page.route('**/*', (r) => (/^(file|data|blob):/.test(r.request().url()) ? r.fallback() : r.abort()));
    await page.goto(pathToFileURL(f).href, { waitUntil: 'load', timeout: 120_000 });
    await page.waitForSelector('#out[data-bitti]', { state: 'attached', timeout: 120_000 });
    return Buffer.from(await page.textContent('#out'));
  } finally {
    await browser.close().catch(() => {});
    fs.rmSync(d, { recursive: true, force: true });
  }
}

export function pdfSunucusu(port, log, host = '0.0.0.0') {
  let sira = Promise.resolve();
  const s = http.createServer((q, c) => {
    const bitir = (kod, tur, govde) => { c.writeHead(kod, { 'Content-Type': tur, 'Content-Length': Buffer.byteLength(govde) }); c.end(govde); };
    if (q.method === 'GET' && q.url === '/') return bitir(200, 'text/plain; charset=utf-8', 'atlas pdf');
    if (q.method !== 'POST' || (q.url !== '/pdf' && q.url !== '/gif')) return bitir(404, 'text/plain; charset=utf-8', 'yok');
    const tur = q.url === '/gif' ? 'gif' : 'pdf';
    const parca = [];
    let n = 0;
    q.on('data', (b) => { n += b.length; if (n > SINIR) { bitir(413, 'text/plain; charset=utf-8', 'çok büyük'); q.destroy(); } else parca.push(b); });
    q.on('end', () => {
      if (n > SINIR) return;
      sira = sira.then(() => (tur === 'gif' ? gif : bas)(Buffer.concat(parca))).then((b) => { log(`${tur}: ${Math.round(b.length / 1024)} KB`); bitir(200, tur === 'gif' ? 'application/json' : 'application/pdf', b); },
        (e) => { log(`${tur} üretilemedi: ` + String(e.message).split('\n')[0].slice(0, 200)); bitir(500, 'text/plain; charset=utf-8', tur === 'gif' ? 'GIF üretilemedi' : 'PDF üretilemedi'); });
    });
  });
  s.listen(port, host, () => log(`PDF servisi ${port} portunda`));
  return s;
}
