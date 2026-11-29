/*
 * E2E senaryosu: yönetici ekranları (raporlar + Chart.js, tanımlar CRUD).
 * Ön koşul: test veritabanında örnek veri (seed.sql) ve örnek hesaplar.
 */
export const ad = 'Yönetici';

export default async function (t, sifre) {
  const { git, degerlendir, kosul, girisYap, cikisYap, kontrol, bekle } = t;
  const sonMesaj = () => degerlendir(`document.querySelector('#mesajlar .alert')?.innerText.split('\\n')[0] || ''`);

  // ------------------------------------------------------------- raporlar
  kontrol('Yönetici girişi -> /yonetici', (await girisYap('yonetici', sifre)) === '/yonetici');
  await kosul(`document.querySelectorAll('#ozetKartlari .card').length === 4`);
  await kosul(`!!(window.Chart && Chart.getChart(document.getElementById('yillikGrafik')))`);
  const rapor = await degerlendir(`({ kartlar: [...document.querySelectorAll('#ozetKartlari .card')].map(c => c.innerText.replace(/\\n/g, ' ')),
    grafik: (() => { const g = Chart.getChart(document.getElementById('yillikGrafik'));
      return g ? { seri: g.data.datasets.length, ay: g.data.labels.length, gelir: g.data.datasets[0].data.reduce((a, b) => a + b, 0) } : null; })() })`);
  kontrol('Aylık rapor kartları (sp_aylik_rapor)', rapor.kartlar.length === 4 && rapor.kartlar[0].includes('%'), rapor.kartlar[0]);
  kontrol('Chart.js 12 aylık grafik', rapor.grafik && rapor.grafik.ay === 12 && rapor.grafik.seri === 2 && rapor.grafik.gelir > 0,
    JSON.stringify(rapor.grafik));

  // ------------------------------------------------------------- tanımlar
  await git('/yonetici/tanimlar');
  await kosul(`document.querySelectorAll('#tabloGovdesi tr').length > 0 && !document.body.innerText.includes('Yükleniyor')`);
  const sekme = async (adi) => {
    await degerlendir(`[...document.querySelectorAll('#sekmeler button')].find(b => b.innerText === ${JSON.stringify(adi)}).click()`);
    await kosul(`!document.getElementById('tabloGovdesi').innerText.includes('Yükleniyor')`);
    await bekle(300);
  };
  const pencereAcik = () => kosul(`document.getElementById('kayitPenceresi').classList.contains('show')`);
  const kaydet = async () => { await degerlendir(`document.getElementById('kayitFormu').requestSubmit()`); await bekle(700); };
  const pencereKapat = async () => {
    await degerlendir(`bootstrap.Modal.getInstance(document.getElementById('kayitPenceresi')).hide()`);
    await bekle(500);
  };
  await degerlendir(`window.confirm = () => true;`);

  await degerlendir(`document.querySelector('#tabloGovdesi button.btn-outline-danger').click()`);
  await kosul(`!!document.querySelector('#mesajlar .alert-danger')`);
  kontrol('Odası olan oda tipi silinemez', (await sonMesaj()).includes('bağlı odalar'), await sonMesaj());

  // Ek hizmet: ekle -> düzenle -> sil
  await sekme('Ek hizmetler');
  const satir = `[...document.querySelectorAll('#tabloGovdesi tr')].find(t => t.innerText.includes('E2E Vale'))`;
  await degerlendir(`document.getElementById('yeniDugmesi').click()`); await pencereAcik();
  await degerlendir(`(() => { const f = document.getElementById('kayitFormu'); f.hizmet_adi.value = 'E2E Vale'; f.birim_fiyat.value = '175'; })()`);
  await kaydet(); await kosul(`!!${satir}`);
  kontrol('Ek hizmet eklendi (POST)', ((await degerlendir(`${satir}?.innerText`)) || '').includes('175'));
  await degerlendir(`${satir}.querySelector('.btn-outline-primary').click()`); await pencereAcik();
  await degerlendir(`document.getElementById('kayitFormu').birim_fiyat.value = '210.5'`);
  await kaydet(); await kosul(`document.getElementById('tabloGovdesi').innerText.includes('210,50')`);
  kontrol('Ek hizmet güncellendi (PUT)', (await sonMesaj()).includes('güncellendi'));
  await degerlendir(`${satir}.querySelector('.btn-outline-danger').click()`);
  await kosul(`!${satir}`);
  kontrol('Ek hizmet silindi (DELETE)', (await sonMesaj()).includes('silindi'));

  // Oda: boş odayı bakıma al, geri boşa çek; dolu odanın durumu kilitli
  await sekme('Odalar');
  const odaNo = await degerlendir(`[...document.querySelectorAll('#tabloGovdesi tr')].find(t => t.cells[4].innerText === 'Boş')?.cells[1].innerText`);
  const odaSatiri = `[...document.querySelectorAll('#tabloGovdesi tr')].find(t => t.cells[1].innerText === ${JSON.stringify(odaNo)})`;
  for (const [hedef, rozet] of [['bakimda', 'Bakımda'], ['bos', 'Boş']]) {
    await degerlendir(`${odaSatiri}.querySelector('.btn-outline-primary').click()`); await pencereAcik();
    await degerlendir(`document.getElementById('kayitFormu').durum.value = '${hedef}'`);
    await kaydet(); await kosul(`${odaSatiri}.cells[4].innerText === '${rozet}'`);
    kontrol(`Oda ${odaNo} -> ${rozet}`, (await degerlendir(`${odaSatiri}.cells[4].innerText`)) === rozet);
  }
  await degerlendir(`[...document.querySelectorAll('#tabloGovdesi tr')].find(t => t.cells[4].innerText === 'Dolu').querySelector('.btn-outline-primary').click()`);
  await pencereAcik();
  kontrol('Dolu odanın durumu elle değiştirilemez', await degerlendir(`document.getElementById('kayitFormu').durum.disabled`));
  await pencereKapat();

  // Sezon fiyatı: çakışan dönem -> trigger mesajı pencerede
  await sekme('Sezon fiyatları');
  const ilk = await degerlendir(`(() => { const t = document.querySelector('#tabloGovdesi tr'); return { tip: t.cells[1].innerText, bas: t.cells[2].innerText }; })()`);
  await degerlendir(`document.getElementById('yeniDugmesi').click()`); await pencereAcik();
  await degerlendir(`(() => { const f = document.getElementById('kayitFormu'); const [g, a, y] = ${JSON.stringify(ilk.bas)}.split('.');
    f.oda_tipi_id.value = [...f.oda_tipi_id.options].find(o => o.text === ${JSON.stringify(ilk.tip)}).value;
    f.baslangic_tarihi.value = y + '-' + a + '-' + g; f.bitis_tarihi.value = y + '-' + a + '-' + g; f.gecelik_fiyat.value = '1'; })()`);
  await kaydet();
  const sezonHatasi = await degerlendir(`document.getElementById('pencereHatasi').innerText`);
  kontrol('Çakışan sezon fiyatı reddedildi (trigger 004)', sezonHatasi.startsWith('Sezon fiyatı çakışması'), sezonHatasi.slice(0, 80));
  await pencereKapat();

  // Personel: işlem kaydı olan personel silinemez
  await sekme('Personel');
  await degerlendir(`[...document.querySelectorAll('#tabloGovdesi tr')].find(t => t.innerText.includes('Resepsiyon')).querySelector('.btn-outline-danger').click()`);
  await kosul(`(document.querySelector('#mesajlar .alert')?.innerText || '').includes('pasif')`);
  kontrol('İşlem kaydı olan personel silinemez', (await sonMesaj()).includes('pasif yapın'), await sonMesaj());
  await cikisYap();
}
