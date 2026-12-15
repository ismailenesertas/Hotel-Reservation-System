/* Oda durumu panosu: GET /api/resepsiyon/odalar (VIEW 2: vw_oda_durumu). */
(function () {
  'use strict';
  const { el } = Otel;
  const DURUMLAR = ['bos', 'dolu', 'temizlikte', 'bakimda'];
  const RENK = { bos: 'yesil', dolu: 'kirmizi', temizlikte: 'turuncu', bakimda: 'lacivert' };

  let tumOdalar = [];
  let secili = 'tumu';
  let aranan = '';

  function kart(o) {
    return el('div', { class: 'col-sm-6 col-lg-4 col-xxl-3' },
      el('div', { class: `card oda-karo oda-karo-${o.durum}` },
        el('div', { class: 'card-body' },
          el('div', { class: 'd-flex justify-content-between align-items-start mb-2' },
            el('div', {},
              el('div', { class: 'oda-no' }, o.oda_no),
              el('div', { class: 'small text-muted mt-1' },
                el('span', { class: 'text-capitalize' }, o.oda_tipi), ` · ${o.kat}. kat · ${o.kapasite} kişi`)),
            Otel.rozet(o.durum)),
          o.mevcut_misafir
            ? el('div', { class: 'misafir-kutu mb-2' },
              el('div', { class: 'fw-semibold' }, o.mevcut_misafir),
              el('div', { class: 'text-muted' }, `Planlanan çıkış: ${Otel.tarih(o.planlanan_cikis)}`))
            : null,
          el('div', { class: 'small text-muted' },
            'Son temizlik: ', o.son_temizlik_tarihi ? `${Otel.tarihSaat(o.son_temizlik_tarihi)} (${o.son_temizleyen})` : '-'))));
  }

  function sayilar() {
    const s = { tumu: tumOdalar.length };
    DURUMLAR.forEach((d) => { s[d] = tumOdalar.filter((o) => o.durum === d).length; });
    return s;
  }

  function ozetiCiz(s) {
    Otel.doldur(document.getElementById('odaOzeti'), DURUMLAR.map((d) =>
      Otel.istatistikKarti(Otel.durumAdi(d), s[d],
        s.tumu ? `${s.tumu} oda içinde oranı: %${Math.round((s[d] / s.tumu) * 100)}` : '', RENK[d])));
  }

  function filtreleriCiz(s) {
    Otel.doldur(document.getElementById('filtreler'),
      ['tumu', ...DURUMLAR].map((d) => el('button', {
        type: 'button',
        class: `btn btn-sm ${d === secili ? 'btn-primary' : 'btn-outline-primary'}`,
        'aria-pressed': d === secili ? 'true' : 'false',
        onclick: () => { secili = d; ciz(); },
      }, `${d === 'tumu' ? 'Tümü' : Otel.durumAdi(d)} (${s[d]})`)));
  }

  function ciz() {
    const s = sayilar();
    ozetiCiz(s);
    filtreleriCiz(s);
    const metin = aranan.toLocaleLowerCase('tr-TR');
    const liste = tumOdalar
      .filter((o) => secili === 'tumu' || o.durum === secili)
      .filter((o) => !metin || String(o.oda_no).includes(metin)
        || String(o.mevcut_misafir || '').toLocaleLowerCase('tr-TR').includes(metin));
    Otel.doldur(document.getElementById('odalar'),
      liste.length ? liste.map(kart) : Otel.bosDurum('Bu filtreye uyan oda yok.'));
  }

  async function yukle() {
    Otel.doldur(document.getElementById('odalar'), el('p', { class: 'text-muted' }, 'Yükleniyor…'));
    try {
      tumOdalar = await Otel.api('/api/resepsiyon/odalar');
      ciz();
    } catch (hata) {
      Otel.doldur(document.getElementById('odalar'));
      Otel.hataGoster(hata);
    }
  }

  Otel.sayfaHazir(() => {
    document.getElementById('odaArama').addEventListener('input', (olay) => { aranan = olay.target.value.trim(); ciz(); });
    document.getElementById('yenile').addEventListener('click', yukle);
    yukle();
  });
})();
