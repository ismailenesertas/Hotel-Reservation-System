/*
 * Ana sayfa: boş oda arama (GET /api/odalar/bos -> sp_bos_odalar) ve rezervasyon
 * (POST /api/rezervasyonlar). Fiyatlar sezon fiyatlarıyla veritabanında hesaplanır.
 * Çakışma (409) veya kapasite (400) hatası olursa sunucunun mesajı gösterilir.
 */
(function () {
  'use strict';
  const { el } = Otel;

  let sonArama = null;   // son aramanın parametreleri (rezervasyon ve yenileme için)

  async function odaTipleriniYukle(secim) {
    try {
      const tipler = await Otel.api('/api/oda-tipleri');
      tipler.forEach((t) => secim.append(
        el('option', { value: t.id }, `${t.tip_adi} (en fazla ${t.kapasite} kişi)`)));
    } catch (hata) {
      Otel.hataGoster(hata);
    }
  }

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
    return el('div', { class: 'col-sm-6 col-lg-4' },
      el('div', { class: 'card oda-karti kart-golge h-100' },
        el('div', { class: 'card-body' },
          el('div', { class: 'd-flex justify-content-between align-items-start' },
            el('h2', { class: 'h5 card-title mb-1' }, `Oda ${oda.oda_no}`),
            el('span', { class: 'badge text-bg-light text-capitalize' }, oda.oda_tipi)),
          el('p', { class: 'text-muted small mb-3' }, `${oda.kat}. kat · en fazla ${oda.kapasite} kişi`),
          el('div', { class: 'fiyat' }, Otel.para(oda.toplam_fiyat)),
          el('div', { class: 'text-muted small' }, `${oda.gece_sayisi} gece toplamı (sezon fiyatlarıyla)`)),
        el('div', { class: 'card-footer bg-transparent border-0 pb-3' }, rezervasyonDugmesi(oda))));
  }

  async function ara(parametreler) {
    const sonuclar = document.getElementById('sonuclar');
    Otel.doldur(sonuclar, el('p', { class: 'text-muted' }, 'Aranıyor…'));
    try {
      const odalar = await Otel.api('/api/odalar/bos', { sorgu: parametreler });
      sonArama = parametreler;
      document.getElementById('aramaOzeti').textContent =
        `${Otel.tarih(parametreler.giris)} – ${Otel.tarih(parametreler.cikis)} için ${odalar.length} boş oda bulundu.`;
      Otel.doldur(sonuclar, odalar.length
        ? odalar.map(odaKarti)
        : el('p', { class: 'text-muted' }, 'Bu tarihlerde uygun oda yok. Farklı tarih veya oda tipi deneyin.'));
    } catch (hata) {
      Otel.doldur(sonuclar);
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
        'Durumu "Rezervasyonlarım" sayfasından izleyebilirsiniz.');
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
    odaTipleriniYukle(form.oda_tipi_id);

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
