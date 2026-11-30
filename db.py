"""Acceso a MySQL con PyMySQL."""
import os
import pymysql
import pymysql.cursors
from flask import g, current_app

BASE = os.path.dirname(os.path.abspath(__file__))

# Catálogo inicial (datos de referencia del municipio, no son usuarios)
DEPARTAMENTOS = [
    ("Obras Públicas e Infraestructura", "Mantenimiento de calles, aceras, puentes y pavimentación."),
    ("Alumbrado Público y Energía", "Instalación, reparación y mantenimiento de luminarias."),
    ("Servicios Públicos y Aseo Urbano", "Recolección de basura, limpieza y áreas verdes."),
    ("Agua Potable y Alcantarillado", "Atención a fugas de agua, drenajes y red pluvial."),
    ("Seguridad Ciudadana y Tránsito", "Semáforos, señalética y orden vial preventivo."),
]
# nombre, departamento (índice), días de atención (SLA), descripción
CATEGORIAS = [
    ("Baches y Pavimentación", 0, 10, "Hoyos o deformidades graves en el asfalto."),
    ("Luminaria Apagada", 1, 3, "Focos de alumbrado público que no encienden de noche."),
    ("Poste Dañado", 1, 5, "Postes de concreto o metal agrietados o en riesgo de caer."),
    ("Acumulación de Basura", 2, 2, "Escombros o desechos depositados en la vía pública."),
    ("Poda de Árboles", 2, 4, "Ramas que obstruyen cables eléctricos o visibilidad vial."),
    ("Fuga de Agua Potable", 3, 2, "Flujo constante de agua limpia saliendo a la acera o calle."),
    ("Drenaje Obstruido", 3, 3, "Alcantarillas o desagües tapados."),
    ("Semáforo Descompuesto", 4, 1, "Semáforos apagados o con fallas."),
    ("Vehículo Abandonado", 4, 7, "Vehículos sin movimiento por largo tiempo en la vía."),
]


def _params(database=True):
    c = current_app.config
    p = dict(host=c["DB_HOST"], port=c["DB_PORT"], user=c["DB_USER"], password=c["DB_PASSWORD"],
             charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor, autocommit=False)
    if database:
        p["database"] = c["DB_NAME"]
    return p


def get_db():
    if "db" not in g:
        g.db = pymysql.connect(**_params())
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def consulta(sql, params=(), uno=False):
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone() if uno else cur.fetchall()


def ejecutar(sql, params=()):
    """INSERT/UPDATE/DELETE. Devuelve el último id insertado (sin hacer commit)."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.lastrowid


def confirmar():
    get_db().commit()


def deshacer():
    get_db().rollback()


def init_db():
    """Crea la base de datos, las tablas y el catálogo inicial si no existen."""
    nombre = current_app.config["DB_NAME"]
    con = pymysql.connect(**_params(database=False))
    with con.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS `%s` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci" % nombre)
        cur.execute("USE `%s`" % nombre)
        with open(os.path.join(BASE, "schema.sql"), encoding="utf-8") as f:
            for stmt in f.read().split(";"):
                lineas = [l for l in stmt.splitlines() if l.strip() and not l.strip().startswith("--")]
                if lineas:
                    cur.execute("\n".join(lineas))
        cur.execute("SELECT COUNT(*) AS n FROM departamentos")
        if cur.fetchone()["n"] == 0:
            for n, d in DEPARTAMENTOS:
                cur.execute("INSERT INTO departamentos(nombre,descripcion) VALUES(%s,%s)", (n, d))
            for n, idx, sla, d in CATEGORIAS:
                cur.execute("INSERT INTO categorias(nombre,descripcion,dias_sla,id_departamento) "
                            "VALUES(%s,%s,%s,%s)", (n, d, sla, idx + 1))
    con.commit()
    con.close()
