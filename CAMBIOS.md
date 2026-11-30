# Registro de cambios (Gestión de configuración)

Completar **Responsable** y **Commit** con los datos reales del equipo (los demás campos describen lo que se hizo).

| ID | Fecha | Responsable | Elemento | Motivo | Resultado | Commit |
|----|-------|-------------|----------|--------|-----------|--------|
| C-01 | 2026-11-29 | (nombre) | `app.py`, `templates/acceso.html`, `templates/login.html` | Un solo login para todos los roles; se pidió acceso separado para ciudadanos, funcionarios y administradores | 3 portales (`/login/<rol>`); cuenta en portal equivocado rechazada (HTTP 403). Pruebas 05b y 05c | (hash) |
| C-02 | 2026-11-29 | (nombre) | `validators.py`, `app.py`, `static/js/app.js` | La regla anterior aceptaba claves como `abcdefg1` | Reglas: 8-64, mayúscula, minúscula, número, sin espacios, sin correo/nombre. Verificación en navegador y servidor. Pruebas 02b y 02c | (hash) |
| C-03 | 2026-11-29 | (nombre) | `app.py` (`_bloqueado`) | No había límite de intentos de acceso (riesgo de adivinar claves) | Bloqueo de 10 min tras 5 fallos por correo. Prueba 05d | (hash) |
| C-04 | 2026-11-29 | (nombre) | `static/css/style.css`, `templates/*.html` | Uso en móvil y tablet: botones pequeños, texto que provoca zoom en iOS, tablas que no caben | Diseño móvil/tablet/laptop; objetivos táctiles >= 44 px; tablas como tarjetas en teléfono; sin desbordes horizontales (Playwright) | (hash) |
| C-05 | 2026-11-29 | (nombre) | `static/css/style.css` (color de botones naranja) | Texto blanco sobre #f97316 tenía contraste 2.8:1 | Color #c2410c, contraste 5.18:1 (mínimo WCAG AA: 4.5:1) | (hash) |
| C-06 | 2026-11-29 | (nombre) | `app.py`, `config.py` | Con `debug=True` y `host=0.0.0.0` cualquier equipo de la red podía ejecutar código en el servidor; la clave de sesión era pública | Debug apagado y bloqueado fuera de 127.0.0.1; host por defecto 127.0.0.1; clave aleatoria en `instance/secret.key`; servidor `waitress`. Prueba 14 | (hash) |
| C-07 | 2026-11-29 | (nombre) | `app.py`, `templates/*.html`, `static/js/app.js` | Sin protección CSRF: un sitio externo podía enviar formularios en nombre de un usuario con sesión | Token por sesión en los 9 formularios POST y en la petición de avisos; 400 si falta o es falso. Prueba 12 | (hash) |
| C-08 | 2026-11-29 | (nombre) | `app.py` (`guardar_foto`) | Solo se validaba la extensión: un archivo cualquiera renombrado a `.png` se aceptaba | Se verifica el contenido real (PNG/JPG/WEBP) y se guarda con la extensión real. Prueba 13 | (hash) |
| C-09 | 2026-11-29 | (nombre) | `app.py`, `schema.sql` (`intentos_login`) | El bloqueo de intentos se guardaba en memoria y se perdía al reiniciar | Intentos en MySQL con limpieza diaria. Prueba 05d actualizada | (hash) |
| C-10 | 2026-11-29 | (nombre) | `app.py` (`exportar_csv`), `templates/panel.html` | RF09 incompleto: no se podían exportar los reportes | CSV por rol (sin datos personales y con fórmulas neutralizadas). Prueba 15 | (hash) |
