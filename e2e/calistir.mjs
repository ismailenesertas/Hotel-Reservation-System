/*
 * E2E senaryolarını sırayla çalıştırır.
 *
 * Doğrudan kullanmak yerine e2e/calistir.ps1 önerilir (test veritabanını hazırlar,
 * sunucuyu başlatır, sonunda temizler). Elle çalıştırma:
 *   E2E_TABAN=http://127.0.0.1:5001 E2E_SIFRE=<örnek hesap parolası> node e2e/calistir.mjs
 */
import resepsiyonMisafir, { ad as ad1 } from './senaryolar/resepsiyon_misafir.mjs';
import yonetici, { ad as ad2 } from './senaryolar/yonetici.mjs';
import { tarayiciAc } from './cdp.mjs';

const taban = process.env.E2E_TABAN || 'http://127.0.0.1:5001';
const sifre = process.env.E2E_SIFRE;
if (!sifre) {
  console.error('E2E_SIFRE ortam değişkeni (örnek hesapların parolası) gerekli.');
  process.exit(2);
}

const senaryolar = [[ad1, resepsiyonMisafir], [ad2, yonetici]];
const t = await tarayiciAc({ taban });
let cokme = null;
try {
  for (const [ad, senaryo] of senaryolar) {
    console.log(`\n=== Senaryo: ${ad} ===`);
    await senaryo(t, sifre);
  }
} catch (hata) {
  cokme = hata;
  console.error('\nSenaryo yarıda kesildi: ' + hata.message);
} finally {
  await t.kapat();
}

const basarisiz = t.sonuclar.filter((s) => !s.basarili);
console.log(`\n=== Özet: ${t.sonuclar.length - basarisiz.length}/${t.sonuclar.length} kontrol geçti ===`);
console.log(`Konsol / CSP sorunları: ${t.sorunlar.length}`);
t.sorunlar.forEach((s) => console.log('  ' + s));
process.exit(cokme || basarisiz.length || t.sorunlar.length ? 1 : 0);
