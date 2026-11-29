/* Giriş sayfası: POST /api/auth/giris -> token'ı sakla -> rolün sayfasına git */
(function () {
  'use strict';

  Otel.sayfaHazir(() => {
    const form = document.getElementById('girisFormu');

    form.addEventListener('submit', async (olay) => {
      olay.preventDefault();
      const dugme = form.querySelector('button[type=submit]');
      dugme.disabled = true;
      try {
        const yanit = await Otel.api('/api/auth/giris', {
          yontem: 'POST',
          govde: { kullanici_adi: form.kullanici_adi.value.trim(), sifre: form.sifre.value },
        });
        Otel.oturum.kaydet(yanit.access_token, yanit.kullanici);
        window.location.assign(Otel.guvenliDonus(Otel.rolAnaSayfasi(yanit.kullanici.rol)));
      } catch (hata) {
        Otel.hataGoster(hata);
        form.sifre.value = '';
        form.sifre.focus();
      } finally {
        dugme.disabled = false;
      }
    });
  });
})();
