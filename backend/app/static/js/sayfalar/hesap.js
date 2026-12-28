/*
 * Konaklama hesabı ve check-out (/resepsiyon/hesap?id=<konaklama_id>):
 *   GET  /api/resepsiyon/konaklamalar/<id>/tutar      (özet + sp_konaklama_tutari + hizmet kalemleri)
 *   GET  /api/resepsiyon/ek-hizmetler
 *   POST /api/resepsiyon/konaklamalar/<id>/hizmetler
 *   POST /api/resepsiyon/konaklamalar/<id>/check-out  (sp_checkout: tek transaction)
 */
(function () {
  'use strict';
  const { el } = Otel;
  let konaklamaId = null;

  function tutarSatiri(etiket, deger, sinif) {
    return el('div', { class: 'd-flex justify-content-between py-1 ' + (sinif || '') },
      el('span', {}, etiket), el('span', {}, Otel.para(deger)));
  }

  function bilgiSatiri(etiket, deger) {
    return el('div', { class: 'row' },
      el('div', { class: 'col-5 text-muted' }, etiket), el('div', { class: 'col-7' }, deger));
  }

  function ciz(veri) {
    const k = veri.konaklama;
    const t = veri.tutar;
    const acik = k.durum === 'devam_ediyor';

    document.getElementById('konaklamaBasligi').textContent = `Konaklama #${k.konaklama_id} · Oda ${k.oda_no}`;
    Otel.doldur(document.getElementById('konaklamaDurumu'), Otel.rozet(k.durum));
    Otel.doldur(document.getElementById('konaklamaBilgisi'),
      bilgiSatiri('Misafir', `${k.misafir_adi} (${k.telefon})`),
      bilgiSatiri('Oda', `${k.oda_no} – ${k.oda_tipi}, ${k.kisi_sayisi} kişi`),
      bilgiSatiri('Rezervasyon', `${Otel.tarih(k.giris_tarihi)} – ${Otel.tarih(k.cikis_tarihi)} (#${k.rezervasyon_id})`),
      bilgiSatiri('Check-in', Otel.tarihSaat(k.gercek_giris_zamani)),
      bilgiSatiri('Check-out', acik ? 'yapılmadı' : Otel.tarihSaat(k.gercek_cikis_zamani)));

    Otel.doldur(document.getElementById('hizmetler'), veri.hizmetler.length
      ? veri.hizmetler.map((h) => el('tr', {},
        el('td', {}, h.hizmet_adi), el('td', {}, Otel.tarihSaat(h.tarih)),
        el('td', { class: 'text-center' }, h.adet), el('td', { class: 'text-end' }, Otel.para(h.birim_fiyat)),
        el('td', { class: 'text-end' }, Otel.para(h.tutar))))
      : Otel.bosSatir(5, 'Hesaba yazılmış ek hizmet yok.'));

    Otel.doldur(document.getElementById('tutar'),
      tutarSatiri('Oda (gece gece sezon fiyatı)', t.oda_tutari),
      tutarSatiri('Ek hizmetler', t.hizmet_tutari),
      tutarSatiri('Toplam', t.toplam, 'fw-semibold border-top'),
      tutarSatiri('Ödenen', t.odenen, 'text-success'),
      tutarSatiri('Kalan', t.kalan, 'fs-5 fw-semibold ' + (t.kalan > 0 ? 'text-danger' : 'text-muted')));

    // Kapalı konaklamada hizmet ekleme ve check-out gösterilmez
    document.getElementById('hizmetAlani').classList.toggle('d-none', !acik);
    document.getElementById('checkoutAlani').classList.toggle('d-none', !acik);
  }

  async function yukle() {
    try {
      ciz(await Otel.api(`/api/resepsiyon/konaklamalar/${konaklamaId}/tutar`));
    } catch (hata) {
      Otel.hataGoster(hata);
    }
  }

  async function hizmetleriYukle(secim) {
    try {
      const hizmetler = await Otel.api('/api/resepsiyon/ek-hizmetler');
      Otel.doldur(secim, hizmetler.map((h) =>
        el('option', { value: h.id }, `${h.hizmet_adi} (${Otel.para(h.birim_fiyat)})`)));
    } catch (hata) {
      Otel.hataGoster(hata);
    }
  }

  Otel.sayfaHazir(() => {
    const id = new URLSearchParams(window.location.search).get('id');
    if (!/^\d+$/.test(id || '')) {
      Otel.mesaj('warning', 'Geçerli bir konaklama seçilmedi. "Otelde kalanlar" listesinden bir hesap açın.');
      return;
    }
    konaklamaId = Number(id);

    const hizmetFormu = document.getElementById('hizmetFormu');
    hizmetleriYukle(hizmetFormu.hizmet_id);
    hizmetFormu.addEventListener('submit', async (olay) => {
      olay.preventDefault();
      try {
        await Otel.api(`/api/resepsiyon/konaklamalar/${konaklamaId}/hizmetler`, {
          yontem: 'POST',
          govde: { hizmet_id: Number(hizmetFormu.hizmet_id.value), adet: Number(hizmetFormu.adet.value) },
        });
        Otel.mesaj('success', 'Hizmet hesaba eklendi.');
        hizmetFormu.adet.value = 1;
        yukle();
      } catch (hata) {
        Otel.hataGoster(hata);
      }
    });

    const checkoutFormu = document.getElementById('checkoutFormu');
    checkoutFormu.addEventListener('submit', async (olay) => {
      olay.preventDefault();
      const tur = checkoutFormu.odeme_turu.value;
      if (!window.confirm(`Kalan tutar ${tur === 'kart' ? 'kartla' : 'nakit'} tahsil edilip check-out yapılsın mı?`)) return;
      const dugme = checkoutFormu.querySelector('button[type=submit]');
      dugme.disabled = true;
      try {
        const yanit = await Otel.api(`/api/resepsiyon/konaklamalar/${konaklamaId}/check-out`,
          { yontem: 'POST', govde: { odeme_turu: tur } });
        Otel.mesaj('success', `Check-out tamamlandı. Tahsil edilen: ${Otel.para(yanit.alinan_odeme)}. ` +
          'Oda temizlik bekliyor.' + Otel.epostaNotu(yanit));
        yukle();
      } catch (hata) {
        Otel.hataGoster(hata);   // hata olursa sp_checkout'un hiçbir adımı kaydedilmemiştir
      } finally {
        dugme.disabled = false;
      }
    });

    yukle();
  });
})();
