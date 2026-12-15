/*
 * Yönetici raporları (yönetim panosunun ana sayfası):
 *   GET /api/yonetici/raporlar/aylik?yil=&ay=   (sp_aylik_rapor)          -> aylık istatistik kartları
 *   GET /api/yonetici/raporlar/yillik?yil=      (12 ay için sp_aylik_rapor) -> grafik, yıllık özet, döküm tablosu
 *   GET /api/resepsiyon/odalar                  (vw_oda_durumu)           -> anlık oda durumu grafiği
 */
(function () {
  'use strict';
  const { el } = Otel;
  const AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  let yillikGrafik = null;
  let odaGrafigi = null;
  let sonYillik = null;            // CSV için son yüklenen yıl verisi

  const yuzde = (deger) => `%${Number(deger || 0).toLocaleString('tr-TR', { maximumFractionDigits: 1 })}`;

  // ------------------------------------------------------------------ aylık kartlar
  async function aylikYukle(yil, ay) {
    document.getElementById('aylikBaslik').textContent = `${AYLAR[ay - 1]} ${yil} raporu`;
    const alan = document.getElementById('ozetKartlari');
    Otel.doldur(alan, el('p', { class: 'text-muted' }, 'Yükleniyor…'));
    try {
      const r = await Otel.api('/api/yonetici/raporlar/aylik', { sorgu: { yil: yil, ay: ay } });
      Otel.doldur(alan,
        Otel.istatistikKarti('Doluluk oranı', yuzde(r.doluluk_orani), `${r.dolu_oda_gece} / ${r.toplam_oda_gece} oda-gece`, 'altin'),
        Otel.istatistikKarti('Gelir', Otel.para(r.gelir), 'o ay alınan ödemeler', 'yesil'),
        Otel.istatistikKarti('Rezervasyon', r.rezervasyon_sayisi, 'o aya gecesi düşen', 'lacivert'),
        Otel.istatistikKarti('Oda sayısı', r.oda_sayisi, 'hizmetteki odalar', 'turuncu'));
    } catch (hata) {
      Otel.doldur(alan);
      Otel.hataGoster(hata);
    }
  }

  // ------------------------------------------------------------------ yıllık grafik, özet ve tablo
  function grafigiCiz(aylar) {
    if (!window.Chart) return;
    if (yillikGrafik) yillikGrafik.destroy();
    yillikGrafik = new window.Chart(document.getElementById('yillikGrafik'), {
      data: {
        labels: AYLAR,
        datasets: [
          { type: 'bar', label: 'Gelir (₺)', data: aylar.map((a) => a.gelir), yAxisID: 'gelir',
            backgroundColor: 'rgba(26, 43, 69, 0.85)', borderRadius: 6, maxBarThickness: 36 },
          { type: 'line', label: 'Doluluk (%)', data: aylar.map((a) => a.doluluk_orani), yAxisID: 'doluluk',
            borderColor: '#c8a45a', backgroundColor: '#c8a45a', borderWidth: 3, pointRadius: 4, tension: 0.3 },
        ],
      },
      options: {
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        scales: {
          gelir: { type: 'linear', position: 'left', beginAtZero: true, ticks: { callback: (d) => Otel.para(d) } },
          doluluk: { type: 'linear', position: 'right', min: 0, max: 100,
            grid: { drawOnChartArea: false }, ticks: { callback: (d) => '%' + d } },
          x: { grid: { display: false } },
        },
        plugins: {
          legend: { position: 'bottom' },
          tooltip: { callbacks: { label: (b) => b.dataset.yAxisID === 'gelir'
            ? `Gelir: ${Otel.para(b.parsed.y)}` : `Doluluk: ${yuzde(b.parsed.y)}` } },
        },
      },
    });
  }

  function yillikOzetiCiz(yil, aylar) {
    document.getElementById('yillikBaslik').textContent = `${yil} yılı özeti`;
    const gelir = aylar.reduce((t, a) => t + Number(a.gelir || 0), 0);
    const dolu = aylar.reduce((t, a) => t + Number(a.dolu_oda_gece || 0), 0);
    const toplam = aylar.reduce((t, a) => t + Number(a.toplam_oda_gece || 0), 0);
    const enYogun = aylar.reduce((en, a) => (a.doluluk_orani > en.doluluk_orani ? a : en), aylar[0]);
    const enKazancli = aylar.reduce((en, a) => (a.gelir > en.gelir ? a : en), aylar[0]);
    Otel.doldur(document.getElementById('yillikOzet'),
      Otel.istatistikKarti('Yıllık gelir', Otel.para(gelir), '12 ayın ödemeleri', 'yesil'),
      // Ağırlıklı ortalama: ayların gün sayısı farklı olduğu için oda-gece toplamları oranlanır
      Otel.istatistikKarti('Yıllık doluluk', yuzde(toplam ? (dolu / toplam) * 100 : 0), `${dolu} / ${toplam} oda-gece`, 'altin'),
      Otel.istatistikKarti('En yoğun ay', AYLAR[enYogun.ay - 1], `doluluk ${yuzde(enYogun.doluluk_orani)}`, 'lacivert'),
      Otel.istatistikKarti('En yüksek gelir', AYLAR[enKazancli.ay - 1], Otel.para(enKazancli.gelir), 'turuncu'));
  }

  function dolulukCubugu(oran) {
    const cubuk = el('div', { class: 'progress-bar', role: 'progressbar', 'aria-valuenow': oran, 'aria-valuemin': 0,
      'aria-valuemax': 100, 'aria-label': `Doluluk ${yuzde(oran)}` });
    // CSP style="" özniteliğine izin vermez; genişlik CSSOM (element.style) ile verilir
    cubuk.style.width = `${Math.min(Number(oran) || 0, 100)}%`;
    return el('div', { class: 'doluluk-cubugu' },
      el('div', { class: 'progress' }, cubuk), el('span', { class: 'small fw-semibold' }, yuzde(oran)));
  }

  function tabloyuCiz(aylar, seciliAy) {
    Otel.doldur(document.getElementById('aylikTablo'), aylar.map((a) =>
      el('tr', { class: a.ay === seciliAy ? 'table-warning' : null },
        el('td', { class: 'fw-semibold' }, AYLAR[a.ay - 1]),
        el('td', {}, dolulukCubugu(a.doluluk_orani)),
        el('td', { class: 'text-end' }, `${a.dolu_oda_gece} / ${a.toplam_oda_gece}`),
        el('td', { class: 'text-end' }, a.rezervasyon_sayisi),
        el('td', { class: 'text-end' }, Otel.para(a.gelir)))));
  }

  async function yillikYukle(yil, seciliAy) {
    document.getElementById('grafikBaslik').textContent = `${yil} yılı aylık doluluk ve gelir`;
    Otel.doldur(document.getElementById('aylikTablo'), Otel.yukleniyor(5));
    document.getElementById('csvDugmesi').disabled = true;
    try {
      const aylar = await Otel.api('/api/yonetici/raporlar/yillik', { sorgu: { yil: yil } });
      sonYillik = { yil: yil, aylar: aylar };
      grafigiCiz(aylar);
      yillikOzetiCiz(yil, aylar);
      tabloyuCiz(aylar, seciliAy);
      document.getElementById('csvDugmesi').disabled = false;
    } catch (hata) {
      Otel.doldur(document.getElementById('aylikTablo'));
      Otel.hataGoster(hata);
    }
  }

  async function odaDurumuYukle() {
    try {
      const odalar = await Otel.api('/api/resepsiyon/odalar');
      odaGrafigi = Otel.odaDurumGrafigi(document.getElementById('odaGrafigi'), document.getElementById('odaLejanti'),
        odalar, odaGrafigi);
    } catch (hata) {
      Otel.hataGoster(hata);
    }
  }

  // ------------------------------------------------------------------ CSV
  /** Excel'in Türkçe ayarlarıyla açılabilsin diye ';' ayırıcı ve UTF-8 BOM kullanılır. */
  function csvIndir() {
    if (!sonYillik) return;
    const alan = (d) => `"${String(d).replace(/"/g, '""')}"`;
    const satirlar = [['Ay', 'Doluluk (%)', 'Dolu oda-gece', 'Toplam oda-gece', 'Rezervasyon', 'Gelir (TL)']]
      .concat(sonYillik.aylar.map((a) => [AYLAR[a.ay - 1], a.doluluk_orani, a.dolu_oda_gece, a.toplam_oda_gece,
        a.rezervasyon_sayisi, a.gelir]));
    const metin = '﻿' + satirlar.map((s) => s.map(alan).join(';')).join('\r\n');
    const adres = URL.createObjectURL(new Blob([metin], { type: 'text/csv;charset=utf-8' }));
    const baglanti = el('a', { href: adres, download: `otel_rapor_${sonYillik.yil}.csv` });
    document.body.append(baglanti);
    baglanti.click();
    baglanti.remove();
    URL.revokeObjectURL(adres);
  }

  Otel.sayfaHazir(() => {
    const form = document.getElementById('donemFormu');
    const bugun = new Date();
    AYLAR.forEach((ad, i) => form.ay.append(el('option', { value: i + 1 }, ad)));
    form.yil.value = bugun.getFullYear();
    form.ay.value = bugun.getMonth() + 1;

    const goster = () => {
      const yil = Number(form.yil.value);
      const ay = Number(form.ay.value);
      aylikYukle(yil, ay);
      yillikYukle(yil, ay);
    };
    form.addEventListener('submit', (olay) => { olay.preventDefault(); goster(); });
    document.getElementById('csvDugmesi').addEventListener('click', csvIndir);
    goster();
    odaDurumuYukle();
  });
})();
