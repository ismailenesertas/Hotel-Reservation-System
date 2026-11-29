/*
 * Rapor için ekran görüntüleri: docs/ekran_goruntuleri/*.png
 *
 * Test veritabanındaki örnek veriyle her rolün ekranlarını açar ve tam boy görüntü alır.
 * Doğrudan değil, şu komutla çalıştırılır (test DB'yi hazırlar ve sonra temizler):
 *   powershell -ExecutionPolicy Bypass -File e2e\calistir.ps1 -EkranGoruntuleri
 */
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { tarayiciAc } from './cdp.mjs';

const KLASOR = join(dirname(fileURLToPath(import.meta.url)), '..', 'docs', 'ekran_goruntuleri');
const taban = process.env.E2E_TABAN || 'http://127.0.0.1:5001';
const sifre = process.env.E2E_SIFRE;
if (!sifre) { console.error('E2E_SIFRE gerekli'); process.exit(2); }
mkdirSync(KLASOR, { recursive: true });

const t = await tarayiciAc({ taban });
const { git, degerlendir, kosul, girisYap, cikisYap, ekranGoruntusu, bekle } = t;

async function kaydet(ad, aciklama) {
  await bekle(500);
  await ekranGoruntusu(join(KLASOR, ad));
  console.log(`kaydedildi: docs/ekran_goruntuleri/${ad}  (${aciklama})`);
}

try {
  // ------------------------------------------------------------------ misafir
  await girisYap('misafir01', sifre);
  await kosul(`document.querySelectorAll('#oda_tipi_id option').length > 1`);
  await degerlendir(`document.getElementById('aramaFormu').requestSubmit()`);
  await kosul(`document.querySelectorAll('#sonuclar .card').length > 0`);
  await kaydet('01_oda_arama.png', 'Misafir: boş oda arama (sp_bos_odalar)');

  await git('/misafir/rezervasyonlarim');
  await kosul(`!document.body.innerText.includes('Yükleniyor')`);
  await kaydet('02_rezervasyonlarim.png', 'Misafir: rezervasyonlarım');

  await git('/misafir/konaklamalarim');
  await kosul(`!document.body.innerText.includes('Yükleniyor')`);
  await kaydet('03_konaklamalarim.png', 'Misafir: konaklamalarım (sp_konaklama_tutari)');
  await cikisYap();

  // ------------------------------------------------------------------ resepsiyon
  await girisYap('resepsiyon1', sifre);
  await kosul(`!document.body.innerText.includes('Yükleniyor')`);
  await kaydet('04_resepsiyon_gunluk.png', 'Resepsiyon: bugünkü giriş/çıkışlar (VIEW 1)');

  await git('/resepsiyon/odalar');
  await kosul(`document.querySelectorAll('#odalar .card').length > 0`);
  await kaydet('05_oda_durumu.png', 'Resepsiyon: oda durumu panosu (VIEW 2)');

  await git('/resepsiyon/konaklamalar');
  await kosul(`document.querySelectorAll('#konaklamalar a').length > 0`);
  await kaydet('06_otelde_kalanlar.png', 'Resepsiyon: otelde kalanlar');

  // Hizmeti olan bir konaklamanın hesabı
  const hesap = await degerlendir(`document.querySelector('#konaklamalar a').getAttribute('href')`);
  await git(hesap);
  await kosul(`document.getElementById('tutar').innerText.includes('Kalan')`);
  await kaydet('07_hesap_checkout.png', 'Resepsiyon: konaklama hesabı ve check-out (sp_checkout)');
  await cikisYap();

  // ------------------------------------------------------------------ yönetici
  await girisYap('yonetici', sifre);
  await kosul(`!!(window.Chart && Chart.getChart(document.getElementById('yillikGrafik')))`);
  // Başsız tarayıcıda animasyon ilk karede yakalanabilir: animasyonu kapatıp grafiği hemen çizdir
  await degerlendir(`(() => { const g = Chart.getChart(document.getElementById('yillikGrafik'));
    g.options.animation = false; g.update('none'); })()`);
  await kaydet('08_yonetici_raporlar.png', 'Yönetici: aylık rapor (sp_aylik_rapor) ve 12 aylık grafik');

  await git('/yonetici/tanimlar#odalar');
  await kosul(`!document.getElementById('tabloGovdesi').innerText.includes('Yükleniyor')`);
  await kaydet('09_yonetici_tanimlar.png', 'Yönetici: tanımlar (odalar sekmesi)');

  await git('/apidocs/');
  await kosul(`document.querySelectorAll('.opblock').length > 10`, 10000);
  await kaydet('10_swagger.png', 'Swagger (OpenAPI 3) dokümantasyonu');
  await cikisYap().catch(() => {});
} finally {
  await t.kapat();
}
