/*
 * Yönetici tanımları: 5 kaynak için genel CRUD ekranı.
 *   GET/POST          /api/yonetici/<kaynak>
 *   GET/PUT/DELETE    /api/yonetici/<kaynak>/<id>
 * Her kaynağın alanları KAYNAKLAR tablosunda tanımlıdır; tablo, form ve istek gövdesi
 * bu tanımdan oluşturulur. Doğrulama ve iş kuralları sunucudadır; hata mesajları
 * (ör. "Bu oda tipine bağlı odalar olduğu için silinemez") olduğu gibi gösterilir.
 */
(function () {
  'use strict';
  const { el } = Otel;

  // tur: metin | sayi | para | tarih | secim | onay ; liste: tabloda gösterilsin mi
  const KAYNAKLAR = {
    'oda-tipleri': {
      ad: 'Oda tipleri', tekil: 'Oda tipi',
      aciklama: 'Oda kategorileri. Odası olan oda tipi silinemez; silinen tipin sezon fiyatları da silinir.',
      alanlar: [
        { ad: 'tip_adi', etiket: 'Tip adı', tur: 'metin', zorunlu: true, enFazla: 50 },
        { ad: 'kapasite', etiket: 'Kapasite (kişi)', tur: 'sayi', zorunlu: true, min: 1, max: 20 },
        { ad: 'temel_fiyat', etiket: 'Temel gecelik fiyat', tur: 'para', zorunlu: true },
        { ad: 'aciklama', etiket: 'Açıklama', tur: 'metin', enFazla: 500 },
      ],
    },
    odalar: {
      ad: 'Odalar', tekil: 'Oda',
      aciklama: "Durum yalnızca 'Boş' ↔ 'Bakımda' değiştirilebilir; 'Dolu' ve 'Temizlikte' check-in/out ve temizlik ile değişir.",
      alanlar: [
        { ad: 'oda_no', etiket: 'Oda no', tur: 'metin', zorunlu: true, enFazla: 10 },
        { ad: 'kat', etiket: 'Kat', tur: 'sayi', zorunlu: true, min: -5, max: 200 },
        { ad: 'oda_tipi_id', etiket: 'Oda tipi', tur: 'secim', zorunlu: true, kaynak: 'oda-tipleri', gosterim: 'tip_adi' },
        { ad: 'durum', etiket: 'Durum', tur: 'secim', secenekler: ['bos', 'bakimda'], rozet: true },
      ],
    },
    'sezon-fiyatlari': {
      ad: 'Sezon fiyatları', tekil: 'Sezon fiyatı',
      aciklama: 'Aynı oda tipinin dönemleri çakışamaz (veritabanı tetikleyicisi). Sezon dışı geceler için temel fiyat kullanılır.',
      alanlar: [
        { ad: 'oda_tipi_id', etiket: 'Oda tipi', tur: 'secim', zorunlu: true, kaynak: 'oda-tipleri', gosterim: 'tip_adi' },
        { ad: 'baslangic_tarihi', etiket: 'Başlangıç', tur: 'tarih', zorunlu: true },
        { ad: 'bitis_tarihi', etiket: 'Bitiş (dahil)', tur: 'tarih', zorunlu: true },
        { ad: 'gecelik_fiyat', etiket: 'Gecelik fiyat', tur: 'para', zorunlu: true },
      ],
    },
    'ek-hizmetler': {
      ad: 'Ek hizmetler', tekil: 'Ek hizmet',
      aciklama: 'Konaklama hesabına yazılabilen hizmetler. Kullanılmış hizmet silinemez.',
      alanlar: [
        { ad: 'hizmet_adi', etiket: 'Hizmet adı', tur: 'metin', zorunlu: true, enFazla: 100 },
        { ad: 'birim_fiyat', etiket: 'Birim fiyat', tur: 'para', zorunlu: true },
      ],
    },
    personel: {
      ad: 'Personel', tekil: 'Personel',
      aciklama: 'İşlem kaydı olan personel silinemez; bunun yerine pasif yapın (pasif personel giriş yapamaz).',
      alanlar: [
        { ad: 'ad', etiket: 'Ad', tur: 'metin', zorunlu: true, enFazla: 50 },
        { ad: 'soyad', etiket: 'Soyad', tur: 'metin', zorunlu: true, enFazla: 50 },
        { ad: 'gorev', etiket: 'Görev', tur: 'secim', zorunlu: true, secenekler: ['resepsiyon', 'kat_gorevlisi', 'yonetici'] },
        { ad: 'ise_giris_tarihi', etiket: 'İşe giriş', tur: 'tarih' },
        { ad: 'aktif', etiket: 'Aktif', tur: 'onay' },
      ],
    },
  };

  let seciliKaynak = 'oda-tipleri';
  let kayitlar = [];
  let aranan = '';                 // tablo içi arama (yalnızca tarayıcıda süzer)
  let duzenlenen = null;           // düzenlenen kayıt (yeni kayıtta null)
  const iliskiler = {};            // kaynak -> {id: gösterim} (ör. oda tipi adları)
  let pencere;

  // ------------------------------------------------------------------ görüntüleme
  function hucreDegeri(alan, kayit) {
    const deger = kayit[alan.ad];
    if (deger === null || deger === undefined || deger === '') return '-';
    if (alan.tur === 'para') return Otel.para(deger);
    if (alan.tur === 'tarih') return Otel.tarih(deger);
    if (alan.tur === 'onay') {
      return el('span', { class: `badge ${deger ? 'text-bg-success' : 'text-bg-secondary'}` }, deger ? 'Aktif' : 'Pasif');
    }
    if (alan.kaynak) return (iliskiler[alan.kaynak] || {})[deger] || `#${deger}`;
    if (alan.rozet) return Otel.rozet(deger);
    if (alan.secenekler) return Otel.durumAdi(deger);
    return deger;
  }

  function tabloyuCiz() {
    const k = KAYNAKLAR[seciliKaynak];
    Otel.doldur(document.getElementById('tabloBasligi'),
      el('th', {}, '#'), k.alanlar.map((a) => el('th', {}, a.etiket)), el('th', {}));
    const govde = document.getElementById('tabloGovdesi');
    const sutun = k.alanlar.length + 2;
    const metin = aranan.toLocaleLowerCase('tr-TR');
    // Arama, hücrelerde görünen metinle (ör. oda tipi adı, "Boş") eşleşir
    const gorunen = (kayit) => k.alanlar.map((a) => {
      const h = hucreDegeri(a, kayit);
      return h instanceof Node ? h.textContent : String(h);
    }).join(' ').toLocaleLowerCase('tr-TR');
    const liste = metin ? kayitlar.filter((kayit) => gorunen(kayit).includes(metin)) : kayitlar;
    document.getElementById('kayitSayaci').textContent = metin ? `${liste.length} / ${kayitlar.length}` : kayitlar.length;
    if (!liste.length) { Otel.doldur(govde, Otel.bosSatir(sutun, kayitlar.length ? 'Aramaya uyan kayıt yok.' : 'Kayıt yok.')); return; }
    Otel.doldur(govde, liste.map((kayit) => el('tr', {},
      el('td', { class: 'text-muted' }, kayit.id),
      k.alanlar.map((a) => el('td', {}, hucreDegeri(a, kayit))),
      el('td', { class: 'text-end text-nowrap' },
        el('button', { class: 'btn btn-sm btn-outline-primary me-1', onclick: () => pencereyiAc(kayit) }, 'Düzenle'),
        el('button', { class: 'btn btn-sm btn-outline-danger', onclick: () => sil(kayit) }, 'Sil')))));
  }

  async function iliskileriYukle() {
    const gerekli = new Set(Object.values(KAYNAKLAR).flatMap((k) => k.alanlar.filter((a) => a.kaynak)
      .map((a) => `${a.kaynak}|${a.gosterim}`)));
    for (const anahtar of gerekli) {
      const [kaynak, gosterim] = anahtar.split('|');
      const liste = await Otel.api(`/api/yonetici/${kaynak}`);
      iliskiler[kaynak] = Object.fromEntries(liste.map((x) => [x.id, x[gosterim]]));
    }
  }

  async function yukle() {
    const k = KAYNAKLAR[seciliKaynak];
    document.getElementById('kaynakBasligi').textContent = k.ad;
    document.getElementById('kaynakAciklamasi').textContent = k.aciklama;
    document.getElementById('kayitSayaci').textContent = '–';
    Otel.doldur(document.getElementById('tabloGovdesi'), Otel.yukleniyor(k.alanlar.length + 2));
    try {
      await iliskileriYukle();
      kayitlar = await Otel.api(`/api/yonetici/${seciliKaynak}`);
      tabloyuCiz();
    } catch (hata) {
      Otel.doldur(document.getElementById('tabloGovdesi'));
      Otel.hataGoster(hata);
    }
  }

  function sekmeleriCiz() {
    Otel.doldur(document.getElementById('sekmeler'), Object.entries(KAYNAKLAR).map(([ad, k]) =>
      el('li', { class: 'nav-item', role: 'presentation' },
        el('button', {
          class: 'nav-link' + (ad === seciliKaynak ? ' active' : ''), type: 'button', role: 'tab',
          'aria-selected': ad === seciliKaynak ? 'true' : 'false',
          onclick: () => {
            seciliKaynak = ad;
            aranan = '';
            document.getElementById('tanimArama').value = '';
            history.replaceState(null, '', '#' + ad);
            sekmeleriCiz();
            yukle();
          },
        }, k.ad))));
  }

  // ------------------------------------------------------------------ form
  function girdi(alan, deger) {
    const ortak = { id: 'alan_' + alan.ad, name: alan.ad, required: alan.zorunlu || false };
    if (alan.tur === 'secim') {
      const secenekler = alan.kaynak
        ? Object.entries(iliskiler[alan.kaynak] || {}).map(([id, ad]) => [id, ad])
        : alan.secenekler.map((s) => [s, Otel.durumAdi(s)]);
      // Oda 'dolu' / 'temizlikte' ise mevcut durum seçilebilir değil, yalnızca gösterilir
      if (alan.ad === 'durum' && deger && !alan.secenekler.includes(deger)) {
        return el('select', { ...ortak, class: 'form-select', disabled: true },
          el('option', { value: deger }, Otel.durumAdi(deger) + ' (otomatik)'));
      }
      const secim = el('select', { ...ortak, class: 'form-select' },
        alan.zorunlu ? null : el('option', { value: '' }, '—'),
        secenekler.map(([v, ad]) => el('option', { value: v }, ad)));
      if (deger !== undefined && deger !== null) secim.value = String(deger);
      return secim;
    }
    if (alan.tur === 'onay') {
      return el('div', { class: 'form-check' },
        el('input', { ...ortak, type: 'checkbox', class: 'form-check-input', checked: deger !== false }),
        el('label', { class: 'form-check-label', for: ortak.id }, alan.etiket));
    }
    const tip = { sayi: 'number', para: 'number', tarih: 'date' }[alan.tur] || 'text';
    const kutu = el('input', { ...ortak, type: tip, class: 'form-control',
      min: alan.min ?? (alan.tur === 'para' ? 0 : undefined), max: alan.max,
      step: alan.tur === 'para' ? '0.01' : undefined, maxlength: alan.enFazla });
    if (deger !== undefined && deger !== null) kutu.value = alan.tur === 'tarih' ? String(deger).slice(0, 10) : deger;
    return kutu;
  }

  function pencereyiAc(kayit) {
    duzenlenen = kayit || null;
    const k = KAYNAKLAR[seciliKaynak];
    document.getElementById('pencereBasligi').textContent = (kayit ? `${k.tekil} düzenle (#${kayit.id})` : `Yeni ${k.tekil.toLowerCase()}`);
    Otel.doldur(document.getElementById('pencereHatasi'));
    Otel.doldur(document.getElementById('formAlanlari'), k.alanlar.map((a) => el('div', { class: 'mb-3' },
      a.tur === 'onay' ? null : el('label', { class: 'form-label', for: 'alan_' + a.ad }, a.etiket + (a.zorunlu ? ' *' : '')),
      girdi(a, kayit ? kayit[a.ad] : undefined))));
    pencere.show();
  }

  function govdeOlustur(form) {
    const govde = {};
    KAYNAKLAR[seciliKaynak].alanlar.forEach((a) => {
      const g = form.elements[a.ad];
      if (!g || g.disabled) return;                          // otomatik durumlar gönderilmez
      if (a.tur === 'onay') { govde[a.ad] = g.checked; return; }
      if (g.value === '') { if (a.zorunlu) govde[a.ad] = ''; return; }
      govde[a.ad] = a.tur === 'sayi' || a.kaynak ? Number(g.value) : g.value;
    });
    return govde;
  }

  async function kaydet(olay) {
    olay.preventDefault();
    const form = olay.target;
    const dugme = form.querySelector('button[type=submit]');
    dugme.disabled = true;
    try {
      const adres = `/api/yonetici/${seciliKaynak}` + (duzenlenen ? `/${duzenlenen.id}` : '');
      await Otel.api(adres, { yontem: duzenlenen ? 'PUT' : 'POST', govde: govdeOlustur(form) });
      pencere.hide();
      Otel.mesaj('success', `${KAYNAKLAR[seciliKaynak].tekil} ${duzenlenen ? 'güncellendi' : 'eklendi'}.`);
      yukle();
    } catch (hata) {
      // Hata pencere içinde gösterilir; kullanıcı girdisini düzeltip tekrar deneyebilir
      Otel.doldur(document.getElementById('pencereHatasi'),
        el('div', { class: 'alert alert-danger py-2' }, hata instanceof Otel.ApiHatasi ? hata.message : 'Beklenmeyen bir hata oluştu'));
    } finally {
      dugme.disabled = false;
    }
  }

  async function sil(kayit) {
    const k = KAYNAKLAR[seciliKaynak];
    if (!window.confirm(`${k.tekil} #${kayit.id} silinsin mi?`)) return;
    try {
      await Otel.api(`/api/yonetici/${seciliKaynak}/${kayit.id}`, { yontem: 'DELETE' });
      Otel.mesaj('success', `${k.tekil} #${kayit.id} silindi.`);
      yukle();
    } catch (hata) {
      Otel.hataGoster(hata);   // ör. 409: "Bu oda tipine bağlı odalar olduğu için silinemez"
    }
  }

  Otel.sayfaHazir(() => {
    pencere = new bootstrap.Modal(document.getElementById('kayitPenceresi'));
    const hash = window.location.hash.slice(1);
    if (KAYNAKLAR[hash]) seciliKaynak = hash;
    document.getElementById('yeniDugmesi').addEventListener('click', () => pencereyiAc(null));
    document.getElementById('tanimArama').addEventListener('input', (olay) => { aranan = olay.target.value.trim(); tabloyuCiz(); });
    document.getElementById('kayitFormu').addEventListener('submit', kaydet);
    sekmeleriCiz();
    yukle();
  });
})();
