// Atlas: a test's replay as an animated GIF (user's choice A, 21.11.2026). Runs inside a page in a browser (the browser container's /gif,
// server/tarayici/pdf.mjs; locally Edge --dump-dom): window.KARELER = [{src: data URL, yazi: one short step}]. Each screenshot is drawn whole,
// scaled down to fit (never cut, never zoomed in), with its step under it; one palette for all frames, LZW coded. The result goes into
// <pre id="out" data-bitti> as JSON {gif: base64, ilk: the first frame as a PNG data URL} or {hata}.
(async () => {
  const out = document.getElementById('out');
  const done = (o) => { out.textContent = JSON.stringify(o); out.setAttribute('data-bitti', '1'); };
  try {
    const K = window.KARELER || [], W = window.GENISLIK || 960, BAR = 44, DELAY = window.SURE || 250;
    const load = (src) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });
    const imgs = await Promise.all(K.map((k) => load(k.src)));
    const H = Math.min(640, Math.max(...imgs.map((i) => Math.round(Math.min(1, W / i.naturalWidth) * i.naturalHeight))));
    const c = document.createElement('canvas'); c.width = W; c.height = H + BAR;
    const x = c.getContext('2d', { willReadFrequently: true });
    const frames = []; let ilk = '';
    imgs.forEach((im, n) => {
      x.fillStyle = '#f3f4f6'; x.fillRect(0, 0, W, H + BAR);
      const s = Math.min(1, W / im.naturalWidth, H / im.naturalHeight), w = Math.round(im.naturalWidth * s), h = Math.round(im.naturalHeight * s);
      x.imageSmoothingQuality = 'high'; x.drawImage(im, Math.round((W - w) / 2), Math.round((H - h) / 2), w, h);
      x.fillStyle = '#1f1147'; x.fillRect(0, H, W, BAR);
      let f = 18; x.font = `600 ${f}px Segoe UI, Arial, sans-serif`;
      const t = K[n].yazi || '';
      while (f > 12 && x.measureText(t).width > W - 28) { f -= 1; x.font = `600 ${f}px Segoe UI, Arial, sans-serif`; }
      x.fillStyle = '#ffffff'; x.textBaseline = 'middle'; x.fillText(t, 14, H + BAR / 2);
      frames.push(x.getImageData(0, 0, W, H + BAR).data);
      if (!n) ilk = c.toDataURL('image/png');
    });
    // one palette: the 255 commonest 15-bit colours of all frames (screens have few colours), each as the mean of its pixels
    const cnt = new Uint32Array(32768), sr = new Float64Array(32768), sg = new Float64Array(32768), sb = new Float64Array(32768);
    for (const d of frames) for (let i = 0; i < d.length; i += 4) {
      const q = ((d[i] >> 3) << 10) | ((d[i + 1] >> 3) << 5) | (d[i + 2] >> 3);
      cnt[q]++; sr[q] += d[i]; sg[q] += d[i + 1]; sb[q] += d[i + 2];
    }
    const used = []; for (let q = 0; q < 32768; q++) if (cnt[q]) used.push(q);
    used.sort((a, b) => cnt[b] - cnt[a]);
    const P = used.slice(0, 256).map((q) => [Math.round(sr[q] / cnt[q]), Math.round(sg[q] / cnt[q]), Math.round(sb[q] / cnt[q])]);
    while (P.length < 256) P.push([0, 0, 0]);
    const map = new Int16Array(32768).fill(-1);
    const near = (q) => {
      const r = (q >> 10) << 3, g = ((q >> 5) & 31) << 3, b = (q & 31) << 3; let best = 0, bd = 1e9;
      for (let j = 0; j < 256; j++) { const p = P[j], e = (p[0] - r) ** 2 * 2 + (p[1] - g) ** 2 * 4 + (p[2] - b) ** 2 * 3; if (e < bd) { bd = e; best = j; } }
      return best;
    };
    const bytes = [];
    const put = (...a) => { for (const v of a) bytes.push(v & 255); };
    const w16 = (v) => put(v, v >> 8);
    put(71, 73, 70, 56, 57, 97); w16(W); w16(H + BAR); put(0xf7, 0, 0);                         // GIF89a, a 256 colour table
    for (const p of P) put(p[0], p[1], p[2]);
    put(0x21, 0xff, 11, ...[...'NETSCAPE2.0'].map((ch) => ch.charCodeAt(0)), 3, 1, 0, 0, 0);       // loops forever
    for (const d of frames) {
      put(0x21, 0xf9, 4, 0, DELAY & 255, DELAY >> 8, 0, 0);                                        // the frame's time (1/100 s)
      put(0x2c); w16(0); w16(0); w16(W); w16(H + BAR); put(0);
      const ix = new Uint8Array(d.length / 4);
      for (let i = 0, k = 0; i < d.length; i += 4, k++) {
        const q = ((d[i] >> 3) << 10) | ((d[i + 1] >> 3) << 5) | (d[i + 2] >> 3);
        if (map[q] < 0) map[q] = near(q);
        ix[k] = map[q];
      }
      lzw(ix, put);
    }
    put(0x3b);
    let s = ''; const u = new Uint8Array(bytes);
    for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    done({ gif: btoa(s), ilk });
  } catch (e) { done({ hata: String(e && e.message || e) }); }

  function lzw(ix, put) {                                                                          // GIF's variable-width LZW, min code size 8
    const MIN = 8, CLEAR = 256, END = 257; put(MIN);
    let size = MIN + 1, next = 258, dict = new Map(), cur = 0, nb = 0, blk = [];
    const emit = (code) => {
      cur |= code << nb; nb += size;
      while (nb >= 8) { blk.push(cur & 255); cur >>>= 8; nb -= 8; if (blk.length === 255) { put(255, ...blk); blk = []; } }
    };
    emit(CLEAR);
    let p = ix[0];
    for (let i = 1; i < ix.length; i++) {
      const k = ix[i], key = p * 256 + k, v = dict.get(key);
      if (v !== undefined) { p = v; continue; }
      emit(p);
      if (next < 4096) { dict.set(key, next++); if (next > (1 << size) && size < 12) size++; }
      else { emit(CLEAR); dict = new Map(); size = MIN + 1; next = 258; }
      p = k;
    }
    emit(p); emit(END);
    if (nb > 0) blk.push(cur & 255);
    if (blk.length) put(blk.length, ...blk);
    put(0);
  }
})();
