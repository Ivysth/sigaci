"""SIGACI v4.1 · Sistema Inteligente de Gestión y Atención Ciudadana (Municipio de Penonomé).
Flask + MySQL + HTML/CSS/JS."""
import csv
import io
import os
import secrets
import uuid
from datetime import datetime, timedelta
from functools import wraps

import pymysql
from flask import (Flask, g, render_template, request, redirect, url_for,
                   session, flash, abort, Response)
from werkzeug.security import generate_password_hash, check_password_hash

import config
import db
from validators import es_correo, es_cedula, es_telefono, errores_clave

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config.from_object(config)
app.config["UPLOAD_FOLDER"] = os.path.join(BASE, "static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=timedelta(hours=8))
app.teardown_appcontext(db.close_db)


# ------------------------------------------------------------------ seguridad: CSRF y cabeceras
def csrf_token():
    """Token por sesión que viaja oculto en cada formulario POST."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def verificar_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and app.config.get("CSRF_ACTIVO", True):
        enviado = (request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or "").encode()
        esperado = session.get("csrf", "").encode()
        if not esperado or not secrets.compare_digest(enviado, esperado):
            abort(400)


@app.after_request
def cabeceras_seguras(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return resp

# Tres accesos independientes. Cada portal solo deja entrar a los roles que le corresponden.
PORTALES = {
    "ciudadano": dict(roles=("ciudadano",), titulo="Portal ciudadano",
                      sub="Reporta daños públicos y sigue su atención.",
                      ayuda="Usa el correo con el que te registraste.", icono="usuario",
                      lema="Reporta, sigue y resuelve",
                      lado="Un solo lugar para reportar daños en tu comunidad y ver cómo avanza su atención.",
                      puntos=("Marca la ubicación exacta en el mapa", "Adjunta una foto del problema",
                              "Recibe avisos cuando cambie el estado")),
    "funcionario": dict(roles=("funcionario", "alcaldia"), titulo="Portal de funcionarios",
                        sub="Atiende las incidencias de tu departamento.",
                        ayuda="Cuenta creada por la administración municipal.", icono="maletin",
                        lema="Atención por departamento",
                        lado="Consulta las incidencias que le corresponden a tu departamento y actualiza su avance.",
                        puntos=("Solo ves los casos de tu departamento", "Cambia el estado y adjunta evidencia",
                                "El ciudadano recibe el aviso al instante")),
    "administrador": dict(roles=("administrador",), titulo="Portal de administración",
                          sub="Gestiona usuarios, departamentos y categorías.",
                          ayuda="Acceso exclusivo del personal administrador.", icono="escudo",
                          lema="Control del sistema",
                          lado="Administra usuarios, departamentos y categorías, y revisa los indicadores del municipio.",
                          puntos=("Alta y baja de personal municipal", "Catálogo de departamentos y plazos",
                                  "Indicadores de gestión en el panel")),
}
MAX_INTENTOS, VENTANA_BLOQUEO = 5, 10 * 60      # 5 fallos en 10 minutos bloquean el correo (se guardan en MySQL)

ESTADOS = ["Pendiente", "En proceso", "Resuelta", "Cerrada"]
PRIORIDADES = ["Baja", "Media", "Alta", "Crítica"]
ROLES = {"ciudadano": "Ciudadano", "funcionario": "Funcionario",
         "administrador": "Administrador", "alcaldia": "Alcaldía"}
EXT_FOTO = {"png", "jpg", "jpeg", "webp"}
# Límites aproximados de Panamá para validar coordenadas
LAT_MIN, LAT_MAX, LNG_MIN, LNG_MAX = 7.0, 10.0, -83.5, -77.0
TRANSICIONES = {"Pendiente": ["En proceso"], "En proceso": ["Resuelta"], "Resuelta": [], "Cerrada": []}


def ahora():
    return datetime.now().replace(microsecond=0)


ABIERTOS = ("Pendiente", "En proceso")


def fecha_limite(fecha_registro, dias_sla):
    """C-13: fecha límite de atención = fecha de registro + plazo (días) de la categoría."""
    return fecha_registro + timedelta(days=dias_sla)


def esta_vencida(inc, referencia=None):
    """Una incidencia abierta está fuera de plazo si ya pasó su fecha límite."""
    if inc["estado"] not in ABIERTOS:
        return False
    return (referencia or ahora()) > fecha_limite(inc["fecha_registro"], inc["dias_sla"])


def cumplio_plazo(fecha_registro, dias_sla, fecha_resuelta):
    return fecha_resuelta <= fecha_limite(fecha_registro, dias_sla)


def calcular_sla(w, p):
    """Métrica de cumplimiento: % de incidencias resueltas dentro de su plazo y cantidad de abiertas fuera de plazo.
    Se mide con la primera vez que la incidencia pasó a «Resuelta» (tabla historial)."""
    resueltas = db.consulta(
        "SELECT i.fecha_registro, c.dias_sla, r.f AS fecha_resuelta FROM incidencias i "
        "JOIN categorias c USING(id_categoria) "
        "JOIN (SELECT id_incidencia, MIN(fecha) AS f FROM historial WHERE estado='Resuelta' "
        "GROUP BY id_incidencia) r ON r.id_incidencia=i.id_incidencia WHERE 1=1" + w, p)
    abiertas = db.consulta(
        "SELECT i.estado, i.fecha_registro, c.dias_sla FROM incidencias i "
        "JOIN categorias c USING(id_categoria) WHERE i.estado IN ('Pendiente','En proceso')" + w, p)
    a_tiempo = sum(1 for r in resueltas if cumplio_plazo(r["fecha_registro"], r["dias_sla"], r["fecha_resuelta"]))
    ref = ahora()
    return dict(evaluadas=len(resueltas), a_tiempo=a_tiempo,
                cumplimiento=round(100.0 * a_tiempo / len(resueltas), 1) if resueltas else None,
                vencidas=sum(1 for a in abiertas if esta_vencida(a, ref)))


@app.template_filter("fmt")
def fmt(d):
    return d.strftime("%d/%m/%Y %H:%M") if d else "—"


# ------------------------------------------------------------------ sesión y permisos
def usuario_actual():
    if "uid" not in session:
        return None
    return db.consulta("SELECT * FROM usuarios WHERE id_usuario=%s AND activo=1",
                       (session["uid"],), uno=True)


def login_required(roles=None):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            u = usuario_actual()
            if u is None:
                session.clear()
                return redirect(url_for("acceso"))
            if roles and u["rol"] not in roles:
                abort(403)
            g.user = u
            return f(*a, **kw)
        return wrapper
    return deco


def hay_admin():
    return db.consulta("SELECT 1 AS x FROM usuarios WHERE rol='administrador' LIMIT 1", uno=True) is not None


def alcance(u, alias="i"):
    """Filtro SQL según rol: cada quien ve solo lo que le corresponde."""
    if u["rol"] == "ciudadano":
        return " AND %s.id_usuario=%%s" % alias, [u["id_usuario"]]
    if u["rol"] == "funcionario":
        return " AND %s.id_departamento=%%s" % alias, [u["id_departamento"]]
    return "", []


def puede_ver(u, inc):
    if u["rol"] == "ciudadano":
        return inc["id_usuario"] == u["id_usuario"]
    if u["rol"] == "funcionario":
        return inc["id_departamento"] == u["id_departamento"]
    return True


@app.context_processor
def globales():
    u = usuario_actual()
    avisos, no_leidas = [], 0
    if u:
        avisos = db.consulta("SELECT * FROM notificaciones WHERE id_usuario=%s "
                             "ORDER BY id_notificacion DESC LIMIT 4", (u["id_usuario"],))
        no_leidas = db.consulta("SELECT COUNT(*) AS n FROM notificaciones WHERE id_usuario=%s AND leida=0",
                                (u["id_usuario"],), uno=True)["n"]
    return dict(user=u, avisos=avisos, no_leidas=no_leidas, ESTADOS=ESTADOS, ROLES=ROLES)


def crear_usuario(nombre, correo, password, rol, telefono=None, cedula=None, id_departamento=None):
    """Valida y crea un usuario. Lanza ValueError con un mensaje claro para el usuario."""
    nombre = (nombre or "").strip()
    correo = (correo or "").strip().lower()
    telefono = (telefono or "").strip() or None
    cedula = (cedula or "").strip().upper() or None
    if len(nombre) < 3:
        raise ValueError("Escribe tu nombre completo.")
    if not es_correo(correo):
        raise ValueError("Escribe un correo válido, por ejemplo nombre@dominio.com.")
    if rol == "ciudadano" and not telefono:
        raise ValueError("El teléfono es obligatorio.")
    if telefono and not es_telefono(telefono):
        raise ValueError("El teléfono no es válido. Usa solo números (mínimo 7 dígitos).")
    if cedula and not es_cedula(cedula):
        raise ValueError("La cédula no tiene un formato válido. Ejemplo: 8-1001-321.")
    faltan = errores_clave(password, correo, nombre)
    if faltan:
        raise ValueError("La contraseña debe " + "; ".join(faltan) + ".")
    if rol == "funcionario" and not id_departamento:
        raise ValueError("El funcionario necesita un departamento asignado.")
    try:
        uid = db.ejecutar(
            "INSERT INTO usuarios(nombre,correo,cedula,telefono,password,rol,id_departamento,fecha_registro) "
            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
            (nombre, correo, cedula, telefono, generate_password_hash(password), rol,
             id_departamento or None, ahora()))
        db.confirmar()
        return uid
    except pymysql.err.IntegrityError:
        db.deshacer()
        raise ValueError("Ese correo o cédula ya está registrado.")


# ------------------------------------------------------------------ acceso
@app.route("/")
def index():
    if not hay_admin():
        return redirect(url_for("configuracion_inicial"))
    return redirect(url_for("panel" if usuario_actual() else "acceso"))


@app.route("/configuracion-inicial", methods=["GET", "POST"])
def configuracion_inicial():
    """Primer arranque: el municipio crea su cuenta de administrador (no hay credenciales fijas)."""
    if hay_admin():
        return redirect(url_for("login_portal", portal="administrador"))
    if request.method == "POST":
        f = request.form
        try:
            if f.get("password") != f.get("password2"):
                raise ValueError("Las contraseñas no coinciden.")
            crear_usuario(f.get("nombre"), f.get("correo"), f.get("password"), "administrador", f.get("telefono"))
            flash("Administrador creado. Ya puedes iniciar sesión.", "ok")
            return redirect(url_for("login_portal", portal="administrador"))
        except ValueError as e:
            flash(str(e), "error")
    return render_template("setup.html")


@app.route("/registro", methods=["GET", "POST"])
def registro():
    if request.method == "POST":
        f = request.form
        try:
            if f.get("password") != f.get("password2"):
                raise ValueError("Las contraseñas no coinciden.")
            crear_usuario(f.get("nombre"), f.get("correo"), f.get("password"), "ciudadano",
                          f.get("telefono"), f.get("cedula"))
            flash("Cuenta creada. Ya puedes iniciar sesión.", "ok")
            return redirect(url_for("login_portal", portal="ciudadano"))
        except ValueError as e:
            flash(str(e), "error")
    return render_template("registro.html", f=request.form)


def _bloqueado(correo):
    """True si el correo acumuló demasiados intentos fallidos recientes (sobrevive a reinicios)."""
    desde = ahora() - timedelta(seconds=VENTANA_BLOQUEO)
    n = db.consulta("SELECT COUNT(*) AS n FROM intentos_login WHERE correo=%s AND fecha>%s",
                    (correo, desde), uno=True)["n"]
    return n >= MAX_INTENTOS


def _registrar_fallo(correo):
    db.ejecutar("INSERT INTO intentos_login(correo,fecha) VALUES(%s,%s)", (correo, ahora()))
    db.ejecutar("DELETE FROM intentos_login WHERE fecha<%s", (ahora() - timedelta(days=1),))
    db.confirmar()


def _limpiar_fallos(correo):
    db.ejecutar("DELETE FROM intentos_login WHERE correo=%s", (correo,))
    db.confirmar()


@app.route("/acceso")
def acceso():
    """Pantalla de entrada: el usuario elige su portal (ciudadano, funcionario o administrador)."""
    if not hay_admin():
        return redirect(url_for("configuracion_inicial"))
    if usuario_actual():
        return redirect(url_for("panel"))
    return render_template("acceso.html", PORTALES=PORTALES)


@app.route("/login", methods=["GET"])
def login():
    return redirect(url_for("acceso"))


@app.route("/login/<portal>", methods=["GET", "POST"])
def login_portal(portal):
    if portal not in PORTALES:
        abort(404)
    if not hay_admin():
        return redirect(url_for("configuracion_inicial"))
    if usuario_actual():
        return redirect(url_for("panel"))
    cfg = PORTALES[portal]
    if request.method == "POST":
        correo = request.form.get("correo", "").strip().lower()
        pw = request.form.get("password", "")
        if not es_correo(correo):
            flash("Escribe un correo válido, por ejemplo nombre@dominio.com.", "error")
        elif _bloqueado(correo):
            flash("Demasiados intentos fallidos. Espera 10 minutos e inténtalo de nuevo.", "error")
        else:
            u = db.consulta("SELECT * FROM usuarios WHERE correo=%s AND activo=1", (correo,), uno=True)
            if u and check_password_hash(u["password"], pw):
                if u["rol"] not in cfg["roles"]:
                    otro = next(k for k, v in PORTALES.items() if u["rol"] in v["roles"])
                    flash("Tu cuenta pertenece al %s. Ingresa por ese acceso." % PORTALES[otro]["titulo"].lower(), "error")
                    return render_template("login.html", correo=correo, portal=portal, cfg=cfg, PORTALES=PORTALES), 403
                _limpiar_fallos(correo)
                session.clear()
                session.permanent = True
                session["uid"] = u["id_usuario"]
                return redirect(url_for("panel"))
            _registrar_fallo(correo)
            flash("Correo o contraseña incorrectos.", "error")
    return render_template("login.html", correo=request.form.get("correo", ""), portal=portal, cfg=cfg,
                           PORTALES=PORTALES)


@app.route("/logout", methods=["POST"])
def logout():
    """C-12: solo por POST (con token CSRF); un enlace externo ya no puede cerrar la sesión."""
    session.clear()
    return redirect(url_for("acceso"))


@app.route("/avisos/leer", methods=["POST"])
@login_required()
def avisos_leer():
    db.ejecutar("UPDATE notificaciones SET leida=1 WHERE id_usuario=%s", (g.user["id_usuario"],))
    db.confirmar()
    return "", 204


# ------------------------------------------------------------------ lógica de incidencias
def notificar(id_usuario, mensaje):
    db.ejecutar("INSERT INTO notificaciones(id_usuario,fecha,mensaje) VALUES(%s,%s,%s)",
                (id_usuario, ahora(), mensaje[:255]))


def registrar_incidencia(id_usuario, categoria, descripcion, ubicacion, prioridad="Media",
                         latitud=None, longitud=None, foto=None):
    """RF03 + RF04: registra la incidencia y la asigna al departamento según su categoría."""
    cat = db.consulta("SELECT * FROM categorias WHERE nombre=%s", (categoria,), uno=True)
    if cat is None:
        raise ValueError("Elige una categoría de la lista.")
    descripcion, ubicacion = (descripcion or "").strip(), (ubicacion or "").strip()
    if not descripcion or not ubicacion:
        raise ValueError("La descripción y la ubicación son obligatorias.")
    lat = lng = None
    if latitud or longitud:
        try:
            lat, lng = round(float(latitud), 6), round(float(longitud), 6)
        except (TypeError, ValueError):
            raise ValueError("Las coordenadas no son válidas.")
        if not (LAT_MIN <= lat <= LAT_MAX and LNG_MIN <= lng <= LNG_MAX):
            raise ValueError("La ubicación marcada está fuera de Panamá.")
    if prioridad not in PRIORIDADES:
        prioridad = "Media"
    try:
        iid = db.ejecutar(
            "INSERT INTO incidencias(fecha_registro,descripcion,estado,prioridad,ubicacion,latitud,longitud,foto,"
            "id_categoria,id_departamento,id_usuario) VALUES(%s,%s,'Pendiente',%s,%s,%s,%s,%s,%s,%s,%s)",
            (ahora(), descripcion, prioridad, ubicacion, lat, lng, foto,
             cat["id_categoria"], cat["id_departamento"], id_usuario))
        folio = "INC-%d-%03d" % (datetime.now().year, iid)
        db.ejecutar("UPDATE incidencias SET folio=%s WHERE id_incidencia=%s", (folio, iid))
        db.ejecutar("INSERT INTO historial(id_incidencia,fecha,estado,comentario,id_usuario) "
                    "VALUES(%s,%s,'Pendiente','Incidencia registrada y asignada automáticamente',%s)",
                    (iid, ahora(), id_usuario))
        dep = db.consulta("SELECT nombre FROM departamentos WHERE id_departamento=%s",
                          (cat["id_departamento"],), uno=True)["nombre"]
        notificar(id_usuario, "Tu reporte %s fue registrado y asignado a %s." % (folio, dep))
        for fu in db.consulta("SELECT id_usuario FROM usuarios WHERE rol='funcionario' AND activo=1 "
                              "AND id_departamento=%s", (cat["id_departamento"],)):
            notificar(fu["id_usuario"], "Nueva incidencia asignada: %s (%s)." % (folio, categoria))
        db.confirmar()
    except Exception:
        db.deshacer()
        raise
    return iid, folio


def cambiar_estado(inc, nuevo, comentario, u, evidencia=None):
    """RF05–RF08: respeta el flujo de control del Componente 3."""
    actual = inc["estado"]
    if nuevo not in ESTADOS:
        raise ValueError("Estado no válido.")
    if u["rol"] == "ciudadano":
        ok = actual == "Resuelta" and nuevo == "Cerrada" and inc["id_usuario"] == u["id_usuario"]
    elif u["rol"] == "administrador":
        ok = nuevo != actual
    elif u["rol"] == "funcionario":
        ok = nuevo in TRANSICIONES.get(actual, [])
    else:
        ok = False
    if not ok:
        raise ValueError("Transición no permitida: %s → %s." % (actual, nuevo))
    try:
        db.ejecutar("UPDATE incidencias SET estado=%s WHERE id_incidencia=%s", (nuevo, inc["id_incidencia"]))
        db.ejecutar("INSERT INTO historial(id_incidencia,fecha,estado,comentario,evidencia,id_usuario) "
                    "VALUES(%s,%s,%s,%s,%s,%s)",
                    (inc["id_incidencia"], ahora(), nuevo, (comentario or "Sin observaciones")[:200],
                     evidencia, u["id_usuario"]))
        notificar(inc["id_usuario"], "Tu reporte %s cambió a: %s." % (inc["folio"], nuevo))
        db.confirmar()
    except Exception:
        db.deshacer()
        raise


def tipo_imagen(cabecera):
    """Detecta el formato real por los primeros bytes del archivo (no por su extensión)."""
    if cabecera.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if cabecera.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WEBP":
        return "webp"
    return None


def guardar_foto(archivo):
    if not archivo or not archivo.filename:
        return None
    ext = archivo.filename.rsplit(".", 1)[-1].lower() if "." in archivo.filename else ""
    if ext not in EXT_FOTO:
        raise ValueError("Formato de foto no permitido. Usa PNG, JPG o WEBP.")
    cabecera = archivo.stream.read(12)
    archivo.stream.seek(0)
    tipo = tipo_imagen(cabecera)
    if tipo is None:
        raise ValueError("El archivo no es una imagen válida. Usa PNG, JPG o WEBP.")
    nombre = uuid.uuid4().hex + "." + tipo
    archivo.save(os.path.join(app.config["UPLOAD_FOLDER"], nombre))
    return nombre


SELECT_INC = ("SELECT i.*, c.nombre AS categoria, c.dias_sla, d.nombre AS departamento, u.nombre AS autor "
              "FROM incidencias i JOIN categorias c USING(id_categoria) "
              "JOIN departamentos d ON d.id_departamento=i.id_departamento "
              "JOIN usuarios u ON u.id_usuario=i.id_usuario ")


# ------------------------------------------------------------------ pantallas
@app.route("/panel")
@login_required()
def panel():
    u = g.user
    w, p = alcance(u)
    conteo = {e: 0 for e in ESTADOS}
    for r in db.consulta("SELECT estado, COUNT(*) AS n FROM incidencias i WHERE 1=1" + w + " GROUP BY estado", p):
        conteo[r["estado"]] = r["n"]
    total = sum(conteo.values())
    recientes = db.consulta(SELECT_INC + "WHERE 1=1" + w + " ORDER BY i.id_incidencia DESC LIMIT 5", p)
    puntos = db.consulta("SELECT i.id_incidencia AS id, i.folio, i.estado, i.latitud AS lat, i.longitud AS lng, "
                         "c.nombre AS categoria FROM incidencias i JOIN categorias c USING(id_categoria) "
                         "WHERE i.latitud IS NOT NULL" + w + " LIMIT 300", p)
    puntos = [dict(x, lat=float(x["lat"]), lng=float(x["lng"])) for x in puntos]
    gestion = None
    if u["rol"] != "ciudadano":
        por_cat = db.consulta("SELECT c.nombre AS k, COUNT(*) AS n FROM incidencias i JOIN categorias c USING(id_categoria) "
                              "WHERE 1=1" + w + " GROUP BY c.nombre ORDER BY n DESC", p)
        por_dep = db.consulta("SELECT d.nombre AS k, COUNT(*) AS n FROM incidencias i JOIN departamentos d "
                              "ON d.id_departamento=i.id_departamento WHERE 1=1" + w + " GROUP BY d.nombre ORDER BY n DESC", p)
        t = db.consulta("SELECT AVG(TIMESTAMPDIFF(MINUTE, i.fecha_registro, r.f)) AS m FROM incidencias i JOIN "
                        "(SELECT id_incidencia, MIN(fecha) AS f FROM historial WHERE estado='Resuelta' "
                        "GROUP BY id_incidencia) r ON r.id_incidencia=i.id_incidencia WHERE 1=1" + w, p, uno=True)["m"]
        resueltas = conteo["Resuelta"] + conteo["Cerrada"]
        gestion = dict(por_cat=por_cat, por_dep=por_dep,
                       pct=round(100.0 * resueltas / total, 1) if total else 0.0,
                       horas=round(float(t) / 60, 1) if t is not None else None,
                       sla=calcular_sla(w, p))
    return render_template("panel.html", conteo=conteo, total=total, recientes=recientes,
                           puntos=puntos, gestion=gestion)


@app.route("/incidencias")
@login_required()
def incidencias():
    u = g.user
    q = request.args.get("q", "").strip()
    estado = request.args.get("estado", "")
    cat = request.args.get("categoria", "")
    prio = request.args.get("prioridad", "")
    w, p = alcance(u)
    if estado in ESTADOS:
        w += " AND i.estado=%s"; p.append(estado)
    if cat.isdigit():
        w += " AND i.id_categoria=%s"; p.append(int(cat))
    if prio in PRIORIDADES:
        w += " AND i.prioridad=%s"; p.append(prio)
    if q:
        w += " AND (i.folio LIKE %s OR i.descripcion LIKE %s OR i.ubicacion LIKE %s)"
        p += ["%" + q + "%"] * 3
    lista = db.consulta(SELECT_INC + "WHERE 1=1" + w + " ORDER BY i.id_incidencia DESC LIMIT 200", p)
    ref = ahora()
    for i in lista:
        i["vencida"] = esta_vencida(i, ref)
    cats = db.consulta("SELECT id_categoria, nombre FROM categorias ORDER BY nombre")
    return render_template("incidencias.html", lista=lista, cats=cats, q=q, estado=estado,
                           cat=cat, prio=prio, PRIORIDADES=PRIORIDADES)


def _form_nueva(form=None):
    cats = db.consulta("SELECT c.*, d.nombre AS departamento FROM categorias c "
                       "JOIN departamentos d USING(id_departamento) ORDER BY c.nombre")
    return render_template("nueva.html", cats=cats, PRIORIDADES=PRIORIDADES, form=form or {})


@app.route("/incidencias/nueva", methods=["GET", "POST"])
@login_required(roles=["ciudadano", "administrador"])
def nueva():
    if request.method == "POST":
        f = request.form
        try:
            foto = guardar_foto(request.files.get("foto"))
            iid, folio = registrar_incidencia(g.user["id_usuario"], f.get("categoria"), f.get("descripcion"),
                                              f.get("ubicacion"), f.get("prioridad", "Media"),
                                              f.get("latitud"), f.get("longitud"), foto)
            flash("Reporte enviado. Tu folio es %s." % folio, "ok")
            return redirect(url_for("detalle", iid=iid))
        except ValueError as e:
            flash(str(e), "error")
            return _form_nueva(f)
    return _form_nueva()


def cargar(iid):
    inc = db.consulta(SELECT_INC + "WHERE i.id_incidencia=%s", (iid,), uno=True)
    if inc is None or not puede_ver(g.user, inc):
        abort(404)
    return inc


@app.route("/incidencias/<int:iid>")
@login_required()
def detalle(iid):
    inc = cargar(iid)
    hist = db.consulta("SELECT h.*, u.nombre AS autor FROM historial h LEFT JOIN usuarios u USING(id_usuario) "
                       "WHERE id_incidencia=%s ORDER BY id_historial", (iid,))
    u = g.user
    if u["rol"] == "ciudadano":
        opciones = ["Cerrada"] if inc["estado"] == "Resuelta" and inc["id_usuario"] == u["id_usuario"] else []
    elif u["rol"] == "administrador":
        opciones = [e for e in ESTADOS if e != inc["estado"]]
    elif u["rol"] == "funcionario":
        opciones = TRANSICIONES.get(inc["estado"], [])
    else:
        opciones = []
    limite = fecha_limite(inc["fecha_registro"], inc["dias_sla"])
    return render_template("detalle.html", inc=inc, hist=hist, opciones=opciones, limite=limite,
                           vencida=esta_vencida(inc))


@app.route("/incidencias/<int:iid>/estado", methods=["POST"])
@login_required()
def estado(iid):
    inc = cargar(iid)
    try:
        ev = guardar_foto(request.files.get("evidencia"))
        cambiar_estado(inc, request.form.get("estado", ""), request.form.get("comentario", "").strip(), g.user, ev)
        flash("Estado actualizado.", "ok")
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("detalle", iid=iid))


def _celda(valor):
    """Evita inyección de fórmulas al abrir el CSV en Excel."""
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valor
    return valor


@app.route("/incidencias/exportar.csv")
@login_required(roles=["funcionario", "alcaldia", "administrador"])
def exportar_csv():
    """RF09: reporte de incidencias (según el alcance del rol) en CSV para Excel. No incluye datos del ciudadano."""
    w, p = alcance(g.user)
    est = request.args.get("estado", "")
    if est in ESTADOS:
        w += " AND i.estado=%s"
        p.append(est)
    filas = db.consulta(SELECT_INC + "WHERE 1=1" + w + " ORDER BY i.id_incidencia", p)
    sal = io.StringIO()
    sal.write("\ufeff")
    cw = csv.writer(sal)
    cw.writerow(["Folio", "Fecha de registro", "Categoría", "Departamento", "Estado", "Prioridad",
                 "Ubicación", "Plazo (días)"])
    for r in filas:
        cw.writerow([_celda(x) for x in (r["folio"], fmt(r["fecha_registro"]), r["categoria"], r["departamento"],
                                         r["estado"], r["prioridad"], r["ubicacion"], r["dias_sla"])])
    nombre = "sigaci_incidencias_%s.csv" % ahora().strftime("%Y%m%d_%H%M")
    return Response(sal.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=" + nombre})


@app.route("/administracion", methods=["GET", "POST"])
@login_required(roles=["administrador"])
def administracion():
    tab = request.args.get("tab", "usuarios")
    if request.method == "POST":
        f, accion = request.form, request.form.get("accion")
        try:
            if accion == "usuario":
                if f.get("rol") not in ("funcionario", "administrador", "alcaldia"):
                    raise ValueError("Rol no válido.")
                crear_usuario(f.get("nombre"), f.get("correo"), f.get("password"), f.get("rol"),
                              f.get("telefono"), None, f.get("departamento"))
                flash("Usuario creado.", "ok")
            elif accion == "estado_usuario":
                uid = int(f.get("id_usuario", 0))
                if uid == g.user["id_usuario"]:
                    raise ValueError("No puedes desactivar tu propia cuenta.")
                db.ejecutar("UPDATE usuarios SET activo=1-activo WHERE id_usuario=%s", (uid,))
                db.confirmar()
                flash("Estado de la cuenta actualizado.", "ok")
            elif accion == "departamento":
                if not f.get("nombre", "").strip():
                    raise ValueError("Escribe el nombre del departamento.")
                db.ejecutar("INSERT INTO departamentos(nombre,descripcion,responsable) VALUES(%s,%s,%s)",
                            (f["nombre"].strip(), f.get("descripcion", "").strip() or None,
                             f.get("responsable", "").strip() or None))
                db.confirmar()
                flash("Departamento agregado.", "ok")
                tab = "departamentos"
            elif accion == "categoria":
                sla = int(f.get("dias_sla") or 0)
                if not f.get("nombre", "").strip() or sla < 1 or not f.get("departamento"):
                    raise ValueError("Completa nombre, departamento y plazo en días (mínimo 1).")
                db.ejecutar("INSERT INTO categorias(nombre,descripcion,dias_sla,id_departamento) VALUES(%s,%s,%s,%s)",
                            (f["nombre"].strip(), f.get("descripcion", "").strip() or None, sla, f["departamento"]))
                db.confirmar()
                flash("Categoría agregada.", "ok")
                tab = "categorias"
        except pymysql.err.IntegrityError:
            db.deshacer()
            flash("Ya existe un registro con ese nombre o correo.", "error")
        except ValueError as e:
            flash(str(e), "error")
        return redirect(url_for("administracion", tab=tab))
    usuarios = db.consulta("SELECT u.*, d.nombre AS departamento FROM usuarios u "
                           "LEFT JOIN departamentos d USING(id_departamento) ORDER BY u.rol, u.nombre")
    deps = db.consulta("SELECT d.*, (SELECT COUNT(*) FROM incidencias i WHERE i.id_departamento=d.id_departamento) AS n "
                       "FROM departamentos d ORDER BY d.nombre")
    cats = db.consulta("SELECT c.*, d.nombre AS departamento FROM categorias c "
                       "JOIN departamentos d USING(id_departamento) ORDER BY c.nombre")
    return render_template("administracion.html", tab=tab, usuarios=usuarios, deps=deps, cats=cats)


@app.errorhandler(400)
def e400(_):
    return render_template("error.html", msg="El formulario venció o no es válido. Vuelve atrás, recarga la página e inténtalo de nuevo."), 400


@app.errorhandler(403)
def e403(_):
    return render_template("error.html", msg="No tienes permiso para ver esta página."), 403


@app.errorhandler(404)
def e404(_):
    return render_template("error.html", msg="No encontramos lo que buscas."), 404


@app.errorhandler(413)
def e413(_):
    return render_template("error.html", msg="La foto es demasiado grande. El máximo es 5 MB."), 413


if __name__ == "__main__":
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    with app.app_context():
        db.init_db()
    host, port = app.config["HOST"], app.config["PORT"]
    if app.config["DEBUG"]:
        if host not in ("127.0.0.1", "localhost"):
            raise SystemExit("Por seguridad, el modo debug solo se permite en 127.0.0.1.")
        app.run(host=host, port=port, debug=True)
    else:
        if config.DB_USER == "root" and not config.DB_PASSWORD:
            print("AVISO: MySQL se usa con 'root' sin clave. Para entregar el sistema cree un usuario propio (ver README).")
        try:
            from waitress import serve
        except ImportError:
            print("AVISO: instale waitress (pip install -r requirements.txt) para un servidor de producción.")
            app.run(host=host, port=port, debug=False)
        else:
            print("SIGACI en http://%s:%d" % (host, port))
            serve(app, host=host, port=port)
