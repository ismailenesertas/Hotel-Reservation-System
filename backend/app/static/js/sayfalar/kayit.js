/*
 * Kayıt sayfası: POST /api/auth/kayit (misafir + kullanıcı tek transaction'da) -> oturum açık.
 * Doğrulama asıl olarak API'de yapılır; hata mesajı (ör. "Bu e-posta adresi zaten kayıtlı")
 * olduğu gibi gösterilir.
 */
(function () {
  'use strict';

  const ALANLAR = ['ad', 'soyad', 'tc_pasaport_no', 'dogum_tarihi', 'eposta', 'telefon', 'kullanici_adi', 'sifre'];

  Otel.sayfaHazir(() => {
    const form = document.getElementById('kayitFormu');
    form.dogum_tarihi.max = Otel.gun(0);

    form.addEventListener('submit', async (olay) => {
      olay.preventDefault();
      if (!form.checkValidity()) {
        form.classList.add('was-validated');
        return;
      }
      const govde = {};
      ALANLAR.forEach((ad) => { govde[ad] = form[ad].value; });

      const dugme = form.querySelector('button[type=submit]');
      dugme.disabled = true;
      try {
        const yanit = await Otel.api('/api/auth/kayit', { yontem: 'POST', govde: govde });
        Otel.oturum.kaydet(yanit.access_token, yanit.kullanici);
        window.location.assign('/');
      } catch (hata) {
        Otel.hataGoster(hata);
      } finally {
        dugme.disabled = false;
      }
    });
  });
})();
