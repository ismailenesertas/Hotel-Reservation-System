/*
 * Yönetici raporları:
 *   GET /api/yonetici/raporlar/aylik?yil=&ay=   (sp_aylik_rapor)
 *   GET /api/yonetici/raporlar/yillik?yil=      (12 ay için sp_aylik_rapor) -> Chart.js grafiği
 */
(function () {
  'use strict';
  const { el } = Otel;
  const AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  let grafik = null;

  function ozetKarti(baslik, deger, alt) {
    return el('div', { class: 'col-sm-6 col-xl' },
      el('div', { class: 'card kart-golge h-100' },
        el('div', { class: 'card-body' },
          el('div', { class: 'text-muted small' }, baslik),
          el('div', { class: 'ozet-sayi' }, deger),
          alt ? el('div', { class: 'text-muted small' }, alt) : null)));
  }

  async function aylikYukle(yil, ay) {
    document.getElementById('aylikBaslik').textContent = `${AYLAR[ay - 1]} ${yil} raporu`;
    const alan = document.getElementById('ozetKartlari');
    Otel.doldur(alan, el('p', { class: 'text-muted' }, 'Yükleniyor…'));
    try {
      const r = await Otel.api('/api/yonetici/raporlar/aylik', { sorgu: { yil: yil, ay: ay } });
      Otel.doldur(alan,
        ozetKarti('Doluluk oranı', `%${r.doluluk_orani.toLocaleString('tr-TR')}`,
          `${r.dolu_oda_gece} / ${r.toplam_oda_gece} oda-gece`),
        ozetKarti('Gelir', Otel.para(r.gelir), 'o ay alınan ödemeler'),
        ozetKarti('Rezervasyon', r.rezervasyon_sayisi, 'o aya gecesi düşen'),
        ozetKarti('Oda sayısı', r.oda_sayisi));
    } catch (hata) {
      Otel.doldur(alan);
      Otel.hataGoster(hata);
    }
  }

  async function yillikYukle(yil) {
    document.getElementById('grafikBaslik').textContent = `${yil} yılı aylık doluluk ve gelir`;
    try {
      const aylar = await Otel.api('/api/yonetici/raporlar/yillik', { sorgu: { yil: yil } });
      const veri = {
        labels: AYLAR,
        datasets: [
          { type: 'bar', label: 'Gelir (₺)', data: aylar.map((a) => a.gelir), yAxisID: 'gelir',
            backgroundColor: 'rgba(13, 110, 253, 0.55)' },
          { type: 'line', label: 'Doluluk (%)', data: aylar.map((a) => a.doluluk_orani), yAxisID: 'doluluk',
            borderColor: 'rgb(220, 53, 69)', backgroundColor: 'rgb(220, 53, 69)', tension: 0.3 },
        ],
      };
      if (grafik) grafik.destroy();
      grafik = new Chart(document.getElementById('yillikGrafik'), {
        data: veri,
        options: {
          responsive: true,
          interaction: { mode: 'index', intersect: false },
          scales: {
            gelir: { type: 'linear', position: 'left', beginAtZero: true,
              ticks: { callback: (d) => Otel.para(d) } },
            doluluk: { type: 'linear', position: 'right', min: 0, max: 100,
              grid: { drawOnChartArea: false }, ticks: { callback: (d) => '%' + d } },
          },
          plugins: {
            tooltip: { callbacks: { label: (b) => b.dataset.yAxisID === 'gelir'
              ? `Gelir: ${Otel.para(b.parsed.y)}` : `Doluluk: %${b.parsed.y}` } },
          },
        },
      });
    } catch (hata) {
      Otel.hataGoster(hata);
    }
  }

  Otel.sayfaHazir(() => {
    const form = document.getElementById('donemFormu');
    const bugun = new Date();
    AYLAR.forEach((ad, i) => form.ay.append(el('option', { value: i + 1 }, ad)));
    form.yil.value = bugun.getFullYear();
    form.ay.value = bugun.getMonth() + 1;

    const goster = () => {
      const yil = Number(form.yil.value);
      aylikYukle(yil, Number(form.ay.value));
      yillikYukle(yil);
    };
    form.addEventListener('submit', (olay) => { olay.preventDefault(); goster(); });
    goster();
  });
})();
