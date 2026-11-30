"""Configuración de SIGACI. Se puede cambiar con variables de entorno."""
import os
import secrets

BASE = os.path.dirname(os.path.abspath(__file__))


def _clave_secreta():
    """Clave que firma las sesiones. Orden: variable de entorno > archivo instance/secret.key > se genera una al azar."""
    de_entorno = os.environ.get("SIGACI_SECRET_KEY")
    if de_entorno:
        return de_entorno
    carpeta = os.path.join(BASE, "instance")
    ruta = os.path.join(carpeta, "secret.key")
    try:
        with open(ruta, encoding="utf-8") as f:
            valor = f.read().strip()
        if valor:
            return valor
    except OSError:
        pass
    valor = secrets.token_hex(32)
    try:
        os.makedirs(carpeta, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(valor)
        os.chmod(ruta, 0o600)
    except OSError:
        pass      # si no se puede guardar, la clave vale solo para esta ejecución
    return valor


DB_HOST = os.environ.get("SIGACI_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("SIGACI_DB_PORT", "3306"))
DB_USER = os.environ.get("SIGACI_DB_USER", "root")
DB_PASSWORD = os.environ.get("SIGACI_DB_PASSWORD", "")      # <- ponga aquí su clave de MySQL
DB_NAME = os.environ.get("SIGACI_DB_NAME", "sigaci")
SECRET_KEY = _clave_secreta()

# Servidor. Por defecto solo escucha en este equipo; para celulares en la red use SIGACI_HOST=0.0.0.0
HOST = os.environ.get("SIGACI_HOST", "127.0.0.1")
PORT = int(os.environ.get("SIGACI_PORT", "5000"))
DEBUG = os.environ.get("SIGACI_DEBUG", "0") == "1"           # solo para desarrollo, nunca en red
CSRF_ACTIVO = True
SESSION_COOKIE_SECURE = os.environ.get("SIGACI_HTTPS", "0") == "1"   # poner 1 si se sirve con HTTPS
