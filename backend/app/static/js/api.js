/*
 * REST API istemcisi ve oturum yönetimi.
 *
 * Oturum (token + kullanıcı bilgisi) sessionStorage'da tutulur: sekme kapanınca silinir.
 * Her istek Authorization: Bearer <token> başlığıyla gönderilir. API'nin hata gövdesi
 * {"hata": {"kod", "mesaj"}} olduğu için hatalar Otel.ApiHatasi nesnesine çevrilir ve
 * sayfa mesajı doğrudan kullanıcıya gösterebilir.
 */
(function () {
  'use strict';

  const Otel = (window.Otel = window.Otel || {});
  const ANAHTAR = 'otel_oturum';

  Otel.oturum = {
    al() {
      try {
        return JSON.parse(sessionStorage.getItem(ANAHTAR));
      } catch (e) {
        return null;
      }
    },
    kaydet(token, kullanici) {
      sessionStorage.setItem(ANAHTAR, JSON.stringify({ token: token, kullanici: kullanici }));
    },
    sil() {
      sessionStorage.removeItem(ANAHTAR);
    },
    rol() {
      const o = this.al();
      return o ? o.kullanici.rol : 'ziyaretci';
    },
  };

  class ApiHatasi extends Error {
    constructor(durum, kod, mesaj) {
      super(mesaj);
      this.durum = durum;
      this.kod = kod;
    }
  }
  Otel.ApiHatasi = ApiHatasi;

  /**
   * API çağrısı.
   * @param {string} yol   - '/api/...' adresi
   * @param {object} secenekler - { yontem: 'GET', govde: {...}, sorgu: {...} }
   * @returns {Promise<any>} JSON gövdesi (204 için null)
   */
  Otel.api = async function (yol, secenekler) {
    const { yontem = 'GET', govde, sorgu } = secenekler || {};
    let adres = yol;
    if (sorgu) {
      const parametreler = new URLSearchParams();
      Object.entries(sorgu).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') parametreler.append(k, v);
      });
      if (parametreler.toString()) adres += '?' + parametreler.toString();
    }

    const basliklar = { Accept: 'application/json' };
    const oturum = Otel.oturum.al();
    if (oturum) basliklar.Authorization = 'Bearer ' + oturum.token;
    if (govde !== undefined) basliklar['Content-Type'] = 'application/json';

    let yanit;
    try {
      yanit = await fetch(adres, {
        method: yontem,
        headers: basliklar,
        body: govde !== undefined ? JSON.stringify(govde) : undefined,
      });
    } catch (e) {
      throw new ApiHatasi(0, 'baglanti', 'Sunucuya ulaşılamadı');
    }

    if (yanit.status === 204) return null;
    const veri = await yanit.json().catch(() => null);

    if (!yanit.ok) {
      const hata = (veri && veri.hata) || {};
      // Oturum düşmüşse (token süresi doldu / geçersiz) giriş sayfasına yönlendir
      if (yanit.status === 401 && oturum && hata.kod !== 'giris_basarisiz') {
        Otel.oturum.sil();
        window.location.assign('/giris?donus=' + encodeURIComponent(window.location.pathname));
      }
      throw new ApiHatasi(yanit.status, hata.kod || 'bilinmeyen', hata.mesaj || 'Beklenmeyen bir hata oluştu');
    }
    return veri;
  };
})();
