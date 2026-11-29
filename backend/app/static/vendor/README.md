# Üçüncü taraf ön yüz kütüphaneleri

Dosyalar CDN'den değil, uygulamanın kendi sunucusundan servis edilir: internet bağlantısı olmadan
da çalışır ve sayfalar `Content-Security-Policy: default-src 'self'` ile korunabilir.
Dosyalar resmi npm paketlerinden (`npm pack`) alınmış, **değiştirilmemiştir**.

| Kütüphane | Sürüm | Dosya | Lisans | SHA-256 |
|---|---|---|---|---|
| Bootstrap | 5.3.9 | `bootstrap-5.3.9/bootstrap.min.css` | MIT | `9caac977a0af0c2229abd397eee3345899c4020da2a1a0b711c1cc543fe3719d` |
| Bootstrap | 5.3.9 | `bootstrap-5.3.9/bootstrap.bundle.min.js` | MIT | `4ad2ad30a7df1fa0a615c4cfeb1aeffbe92019a8dff0262c99464acbd56dca5c` |
| Chart.js | 4.6.2 | `chartjs-4.6.2/chart.umd.min.js` | MIT | `3f288f4f26882c26b58931fb586a9b4f30370b5de38d69dc005b0bd05b08e113` |

Güncelleme: `npm pack bootstrap@<sürüm> chart.js@<sürüm>` ile paketleri indirip `dist/` altındaki aynı
dosyaları yeni sürüm klasörüne kopyalayın ve şablonlardaki yolu (`templates/base.html`) güncelleyin.
