/* Otelde kalanlar: GET /api/resepsiyon/konaklamalar (açık konaklamalar). */
(function () {
  'use strict';
  const { el } = Otel;
  const SUTUN = 7;

  function cikisEtiketi(tarih) {
    const bugun = Otel.gun(0);
    if (tarih < bugun) return el('span', { class: 'badge text-bg-danger ms-1' }, 'gecikmiş');
    if (tarih === bugun) return el('span', { class: 'badge text-bg-warning ms-1' }, 'bugün');
    return null;
  }

  function satir(k) {
    return el('tr', {},
      el('td', {}, `${k.oda_no} `, el('span', { class: 'text-muted small text-capitalize' }, k.oda_tipi)),
      el('td', {}, k.misafir_adi), el('td', {}, k.telefon),
      el('td', {}, Otel.tarihSaat(k.gercek_giris_zamani)),
      el('td', {}, Otel.tarih(k.cikis_tarihi), cikisEtiketi(k.cikis_tarihi)),
      el('td', { class: 'text-center' }, k.kisi_sayisi),
      el('td', { class: 'text-end' },
        el('a', { class: 'btn btn-sm btn-outline-primary', href: `/resepsiyon/hesap?id=${k.konaklama_id}` }, 'Hesap')));
  }

  Otel.sayfaHazir(async () => {
    const tablo = document.getElementById('konaklamalar');
    Otel.doldur(tablo, Otel.yukleniyor(SUTUN));
    try {
      const liste = await Otel.api('/api/resepsiyon/konaklamalar');
      Otel.doldur(tablo, liste.length ? liste.map(satir) : Otel.bosSatir(SUTUN, 'Şu an otelde kalan misafir yok.'));
    } catch (hata) {
      Otel.doldur(tablo);
      Otel.hataGoster(hata);
    }
  });
})();
