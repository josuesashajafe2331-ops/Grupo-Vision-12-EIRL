"""Crea la cuenta admin o cambia su contraseña.  Uso:  python crear_admin.py"""
import getpass
import os

os.environ["GV12_SKIP_ADMIN"] = "1"
from werkzeug.security import generate_password_hash  # noqa: E402

from app import ADMIN_EMAIL, EMAIL_RE, ahora, app, q  # noqa: E402

email = input(f"Correo del admin [{ADMIN_EMAIL}]: ").strip().lower() or ADMIN_EMAIL
if not EMAIL_RE.match(email):
    raise SystemExit("Correo no válido.")
pwd = getpass.getpass("Nueva contraseña (mínimo 8 caracteres): ")
if len(pwd) < 8 or pwd != getpass.getpass("Repite la contraseña: "):
    raise SystemExit("Las contraseñas no coinciden o son muy cortas.")
with app.app_context():
    h = generate_password_hash(pwd)
    if q("SELECT id FROM usuarios WHERE email = ?", (email,), one=True):
        q("UPDATE usuarios SET password_hash = ?, rol = 'admin', aprobado = 1 WHERE email = ?", (h, email), commit=True)
    else:
        q("INSERT INTO usuarios (nombre, email, password_hash, rol, aprobado, creado) "
          "VALUES ('Grupo Vision 12', ?, ?, 'admin', 1, ?)", (email, h, ahora()), commit=True)
    # solo puede haber un administrador: cualquier otro admin pasa a usuario normal
    q("UPDATE usuarios SET rol = 'usuario' WHERE rol = 'admin' AND email != ?", (email,), commit=True)
print("Listo. Ya puedes ingresar con", email, "(único administrador)")
