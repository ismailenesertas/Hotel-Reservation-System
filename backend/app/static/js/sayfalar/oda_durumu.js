/* Oda durumu panosu: GET /api/resepsiyon/odalar (VIEW 2: vw_oda_durumu). */
(function () {
  'use strict';
  const { el } = Otel;
  const DURUMLAR = ['bos', 'dolu', 'temizlikte', 'bakimda'];
  const KENAR = { bos: 'success', dolu: 'danger', temizlikte: 'warning', bakimda: 'dark' };

  let tumOdalar = [];
  let secili = 'tumu';

  function kart(o) {
    return el('div', { class: 'col-sm-6 col-md-4 col-xl-3' },
      el('div', { class: `card h-100 kart-golge border-start border-4 border-${KENAR[o.durum] || 'secondary'}` },
        el('div', { class: 'card-body' },
          el('div', { class: 'd-flex justify-content-between align-items-start mb-1' },
            el('h2', { class: 'h5 mb-0' }, `Oda ${o.oda_no}`), Otel.rozet(o.durum)),
          el('p', { class: 'small text-muted mb-2' },
            el('span', { class: 'text-capitalize' }, o.oda_tipi), ` · ${o.kat}. kat · ${o.kapasite} kişi`),
          o.mevcut_misafir
            ? el('p', { class: 'small mb-1' }, el('strong', {}, o.mevcut_misafir),
              el('br', {}), `Planlanan çıkış: ${Otel.tarih(o.planlanan_cikis)}`)
            : null,
          el('p', { class: 'small text-muted mb-0' },
            'Son temizlik: ', o.son_temizlik_tarihi ? `${Otel.tarihSaat(o.son_temizlik_tarihi)} (${o.son_temizleyen})` : '-'))));
  }

  function filtreleriCiz() {
    const sayilar = { tumu: tumOdalar.length };
    DURUMLAR.forEach((d) => { sayilar[d] = tumOdalar.filter((o) => o.durum === d).length; });
    Otel.doldur(document.getElementById('filtreler'),
      ['tumu', ...DURUMLAR].map((d) => el('button', {
        type: 'button',
        class: `btn btn-sm ${d === secili ? 'btn-dark' : 'btn-outline-dark'}`,
        'aria-pressed': d === secili ? 'true' : 'false',
        onclick: () => { secili = d; ciz(); },
      }, `${d === 'tumu' ? 'Tümü' : Otel.durumAdi(d)} (${sayilar[d]})`)));
  }

  function ciz() {
    filtreleriCiz();
    const liste = secili === 'tumu' ? tumOdalar : tumOdalar.filter((o) => o.durum === secili);
    Otel.doldur(document.getElementById('odalar'),
      liste.length ? liste.map(kart) : el('p', { class: 'text-muted' }, 'Bu durumda oda yok.'));
  }

  Otel.sayfaHazir(async () => {
    Otel.doldur(document.getElementById('odalar'), el('p', { class: 'text-muted' }, 'Yükleniyor…'));
    try {
      tumOdalar = await Otel.api('/api/resepsiyon/odalar');
      ciz();
    } catch (hata) {
      Otel.doldur(document.getElementById('odalar'));
      Otel.hataGoster(hata);
    }
  });
})();
