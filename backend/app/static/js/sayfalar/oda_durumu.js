/*
 * Oda durumu panosu:
 *   GET  /api/resepsiyon/odalar                 (VIEW 2: vw_oda_durumu)
 *   GET  /api/resepsiyon/kat-gorevlileri        (temizlik penceresindeki görevli listesi)
 *   POST /api/resepsiyon/odalar/<id>/temizlik   (TemizlikKaydi -> trigger trg_temizlik_oda_durumu)
 */
(function () {
  'use strict';
  const { el } = Otel;
  const DURUMLAR = ['bos', 'dolu', 'temizlikte', 'bakimda'];
  const RENK = { bos: 'yesil', dolu: 'kirmizi', temizlikte: 'turuncu', bakimda: 'lacivert' };

  // Oda durumuna göre karttaki düğme ve pencerede önceden seçili sonuç
  const TEMIZLIK_EYLEMI = {
    temizlikte: { metin: 'Temizlik kaydı', sonuc: 'temizlendi', sinif: 'btn-primary' },
    bakimda: { metin: 'Bakım bitti', sonuc: 'temizlendi', sinif: 'btn-outline-primary' },
    bos: { metin: 'Bakıma al', sonuc: 'bakimda', sinif: 'btn-outline-secondary' },
  };

  let tumOdalar = [];
  let secili = 'tumu';
  let aranan = '';
  let pencere = null;
  let pencereOdasi = null;
  let gorevliler = null;           // ilk açılışta bir kez yüklenir

  function kart(o) {
    const eylem = TEMIZLIK_EYLEMI[o.durum];
    return el('div', { class: 'col-sm-6 col-lg-4 col-xxl-3' },
      el('div', { class: `card oda-karo oda-karo-${o.durum}` },
        el('div', { class: 'card-body d-flex flex-column' },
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
            'Son temizlik: ', o.son_temizlik_tarihi ? `${Otel.tarihSaat(o.son_temizlik_tarihi)} (${o.son_temizleyen})` : '-'),
          eylem
            ? el('div', { class: 'mt-auto pt-3' },
              el('button', { type: 'button', class: `btn btn-sm w-100 ${eylem.sinif}`,
                onclick: () => pencereyiAc(o, eylem.sonuc) }, eylem.metin))
            : null)));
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

  // ------------------------------------------------------------------ temizlik penceresi
  async function pencereyiAc(oda, varsayilanSonuc) {
    pencereOdasi = oda;
    const form = document.getElementById('temizlikFormu');
    document.getElementById('temizlikBasligi').textContent = `Oda ${oda.oda_no} · temizlik / bakım kaydı`;
    document.getElementById('temizlikAciklamasi').textContent =
      `Odanın şu anki durumu: ${Otel.durumAdi(oda.durum)}. Kayıt TemizlikKaydi tablosuna eklenir; ` +
      'oda durumunu veritabanı tetikleyicisi değiştirir.';
    Otel.doldur(document.getElementById('temizlikHatasi'));
    form.durum.value = varsayilanSonuc;
    try {
      if (!gorevliler) gorevliler = await Otel.api('/api/resepsiyon/kat-gorevlileri');
    } catch (hata) {
      Otel.hataGoster(hata);
      return;
    }
    Otel.doldur(form.personel_id, gorevliler.length
      ? gorevliler.map((p) => el('option', { value: p.id }, p.ad_soyad))
      : el('option', { value: '' }, 'Aktif kat görevlisi yok (Tanımlar > Personel)'));
    pencere.show();
  }

  async function temizlikKaydet(olay) {
    olay.preventDefault();
    const form = olay.target;
    const dugme = form.querySelector('button[type=submit]');
    dugme.disabled = true;
    try {
      const yanit = await Otel.api(`/api/resepsiyon/odalar/${pencereOdasi.oda_id}/temizlik`, {
        yontem: 'POST',
        govde: { personel_id: Number(form.personel_id.value), durum: form.durum.value },
      });
      pencere.hide();
      Otel.mesaj('success', `Oda ${yanit.oda.oda_no}: ${Otel.durumAdi(yanit.onceki_durum)} → ` +
        `${Otel.durumAdi(yanit.oda.durum)} (temizlik kaydı #${yanit.temizlik.id}).`);
      yukle();
    } catch (hata) {
      Otel.doldur(document.getElementById('temizlikHatasi'),
        el('div', { class: 'alert alert-danger py-2' }, hata instanceof Otel.ApiHatasi ? hata.message : 'Beklenmeyen bir hata oluştu'));
    } finally {
      dugme.disabled = false;
    }
  }

  Otel.sayfaHazir(() => {
    pencere = new bootstrap.Modal(document.getElementById('temizlikPenceresi'));
    document.getElementById('temizlikFormu').addEventListener('submit', temizlikKaydet);
    document.getElementById('odaArama').addEventListener('input', (olay) => { aranan = olay.target.value.trim(); ciz(); });
    document.getElementById('yenile').addEventListener('click', yukle);
    yukle();
  });
})();
