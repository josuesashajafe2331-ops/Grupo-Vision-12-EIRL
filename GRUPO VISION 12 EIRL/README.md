# Grupo Vision 12 EIRL: sitio web + panel de administración

Sitio en HTML/CSS/JS (carpeta `site/`) servido por **Flask** (Python). Los mensajes del formulario
"Contacto" se guardan en una base de datos y el personal los ve en un panel con login.

## Abrirlo en tu computadora (Windows)
1. Instala Python 3.10 o superior (marca "Add Python to PATH").
2. Abre una terminal **dentro de esta carpeta** (donde está `app.py`) y ejecuta:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```
3. Abre http://127.0.0.1:5000

La **primera vez** que corre, la terminal muestra el correo y la contraseña de la cuenta admin
(se genera al azar y no se vuelve a mostrar). Para elegir o cambiar la contraseña: `python crear_admin.py`.

> Si `pip install` falla con `psycopg2-binary`, borra esa línea de `requirements.txt`: solo se necesita con PostgreSQL.

## Panel de administración
- Entra en `/login` (también está el enlace "Ingresar" en el menú del sitio).
- **Crear cuenta** (`/registro`): la cuenta queda *pendiente* hasta que el admin la apruebe en la pestaña **Usuarios**.
- **Staff**: una sola opción, **Mensajes** (ver, filtrar y marcar como leído; responder por correo o WhatsApp).
- **Admin**: además puede aprobar/desactivar/eliminar cuentas y eliminar mensajes.

- **Cerrar la sesión de alguien a la fuerza**: `python cerrar_sesion_usuario.py correo@ejemplo.com` (no borra la cuenta; en la nube define antes `DATABASE_URL`).

## Subir a GitHub
`.gitignore` ya excluye `instance/` (base de datos con datos personales) y `.env`. No subas contraseñas.

## Publicar en Render
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Variables de entorno: `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` y `DATABASE_URL` (PostgreSQL de Render).
  Sin `DATABASE_URL` se usa SQLite, que en el plan gratis de Render se borra en cada despliegue.

## Legal y seguridad
Variables nuevas en Render: `RUC`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` (sin SMTP no se envía la copia del reclamo).
