"""Validaciones de datos de entrada (se usan en el servidor; el navegador repite las de correo)."""
import re

_CORREO = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
_CEDULA = re.compile(r"^(?:\d{1,2}|PE|E|N|\d{1,2}(?:AV|PI))-\d{1,4}-\d{1,6}$")


def es_correo(valor):
    """usuario@dominio.ext, sin espacios ni caracteres raros, máx. 100."""
    return bool(valor) and len(valor) <= 100 and bool(_CORREO.match(valor))


def es_cedula(valor):
    """Formato de cédula panameña, p. ej. 8-1001-321, PE-12-345, 2AV-45-678."""
    return bool(_CEDULA.match((valor or "").upper()))


def es_telefono(valor):
    digitos = re.sub(r"\D", "", valor or "")
    return bool(re.fullmatch(r"[0-9+\-\s()]{7,20}", valor or "")) and 7 <= len(digitos) <= 15


CLAVE_MIN, CLAVE_MAX = 8, 64


def errores_clave(valor, correo=None, nombre=None):
    """Devuelve la lista de reglas de contraseña que NO se cumplen (vacía = contraseña válida).
    Reglas: 8-64 caracteres, una mayúscula, una minúscula, un número, sin espacios,
    y sin contener la parte local del correo ni el nombre de la persona."""
    v = valor or ""
    faltan = []
    if not (CLAVE_MIN <= len(v) <= CLAVE_MAX):
        faltan.append("tener entre %d y %d caracteres" % (CLAVE_MIN, CLAVE_MAX))
    if not re.search(r"[A-Z]", v):
        faltan.append("incluir una letra mayúscula")
    if not re.search(r"[a-z]", v):
        faltan.append("incluir una letra minúscula")
    if not re.search(r"\d", v):
        faltan.append("incluir un número")
    if re.search(r"\s", v):
        faltan.append("no tener espacios")
    bajo = v.lower()
    local = (correo or "").split("@")[0].lower()
    if len(local) >= 4 and local in bajo:
        faltan.append("no contener tu correo")
    primero = (nombre or "").strip().split(" ")[0].lower()
    if len(primero) >= 4 and primero in bajo:
        faltan.append("no contener tu nombre")
    return faltan


def clave_valida(valor, correo=None, nombre=None):
    return not errores_clave(valor, correo, nombre)
