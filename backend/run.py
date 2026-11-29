import os

from app import create_app

app = create_app()  # .env burada yüklenir (load_dotenv)

if __name__ == '__main__':
    # Güvenli varsayılanlar: debug kapalı, yalnızca bu bilgisayardan erişim.
    # Geliştirirken backend/.env içinde FLASK_DEBUG=1 yapılabilir.
    debug = os.getenv('FLASK_DEBUG', '0').lower() in ('1', 'true', 'yes')
    host = os.getenv('FLASK_HOST', '127.0.0.1')
    port = int(os.getenv('FLASK_PORT', '5000'))   # uçtan uca testler ayrı portta (5001) çalışır
    app.run(host=host, port=port, debug=debug)
