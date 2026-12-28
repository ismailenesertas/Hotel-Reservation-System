/*
 * Ana sayfa: boş oda arama (GET /api/odalar/bos -> sp_bos_odalar) ve rezervasyon
 * (POST /api/rezervasyonlar). Fiyatlar sezon fiyatlarıyla veritabanında hesaplanır.
 * Çakışma (409) veya kapasite (400) hatası olursa sunucunun mesajı gösterilir.
 * Oda tipi galerisi GET /api/oda-tipleri ile doldurulur (arama formundaki liste de buradan gelir).
 */
(function () {
  'use strict';
  const { el } = Otel;

  let sonArama = null;   // son aramanın parametreleri (rezervasyon ve yenileme için)

  // ------------------------------------------------------------------ oda tipi galerisi
  function odaTipiKarti(tip, form) {
    const buTipiAra = () => {
      form.oda_tipi_id.value = String(tip.id);
      if (Number(form.kisi_sayisi.value) > tip.kapasite) form.kisi_sayisi.value = tip.kapasite;
      form.requestSubmit();
      document.getElementById('sonucBolumu').scrollIntoView({ behavior: 'smooth' });
    };
    return el('div', { class: 'col-md-6 col-lg-4' },
      el('article', { class: 'card oda-karti h-100' },
        el('div', { class: 'oda-foto' },
          Otel.odaFotografi(tip.tip_adi),
          el('span', { class: 'foto-etiket' }, `En fazla ${tip.kapasite} kişi`)),
        el('div', { class: 'card-body' },
          el('h3', { class: 'h4 card-title text-capitalize mb-2' }, tip.tip_adi),
          el('p', { class: 'text-muted small mb-3' }, tip.aciklama || ''),
          el('div', { class: 'fiyat-alt' }, 'Temel gecelik fiyat'),
          el('div', { class: 'fiyat' }, Otel.para(tip.temel_fiyat))),
        el('div', { class: 'card-footer bg-transparent border-0 pb-4 px-3' },
          el('button', { type: 'button', class: 'btn btn-outline-primary w-100', onclick: buTipiAra },
            'Bu tipte müsait odaları gör'))));
  }

  async function odaTipleriniYukle(form) {
    const galeri = document.getElementById('odaTipleri');
    try {
      const tipler = await Otel.api('/api/oda-tipleri');
      tipler.forEach((t) => form.oda_tipi_id.append(
        el('option', { value: t.id }, `${t.tip_adi} (en fazla ${t.kapasite} kişi)`)));
      Otel.doldur(galeri, tipler.length
        ? tipler.map((t) => odaTipiKarti(t, form))
        : Otel.bosDurum('Henüz tanımlı oda tipi yok.'));
    } catch (hata) {
      Otel.doldur(galeri);
      Otel.hataGoster(hata);
    }
  }

  // ------------------------------------------------------------------ arama sonuçları
  function rezervasyonDugmesi(oda) {
    const rol = Otel.oturum.rol();
    if (rol === 'ziyaretci') {
      return el('a', { class: 'btn btn-outline-primary w-100', href: '/giris?donus=/' }, 'Rezervasyon için giriş yapın');
    }
    if (rol !== 'misafir') {
      return el('button', { class: 'btn btn-outline-secondary w-100', disabled: true }, 'Yalnızca misafir hesapları');
    }
    return el('button', { class: 'btn btn-primary w-100', onclick: () => rezervasyonYap(oda) }, 'Rezervasyon yap');
  }

  function odaKarti(oda) {
    const geceBasi = oda.gece_sayisi ? Number(oda.toplam_fiyat) / oda.gece_sayisi : null;
    return el('div', { class: 'col-md-6 col-xl-4' },
      el('div', { class: 'card oda-karti h-100' },
        el('div', { class: 'oda-foto' },
          Otel.odaFotografi(oda.oda_tipi),
          el('span', { class: 'foto-etiket text-capitalize' }, oda.oda_tipi),
          el('span', { class: 'foto-etiket foto-etiket-sag' }, `${oda.gece_sayisi} gece`)),
        el('div', { class: 'card-body' },
          el('h3', { class: 'h4 card-title mb-2' }, `Oda ${oda.oda_no}`),
          el('div', { class: 'oda-bilgi' },
            el('span', {}, `${oda.kat}. kat`),
            el('span', {}, `En fazla ${oda.kapasite} kişi`),
            geceBasi !== null ? el('span', {}, `Gecelik ort. ${Otel.para(geceBasi)}`) : null),
          el('div', { class: 'fiyat-alt' }, `${oda.gece_sayisi} gece toplamı (sezon fiyatlarıyla)`),
          el('div', { class: 'fiyat' }, Otel.para(oda.toplam_fiyat))),
        el('div', { class: 'card-footer bg-transparent border-0 pb-4 px-3' }, rezervasyonDugmesi(oda))));
  }

  async function ara(parametreler) {
    const sonuclar = document.getElementById('sonuclar');
    const ozet = document.getElementById('aramaOzeti');
    ozet.textContent = 'Aranıyor…';
    Otel.doldur(sonuclar);
    try {
      const odalar = await Otel.api('/api/odalar/bos', { sorgu: parametreler });
      sonArama = parametreler;
      ozet.textContent =
        `${Otel.tarih(parametreler.giris)} – ${Otel.tarih(parametreler.cikis)} için ${odalar.length} boş oda bulundu.`;
      Otel.doldur(sonuclar, odalar.length
        ? odalar.map(odaKarti)
        : Otel.bosDurum('Bu tarihlerde uygun oda yok. Farklı tarih veya oda tipi deneyin.'));
    } catch (hata) {
      ozet.textContent = '';
      Otel.hataGoster(hata);
    }
  }

  async function rezervasyonYap(oda) {
    const { giris, cikis, kisi_sayisi } = sonArama;
    const onay = window.confirm(
      `Oda ${oda.oda_no}, ${Otel.tarih(giris)} – ${Otel.tarih(cikis)}, ${kisi_sayisi} kişi.\n` +
      `Tahmini tutar: ${Otel.para(oda.toplam_fiyat)}\n\nRezervasyon yapılsın mı?`);
    if (!onay) return;
    try {
      const yanit = await Otel.api('/api/rezervasyonlar', {
        yontem: 'POST',
        govde: { oda_id: oda.oda_id, giris_tarihi: giris, cikis_tarihi: cikis, kisi_sayisi: Number(kisi_sayisi) },
      });
      Otel.mesaj('success',
        `Rezervasyonunuz alındı (#${yanit.rezervasyon.id}). Tahmini tutar ${Otel.para(yanit.tahmini_tutar)}. ` +
        'Durumu "Rezervasyonlarım" sayfasından izleyebilirsiniz.' +
        (Otel.epostaNotu(yanit) && ' Size e-posta gönderiliyor.'));
      ara(sonArama);   // oda artık listede görünmez
    } catch (hata) {
      Otel.hataGoster(hata);   // ör. 409: "Rezervasyon çakışması: ..."
    }
  }

  Otel.sayfaHazir(() => {
    const form = document.getElementById('aramaFormu');
    form.giris.min = Otel.gun(0);
    form.giris.value = Otel.gun(7);
    form.cikis.value = Otel.gun(10);
    form.giris.addEventListener('change', () => { form.cikis.min = form.giris.value; });
    odaTipleriniYukle(form);

    form.addEventListener('submit', (olay) => {
      olay.preventDefault();
      ara({
        giris: form.giris.value,
        cikis: form.cikis.value,
        oda_tipi_id: form.oda_tipi_id.value,
        kisi_sayisi: form.kisi_sayisi.value,
      });
    });
  });
})();
