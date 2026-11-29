"""
Kişisel verilerin maskelenmesi (KVKK: veri minimizasyonu).

TC kimlik / pasaport numarası veritabanında tam olarak saklanır (check-in'de kimlik
doğrulaması için gerekir), ancak API yanıtlarında ve ekranlarda yalnızca ilk ve son
haneleri görünür. Böylece ekran görüntüsü, tarayıcı geçmişi veya ağ kaydı gibi
yollarla tam numara sızmaz.
"""


def kimlik_no_maskele(no):
    """'12345678950' -> '123******50', 'U12345678' -> 'U1*****78'"""
    if not no:
        return no
    gorunen_bas = 3 if no.isdigit() else 2
    if len(no) <= gorunen_bas + 2:
        return "*" * len(no)
    return no[:gorunen_bas] + "*" * (len(no) - gorunen_bas - 2) + no[-2:]
