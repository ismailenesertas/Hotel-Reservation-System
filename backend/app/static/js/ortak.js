/*
 * Bütün sayfaların ortak yardımcıları: güvenli DOM oluşturma, biçimlendirme,
 * mesajlar, menü ve sayfa koruması.
 *
 * GÜVENLİK: Sunucudan gelen veriler HİÇBİR ZAMAN innerHTML ile yazılmaz. Otel.el()
 * metinleri textContent ile ekler; misafir adında "<script>" olsa bile çalıştırılmaz,
 * düz metin olarak görünür.
 */
(function () {
  'use strict';

  const Otel = (window.Otel = window.Otel || {});

  /**
   * Güvenli eleman oluşturucu.
   * Otel.el('td', { class: 'text-end' }, 'metin', baskaEleman)
   * Özellikler: class, on<olay> (ör. onclick: fonksiyon), dataset, diğerleri setAttribute.
   */
  Otel.el = function (etiket, ozellikler, ...cocuklar) {
    const eleman = document.createElement(etiket);
    Object.entries(ozellikler || {}).forEach(([ad, deger]) => {
      if (deger === undefined || deger === null || deger === false) return;
      if (ad === 'class') eleman.className = deger;
      else if (ad === 'dataset') Object.assign(eleman.dataset, deger);
      else if (ad.startsWith('on') && typeof deger === 'function') eleman.addEventListener(ad.slice(2), deger);
      else eleman.setAttribute(ad, deger === true ? '' : deger);
    });
    cocuklar.flat().forEach((c) => {
      if (c === undefined || c === null || c === false) return;
      eleman.append(c instanceof Node ? c : document.createTextNode(String(c)));
    });
    return eleman;
  };

  /** Bir elemanın içini temizleyip yeni çocuklar ekler. */
  Otel.doldur = function (hedef, ...cocuklar) {
    hedef.replaceChildren(...cocuklar.flat().filter((c) => c !== null && c !== undefined));
  };

  // ------------------------------------------------------------------ biçimlendirme
  const paraBicimi = new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' });
  Otel.para = (deger) => (deger === null || deger === undefined ? '-' : paraBicimi.format(deger));

  Otel.tarih = function (deger) {
    if (!deger) return '-';
    const [y, a, g] = String(deger).slice(0, 10).split('-');
    return `${g}.${a}.${y}`;
  };

  Otel.tarihSaat = function (deger) {
    if (!deger) return '-';
    return Otel.tarih(deger) + ' ' + String(deger).slice(11, 16);
  };

  /** Yerel saate göre 'YYYY-AA-GG' (bugün + gün). */
  Otel.gun = function (fark) {
    const d = new Date();
    d.setDate(d.getDate() + (fark || 0));
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  };

  const DURUM_RENKLERI = {
    beklemede: 'warning', onayli: 'primary', iptal: 'secondary', tamamlandi: 'success',
    bos: 'success', dolu: 'danger', temizlikte: 'warning', bakimda: 'dark',
    devam_ediyor: 'info', giris: 'primary', cikis: 'danger',
  };
  const DURUM_ADLARI = {
    beklemede: 'Beklemede', onayli: 'Onaylı', iptal: 'İptal', tamamlandi: 'Tamamlandı',
    bos: 'Boş', dolu: 'Dolu', temizlikte: 'Temizlikte', bakimda: 'Bakımda',
    devam_ediyor: 'Devam ediyor', giris: 'Giriş', cikis: 'Çıkış',
    misafir: 'Misafir', resepsiyon: 'Resepsiyon', yonetici: 'Yönetici', kat_gorevlisi: 'Kat görevlisi',
  };
  Otel.durumAdi = (durum) => DURUM_ADLARI[durum] || durum;
  Otel.rozet = (durum) =>
    Otel.el('span', { class: 'badge text-bg-' + (DURUM_RENKLERI[durum] || 'light') }, Otel.durumAdi(durum));

  // ------------------------------------------------------------------ oda görselleri
  // Fotoğraflar static/img/odalar/ altındadır (kaynaklar: static/img/KAYNAKLAR.txt).
  // Veritabanına yeni bir oda tipi eklenirse varsayılan fotoğraf gösterilir.
  const ODA_FOTOGRAFLARI = ['standart', 'deluxe', 'suit'];
  Otel.odaGorseli = function (tipAdi) {
    const ad = String(tipAdi || '').toLowerCase();
    return `/static/img/odalar/${ODA_FOTOGRAFLARI.includes(ad) ? ad : 'varsayilan'}.jpg`;
  };
  Otel.odaFotografi = (tipAdi, sinif) =>
    Otel.el('img', { src: Otel.odaGorseli(tipAdi), alt: `${tipAdi || 'Oda'} fotoğrafı`, class: sinif, loading: 'lazy' });

  /**
   * Panel istatistik kartı (sütun içinde).
   * renk: 'lacivert' | 'altin' | 'yesil' | 'kirmizi' | 'turuncu' (otel.css: .istatistik-<renk>)
   */
  Otel.istatistikKarti = (etiket, deger, alt, renk) =>
    Otel.el('div', { class: 'col-6 col-xl-3' },
      Otel.el('div', { class: `card istatistik istatistik-${renk || 'lacivert'}` },
        Otel.el('div', { class: 'istatistik-etiket' }, etiket),
        Otel.el('div', { class: 'istatistik-deger' }, deger),
        alt ? Otel.el('div', { class: 'istatistik-alt' }, alt) : null));

  // ------------------------------------------------------------------ oda durumu grafiği
  Otel.ODA_DURUMLARI = ['bos', 'dolu', 'temizlikte', 'bakimda'];
  const ODA_DURUM_RENKLERI = { bos: '#2f855a', dolu: '#c53030', temizlikte: '#d69e2e', bakimda: '#4a5568' };

  /** vw_oda_durumu satırlarından durum -> oda sayısı. */
  Otel.odaDurumSayilari = function (odalar) {
    const s = {};
    Otel.ODA_DURUMLARI.forEach((d) => { s[d] = odalar.filter((o) => o.durum === d).length; });
    return s;
  };

  /**
   * Oda durumlarını halka grafikle (Chart.js) ve renkli lejantla çizer.
   * Önceki grafik nesnesi verilirse yok edilir; yeni grafik döner (Chart.js yüklenmediyse null).
   */
  Otel.odaDurumGrafigi = function (tuval, lejant, odalar, oncekiGrafik) {
    const sayilar = Otel.odaDurumSayilari(odalar);
    Otel.doldur(lejant, Otel.ODA_DURUMLARI.map((d) =>
      Otel.el('li', {}, Otel.el('span', { class: `lejant-renk durum-renk-${d}` }), `${Otel.durumAdi(d)}: `,
        Otel.el('strong', {}, sayilar[d]))));
    if (oncekiGrafik) oncekiGrafik.destroy();
    if (!window.Chart) return null;   // grafik kütüphanesi yüklenemezse sayılar yine görünür
    return new window.Chart(tuval, {
      type: 'doughnut',
      data: {
        labels: Otel.ODA_DURUMLARI.map(Otel.durumAdi),
        datasets: [{ data: Otel.ODA_DURUMLARI.map((d) => sayilar[d]),
          backgroundColor: Otel.ODA_DURUMLARI.map((d) => ODA_DURUM_RENKLERI[d]), borderWidth: 2, borderColor: '#fff' }],
      },
      options: { maintainAspectRatio: false, cutout: '68%', plugins: { legend: { display: false } } },
    });
  };

  /** Tablolarda misafir adı: baş harf yuvarlağı + ad (+ isteğe bağlı alt satır, ör. telefon). */
  Otel.misafirHucre = function (ad, alt) {
    const harfler = String(ad || '?').trim().split(/\s+/).slice(0, 2)
      .map((p) => p.charAt(0).toLocaleUpperCase('tr-TR')).join('');
    return Otel.el('div', { class: 'misafir-hucre' },
      Otel.el('span', { class: 'bas-harf', 'aria-hidden': 'true' }, harfler),
      Otel.el('div', {},
        Otel.el('div', { class: 'fw-semibold' }, ad),
        alt ? Otel.el('div', { class: 'small text-muted' }, alt) : null));
  };

  /** Oda hücresi: "Oda 101" + tip. */
  Otel.odaHucre = (odaNo, tip) =>
    Otel.el('div', {},
      Otel.el('div', { class: 'fw-semibold' }, `Oda ${odaNo}`),
      Otel.el('div', { class: 'small text-muted text-capitalize' }, tip));

  /** Liste boşken gösterilen kutu. */
  Otel.bosDurum = (metin) => Otel.el('div', { class: 'col-12' }, Otel.el('div', { class: 'bos-durum' }, metin));

  // ------------------------------------------------------------------ mesajlar
  /** tur: 'success' | 'danger' | 'warning' | 'info' */
  Otel.mesaj = function (tur, metin) {
    const kutu = document.getElementById('mesajlar');
    const uyari = Otel.el('div', { class: `alert alert-${tur} alert-dismissible fade show`, role: 'alert' },
      metin,
      Otel.el('button', { type: 'button', class: 'btn-close', 'data-bs-dismiss': 'alert', 'aria-label': 'Kapat' }));
    kutu.prepend(uyari);
    // Ana sayfada mesaj kutusu büyük görselin altında kalır: sayfanın başına değil kutuya kaydır.
    kutu.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  /** API hatasını kullanıcıya gösterir (sunucunun Türkçe mesajı). */
  Otel.hataGoster = function (hata) {
    const metin = hata instanceof Otel.ApiHatasi ? hata.message : 'Beklenmeyen bir hata oluştu';
    Otel.mesaj('danger', metin);
    if (!(hata instanceof Otel.ApiHatasi)) console.error(hata);
  };

  Otel.yukleniyor = (sutun) =>
    Otel.el('tr', {}, Otel.el('td', { colspan: sutun, class: 'text-center text-muted py-4' }, 'Yükleniyor…'));
  Otel.bosSatir = (sutun, metin) =>
    Otel.el('tr', {}, Otel.el('td', { colspan: sutun, class: 'text-center text-muted py-4' }, metin));

  // ------------------------------------------------------------------ menü ve sayfa koruması
  function menuyuHazirla() {
    const rol = Otel.oturum.rol();
    document.querySelectorAll('[data-rol]').forEach((oge) => {
      oge.classList.toggle('d-none', !oge.dataset.rol.split(' ').includes(rol));
    });
    // Bulunulan sayfanın menü bağlantısını vurgula (hesap sayfası "Otelde Kalanlar"ın alt sayfasıdır)
    const ALT_SAYFALAR = { '/resepsiyon/hesap': '/resepsiyon/konaklamalar' };
    const yol = ALT_SAYFALAR[window.location.pathname] || window.location.pathname;
    document.querySelectorAll('.ust-menu .nav-link[href], .yan-menu .yan-baglanti[href]').forEach((baglanti) => {
      if (baglanti.getAttribute('href') === yol) {
        baglanti.classList.add('active');
        baglanti.setAttribute('aria-current', 'page');
      }
    });
    const oturum = Otel.oturum.al();
    if (oturum) {
      document.getElementById('oturumBilgisi').textContent =
        `${oturum.kullanici.kullanici_adi} (${Otel.durumAdi(oturum.kullanici.rol)})`;
    }
    const cikis = document.getElementById('cikisDugmesi');
    if (cikis) {
      cikis.addEventListener('click', () => {
        Otel.oturum.sil();
        window.location.assign('/');
      });
    }
  }

  /**
   * Sayfa bir rol gerektiriyorsa (body data-sayfa-rolu) ve kullanıcı o rolde değilse
   * yönlendirir. Gerçek yetki kontrolü API'dedir; bu yalnızca kullanıcı deneyimi içindir.
   */
  function sayfayiKoru() {
    const gereken = document.body.dataset.sayfaRolu;
    if (!gereken) return true;
    const rol = Otel.oturum.rol();
    if (rol === 'ziyaretci') {
      window.location.assign('/giris?donus=' + encodeURIComponent(window.location.pathname));
      return false;
    }
    if (!gereken.split(' ').includes(rol)) {
      Otel.mesaj('warning', 'Bu sayfa için yetkiniz yok.');
      document.querySelectorAll('[data-icerik]').forEach((e) => e.classList.add('d-none'));
      return false;
    }
    return true;
  }

  /** Sayfa betikleri başlangıç fonksiyonlarını buraya verir; koruma geçilirse çalışır. */
  Otel.sayfaHazir = function (baslat) {
    document.addEventListener('DOMContentLoaded', () => {
      menuyuHazirla();
      if (sayfayiKoru()) baslat();
    });
  };

  /** Giriş sonrası güvenli geri dönüş adresi (yalnızca bu siteye ait göreli yol). */
  Otel.guvenliDonus = function (varsayilan) {
    const donus = new URLSearchParams(window.location.search).get('donus');
    return donus && donus.startsWith('/') && !donus.startsWith('//') ? donus : varsayilan;
  };

  /** Yanıta göre başarı mesajına eklenecek e-posta notu (bildirim kapalıysa boş). */
  Otel.epostaNotu = (yanit) =>
    (yanit && yanit.eposta_bildirimi === 'gonderiliyor' ? ' Misafire e-posta gönderiliyor.' : '');

  /** Rolün ana sayfası. */
  Otel.rolAnaSayfasi = (rol) => ({ misafir: '/', resepsiyon: '/resepsiyon', yonetici: '/yonetici' }[rol] || '/');
})();
