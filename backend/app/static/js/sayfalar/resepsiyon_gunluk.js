/*
 * Resepsiyon günlük işlemler:
 *   GET  /api/resepsiyon/bugun                          (VIEW 1: vw_bugun_giris_cikis)
 *   GET  /api/resepsiyon/rezervasyonlar?durum=beklemede
 *   POST /api/resepsiyon/rezervasyonlar/<id>/onayla
 *   POST /api/resepsiyon/rezervasyonlar/<id>/check-in   (trigger 007: oda dolu)
 * Check-out, konaklamanın hesap sayfasında yapılır.
 */
(function () {
  'use strict';
  const { el } = Otel;

  function tarihAraligi(r) {
    return `${Otel.tarih(r.giris_tarihi)} – ${Otel.tarih(r.cikis_tarihi)}`;
  }

  async function islem(adres, basariMesaji) {
    try {
      await Otel.api(adres, { yontem: 'POST' });
      Otel.mesaj('success', basariMesaji);
      yukle();
    } catch (hata) {
      Otel.hataGoster(hata);   // ör. 409: "Oda 102 şu anda 'dolu' durumunda..."
    }
  }

  const hesapBaglantisi = (konaklamaId, metin) =>
    el('a', { class: 'btn btn-sm btn-outline-primary', href: `/resepsiyon/hesap?id=${konaklamaId}` }, metin);

  function girisSatiri(h) {
    let eylem;
    if (h.check_in_yapildi) {
      eylem = hesapBaglantisi(h.konaklama_id, 'Hesap');
    } else {
      eylem = el('div', { class: 'd-flex gap-1 justify-content-end' },
        h.rezervasyon_durumu === 'beklemede'
          ? el('button', { class: 'btn btn-sm btn-outline-success',
            onclick: () => islem(`/api/resepsiyon/rezervasyonlar/${h.rezervasyon_id}/onayla`,
              `#${h.rezervasyon_id} onaylandı.`) }, 'Onayla')
          : null,
        el('button', { class: 'btn btn-sm btn-primary',
          onclick: () => islem(`/api/resepsiyon/rezervasyonlar/${h.rezervasyon_id}/check-in`,
            `${h.misafir_adi} için check-in yapıldı; oda ${h.oda_no} artık dolu.`) }, 'Check-in'));
    }
    return el('tr', {},
      el('td', {}, h.misafir_adi), el('td', {}, h.telefon),
      el('td', {}, `${h.oda_no} `, el('span', { class: 'text-muted small text-capitalize' }, h.oda_tipi)),
      el('td', {}, tarihAraligi(h)), el('td', { class: 'text-center' }, h.kisi_sayisi),
      el('td', {}, h.check_in_yapildi ? Otel.rozet('devam_ediyor') : Otel.rozet(h.rezervasyon_durumu)),
      el('td', { class: 'text-end' }, eylem));
  }

  function cikisSatiri(h) {
    let durum;
    let eylem = null;
    if (h.check_out_yapildi) {
      durum = Otel.rozet('tamamlandi');
    } else if (h.check_in_yapildi) {
      durum = Otel.rozet('devam_ediyor');
      eylem = hesapBaglantisi(h.konaklama_id, 'Hesap / Check-out');
    } else {
      durum = el('span', { class: 'text-muted small' }, 'Check-in yapılmamış');
    }
    return el('tr', {},
      el('td', {}, h.misafir_adi), el('td', {}, h.telefon),
      el('td', {}, `${h.oda_no} `, el('span', { class: 'text-muted small text-capitalize' }, h.oda_tipi)),
      el('td', {}, tarihAraligi(h)), el('td', { class: 'text-center' }, h.kisi_sayisi),
      el('td', {}, durum), el('td', { class: 'text-end' }, eylem));
  }

  function bekleyenSatiri(r) {
    return el('tr', {},
      el('td', {}, r.id), el('td', {}, r.misafir_adi),
      el('td', {}, `${r.oda_no} `, el('span', { class: 'text-muted small text-capitalize' }, r.oda_tipi)),
      el('td', {}, tarihAraligi(r)), el('td', { class: 'text-center' }, r.kisi_sayisi),
      el('td', { class: 'text-end' },
        el('button', { class: 'btn btn-sm btn-outline-success',
          onclick: () => islem(`/api/resepsiyon/rezervasyonlar/${r.id}/onayla`, `#${r.id} onaylandı.`) }, 'Onayla')));
  }

  async function yukle() {
    const girisler = document.getElementById('girisler');
    const cikislar = document.getElementById('cikislar');
    const bekleyenler = document.getElementById('bekleyenler');
    [girisler, cikislar].forEach((t) => Otel.doldur(t, Otel.yukleniyor(7)));
    Otel.doldur(bekleyenler, Otel.yukleniyor(6));
    try {
      const [hareketler, bekleyen] = await Promise.all([
        Otel.api('/api/resepsiyon/bugun'),
        Otel.api('/api/resepsiyon/rezervasyonlar', { sorgu: { durum: 'beklemede' } }),
      ]);
      const g = hareketler.filter((h) => h.hareket === 'giris');
      const c = hareketler.filter((h) => h.hareket === 'cikis');
      Otel.doldur(girisler, g.length ? g.map(girisSatiri) : Otel.bosSatir(7, 'Bugün giriş yapacak misafir yok.'));
      Otel.doldur(cikislar, c.length ? c.map(cikisSatiri) : Otel.bosSatir(7, 'Bugün çıkış yapacak misafir yok.'));
      Otel.doldur(bekleyenler, bekleyen.length ? bekleyen.map(bekleyenSatiri) : Otel.bosSatir(6, 'Onay bekleyen rezervasyon yok.'));
    } catch (hata) {
      [girisler, cikislar, bekleyenler].forEach((t) => Otel.doldur(t));
      Otel.hataGoster(hata);
    }
  }

  Otel.sayfaHazir(() => {
    document.getElementById('yenile').addEventListener('click', yukle);
    yukle();
  });
})();
