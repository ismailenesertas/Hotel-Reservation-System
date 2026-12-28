/*
 * Rezervasyonlarım: GET /api/rezervasyonlar/benim ve iptal (POST .../iptal).
 * İptal kuralları (kendi rezervasyonu, check-in yapılmamış, tarihi geçmemiş) API'dedir;
 * düğme yalnızca uygun görünen satırlarda gösterilir, son karar sunucunundur.
 */
(function () {
  'use strict';
  const { el } = Otel;
  const SUTUN = 9;

  function iptalEdilebilir(r) {
    return ['beklemede', 'onayli'].includes(r.durum) && !r.check_in_yapildi && r.giris_tarihi >= Otel.gun(0);
  }

  async function iptalEt(r) {
    if (!window.confirm(`#${r.id} numaralı rezervasyon (Oda ${r.oda_no}, ${Otel.tarih(r.giris_tarihi)}) iptal edilsin mi?`)) return;
    try {
      const yanit = await Otel.api(`/api/rezervasyonlar/${r.id}/iptal`, { yontem: 'POST' });
      Otel.mesaj('success', `#${r.id} numaralı rezervasyon iptal edildi.` + (Otel.epostaNotu(yanit) && ' Size e-posta gönderiliyor.'));
      yukle();
    } catch (hata) {
      Otel.hataGoster(hata);
    }
  }

  function satir(r) {
    return el('tr', {},
      el('td', {}, r.id),
      el('td', {},
        el('div', { class: 'd-flex align-items-center gap-2' },
          Otel.odaFotografi(r.oda_tipi, 'oda-kucuk-foto'),
          el('div', {},
            el('div', { class: 'fw-semibold' }, `Oda ${r.oda_no}`),
            el('div', { class: 'text-muted small text-capitalize' }, r.oda_tipi)))),
      el('td', {}, Otel.tarih(r.giris_tarihi)),
      el('td', {}, Otel.tarih(r.cikis_tarihi)),
      el('td', { class: 'text-center' }, r.gece_sayisi),
      el('td', { class: 'text-center' }, r.kisi_sayisi),
      el('td', { class: 'text-end' }, Otel.para(r.tahmini_tutar)),
      el('td', {}, Otel.rozet(r.durum), r.check_in_yapildi ? el('span', { class: 'ms-1 small text-muted' }, '(otelde)') : null),
      el('td', { class: 'text-end' }, iptalEdilebilir(r)
        ? el('button', { class: 'btn btn-sm btn-outline-danger', onclick: () => iptalEt(r) }, 'İptal et')
        : null));
  }

  async function yukle() {
    const tablo = document.getElementById('rezervasyonTablosu');
    Otel.doldur(tablo, Otel.yukleniyor(SUTUN));
    try {
      const liste = await Otel.api('/api/rezervasyonlar/benim');
      Otel.doldur(tablo, liste.length ? liste.map(satir) : Otel.bosSatir(SUTUN, 'Henüz rezervasyonunuz yok.'));
    } catch (hata) {
      Otel.doldur(tablo);
      Otel.hataGoster(hata);
    }
  }

  Otel.sayfaHazir(yukle);
})();
