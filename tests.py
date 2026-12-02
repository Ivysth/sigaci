"""Pruebas automáticas de SIGACI v4.1 (usan la base de datos MySQL 'sigaci_test').
Ejecutar:  python tests.py        (el servidor MySQL debe estar encendido)"""
import io
import os
import time
import unittest
from datetime import datetime, timedelta

import pymysql
from werkzeug.datastructures import FileStorage

import app as sigaci
import db
from validators import es_correo, es_cedula, es_telefono, clave_valida, errores_clave


class SigaciTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sigaci.app.config.update(DB_NAME="sigaci_test", TESTING=True, CSRF_ACTIVO=False)
        c = sigaci.app.config
        con = pymysql.connect(host=c["DB_HOST"], port=c["DB_PORT"], user=c["DB_USER"], password=c["DB_PASSWORD"])
        con.cursor().execute("DROP DATABASE IF EXISTS sigaci_test")
        con.close()
        with sigaci.app.app_context():
            db.init_db()
            cls.admin = sigaci.crear_usuario("Admin Prueba", "admin@municipio.gob.pa", "Clave1234", "administrador")
            cls.ciud = sigaci.crear_usuario("Ana Pérez", "ana@correo.com", "Clave1234", "ciudadano", "6123-4567", "8-100-200")
            cls.func = sigaci.crear_usuario("Luis Obras", "luis@municipio.gob.pa", "Clave1234", "funcionario", None, None, 1)

    PORTAL = {"ana@correo.com": "ciudadano", "luis@municipio.gob.pa": "funcionario",
              "admin@municipio.gob.pa": "administrador"}

    def entrar(self, correo, pw="Clave1234"):
        c = sigaci.app.test_client()
        c.post("/login/" + self.PORTAL[correo], data={"correo": correo, "password": pw})
        return c

    # --- validaciones de formato (correo, cédula, teléfono, clave)
    def test_01_formato_de_correo(self):
        for ok in ["a@b.com", "nombre.apellido@dominio.com.pa", "x_y+z@mail.org"]:
            self.assertTrue(es_correo(ok), ok)
        for mal in ["", "sin-arroba.com", "a@b", "a@@b.com", "a b@c.com", "@dominio.com", "a@.com", "a@b.c"]:
            self.assertFalse(es_correo(mal), mal)

    def test_02_otras_validaciones(self):
        self.assertTrue(es_cedula("8-1001-321")); self.assertTrue(es_cedula("PE-12-345"))
        self.assertFalse(es_cedula("abc")); self.assertFalse(es_cedula("8-1001"))
        self.assertTrue(es_telefono("6123-4567")); self.assertFalse(es_telefono("123"))
        self.assertTrue(clave_valida("Clave1234")); self.assertFalse(clave_valida("corta1")); self.assertFalse(clave_valida("sololetras"))

    def test_02b_reglas_de_contrasena(self):
        casos = {"Clave1234": [], "clave1234": ["incluir una letra mayúscula"], "CLAVE1234": ["incluir una letra minúscula"],
                 "ClaveSegura": ["incluir un número"], "Cl1": ["tener entre 8 y 64 caracteres"],
                 "Clave 1234": ["no tener espacios"]}
        for clave, esperado in casos.items():
            self.assertEqual(errores_clave(clave), esperado, clave)
        self.assertEqual(errores_clave("Segura2026x", "maria@x.com", "Pedro Gil"), [])
        self.assertIn("no contener tu correo", errores_clave("Ricardo123", "ricardo@x.com"))
        self.assertIn("no contener tu nombre", errores_clave("Pedro2026x", "otro@x.com", "Pedro Gil"))
        self.assertFalse(clave_valida("A1" + "b" * 80))                      # más de 64 caracteres

    def test_02c_servidor_rechaza_clave_debil_al_registrar(self):
        c = sigaci.app.test_client()
        base = {"nombre": "Rosa Díaz", "correo": "rosa@correo.com", "telefono": "6000-1111"}
        for clave in ["abcdefgh", "12345678", "clave1234"]:
            r = c.post("/registro", data=dict(base, password=clave, password2=clave))
            self.assertIn("contraseña debe".encode(), r.data, clave)

    # --- acceso
    def test_03_login_rechaza_correo_mal_formado(self):
        r = sigaci.app.test_client().post("/login/ciudadano", data={"correo": "ana-sin-arroba", "password": "Clave1234"})
        self.assertIn("correo válido".encode(), r.data)

    def test_04_login_valido_e_invalido(self):
        ok = sigaci.app.test_client().post("/login/ciudadano", data={"correo": "ana@correo.com", "password": "Clave1234"})
        self.assertEqual(ok.status_code, 302)
        mal = sigaci.app.test_client().post("/login/ciudadano", data={"correo": "ana@correo.com", "password": "otra"})
        self.assertIn("incorrectos".encode(), mal.data)

    def test_05_registro_rechaza_correo_y_duplicados(self):
        c = sigaci.app.test_client()
        base = {"nombre": "Pedro Gil", "telefono": "6000-0000", "password": "Clave1234", "password2": "Clave1234"}
        r = c.post("/registro", data=dict(base, correo="pedro@@x"))
        self.assertIn("correo válido".encode(), r.data)
        r = c.post("/registro", data=dict(base, correo="ana@correo.com"))
        self.assertIn("ya está registrado".encode(), r.data)

    def test_05b_cada_portal_solo_admite_su_rol(self):
        """Los tres accesos (ciudadano, funcionario, administrador) rechazan cuentas de otro rol."""
        cuentas = {"ana@correo.com": "ciudadano", "luis@municipio.gob.pa": "funcionario",
                   "admin@municipio.gob.pa": "administrador"}
        for correo, propio in cuentas.items():
            for portal in cuentas.values():
                r = sigaci.app.test_client().post("/login/" + portal, data={"correo": correo, "password": "Clave1234"})
                if portal == propio:
                    self.assertEqual(r.status_code, 302, (correo, portal))
                else:
                    self.assertEqual(r.status_code, 403, (correo, portal))
                    self.assertIn("pertenece al".encode(), r.data)

    def test_05c_pantalla_de_acceso_y_portal_inexistente(self):
        c = sigaci.app.test_client()
        r = c.get("/acceso")
        for t in ["Portal ciudadano", "Portal de funcionarios", "Portal de administración"]:
            self.assertIn(t.encode(), r.data)
        self.assertEqual(c.get("/login/otro").status_code, 404)
        self.assertEqual(c.get("/login").status_code, 302)

    def _limpiar_intentos(self):
        with sigaci.app.app_context():
            db.ejecutar("DELETE FROM intentos_login")
            db.confirmar()

    def test_05d_bloqueo_tras_intentos_fallidos(self):
        c = sigaci.app.test_client()
        self._limpiar_intentos()
        for _ in range(sigaci.MAX_INTENTOS):
            c.post("/login/ciudadano", data={"correo": "ana@correo.com", "password": "mala"})
        r = c.post("/login/ciudadano", data={"correo": "ana@correo.com", "password": "Clave1234"})
        self.assertIn("Demasiados intentos".encode(), r.data)
        with sigaci.app.app_context():       # el bloqueo está en MySQL: no depende de la memoria del servidor
            self.assertTrue(sigaci._bloqueado("ana@correo.com"))
        self._limpiar_intentos()

    def test_06_ciudadano_no_entra_a_administracion(self):
        self.assertEqual(self.entrar("ana@correo.com").get("/administracion").status_code, 403)

    # --- incidencias
    def _nueva(self, cat="Luminaria Apagada", **extra):
        datos = dict(categoria=cat, prioridad="Media", ubicacion="Calle 5", descripcion="Poste sin luz",
                     latitud="8.5167", longitud="-80.3567")
        datos.update(extra)
        self.entrar("ana@correo.com").post("/incidencias/nueva", data=datos)
        with sigaci.app.app_context():
            return db.consulta("SELECT i.*, d.nombre AS dep FROM incidencias i JOIN departamentos d "
                               "USING(id_departamento) ORDER BY id_incidencia DESC LIMIT 1", uno=True)

    def test_07_asignacion_automatica_y_folio(self):
        inc = self._nueva("Luminaria Apagada")
        self.assertEqual(inc["dep"], "Alumbrado Público y Energía")
        self.assertRegex(inc["folio"], r"^INC-\d{4}-\d{3}$")

    def test_08_campos_obligatorios_y_coordenadas(self):
        c = self.entrar("ana@correo.com")
        r = c.post("/incidencias/nueva", data={"categoria": "Poste Dañado", "ubicacion": "", "descripcion": ""})
        self.assertIn("obligatorias".encode(), r.data)
        r = c.post("/incidencias/nueva", data={"categoria": "Poste Dañado", "ubicacion": "x", "descripcion": "y",
                                               "latitud": "40.0", "longitud": "-3.0"})
        self.assertIn("fuera de Panamá".encode(), r.data)

    def test_09_flujo_de_estados_completo(self):
        inc = self._nueva("Baches y Pavimentación")
        iid = inc["id_incidencia"]
        f, c = self.entrar("luis@municipio.gob.pa"), self.entrar("ana@correo.com")
        f.post("/incidencias/%d/estado" % iid, data={"estado": "En proceso"})
        f.post("/incidencias/%d/estado" % iid, data={"estado": "Resuelta", "comentario": "Reparado"})
        c.post("/incidencias/%d/estado" % iid, data={"estado": "Cerrada"})
        with sigaci.app.app_context():
            est = db.consulta("SELECT estado FROM incidencias WHERE id_incidencia=%s", (iid,), uno=True)["estado"]
            n = db.consulta("SELECT COUNT(*) AS n FROM historial WHERE id_incidencia=%s", (iid,), uno=True)["n"]
        self.assertEqual((est, n), ("Cerrada", 4))

    def test_10_transicion_invalida_y_alcance(self):
        inc = self._nueva("Baches y Pavimentación")
        iid = inc["id_incidencia"]
        f = self.entrar("luis@municipio.gob.pa")
        f.post("/incidencias/%d/estado" % iid, data={"estado": "Cerrada"})  # no permitido para funcionario
        with sigaci.app.app_context():
            self.assertEqual(db.consulta("SELECT estado FROM incidencias WHERE id_incidencia=%s", (iid,), uno=True)["estado"], "Pendiente")
        luminaria = self._nueva("Luminaria Apagada")  # es de otro departamento: el funcionario de Obras no la ve
        self.assertEqual(f.get("/incidencias/%d" % luminaria["id_incidencia"]).status_code, 404)

    def test_11_tiempo_de_respuesta(self):
        c = self.entrar("admin@municipio.gob.pa")
        t = time.time(); r = c.get("/panel"); dt = time.time() - t
        print("\n  Tiempo de respuesta /panel: %.3f s (límite RNF01: 3 s)" % dt)
        self.assertEqual(r.status_code, 200); self.assertLess(dt, 3)

    # --- seguridad añadida en v4.0
    def test_12_csrf_rechaza_post_sin_token(self):
        sigaci.app.config["CSRF_ACTIVO"] = True
        try:
            c = sigaci.app.test_client()
            c.get("/registro")                                    # crea el token de la sesión
            self.assertEqual(c.post("/registro", data={"nombre": "X"}).status_code, 400)
            self.assertEqual(c.post("/registro", data={"nombre": "X", "csrf_token": "falso"}).status_code, 400)
            with c.session_transaction() as s:
                token = s["csrf"]
            self.assertEqual(c.post("/registro", data={"nombre": "X", "csrf_token": token}).status_code, 200)
        finally:
            sigaci.app.config["CSRF_ACTIVO"] = False

    def test_13_foto_falsa_es_rechazada(self):
        os.makedirs(sigaci.app.config["UPLOAD_FOLDER"], exist_ok=True)
        falsa = FileStorage(io.BytesIO(b"esto no es una imagen, es texto"), filename="virus.png")
        with self.assertRaises(ValueError):
            sigaci.guardar_foto(falsa)
        buena = FileStorage(io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 20), filename="foto.png")
        nombre = sigaci.guardar_foto(buena)
        self.assertTrue(nombre.endswith(".png"))
        os.remove(os.path.join(sigaci.app.config["UPLOAD_FOLDER"], nombre))

    def test_14_configuracion_segura_por_defecto(self):
        self.assertFalse(sigaci.app.config["DEBUG"])
        self.assertNotEqual(sigaci.app.config["SECRET_KEY"], "cambiar-esta-clave-en-produccion")
        self.assertGreaterEqual(len(sigaci.app.config["SECRET_KEY"]), 32)
        self.assertEqual(sigaci.app.config["HOST"], "127.0.0.1")

    def test_15_exportar_csv_por_rol(self):
        self._nueva("Luminaria Apagada", ubicacion="=1+1")
        self.assertEqual(self.entrar("ana@correo.com").get("/incidencias/exportar.csv").status_code, 403)
        r = self.entrar("admin@municipio.gob.pa").get("/incidencias/exportar.csv")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r.content_type)
        texto = r.data.decode("utf-8-sig")
        self.assertTrue(texto.startswith("Folio,"))
        self.assertIn("'=1+1", texto)                             # fórmula neutralizada
        self.assertNotIn("Ana Pérez", texto)                      # sin datos personales

    # --- notificaciones (RF07 y RF08)
    def _avisos(self, id_usuario, folio):
        with sigaci.app.app_context():
            return [a["mensaje"] for a in db.consulta(
                "SELECT mensaje FROM notificaciones WHERE id_usuario=%s AND mensaje LIKE %s",
                (id_usuario, "%" + folio + "%"))]

    def test_16_notificaciones_al_registrar_incidencia(self):
        """RF08: el funcionario del departamento recibe aviso; RF07: el ciudadano recibe su confirmación."""
        inc = self._nueva("Baches y Pavimentación")
        folio = inc["folio"]
        del_ciudadano = self._avisos(self.ciud, folio)
        del_funcionario = self._avisos(self.func, folio)
        self.assertEqual(len(del_ciudadano), 1)
        self.assertIn("registrado y asignado a " + inc["dep"], del_ciudadano[0])
        self.assertEqual(len(del_funcionario), 1)
        self.assertTrue(del_funcionario[0].startswith("Nueva incidencia asignada"))
        self.assertEqual(self._avisos(self.admin, folio), [])    # el administrador no recibe avisos de cada caso

    def test_17_notificacion_por_cambio_de_estado_y_lectura(self):
        """RF07: cada cambio de estado avisa al ciudadano; /avisos/leer deja todos como leídos."""
        inc = self._nueva("Baches y Pavimentación")
        folio = inc["folio"]
        f, c = self.entrar("luis@municipio.gob.pa"), self.entrar("ana@correo.com")
        f.post("/incidencias/%d/estado" % inc["id_incidencia"], data={"estado": "En proceso"})
        avisos = self._avisos(self.ciud, folio)
        self.assertTrue(any("cambió a: En proceso" in a for a in avisos))
        with sigaci.app.app_context():
            sin_leer = db.consulta("SELECT COUNT(*) AS n FROM notificaciones WHERE id_usuario=%s AND leida=0",
                                   (self.ciud,), uno=True)["n"]
        self.assertGreater(sin_leer, 0)
        self.assertEqual(c.post("/avisos/leer").status_code, 204)
        with sigaci.app.app_context():
            sin_leer = db.consulta("SELECT COUNT(*) AS n FROM notificaciones WHERE id_usuario=%s AND leida=0",
                                   (self.ciud,), uno=True)["n"]
        self.assertEqual(sin_leer, 0)

    # --- cierre de sesión (C-12)
    def test_18_cierre_de_sesion_solo_por_post_con_token(self):
        sigaci.app.config["CSRF_ACTIVO"] = True
        try:
            c = sigaci.app.test_client()
            c.get("/login/ciudadano")                              # crea el token de la sesión
            with c.session_transaction() as s:
                token = s["csrf"]
            c.post("/login/ciudadano", data={"correo": "ana@correo.com", "password": "Clave1234",
                                             "csrf_token": token})
            self.assertEqual(c.get("/panel").status_code, 200)     # sesión iniciada
            with c.session_transaction() as s:                     # el inicio de sesión renueva el token
                token = s["csrf"]
            self.assertEqual(c.get("/logout").status_code, 405)    # por enlace (GET) ya no se cierra
            self.assertEqual(c.get("/panel").status_code, 200)
            self.assertEqual(c.post("/logout").status_code, 400)   # POST sin token: rechazado
            self.assertEqual(c.get("/panel").status_code, 200)
            self.assertEqual(c.post("/logout", data={"csrf_token": token}).status_code, 302)
            self.assertEqual(c.get("/panel").status_code, 302)     # ya sin sesión: redirige al acceso
        finally:
            sigaci.app.config["CSRF_ACTIVO"] = False

    # --- cumplimiento de plazo (SLA, C-13)
    def test_19_cumplimiento_de_plazo_y_vencidas(self):
        base, ref = datetime(2026, 12, 1, 12, 0), datetime(2026, 12, 10, 12, 0)
        abierta = lambda dias: {"estado": "Pendiente", "fecha_registro": base, "dias_sla": dias}
        self.assertTrue(sigaci.esta_vencida(abierta(3), ref))
        self.assertFalse(sigaci.esta_vencida(abierta(10), ref))
        self.assertFalse(sigaci.esta_vencida(dict(abierta(3), estado="Resuelta"), ref))   # solo las abiertas vencen
        self.assertTrue(sigaci.cumplio_plazo(base, 3, base + timedelta(days=2)))
        self.assertFalse(sigaci.cumplio_plazo(base, 3, base + timedelta(days=4)))
        # integración: una incidencia registrada hace 90 días, aún abierta, aparece fuera de plazo
        inc = self._nueva("Luminaria Apagada")
        iid = inc["id_incidencia"]
        with sigaci.app.app_context():
            db.ejecutar("UPDATE incidencias SET fecha_registro=%s WHERE id_incidencia=%s",
                        (datetime.now() - timedelta(days=90), iid))
            db.confirmar()
            self.assertGreaterEqual(sigaci.calcular_sla("", [])["vencidas"], 1)
        adm = self.entrar("admin@municipio.gob.pa")
        self.assertIn("Fuera de plazo".encode(), adm.get("/incidencias").data)
        self.assertIn("Fuera de plazo".encode(), adm.get("/incidencias/%d" % iid).data)
        # al resolverla tarde, el cumplimiento baja del 100 %
        adm.post("/incidencias/%d/estado" % iid, data={"estado": "En proceso"})
        adm.post("/incidencias/%d/estado" % iid, data={"estado": "Resuelta"})
        with sigaci.app.app_context():
            sla = sigaci.calcular_sla("", [])
        self.assertGreaterEqual(sla["evaluadas"], 1)
        self.assertLess(sla["a_tiempo"], sla["evaluadas"])
        self.assertLess(sla["cumplimiento"], 100.0)
        self.assertIn("Resueltas dentro del plazo".encode(), adm.get("/panel").data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
