/*
 * Uçtan uca (E2E) test altyapısı.
 *
 * Başsız (headless) Microsoft Edge ya da Google Chrome'u Chrome DevTools Protocol (CDP)
 * ile yönetir. Ek paket gerekmez: Node.js'in yerleşik fetch ve WebSocket'i kullanılır.
 * Tarayıcı konsolundaki hatalar ve Content-Security-Policy ihlalleri toplanır.
 */
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as bekle } from 'node:timers/promises';

export { bekle };

const TARAYICILAR = [
  process.env.E2E_TARAYICI,
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  '/usr/bin/microsoft-edge', '/usr/bin/google-chrome', '/usr/bin/chromium',
].filter(Boolean);

/** Tarayıcıyı başlatır ve test yardımcılarını içeren bir nesne döndürür. */
export async function tarayiciAc({ taban, port = 9333 }) {
  const yol = TARAYICILAR.find((y) => existsSync(y));
  if (!yol) throw new Error('Edge veya Chrome bulunamadı (E2E_TARAYICI ortam değişkeniyle yol verebilirsiniz)');

  const profil = mkdtempSync(join(tmpdir(), 'otel-e2e-'));
  const surec = spawn(yol, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--lang=tr-TR',
    `--remote-debugging-port=${port}`, `--user-data-dir=${profil}`, 'about:blank'], { stdio: 'ignore' });

  let hedef;
  for (let i = 0; i < 60 && !hedef; i++) {
    try {
      hedef = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page');
    } catch { await bekle(250); }
  }
  if (!hedef) throw new Error('Tarayıcının hata ayıklama portuna bağlanılamadı');

  const ws = new WebSocket(hedef.webSocketDebuggerUrl);
  await new Promise((tamam, hata) => { ws.addEventListener('open', tamam); ws.addEventListener('error', hata); });

  let sira = 0;
  const yanitBekleyenler = new Map();
  const olayDinleyicileri = [];
  const sorunlar = [];

  ws.addEventListener('message', (m) => {
    const v = JSON.parse(m.data);
    if (v.id && yanitBekleyenler.has(v.id)) { yanitBekleyenler.get(v.id)(v); yanitBekleyenler.delete(v.id); return; }
    if (v.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(v.params.type)) {
      sorunlar.push(`console.${v.params.type}: ` + v.params.args.map((a) => a.value ?? a.description).join(' '));
    }
    if (v.method === 'Runtime.exceptionThrown') {
      sorunlar.push('JS istisnası: ' + (v.params.exceptionDetails.exception?.description || v.params.exceptionDetails.text));
    }
    if (v.method === 'Log.entryAdded' && ['error', 'warning'].includes(v.params.entry.level)) {
      const e = v.params.entry;
      // favicon yok (404) ve testlerin bilerek tetiklediği 4xx yanıtları hata sayılmaz
      if (!/favicon/.test(`${e.url} ${e.text}`) && !(e.source === 'network' && /status of 4\d\d/.test(e.text))) {
        sorunlar.push(`${e.source}: ${e.text}`);
      }
    }
    olayDinleyicileri.forEach((f) => f(v));
  });

  const gonder = (method, params = {}) => new Promise((tamam) => {
    const id = ++sira;
    yanitBekleyenler.set(id, tamam);
    ws.send(JSON.stringify({ id, method, params }));
  });

  /** Sayfada JavaScript ifadesi çalıştırır, sonucu döndürür. */
  async function degerlendir(ifade) {
    const y = await gonder('Runtime.evaluate', { expression: ifade, awaitPromise: true, returnByValue: true });
    if (y.result.exceptionDetails) {
      throw new Error('Sayfada hata: ' + (y.result.exceptionDetails.exception?.description || y.result.exceptionDetails.text));
    }
    return y.result.result.value;
  }

  const yuklenme = () => new Promise((tamam) => {
    const f = (v) => {
      if (v.method === 'Page.loadEventFired') { olayDinleyicileri.splice(olayDinleyicileri.indexOf(f), 1); tamam(); }
    };
    olayDinleyicileri.push(f);
  });

  /** Adrese gider, sayfanın yüklenmesini ve ilk API çağrılarını bekler. */
  async function git(yol) {
    const y = yuklenme();
    await gonder('Page.navigate', { url: taban + yol });
    await y;
    await bekle(800);
  }

  /** İfade doğru olana kadar bekler (en fazla ms). */
  async function kosul(ifade, ms = 6000) {
    for (let t = 0; t < ms; t += 150) {
      if (await degerlendir(ifade)) return true;
      await bekle(150);
    }
    return false;
  }

  /** Giriş formunu doldurup gönderir; yönlendirilen adresi döndürür. */
  async function girisYap(kullanici, sifre) {
    await git('/giris');
    const y = yuklenme();
    await degerlendir(`(() => { const f = document.getElementById('girisFormu');
      f.kullanici_adi.value = ${JSON.stringify(kullanici)}; f.sifre.value = ${JSON.stringify(sifre)}; f.requestSubmit(); })()`);
    await y;
    await bekle(800);
    return degerlendir('location.pathname');
  }

  async function cikisYap() {
    await degerlendir(`document.getElementById('cikisDugmesi').click()`);
    await bekle(700);
  }

  const sonuclar = [];
  function kontrol(ad, basarili, ayrinti = '') {
    sonuclar.push({ ad, basarili: Boolean(basarili), ayrinti });
    console.log(`${basarili ? 'GEÇTİ    ' : 'BAŞARISIZ'}  ${ad}${ayrinti ? '  ->  ' + ayrinti : ''}`);
  }

  /**
   * Sayfanın PNG ekran görüntüsünü kaydeder: genişlik sabit, yükseklik içerik kadar (en fazla
   * enFazlaYukseklik). Pencere içerik boyuna büyütülüp öyle çekilir; görünür alanın dışını
   * yakalama yöntemi (captureBeyondViewport) başsız tarayıcıda tekrarlanan parçalar üretebiliyor.
   */
  async function ekranGoruntusu(dosya, genislik = 1366, enFazlaYukseklik = 2000) {
    const boyut = (height) => gonder('Emulation.setDeviceMetricsOverride',
      { width: genislik, height, deviceScaleFactor: 1, mobile: false });
    await boyut(900);
    await bekle(300);
    const yukseklik = Math.min(await degerlendir('Math.ceil(document.documentElement.scrollHeight)'), enFazlaYukseklik);
    await boyut(Math.max(yukseklik, 900));
    await bekle(500);
    const y = await gonder('Page.captureScreenshot', { format: 'png' });
    writeFileSync(dosya, Buffer.from(y.result.data, 'base64'));
    await boyut(900);
  }

  async function kapat() {
    try { ws.close(); } catch { /* zaten kapalı */ }
    surec.kill();
    await bekle(500);
    try { rmSync(profil, { recursive: true, force: true }); } catch { /* tarayıcı dosyayı bırakmamış olabilir */ }
  }

  await gonder('Page.enable');
  await gonder('Runtime.enable');
  await gonder('Log.enable');

  return { git, degerlendir, kosul, girisYap, cikisYap, kontrol, ekranGoruntusu, kapat, sonuclar, sorunlar, bekle };
}
