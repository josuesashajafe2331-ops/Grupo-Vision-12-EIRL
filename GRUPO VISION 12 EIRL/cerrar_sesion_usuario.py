"""Cierra TODAS las sesiones abiertas de una cuenta (en cualquier dispositivo).
Uso:  python cerrar_sesion_usuario.py josuegalindez6771@gmail.com
Acepta el correo completo o solo lo que va antes de la @.
Local usa instance/gv12.db; en la nube define DATABASE_URL (la de Render) antes de ejecutarlo.
La cuenta NO se borra: solo tendrá que volver a iniciar sesión."""
import os
import sys

os.environ["GV12_SKIP_ADMIN"] = "1"
from app import app, q  # noqa: E402

if len(sys.argv) != 2:
    raise SystemExit("Uso: python cerrar_sesion_usuario.py <correo o usuario>")
buscado = sys.argv[1].strip().lower()

with app.app_context():
    filas = q("SELECT id, nombre, email FROM usuarios WHERE email = ? OR email LIKE ?",
              (buscado, buscado + "@%"))
    if not filas:
        raise SystemExit(f"No existe ninguna cuenta que coincida con '{buscado}'.")
    if len(filas) > 1:
        print("Hay varias coincidencias, escribe el correo completo:")
        for f in filas:
            print(f"  {f['email']}")
        raise SystemExit(1)
    u = filas[0]
    q("UPDATE usuarios SET sesion_v = sesion_v + 1 WHERE id = ?", (u["id"],), commit=True)
    print(f"Sesiones cerradas para {u['nombre']} <{u['email']}>.")
