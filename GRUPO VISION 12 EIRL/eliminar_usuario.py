"""Elimina una cuenta de usuario.  Uso:  python eliminar_usuario.py josuegalindez6771
Acepta el correo completo o solo lo que va antes de la @.
Local usa instance/gv12.db; en la nube define DATABASE_URL (la de Render) antes de ejecutarlo.
No deja el sitio sin administrador: se niega a borrar al único admin que quede."""
import os
import sys

os.environ["GV12_SKIP_ADMIN"] = "1"
from app import app, q  # noqa: E402

if len(sys.argv) != 2:
    raise SystemExit("Uso: python eliminar_usuario.py <correo o usuario>")
buscado = sys.argv[1].strip().lower()

with app.app_context():
    filas = q("SELECT id, nombre, email, rol FROM usuarios WHERE email = ? OR email LIKE ?",
              (buscado, buscado + "@%"))
    if not filas:
        raise SystemExit(f"No existe ninguna cuenta que coincida con '{buscado}'.")
    if len(filas) > 1:
        print("Hay varias coincidencias, escribe el correo completo:")
        for f in filas:
            print(f"  {f['email']} ({f['rol']})")
        raise SystemExit(1)
    u = filas[0]
    if u["rol"] == "admin":
        n = q("SELECT COUNT(*) AS n FROM usuarios WHERE rol = 'admin'", one=True)["n"]
        if int(n) <= 1:
            raise SystemExit("Es el único administrador: no se elimina para no dejar el sitio sin admin.")
    print(f"Se va a eliminar: {u['nombre']} <{u['email']}> (rol: {u['rol']})")
    if input("Escribe SI para confirmar: ").strip().upper() != "SI":
        raise SystemExit("Cancelado.")
    q("DELETE FROM usuarios WHERE id = ?", (u["id"],), commit=True)
    print("Cuenta eliminada.")
