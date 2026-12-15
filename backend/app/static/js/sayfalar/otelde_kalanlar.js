/* Otelde kalanlar: GET /api/resepsiyon/konaklamalar (açık konaklamalar). */
(function () {
  'use strict';
  const { el } = Otel;
  const SUTUN = 6;

  let tumListe = [];
  let aranan = '';

  function cikisEtiketi(tarih) {
    const bugun = Otel.gun(0);
    if (tarih < bugun) return el('span', { class: 'badge text-bg-danger ms-1' }, 'gecikmiş');
    if (tarih === bugun) return el('span', { class: 'badge text-bg-warning ms-1' }, 'bugün');
    return null;
  }

  function satir(k) {
    return el('tr', {},
      el('td', {}, Otel.odaHucre(k.oda_no, k.oda_tipi)),
      el('td', {}, Otel.misafirHucre(k.misafir_adi, k.telefon)),
      el('td', {}, Otel.tarihSaat(k.gercek_giris_zamani)),
      el('td', {}, Otel.tarih(k.cikis_tarihi), cikisEtiketi(k.cikis_tarihi)),
      el('td', { class: 'text-center' }, k.kisi_sayisi),
      el('td', { class: 'text-end' },
        el('a', { class: 'btn btn-sm btn-outline-primary', href: `/resepsiyon/hesap?id=${k.konaklama_id}` }, 'Hesap / Check-out')));
  }

  function ozetiCiz() {
    const bugun = Otel.gun(0);
    const kisi = tumListe.reduce((t, k) => t + Number(k.kisi_sayisi || 0), 0);
    Otel.doldur(document.getElementById('kalanOzeti'),
      Otel.istatistikKarti('Açık konaklama', tumListe.length, 'check-in yapılmış oda', 'lacivert'),
      Otel.istatistikKarti('Misafir sayısı', kisi, 'şu an otelde', 'altin'),
      Otel.istatistikKarti('Bugün çıkacak', tumListe.filter((k) => k.cikis_tarihi === bugun).length,
        'planlanan check-out', 'turuncu'),
      Otel.istatistikKarti('Gecikmiş çıkış', tumListe.filter((k) => k.cikis_tarihi < bugun).length,
        'tarihi geçmiş', 'kirmizi'));
    document.getElementById('kalanSayaci').textContent = tumListe.length;
  }

  function ciz() {
    const metin = aranan.toLocaleLowerCase('tr-TR');
    const liste = tumListe.filter((k) => !metin ||
      [k.oda_no, k.misafir_adi, k.telefon].some((d) => String(d || '').toLocaleLowerCase('tr-TR').includes(metin)));
    Otel.doldur(document.getElementById('konaklamalar'), liste.length
      ? liste.map(satir)
      : Otel.bosSatir(SUTUN, tumListe.length ? 'Aramaya uyan konaklama yok.' : 'Şu an otelde kalan misafir yok.'));
  }

  Otel.sayfaHazir(async () => {
    const tablo = document.getElementById('konaklamalar');
    document.getElementById('kalanArama').addEventListener('input', (olay) => { aranan = olay.target.value.trim(); ciz(); });
    Otel.doldur(tablo, Otel.yukleniyor(SUTUN));
    try {
      tumListe = await Otel.api('/api/resepsiyon/konaklamalar');
      ozetiCiz();
      ciz();
    } catch (hata) {
      Otel.doldur(tablo);
      Otel.hataGoster(hata);
    }
  });
})();
