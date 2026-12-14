/* Konaklamalarım: GET /api/konaklamalar/benim (her biri için sp_konaklama_tutari dökümü). */
(function () {
  'use strict';
  const { el } = Otel;

  function tutarSatiri(etiket, deger, sinif) {
    return el('div', { class: 'tutar-satiri ' + (sinif || '') },
      el('span', {}, etiket), el('span', {}, Otel.para(deger)));
  }

  function kart(k) {
    const t = k.tutar;
    return el('div', { class: 'col-md-6 col-xl-4' },
      el('div', { class: 'card oda-karti konaklama-karti h-100' },
        el('div', { class: 'oda-foto' },
          Otel.odaFotografi(k.oda_tipi),
          el('span', { class: 'foto-etiket text-capitalize' }, k.oda_tipi)),
        el('div', { class: 'card-header bg-transparent d-flex justify-content-between align-items-center' },
          el('strong', { class: 'h5 mb-0 card-title' }, `Oda ${k.oda_no}`),
          Otel.rozet(k.durum)),
        el('div', { class: 'card-body' },
          el('p', { class: 'small text-muted mb-2' },
            `${Otel.tarih(k.giris_tarihi)} – ${Otel.tarih(k.cikis_tarihi)} · ${k.kisi_sayisi} kişi`),
          el('p', { class: 'small mb-3' },
            `Giriş: ${Otel.tarihSaat(k.gercek_giris_zamani)}`, el('br', {}),
            `Çıkış: ${k.gercek_cikis_zamani ? Otel.tarihSaat(k.gercek_cikis_zamani) : 'otelde'}`),
          tutarSatiri('Oda (sezon fiyatlı)', t.oda_tutari),
          tutarSatiri('Ek hizmetler', t.hizmet_tutari),
          tutarSatiri('Toplam', t.toplam, 'fw-semibold border-top mt-1 pt-1'),
          tutarSatiri('Ödenen', t.odenen, 'text-success'),
          tutarSatiri('Kalan', t.kalan, t.kalan > 0 ? 'text-danger fw-semibold' : 'text-muted'))));
  }

  Otel.sayfaHazir(async () => {
    const alan = document.getElementById('konaklamalar');
    Otel.doldur(alan, el('p', { class: 'text-muted' }, 'Yükleniyor…'));
    try {
      const liste = await Otel.api('/api/konaklamalar/benim');
      Otel.doldur(alan, liste.length ? liste.map(kart) : Otel.bosDurum('Henüz konaklamanız yok.'));
    } catch (hata) {
      Otel.doldur(alan);
      Otel.hataGoster(hata);
    }
  });
})();
