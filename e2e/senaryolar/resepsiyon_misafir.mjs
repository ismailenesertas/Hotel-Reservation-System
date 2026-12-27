/*
 * E2E senaryosu: resepsiyon ve misafir ekranları (+ XSS denemesi).
 * Ön koşul: test veritabanında örnek veri (seed.sql) ve örnek hesaplar.
 */
export const ad = 'Resepsiyon ve misafir';

export default async function (t, sifre) {
  const { git, degerlendir, kosul, girisYap, cikisYap, kontrol, bekle } = t;
  const sonMesaj = () => degerlendir(`document.querySelector('#mesajlar .alert')?.innerText.split('\\n')[0] || ''`);

  // ------------------------------------------------------------- resepsiyon: günlük işlemler (VIEW 1)
  kontrol('Resepsiyon girişi -> /resepsiyon', (await girisYap('resepsiyon1', sifre)) === '/resepsiyon');
  await kosul(`!document.body.innerText.includes('Yükleniyor')`);
  const gunluk = await degerlendir(`({ giris: document.querySelectorAll('#girisler tr').length,
    cikis: document.querySelectorAll('#cikislar tr').length, bekleyen: document.querySelectorAll('#bekleyenler tr').length })`);
  kontrol('Günlük işlemler tabloları doldu (vw_bugun_giris_cikis)',
    gunluk.giris > 0 && gunluk.cikis > 0 && gunluk.bekleyen > 0, JSON.stringify(gunluk));

  const onayOncesi = await degerlendir(`document.querySelectorAll('#bekleyenler button').length`);
  await degerlendir(`document.querySelector('#bekleyenler button').click()`);
  await kosul(`!!document.querySelector('#mesajlar .alert-success')`);
  await kosul(`document.querySelectorAll('#bekleyenler button').length === ${onayOncesi - 1}`);
  kontrol('Rezervasyon onaylandı', (await sonMesaj()).includes('onaylandı'), await sonMesaj());

  if (await degerlendir(`[...document.querySelectorAll('#girisler button')].some(b => b.innerText === 'Check-in')`)) {
    await degerlendir(`[...document.querySelectorAll('#girisler button')].find(b => b.innerText === 'Check-in').click()`);
    await kosul(`document.querySelectorAll('#mesajlar .alert').length >= 2`);
    const m = await sonMesaj();
    kontrol('Check-in (başarı ya da anlaşılır sunucu mesajı)', /check-in yapıldı|durumunda/.test(m), m);
  }

  // ------------------------------------------------------------- oda durumu (VIEW 2)
  await git('/resepsiyon/odalar');
  await kosul(`document.querySelectorAll('#odalar .card').length > 0`);
  const odalar = await degerlendir(`({ kart: document.querySelectorAll('#odalar .card').length,
    filtre: [...document.querySelectorAll('#filtreler button')].map(b => b.innerText).join(' | ') })`);
  kontrol('Oda durumu panosu (vw_oda_durumu)', odalar.kart === 20, JSON.stringify(odalar));
  await degerlendir(`[...document.querySelectorAll('#filtreler button')].find(b => b.innerText.startsWith('Dolu')).click()`);
  const doluKart = await degerlendir(`document.querySelectorAll('#odalar .card').length`);
  kontrol('Durum filtresi', doluKart > 0 && doluKart < 20, `dolu: ${doluKart}`);

  // ------------------------------------------------------------- hesap ve check-out (sp_checkout)
  await git('/resepsiyon/konaklamalar');
  await kosul(`document.querySelectorAll('#konaklamalar a').length > 0`);
  const hesap = await degerlendir(`document.querySelector('#konaklamalar a').getAttribute('href')`);
  kontrol('Otelde kalanlar listesi', /^\/resepsiyon\/hesap\?id=\d+$/.test(hesap), hesap);

  await git(hesap);
  await kosul(`document.getElementById('tutar').innerText.includes('Kalan')`);
  const tutarOnce = await degerlendir(`document.getElementById('tutar').innerText`);
  await degerlendir(`(() => { const f = document.getElementById('hizmetFormu'); f.adet.value = 2; f.requestSubmit(); })()`);
  await kosul(`!!document.querySelector('#mesajlar .alert-success')`);
  await kosul(`document.getElementById('tutar').innerText !== ${JSON.stringify(tutarOnce)}`);
  kontrol('Ek hizmet hesaba eklendi, tutar güncellendi', (await degerlendir(`document.getElementById('tutar').innerText`)) !== tutarOnce);

  await degerlendir(`window.confirm = () => true; document.getElementById('checkoutFormu').requestSubmit()`);
  await kosul(`(document.querySelector('#mesajlar .alert')?.innerText || '').includes('Check-out tamamlandı')`);
  await bekle(600);
  const son = await degerlendir(`({ rozet: document.getElementById('konaklamaDurumu').innerText,
    gizli: document.getElementById('checkoutAlani').classList.contains('d-none'),
    kalan: [...document.querySelectorAll('#tutar div')].find(d => d.innerText.startsWith('Kalan'))?.innerText.replace(/\\s+/g, ' ') })`);
  kontrol('Check-out tamamlandı (sp_checkout)', son.rozet === 'Tamamlandı' && son.gizli && son.kalan.endsWith('₺0,00'), JSON.stringify(son));

  // ------------------------------------------------------------- misafir
  await cikisYap();
  kontrol('Misafir girişi -> /', (await girisYap('misafir02', sifre)) === '/');
  await kosul(`document.querySelectorAll('#oda_tipi_id option').length > 1`);
  await degerlendir(`document.getElementById('aramaFormu').requestSubmit()`);
  await kosul(`document.querySelectorAll('#sonuclar .card').length > 0`);
  const ilkOda = await degerlendir(`document.querySelector('#sonuclar .card')?.innerText.replace(/\\n/g, ' ')`);
  kontrol('Boş oda arama (sp_bos_odalar)', (ilkOda || '').includes('₺'), ilkOda);

  await degerlendir(`window.confirm = () => true; document.querySelector('#sonuclar .card button.btn-primary').click()`);
  await kosul(`!!document.querySelector('#mesajlar .alert-success')`);
  kontrol('Rezervasyon yapıldı', (await sonMesaj()).startsWith('Rezervasyonunuz alındı'), await sonMesaj());

  await git('/misafir/rezervasyonlarim');
  await kosul(`document.querySelectorAll('#rezervasyonTablosu button').length > 0`);
  await degerlendir(`window.confirm = () => true; document.querySelector('#rezervasyonTablosu button').click()`);
  await kosul(`!!document.querySelector('#mesajlar .alert-success')`);
  kontrol('Rezervasyon iptal edildi', (await sonMesaj()).includes('iptal edildi'), await sonMesaj());

  await git('/misafir/konaklamalarim');
  await kosul(`!document.body.innerText.includes('Yükleniyor')`);
  kontrol('Konaklamalarım (sp_konaklama_tutari)',
    (await degerlendir(`document.getElementById('konaklamalar').innerText`)).includes('Kalan'));

  await git('/resepsiyon');
  kontrol('Misafir resepsiyon sayfasında yetkisiz uyarısı', (await sonMesaj()).includes('yetkiniz yok'));

  // ------------------------------------------------------------- XSS denemesi
  await cikisYap();
  await git('/kayit');
  const damga = Date.now();
  await degerlendir(`(() => { const f = document.getElementById('kayitFormu');
    f.ad.value = '<img src=x onerror="window.__xss=1">'; f.soyad.value = 'Xss'; f.tc_pasaport_no.value = 'XSS${damga}';
    f.dogum_tarihi.value = '1990-01-01'; f.eposta.value = 'xss${damga}@example.com'; f.telefon.value = '0500';
    f.kullanici_adi.value = 'xss${damga}'; f.sifre.value = 'Guclu.Parola1'; f.requestSubmit(); })()`);
  await bekle(1500);
  kontrol('XSS: zararlı adla kayıt ve otomatik giriş', (await degerlendir('location.pathname')) === '/');
  await kosul(`document.querySelectorAll('#oda_tipi_id option').length > 1`);
  await degerlendir(`document.getElementById('aramaFormu').requestSubmit()`);
  await kosul(`document.querySelectorAll('#sonuclar .card').length > 0`);
  await degerlendir(`window.confirm = () => true; document.querySelector('#sonuclar .card button.btn-primary').click()`);
  await kosul(`!!document.querySelector('#mesajlar .alert-success')`);
  await cikisYap();
  await girisYap('resepsiyon1', sifre);
  await kosul(`document.getElementById('bekleyenler').innerText.includes('Xss')`);
  // Hücrede addan önce baş harf rozeti var; bu yüzden metnin başı değil, adın aynen geçmesi aranır
  const xss = await degerlendir(`({ calisti: window.__xss === 1,
    etiketOlustu: !!document.querySelector('#bekleyenler img[src="x"]'),
    gorunen: [...document.querySelectorAll('#bekleyenler td')].map(t => t.innerText).find(t => t.includes('Xss')) })`);
  kontrol('XSS: resepsiyon ekranında kod çalışmadı, ad düz metin',
    !xss.calisti && !xss.etiketOlustu && (xss.gorunen || '').includes('<img src=x onerror="window.__xss=1"> Xss'), JSON.stringify(xss));
  await cikisYap();
}
