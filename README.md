# SIGACI v4.1 – Sistema Inteligente de Gestión y Atención Ciudadana
Municipio de Penonomé · Flask + MySQL + HTML/CSS/JavaScript (Leaflet + OpenStreetMap)

## Requisitos
- Python 3.10 o superior
- MySQL 8 (o MariaDB / XAMPP) encendido en el puerto 3306
- Internet solo para el mapa y las tipografías (el sistema funciona sin ellos)

## Instalación y ejecución
1. Encender MySQL (en XAMPP: botón *Start* en MySQL).
2. Si su usuario `root` tiene clave, escribirla en `config.py` (`DB_PASSWORD`) o definir `SIGACI_DB_PASSWORD`.
3. En una terminal dentro de esta carpeta:
   ```
   pip install -r requirements.txt
   python app.py
   ```
   El servidor de producción `waitress` se usa automáticamente. Por seguridad solo escucha en este equipo (`127.0.0.1`).
   La base de datos `sigaci`, las tablas y el catálogo de departamentos y categorías se crean solas.
4. Abrir http://127.0.0.1:5000. **La primera vez** el sistema pide crear la cuenta del administrador.
5. Como administrador, registrar funcionarios en *Administración → Usuarios*. Los ciudadanos se registran solos.

Desde un celular o tablet en la misma red Wi-Fi: iniciar con `SIGACI_HOST=0.0.0.0` (Windows PowerShell: `$env:SIGACI_HOST="0.0.0.0"; python app.py`)
y abrir `http://IP-DE-LA-PC:5000`.

## Configuración (variables de entorno)
| Variable | Para qué sirve | Por defecto |
|---|---|---|
| `SIGACI_DB_USER` / `SIGACI_DB_PASSWORD` | Usuario y clave de MySQL | `root` / vacía |
| `SIGACI_SECRET_KEY` | Clave que firma las sesiones | Se genera al azar y se guarda en `instance/secret.key` |
| `SIGACI_HOST` / `SIGACI_PORT` | Dirección y puerto | `127.0.0.1` / `5000` |
| `SIGACI_HTTPS` | `1` si se sirve con HTTPS (cookie segura) | `0` |
| `SIGACI_DEBUG` | `1` solo para desarrollo (solo funciona en 127.0.0.1) | `0` |

### Usuario propio de MySQL (recomendado para la entrega)
Entrar a MySQL como `root` y ejecutar (cambiar la clave):
```sql
CREATE USER 'sigaci'@'localhost' IDENTIFIED BY 'CambiarEstaClave123';
GRANT ALL PRIVILEGES ON sigaci.* TO 'sigaci'@'localhost';
GRANT ALL PRIVILEGES ON sigaci_test.* TO 'sigaci'@'localhost';
FLUSH PRIVILEGES;
```
Luego iniciar con `SIGACI_DB_USER=sigaci` y `SIGACI_DB_PASSWORD=CambiarEstaClave123`. Como ese usuario no puede crear la base `sigaci`
por sí solo, la primera vez se debe crear con `CREATE DATABASE sigaci CHARACTER SET utf8mb4;` desde `root`.

## Tres accesos independientes (v3.0)
| Acceso | Dirección | Quién entra |
|---|---|---|
| Portal ciudadano | `/login/ciudadano` | Ciudadanos (con registro propio) |
| Portal de funcionarios | `/login/funcionario` | Funcionarios y Alcaldía (cuentas creadas por el administrador) |
| Portal de administración | `/login/administrador` | Administrador |

La pantalla `/acceso` deja elegir. Si una cuenta intenta entrar por el portal equivocado, el sistema lo rechaza
y le indica el correcto. Tras 5 intentos fallidos con un mismo correo, ese correo se bloquea 10 minutos.

## Seguridad incluida (v4.0)
- Protección CSRF: todos los formularios POST llevan un token de sesión; sin token válido el servidor responde 400.
- El bloqueo por intentos fallidos se guarda en MySQL (tabla `intentos_login`) y sobrevive a reinicios.
- Las fotos se validan por su contenido real (PNG, JPG o WEBP), no solo por la extensión; se guardan con nombre aleatorio.
- Clave de sesión aleatoria (nunca una clave pública fija), cookie `HttpOnly` y `SameSite=Lax`, cabeceras `nosniff`, `X-Frame-Options` y `Referrer-Policy`.
- Cierre de sesión solo por POST con token CSRF (un enlace externo no puede cerrar la sesión).
- Modo debug apagado por defecto y bloqueado fuera de `127.0.0.1`.
- Control de acceso por rol en el servidor (no solo botones ocultos) y alcance por departamento.

## Reglas de contraseña (se verifican en el navegador y de nuevo en el servidor)
8 a 64 caracteres · una mayúscula · una minúscula · un número · sin espacios · no contener el correo ni el nombre.
Mientras se escribe aparece la lista de reglas con su estado y un medidor de fortaleza.

## Diseño adaptable
Probado en tres anchos: móvil (390 px), tablet (820 px) y laptop (1440 px). En móvil y tablet el menú es un panel
desplegable; las tablas se muestran como tarjetas en teléfono; botones y campos miden al menos 44 px.

## Funciones incluidas en la oferta
1. Registro e inicio de sesión por roles, con correo y contraseña validados (RF01, RF02).
2. Reporte de incidencias con mapa, foto y asignación automática de departamento (RF03, RF04).
3. Seguimiento con historial, cambio de estado, evidencia y avisos internos (RF05–RF08).
4. Panel de indicadores para funcionarios, alcaldía y administración, con descarga de incidencias en CSV para Excel (RF09), porcentaje de incidencias resueltas dentro del plazo y marca «Fuera de plazo» en las abiertas vencidas.
5. Administración de usuarios, departamentos y categorías (RF10).

## Fuera de esta versión
SMS o correos reales, recuperación de contraseña (requiere un servidor de correo), reportes en PDF, app nativa,
HTTPS propio (se recomienda un proxy como Nginx o Caddy con certificado),
política de seguridad de contenido (CSP).

## Pruebas
- `python tests.py` → 24 pruebas automáticas (usa la base `sigaci_test`, que se recrea en cada ejecución).
- `herramientas/datos_demo.py` + `herramientas/pruebas_ui.py` → datos de demostración y capturas en 3 tamaños
  con Playwright (`pip install playwright` y `playwright install chromium`). Las capturas salen en `evidencias/capturas/`.
