"""
SERVICE katmanı: iş akışları ve transaction sınırları.

Bir kullanım senaryosunu (ör. rezervasyon oluşturma, check-out) yönetir:
transaction() ile transaction açar, gerekli repository fonksiyonlarını
çağırır, yetki ve sahiplik kontrollerini yapar. HTTP'den habersizdir;
hatalı durumlarda ApiHatasi fırlatır. Veritabanında zaten uygulanan iş
kurallarını (çakışma, kapasite...) tekrar yazmaz.
"""
