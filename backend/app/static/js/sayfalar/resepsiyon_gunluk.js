/*
 * Resepsiyon günlük işlemler (panonun ana sayfası):
 *   GET  /api/resepsiyon/bugun                          (VIEW 1: vw_bugun_giris_cikis)
 *   GET  /api/resepsiyon/rezervasyonlar?durum=beklemede
 *   GET  /api/resepsiyon/odalar                         (VIEW 2: vw_oda_durumu -> istatistik + grafik)
 *   POST /api/resepsiyon/rezervasyonlar/<id>/onayla
 *   POST /api/resepsiyon/rezervasyonlar/<id>/check-in   (trigger: oda dolu)
 * Check-out, konaklamanın hesap sayfasında yapılır.
 */
(function () {
  'use strict';
  const { el } = Otel;

  const DURUMLAR = ['bos', 'dolu', 'temizlikte', 'bakimda'];
  const DURUM_RENKLERI = { bos: '#2f855a', dolu: '#c53030', temizlikte: '#d69e2e', bakimda: '#4a5568' };
  let grafik = null;

  function tarihAraligi(r) {
    return `${Otel.tarih(r.giris_tarihi)} – ${Otel.tarih(r.cikis_tarihi)}`;
  }

  async function islem(adres, basariMesaji) {
    try {
      await Otel.api(adres, { yontem: 'POST' });
      Otel.mesaj('success', basariMesaji);
      yukle();
    } catch (hata) {
      Otel.hataGoster(hata);   // ör. 409: "Oda 102 şu anda 'dolu' durumunda..."
    }
  }

  const hesapBaglantisi = (konaklamaId, metin) =>
    el('a', { class: 'btn btn-sm btn-outline-primary', href: `/resepsiyon/hesap?id=${konaklamaId}` }, metin);

  function girisSatiri(h) {
    let eylem;
    if (h.check_in_yapildi) {
      eylem = hesapBaglantisi(h.konaklama_id, 'Hesap');
    } else {
      eylem = el('div', { class: 'd-flex gap-1 justify-content-end' },
        h.rezervasyon_durumu === 'beklemede'
          ? el('button', { class: 'btn btn-sm btn-outline-success',
            onclick: () => islem(`/api/resepsiyon/rezervasyonlar/${h.rezervasyon_id}/onayla`,
              `#${h.rezervasyon_id} onaylandı.`) }, 'Onayla')
          : null,
        el('button', { class: 'btn btn-sm btn-primary',
          onclick: () => islem(`/api/resepsiyon/rezervasyonlar/${h.rezervasyon_id}/check-in`,
            `${h.misafir_adi} için check-in yapıldı; oda ${h.oda_no} artık dolu.`) }, 'Check-in'));
    }
    return el('tr', {},
      el('td', {}, Otel.misafirHucre(h.misafir_adi, h.telefon)),
      el('td', {}, Otel.odaHucre(h.oda_no, h.oda_tipi)),
      el('td', {}, tarihAraligi(h)), el('td', { class: 'text-center' }, h.kisi_sayisi),
      el('td', {}, h.check_in_yapildi ? Otel.rozet('devam_ediyor') : Otel.rozet(h.rezervasyon_durumu)),
      el('td', { class: 'text-end' }, eylem));
  }

  function cikisSatiri(h) {
    let durum;
    let eylem = null;
    if (h.check_out_yapildi) {
      durum = Otel.rozet('tamamlandi');
    } else if (h.check_in_yapildi) {
      durum = Otel.rozet('devam_ediyor');
      eylem = hesapBaglantisi(h.konaklama_id, 'Hesap / Check-out');
    } else {
      durum = el('span', { class: 'text-muted small' }, 'Check-in yapılmamış');
    }
    return el('tr', {},
      el('td', {}, Otel.misafirHucre(h.misafir_adi, h.telefon)),
      el('td', {}, Otel.odaHucre(h.oda_no, h.oda_tipi)),
      el('td', {}, tarihAraligi(h)), el('td', { class: 'text-center' }, h.kisi_sayisi),
      el('td', {}, durum), el('td', { class: 'text-end' }, eylem));
  }

  function bekleyenSatiri(r) {
    return el('tr', {},
      el('td', {}, r.id),
      el('td', {}, Otel.misafirHucre(r.misafir_adi)),
      el('td', {}, Otel.odaHucre(r.oda_no, r.oda_tipi)),
      el('td', {}, tarihAraligi(r)), el('td', { class: 'text-center' }, r.kisi_sayisi),
      el('td', { class: 'text-end' },
        el('button', { class: 'btn btn-sm btn-outline-success',
          onclick: () => islem(`/api/resepsiyon/rezervasyonlar/${r.id}/onayla`, `#${r.id} onaylandı.`) }, 'Onayla')));
  }

  // ------------------------------------------------------------------ özet ve grafik
  function ozetiCiz(girisler, cikislar, bekleyen, odalar) {
    const sayilar = {};
    DURUMLAR.forEach((d) => { sayilar[d] = odalar.filter((o) => o.durum === d).length; });
    const doluluk = odalar.length ? Math.round((sayilar.dolu / odalar.length) * 100) : 0;

    Otel.doldur(document.getElementById('gunlukOzet'),
      Otel.istatistikKarti('Bugün giriş', girisler.length,
        `${girisler.filter((h) => h.check_in_yapildi).length} check-in yapıldı`, 'lacivert'),
      Otel.istatistikKarti('Bugün çıkış', cikislar.length,
        `${cikislar.filter((h) => h.check_out_yapildi).length} check-out tamamlandı`, 'kirmizi'),
      Otel.istatistikKarti('Onay bekleyen', bekleyen.length, 'rezervasyon', 'turuncu'),
      Otel.istatistikKarti('Doluluk', `%${doluluk}`, `${sayilar.dolu} / ${odalar.length} oda dolu`, 'altin'));

    document.getElementById('girisSayaci').textContent = girisler.length;
    document.getElementById('cikisSayaci').textContent = cikislar.length;
    document.getElementById('bekleyenSayaci').textContent = bekleyen.length;

    Otel.doldur(document.getElementById('odaLejanti'), DURUMLAR.map((d) =>
      el('li', {}, el('span', { class: `lejant-renk durum-renk-${d}` }), `${Otel.durumAdi(d)}: `,
        el('strong', {}, sayilar[d]))));

    if (!window.Chart) return;   // grafik kütüphanesi yüklenemezse sayılar yine görünür
    if (grafik) grafik.destroy();
    grafik = new window.Chart(document.getElementById('odaGrafigi'), {
      type: 'doughnut',
      data: {
        labels: DURUMLAR.map(Otel.durumAdi),
        datasets: [{ data: DURUMLAR.map((d) => sayilar[d]), backgroundColor: DURUMLAR.map((d) => DURUM_RENKLERI[d]),
          borderWidth: 2, borderColor: '#fff' }],
      },
      options: { maintainAspectRatio: false, cutout: '68%', plugins: { legend: { display: false } } },
    });
  }

  async function yukle() {
    const girisler = document.getElementById('girisler');
    const cikislar = document.getElementById('cikislar');
    const bekleyenler = document.getElementById('bekleyenler');
    [girisler, cikislar].forEach((t) => Otel.doldur(t, Otel.yukleniyor(6)));
    Otel.doldur(bekleyenler, Otel.yukleniyor(6));
    try {
      const [hareketler, bekleyen, odalar] = await Promise.all([
        Otel.api('/api/resepsiyon/bugun'),
        Otel.api('/api/resepsiyon/rezervasyonlar', { sorgu: { durum: 'beklemede' } }),
        Otel.api('/api/resepsiyon/odalar'),
      ]);
      const g = hareketler.filter((h) => h.hareket === 'giris');
      const c = hareketler.filter((h) => h.hareket === 'cikis');
      Otel.doldur(girisler, g.length ? g.map(girisSatiri) : Otel.bosSatir(6, 'Bugün giriş yapacak misafir yok.'));
      Otel.doldur(cikislar, c.length ? c.map(cikisSatiri) : Otel.bosSatir(6, 'Bugün çıkış yapacak misafir yok.'));
      Otel.doldur(bekleyenler, bekleyen.length ? bekleyen.map(bekleyenSatiri) : Otel.bosSatir(6, 'Onay bekleyen rezervasyon yok.'));
      ozetiCiz(g, c, bekleyen, odalar);
    } catch (hata) {
      [girisler, cikislar, bekleyenler].forEach((t) => Otel.doldur(t));
      Otel.hataGoster(hata);
    }
  }

  Otel.sayfaHazir(() => {
    document.getElementById('bugunTarihi').textContent =
      new Date().toLocaleDateString('tr-TR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
    document.getElementById('yenile').addEventListener('click', yukle);
    yukle();
  });
})();
