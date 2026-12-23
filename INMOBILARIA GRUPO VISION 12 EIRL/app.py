"""Grupo Vision 12 EIRL: sitio web + mensajes de contacto en base de datos + panel de administración."""
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
import smtplib
from email.message import EmailMessage
from urllib.parse import quote, urlparse

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
SITE_DIR = os.path.join(BASE_DIR, "site")
UPLOADS_DIR = os.path.join(SITE_DIR, "assets", "img", "propiedades")
INSTANCE_DIR = os.environ.get("INSTANCE_DIR") or os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
ESTADOS = ["DISPONIBLE", "EN CONSTRUCCIÓN", "PROPIEDAD DIRECTO", "VENDIDO", "EN VENTA", "RESERVADO"]
TIPOS = ["Campo", "Playa", "Ciudad", "Casa", "Departamento", "Terreno", "Local comercial"]
PRODUCTION = bool(os.environ.get("RENDER") or os.environ.get("PRODUCTION"))
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "grupovision12@hotmail.com").strip().lower()
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LIMA = timezone(timedelta(hours=-5))  # Perú no usa horario de verano
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _secret_key():
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(INSTANCE_DIR, "secret.key")
    if os.path.exists(path):
        with open(path) as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    with open(path, "w") as f:
        f.write(key)
    return key


app = Flask(__name__, static_folder=SITE_DIR, static_url_path="",
            template_folder=os.path.join(BASE_DIR, "templates"))
app.config.update(
    SECRET_KEY=_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=PRODUCTION,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=8 * 1024 * 1024,
)
if PRODUCTION:  # detrás del proxy de Render: IP y https reales
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# ---------------------------------------------------------------- base de datos
# Local: SQLite (instance/gv12.db). En la nube: PostgreSQL si existe DATABASE_URL.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]
USE_PG = DATABASE_URL.startswith("postgresql://")
SQLITE_PATH = os.path.join(INSTANCE_DIR, "gv12.db")


def _connect():
    if USE_PG:
        import psycopg2
        import psycopg2.extras
        return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
    import sqlite3
    conn = sqlite3.connect(SQLITE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def get_db():
    if "db" not in g:
        g.db = _connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def q(sql, params=(), one=False, commit=False):
    """Ejecuta una consulta con marcadores '?' (sirve en SQLite y PostgreSQL)."""
    db = get_db()
    if USE_PG:
        sql = sql.replace("?", "%s")
    cur = db.cursor()
    try:
        cur.execute(sql, params)
        rows = [dict(r) for r in cur.fetchall()] if cur.description else None
        if commit:
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close()
    if rows is None:
        return None
    return (rows[0] if rows else None) if one else rows


def ahora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def init_db():
    pk = "SERIAL PRIMARY KEY" if USE_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    stmts = [
        f"""CREATE TABLE IF NOT EXISTS usuarios (
            id {pk}, nombre TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, rol TEXT NOT NULL DEFAULT 'usuario',
            aprobado INTEGER NOT NULL DEFAULT 0, creado TEXT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS mensajes (
            id {pk}, nombre TEXT NOT NULL, email TEXT NOT NULL, telefono TEXT,
            mensaje TEXT NOT NULL, leido INTEGER NOT NULL DEFAULT 0, creado TEXT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS eventos (
            id {pk}, tipo TEXT NOT NULL, clave TEXT NOT NULL, ts BIGINT NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_eventos ON eventos (tipo, clave, ts)",
        f"""CREATE TABLE IF NOT EXISTS chat (
            id {pk}, mensaje_id INTEGER NOT NULL, autor TEXT NOT NULL,
            staff_nombre TEXT, texto TEXT NOT NULL, creado TEXT NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS idx_chat ON chat (mensaje_id, id)",
        f"""CREATE TABLE IF NOT EXISTS propiedades (
            id {pk}, nombre TEXT NOT NULL, ubicacion TEXT NOT NULL,
            telefono TEXT NOT NULL DEFAULT '',
            descripcion TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'DISPONIBLE',
            imagen TEXT NOT NULL, creado TEXT NOT NULL)""",
    ]
    conn = _connect()
    try:
        cur = conn.cursor()
        for s in stmts:
            cur.execute(s)
        conn.commit()
        for col, ddl in (
            ("token", "TEXT"),
            ("chat_nuevos", "INTEGER NOT NULL DEFAULT 0"),
            ("finalizado", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if USE_PG:
                cur.execute(f"ALTER TABLE mensajes ADD COLUMN IF NOT EXISTS {col} {ddl}")
            else:
                cur.execute("PRAGMA table_info(mensajes)")
                if col not in [r[1] for r in cur.fetchall()]:
                    cur.execute(f"ALTER TABLE mensajes ADD COLUMN {col} {ddl}")
        if USE_PG:
            cur.execute("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS sesion_v INTEGER NOT NULL DEFAULT 0")
        else:
            cur.execute("PRAGMA table_info(usuarios)")
            if "sesion_v" not in [r[1] for r in cur.fetchall()]:
                cur.execute("ALTER TABLE usuarios ADD COLUMN sesion_v INTEGER NOT NULL DEFAULT 0")
        if USE_PG:
            cur.execute("ALTER TABLE propiedades ADD COLUMN IF NOT EXISTS telefono TEXT NOT NULL DEFAULT ''")
        else:
            cur.execute("PRAGMA table_info(propiedades)")
            if "telefono" not in [r[1] for r in cur.fetchall()]:
                cur.execute("ALTER TABLE propiedades ADD COLUMN telefono TEXT NOT NULL DEFAULT ''")
        for tabla, col, ddl in (
            ("propiedades", "tipo", "TEXT NOT NULL DEFAULT ''"),
            ("propiedades", "distancia", "TEXT NOT NULL DEFAULT ''"),
            ("mensajes", "proyecto", "TEXT"),
            ("mensajes", "categoria", "TEXT NOT NULL DEFAULT 'contacto'"),
        ):
            if USE_PG:
                cur.execute(f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS {col} {ddl}")
            else:
                cur.execute(f"PRAGMA table_info({tabla})")
                if col not in [r[1] for r in cur.fetchall()]:
                    cur.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {ddl}")
        cur.execute("UPDATE usuarios SET aprobado = 1 WHERE aprobado = 0")
        conn.commit()
    finally:
        conn.close()


def ensure_admin():
    """Crea o sincroniza la cuenta admin con ADMIN_EMAIL y ADMIN_PASSWORD."""
    with app.app_context():
        admin_row = q("SELECT id, email FROM usuarios WHERE rol = 'admin' ORDER BY id LIMIT 1", one=True)
        env_email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
        env_pwd = (os.environ.get("ADMIN_PASSWORD") or "").strip()

        if admin_row:
            updates = []
            params = []
            if env_email and EMAIL_RE.match(env_email) and admin_row["email"] != env_email:
                # Si existe otro usuario con ese correo, lo eliminamos o evitamos choque
                otro = q("SELECT id FROM usuarios WHERE email = ? AND id != ?", (env_email, admin_row["id"]), one=True)
                if not otro:
                    updates.append("email = ?")
                    params.append(env_email)
            if env_pwd:
                updates.append("password_hash = ?")
                params.append(generate_password_hash(env_pwd))
            if updates:
                updates.append("sesion_v = COALESCE(sesion_v, 0) + 1")
                params.append(admin_row["id"])
                q(f"UPDATE usuarios SET {', '.join(updates)} WHERE id = ?", tuple(params), commit=True)
            return

        pwd = env_pwd
        generada = not pwd
        if generada:
            pwd = secrets.token_urlsafe(9)
        try:
            q("INSERT INTO usuarios (nombre, email, password_hash, rol, aprobado, creado) "
              "VALUES (?, ?, ?, 'admin', 1, ?)",
              ("Grupo Vision 12", ADMIN_EMAIL, generate_password_hash(pwd), ahora()), commit=True)
        except Exception:
            return
        print("\n" + "=" * 60)
        print(" CUENTA ADMIN CREADA")
        print(" Correo     :", ADMIN_EMAIL)
        print(" Contrasena :", pwd if generada else "(la de ADMIN_PASSWORD)")
        if generada:
            print(" Guardala ahora: no se vuelve a mostrar.")
            print(" Para cambiarla: python crear_admin.py")
        print("=" * 60 + "\n")


# ---------------------------------------------------------------- seguridad
CDN = "https://cdn.jsdelivr.net https://unpkg.com https://cdnjs.cloudflare.com"
CSP = ("default-src 'self'; "
       f"script-src 'self' 'unsafe-inline' {CDN}; "
       f"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com {CDN}; "
       f"font-src 'self' data: https://fonts.gstatic.com {CDN}; "
       "img-src 'self' data: https:; frame-src https://maps.google.com https://www.google.com; "
       "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'")


def es_imagen(archivo):
    """Comprueba el contenido real del archivo, no solo su extensión."""
    c = archivo.stream.read(16)
    archivo.stream.seek(0)
    return (c.startswith((b"\xff\xd8\xff", b"\x89PNG")) or c[8:12] == b"WEBP" or c[4:8] == b"ftyp")


def enviar_constancia(destinatario, tipo, numero, detalle):
    """Envía copia de la hoja de reclamación. Requiere SMTP_HOST, SMTP_USER y SMTP_PASSWORD."""
    host, usuario = os.environ.get("SMTP_HOST"), os.environ.get("SMTP_USER")
    if not host or not usuario:
        return
    m = EmailMessage()
    m["Subject"] = f"Grupo Vision 12: constancia de {tipo} N.º {numero:06d}"
    m["From"], m["To"], m["Bcc"] = usuario, destinatario, ADMIN_EMAIL
    m.set_content(f"{detalle}\n\nResponderemos en un máximo de 15 días hábiles.")
    try:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=10) as s:
            s.starttls()
            s.login(usuario, os.environ.get("SMTP_PASSWORD", ""))
            s.send_message(m)
    except Exception as e:
        app.logger.error("No se pudo enviar la constancia %s: %s", numero, type(e).__name__)


DUMMY_HASH = generate_password_hash("no-existe")


def demasiados(tipo, clave, limite, ventana):
    ahora_ts = int(time.time())
    n = q("SELECT COUNT(*) AS n FROM eventos WHERE tipo = ? AND clave = ? AND ts > ?",
          (tipo, clave, ahora_ts - ventana), one=True)["n"]
    return n >= limite


def registrar(tipo, clave):
    ahora_ts = int(time.time())
    q("DELETE FROM eventos WHERE ts < ?", (ahora_ts - 86400,))
    q("INSERT INTO eventos (tipo, clave, ts) VALUES (?, ?, ?)", (tipo, clave, ahora_ts), commit=True)


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@app.before_request
def csrf_protect():
    origen = request.headers.get("Origin")
    if request.method == "POST" and origen and urlparse(origen).netloc != request.host:
        abort(403)
    if (request.method == "POST"
            and request.path not in ("/api/contacto", "/api/reclamo")
            and not request.path.startswith("/api/chat/")
            and request.path != "/admin/propiedades/crear"):
        token = (request.form.get("csrf_token") or "").encode()
        if not token or not secrets.compare_digest(token, session.get("csrf", "").encode()):
            abort(400, "Solicitud no válida. Recarga la página e inténtalo de nuevo.")


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    resp.headers.setdefault("Content-Security-Policy", CSP)
    if PRODUCTION:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.path.startswith(("/mi-cuenta", "/admin", "/login", "/registro", "/api/chat", "/api/sesion")):
        resp.headers["Cache-Control"] = "no-store"
    return resp


def current_user():
    if "_user" not in g:
        uid = session.get("uid")
        u = q("SELECT id, nombre, email, rol, aprobado, sesion_v FROM usuarios WHERE id = ?",
              (uid,), one=True) if uid else None
        if u and int(u["sesion_v"] or 0) != int(session.get("sv", 0)):
            u = None
            session.clear()
        g._user = u
    return g._user


def es_personal(u):
    return bool(u) and u["rol"] in ("admin", "staff")


def destino(u):
    return url_for("admin_home") if es_personal(u) else "/"


def login_required(admin=False):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            u = current_user()
            if not u:
                session.clear()
                return redirect(url_for("login"))
            if u["rol"] not in ("admin", "staff"):
                abort(403)
            if admin and u["rol"] != "admin":
                abort(403)
            return fn(*a, **kw)
        return wrapper
    return deco


# ---------------------------------------------------------------- ayudas para las plantillas
def wa_link(tel, nombre=""):
    d = re.sub(r"\D", "", tel or "")
    if len(d) == 9 and d.startswith("9"):
        d = "51" + d
    if not 8 <= len(d) <= 15:
        return ""
    primero = (nombre or "").split()[0] if (nombre or "").split() else ""
    txt = f"Hola {primero}, te escribimos de Grupo Vision 12 por el mensaje que dejaste en nuestro sitio web."
    return f"https://wa.me/{d}?text={quote(txt)}"


def gmail_link(email):
    return ("https://mail.google.com/mail/?view=cm&fs=1&to=" + quote(email, safe="@")
            + "&su=" + quote("Grupo Vision 12: respuesta a tu consulta"))


@app.template_filter("fecha")
def fecha(iso):
    try:
        dt = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).astimezone(LIMA)
    except (TypeError, ValueError):
        return iso
    return f"{dt.day} {MESES[dt.month - 1]} {dt.year}, {dt:%H:%M}"


app.jinja_env.globals.update(csrf_token=csrf_token, wa_link=wa_link, gmail_link=gmail_link)


@app.context_processor
def inject():
    u = current_user()
    return {"user": u}


# ---------------------------------------------------------------- sitio y formulario de contacto
@app.get("/")
def inicio():
    return send_from_directory(SITE_DIR, "index.html")


@app.post("/api/contacto")
def api_contacto():
    f = request.form
    if f.get("website"):
        return jsonify(ok=True)
    ip = request.remote_addr or "?"
    if demasiados("contacto", ip, 5, 600):
        return jsonify(ok=False, error="Enviaste varios mensajes seguidos. Inténtalo de nuevo en unos minutos."), 429
    nombre = (f.get("nombre") or "").strip()
    email = (f.get("email") or "").strip().lower()
    telefono = (f.get("telefono") or "").strip()
    mensaje = (f.get("mensaje") or "").strip()
    proyecto = (f.get("proyecto") or "").strip()[:120]
    if proyecto and not q("SELECT id FROM propiedades WHERE nombre = ?", (proyecto,), one=True):
        proyecto = ""
    if not 2 <= len(nombre) <= 100 or len(nombre.split()) < 2:
        return jsonify(ok=False, error="Escribe tu nombre y apellidos."), 400
    if not EMAIL_RE.match(email) or len(email) > 150:
        return jsonify(ok=False, error="Escribe un correo válido."), 400
    if not re.fullmatch(r"[0-9]{6,15}", telefono):
        return jsonify(ok=False, error="Ingresa un teléfono válido (solo números, entre 6 y 15 dígitos)."), 400
    if not mensaje:
        return jsonify(ok=False, error="Escribe tu mensaje."), 400
    if len(mensaje) > 2000:
        return jsonify(ok=False, error="Tu mensaje es muy largo (máximo 2000 caracteres)."), 400
    if not f.get("privacidad"):
        return jsonify(ok=False, error="Debes aceptar la Política de Privacidad."), 400
    token = secrets.token_urlsafe(24)
    t = ahora()
    q("INSERT INTO mensajes (nombre, email, telefono, mensaje, proyecto, leido, creado, token, chat_nuevos, finalizado) "
      "VALUES (?, ?, ?, ?, ?, 0, ?, ?, 0, 0)",
      (nombre, email, telefono or None, mensaje, proyecto or None, t, token), commit=True)
    mid = q("SELECT id FROM mensajes WHERE token = ?", (token,), one=True)["id"]
    primero = nombre.split()[0]
    q("INSERT INTO chat (mensaje_id, autor, texto, creado) VALUES (?, 'cliente', ?, ?)", (mid, mensaje, t), commit=True)
    q("INSERT INTO chat (mensaje_id, autor, texto, creado) VALUES (?, 'sistema', ?, ?)",
      (mid, f"¡Hola, {primero}! Recibimos tu mensaje. Un asesor de Grupo Vision 12 se unirá a este chat "
            "en breve. Mientras tanto, puedes seguir escribiendo aquí.", t), commit=True)
    registrar("contacto", ip)
    return jsonify(ok=True, token=token, nombre=nombre)


@app.post("/api/reclamo")
def api_reclamo():
    """Libro de reclamaciones: guarda la queja o el reclamo y abre un chat con el staff."""
    f = request.form
    if f.get("website"):
        return jsonify(ok=True)
    ip = request.remote_addr or "?"
    if demasiados("reclamo", ip, 5, 600):
        return jsonify(ok=False, error="Enviaste varios mensajes seguidos. Inténtalo de nuevo en unos minutos."), 429
    nombre = (f.get("nombre") or "").strip()
    email = (f.get("email") or "").strip().lower()
    telefono = (f.get("telefono") or "").strip()
    mensaje = (f.get("mensaje") or "").strip()
    tipo = (f.get("tipo") or "").strip().lower()
    proyecto = (f.get("proyecto") or "").strip()[:120]
    if proyecto and not q("SELECT id FROM propiedades WHERE nombre = ?", (proyecto,), one=True):
        proyecto = ""
    if not 2 <= len(nombre) <= 100 or len(nombre.split()) < 2:
        return jsonify(ok=False, error="Escribe tus nombres y apellidos."), 400
    if not EMAIL_RE.match(email) or len(email) > 150:
        return jsonify(ok=False, error="Escribe un correo válido."), 400
    if not re.fullmatch(r"[0-9]{6,15}", telefono):
        return jsonify(ok=False, error="Ingresa un teléfono válido (solo números, entre 6 y 15 dígitos)."), 400
    if tipo not in ("queja", "reclamo"):
        return jsonify(ok=False, error="Elige si es una queja o un reclamo."), 400
    if not mensaje:
        return jsonify(ok=False, error="Escribe tu mensaje."), 400
    if len(mensaje) > 2000:
        return jsonify(ok=False, error="Tu mensaje es muy largo (máximo 2000 caracteres)."), 400
    if not f.get("acepto"):
        return jsonify(ok=False, error="Debes aceptar la declaración para enviar."), 400
    hoja = {k: (f.get(k) or "").strip()[:n] for k, n in
            (("documento", 20), ("domicilio", 200), ("bien", 200), ("monto", 30), ("pedido", 600), ("apoderado", 100))}
    if not all(hoja[k] for k in ("documento", "domicilio", "bien", "pedido")):
        return jsonify(ok=False, error="Completa documento, domicilio, producto o servicio y tu pedido."), 400
    mensaje = (f"Documento: {hoja['documento']}\nDomicilio: {hoja['domicilio']}\n"
               f"Producto o servicio: {hoja['bien']}\nMonto reclamado: {hoja['monto'] or '-'}\n"
               f"Padre, madre o apoderado: {hoja['apoderado'] or '-'}\nDetalle: {mensaje}\nPedido: {hoja['pedido']}")
    token = secrets.token_urlsafe(24)
    t = ahora()
    q("INSERT INTO mensajes (nombre, email, telefono, mensaje, proyecto, categoria, leido, creado, token, chat_nuevos, finalizado) "
      "VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, 0, 0)",
      (nombre, email, telefono, mensaje, proyecto or None, tipo, t, token), commit=True)
    mid = q("SELECT id FROM mensajes WHERE token = ?", (token,), one=True)["id"]
    primero = nombre.split()[0]
    q("INSERT INTO chat (mensaje_id, autor, texto, creado) VALUES (?, 'cliente', ?, ?)", (mid, mensaje, t), commit=True)
    q("INSERT INTO chat (mensaje_id, autor, texto, creado) VALUES (?, 'sistema', ?, ?)",
      (mid, f"¡Hola, {primero}! Recibimos tu {tipo} y se registró con el N.º {mid:06d}. "
            "Un asesor de Grupo Vision 12 se unirá a este chat en breve. Mientras tanto, puedes seguir escribiendo aquí.", t),
      commit=True)
    registrar("reclamo", ip)
    enviar_constancia(email, tipo, mid, f"Fecha: {fecha(t)}\nNombre: {nombre}\n{mensaje}")
    return jsonify(ok=True, token=token, nombre=nombre)


# ---------------------------------------------------------------- chat visitante <-> staff
def _chat_row(r):
    return {"id": r["id"], "autor": r["autor"], "texto": r["texto"], "ts": r["creado"],
            "staff": r["staff_nombre"] or ""}


def _conv(token):
    if not token or len(token) > 80:
        abort(404)
    row = q("SELECT id, nombre, finalizado FROM mensajes WHERE token = ?", (token,), one=True)
    if not row or int(row.get("finalizado") or 0) == 1:
        abort(404)
    return row


@app.get("/api/chat/<token>")
def api_chat_leer(token):
    conv = _conv(token)
    try:
        desde = int(request.args.get("desde", 0))
    except ValueError:
        desde = 0
    rows = q("SELECT id, autor, staff_nombre, texto, creado FROM chat "
             "WHERE mensaje_id = ? AND id > ? ORDER BY id LIMIT 200", (conv["id"], desde))
    resp = jsonify(ok=True, mensajes=[_chat_row(r) for r in rows])
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/api/chat/<token>")
def api_chat_enviar(token):
    conv = _conv(token)
    texto = ((request.get_json(silent=True) or {}).get("texto") or "").strip()
    if not texto:
        return jsonify(ok=False, error="Escribe un mensaje."), 400
    if len(texto) > 1000:
        return jsonify(ok=False, error="El mensaje es demasiado largo (máximo 1000 caracteres)."), 400
    if demasiados("chat", token, 30, 600):
        return jsonify(ok=False, error="Estás escribiendo muy rápido. Espera un momento."), 429
    q("INSERT INTO chat (mensaje_id, autor, texto, creado) VALUES (?, 'cliente', ?, ?)",
      (conv["id"], texto, ahora()), commit=True)
    q("UPDATE mensajes SET chat_nuevos = chat_nuevos + 1, leido = 0 WHERE id = ?", (conv["id"],), commit=True)
    registrar("chat", token)
    return jsonify(ok=True)


@app.post("/api/chat/<token>/finalizar")
def api_chat_finalizar(token):
    """Marca el chat como finalizado para que deje de aparecer en la administración."""
    if not token or len(token) > 80:
        return jsonify(ok=True)
    row = q("SELECT id, categoria FROM mensajes WHERE token = ?", (token,), one=True)
    if row and row["categoria"] not in ("queja", "reclamo"):
        q("UPDATE mensajes SET finalizado = 1, chat_nuevos = 0, leido = 1 WHERE id = ?",
          (row["id"],), commit=True)
    return jsonify(ok=True)


# ---------------------------------------------------------------- propiedades (público + admin)
@app.get("/api/propiedades")
def api_propiedades():
    rows = q("SELECT id, nombre, ubicacion, tipo, distancia, telefono, descripcion, estado, imagen "
             "FROM propiedades ORDER BY id DESC")
    return jsonify(ok=True, propiedades=rows)


@app.get("/admin/propiedades")
@login_required(admin=True)
def admin_propiedades():
    rows = q("SELECT * FROM propiedades ORDER BY id DESC")
    return render_template("admin_propiedades.html", propiedades=rows, active="propiedades",
                           estados=ESTADOS, tipos=TIPOS)


@app.post("/admin/propiedades/crear")
@login_required(admin=True)
def admin_propiedades_crear():
    token = (request.form.get("csrf_token") or "").encode()
    if not token or not secrets.compare_digest(token, session.get("csrf", "").encode()):
        abort(400, "Solicitud no válida. Recarga la página e inténtalo de nuevo.")

    nombre = (request.form.get("referencia") or "").strip()
    ubicacion = (request.form.get("ubicacion") or "").strip()
    telefono = (request.form.get("telefono") or "").strip()
    descripcion = (request.form.get("descripcion") or "").strip()
    estado = (request.form.get("estado") or "DISPONIBLE").strip().upper()
    tipo = (request.form.get("tipo") or "").strip()
    distancia = (request.form.get("distancia") or "").strip()
    archivo = request.files.get("imagen")

    if estado not in ESTADOS:
        estado = "DISPONIBLE"
    if tipo not in TIPOS:
        flash("Selecciona el tipo de propiedad.", "error")
        return redirect(url_for("admin_propiedades"))

    if not nombre or not ubicacion or not telefono or not descripcion:
        flash("Completa la propiedad de referencia, la ubicación, el teléfono y la descripción.", "error")
        return redirect(url_for("admin_propiedades"))

    if not re.fullmatch(r"[0-9]{6,15}", telefono):
        flash("El teléfono debe contener solo números (entre 6 y 15 dígitos).", "error")
        return redirect(url_for("admin_propiedades"))

    if not archivo or not archivo.filename:
        flash("Selecciona una imagen para la propiedad.", "error")
        return redirect(url_for("admin_propiedades"))

    ext = os.path.splitext(secure_filename(archivo.filename))[1].lower()
    if ext not in ALLOWED_EXT or not es_imagen(archivo):
        flash("Formato de imagen no válido (usa JPG, PNG, WEBP o AVIF).", "error")
        return redirect(url_for("admin_propiedades"))

    filename = f"prop_{secrets.token_hex(8)}{ext}"
    archivo.save(os.path.join(UPLOADS_DIR, filename))
    ruta_web = f"assets/img/propiedades/{filename}"

    q("INSERT INTO propiedades (nombre, ubicacion, tipo, distancia, telefono, descripcion, estado, imagen, creado) "
      "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
      (nombre[:120], ubicacion[:120], tipo, distancia[:40], telefono[:30], descripcion[:500], estado, ruta_web, ahora()),
      commit=True)
    flash("Propiedad publicada correctamente.", "ok")
    return redirect(url_for("admin_propiedades"))


@app.route("/admin/propiedades/<int:pid>/editar", methods=["GET", "POST"])
@login_required(admin=True)
def admin_propiedades_editar(pid):
    prop = q("SELECT * FROM propiedades WHERE id = ?", (pid,), one=True)
    if not prop:
        abort(404)
    if request.method == "POST":
        f = request.form
        nombre = (f.get("referencia") or "").strip()
        ubicacion = (f.get("ubicacion") or "").strip()
        telefono = (f.get("telefono") or "").strip()
        descripcion = (f.get("descripcion") or "").strip()
        distancia = (f.get("distancia") or "").strip()
        tipo = (f.get("tipo") or "").strip()
        estado = (f.get("estado") or "").strip().upper()
        archivo = request.files.get("imagen")
        error = None
        if not nombre or not ubicacion or not telefono or not descripcion:
            error = "Completa la propiedad de referencia, la ubicación, el teléfono y la descripción."
        elif not re.fullmatch(r"[0-9]{6,15}", telefono):
            error = "El teléfono debe contener solo números (entre 6 y 15 dígitos)."
        elif tipo not in TIPOS:
            error = "Selecciona el tipo de propiedad."
        elif estado not in ESTADOS:
            error = "Selecciona el estado de la propiedad."
        nueva_ruta = None
        if not error and archivo and archivo.filename:
            ext = os.path.splitext(secure_filename(archivo.filename))[1].lower()
            if ext not in ALLOWED_EXT or not es_imagen(archivo):
                error = "Formato de imagen no válido (usa JPG, PNG, WEBP o AVIF)."
            else:
                filename = f"prop_{secrets.token_hex(8)}{ext}"
                archivo.save(os.path.join(UPLOADS_DIR, filename))
                nueva_ruta = f"assets/img/propiedades/{filename}"
        if error:
            flash(error, "error")
            prop.update(nombre=nombre, ubicacion=ubicacion, telefono=telefono, descripcion=descripcion,
                        distancia=distancia, tipo=tipo, estado=estado)
            return render_template("admin_propiedad_editar.html", p=prop, estados=ESTADOS, tipos=TIPOS,
                                   active="propiedades"), 400
        q("UPDATE propiedades SET nombre = ?, ubicacion = ?, tipo = ?, distancia = ?, telefono = ?, "
          "descripcion = ?, estado = ?, imagen = ? WHERE id = ?",
          (nombre[:120], ubicacion[:120], tipo, distancia[:40], telefono[:30], descripcion[:500], estado,
           nueva_ruta or prop["imagen"], pid), commit=True)
        if nueva_ruta:  # se reemplazó la foto: borra la anterior
            vieja = os.path.join(SITE_DIR, prop["imagen"].replace("/", os.sep))
            if os.path.isfile(vieja):
                try:
                    os.remove(vieja)
                except OSError:
                    pass
        flash("Propiedad actualizada correctamente.", "ok")
        return redirect(url_for("admin_propiedades"))
    return render_template("admin_propiedad_editar.html", p=prop, estados=ESTADOS, tipos=TIPOS,
                           active="propiedades")


@app.post("/admin/propiedades/<int:pid>/eliminar")
@login_required(admin=True)
def admin_propiedades_eliminar(pid):
    prop = q("SELECT imagen FROM propiedades WHERE id = ?", (pid,), one=True)
    if prop:
        img_path = os.path.join(SITE_DIR, prop["imagen"].replace("/", os.sep))
        if os.path.exists(img_path):
            try:
                os.remove(img_path)
            except OSError:
                pass
        q("DELETE FROM propiedades WHERE id = ?", (pid,), commit=True)
        flash("Propiedad eliminada.", "ok")
    return redirect(url_for("admin_propiedades"))


# ---------------------------------------------------------------- login / registro
@app.route("/login", methods=["GET", "POST"])
def login():
    u = current_user()
    if u:
        return redirect(destino(u))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()[:150]
        pwd = request.form.get("password") or ""
        ip = request.remote_addr or "?"
        if demasiados("login_ip", ip, 15, 900) or demasiados("login_em", email, 6, 900):
            flash("Demasiados intentos. Espera unos minutos e inténtalo otra vez.", "error")
            return render_template("login.html", email=email), 429
        row = q("SELECT * FROM usuarios WHERE email = ?", (email,), one=True)
        ok = check_password_hash(row["password_hash"] if row else DUMMY_HASH, pwd)
        if not (row and ok):
            registrar("login_ip", ip)
            registrar("login_em", email)
            flash("Correo o contraseña incorrectos.", "error")
            return render_template("login.html", email=email), 401
        session.clear()
        session.permanent = True
        session["uid"] = row["id"]
        session["sv"] = int(row["sesion_v"] or 0)
        session["csrf"] = secrets.token_urlsafe(32)
        return redirect(destino(row))
    return render_template("login.html", email="")


@app.route("/registro", methods=["GET", "POST"])
def registro():
    u = current_user()
    if u:
        return redirect(destino(u))
    if request.method == "POST":
        f = request.form
        nombre = (f.get("nombre") or "").strip()
        email = (f.get("email") or "").strip().lower()
        p1, p2 = f.get("password") or "", f.get("password2") or ""
        ip = request.remote_addr or "?"
        err = None
        if not 2 <= len(nombre) <= 80:
            err = "Escribe tu nombre completo."
        elif not EMAIL_RE.match(email) or len(email) > 150:
            err = "Escribe un correo válido."
        elif not 8 <= len(p1) <= 128:
            err = "La contraseña debe tener entre 8 y 128 caracteres."
        elif not f.get("privacidad"):
            err = "Debes aceptar la Política de Privacidad y los Términos."
        elif p1.lower() in ("12345678", "123456789", "password", "contraseña", "qwerty123") or p1.lower() == email:
            err = "Elige una contraseña menos fácil de adivinar."
        elif p1 != p2:
            err = "Las contraseñas no coinciden."
        elif demasiados("registro", ip, 5, 3600):
            err = "Demasiados registros desde esta conexión. Inténtalo más tarde."
        elif q("SELECT id FROM usuarios WHERE email = ?", (email,), one=True):
            err = "Ese correo ya tiene una cuenta."
        if not err:
            try:
                q("INSERT INTO usuarios (nombre, email, password_hash, rol, aprobado, creado) "
                  "VALUES (?, ?, ?, 'usuario', 1, ?)",
                  (nombre, email, generate_password_hash(p1), ahora()), commit=True)
            except Exception:
                err = "No se pudo crear la cuenta. Inténtalo de nuevo."
        if err:
            flash(err, "error")
            return render_template("registro.html", nombre=nombre, email=email), 400
        registrar("registro", ip)
        nuevo = q("SELECT id FROM usuarios WHERE email = ?", (email,), one=True)
        session.clear()
        session.permanent = True
        session["uid"] = nuevo["id"]
        session["sv"] = 0
        session["csrf"] = secrets.token_urlsafe(32)
        return redirect("/")
    return render_template("registro.html", nombre="", email="")


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.get("/api/sesion")
def api_sesion():
    u = current_user()
    resp = jsonify(logged=bool(u), panel=es_personal(u), email=u["email"] if u else "",
                   csrf=csrf_token() if u else "")
    resp.headers["Cache-Control"] = "no-store"
    return resp


# ---------------------------------------------------------------- legal y datos personales
@app.get("/<any(privacidad, cookies, terminos):pagina>")
def legal(pagina):
    return render_template("legal.html", pagina=pagina, email=ADMIN_EMAIL,
                           ruc=os.environ.get("RUC", "[COMPLETAR RUC]"))


@app.route("/mi-cuenta", methods=["GET", "POST"])
def mi_cuenta():
    u = current_user()
    if not u:
        return redirect(url_for("login"))
    if request.method == "POST":
        row = q("SELECT password_hash FROM usuarios WHERE id = ?", (u["id"],), one=True)
        if demasiados("baja", str(u["id"]), 5, 900):
            flash("Demasiados intentos. Espera unos minutos.", "error")
        elif u["rol"] == "admin":
            flash("La cuenta de administrador no se puede eliminar desde aquí.", "error")
        elif not check_password_hash(row["password_hash"], request.form.get("password") or ""):
            registrar("baja", str(u["id"]))
            flash("Contraseña incorrecta.", "error")
        else:
            q("DELETE FROM usuarios WHERE id = ?", (u["id"],), commit=True)
            session.clear()
            return redirect("/")
    return render_template("mi_cuenta.html")


def _filtro():
    f = request.form.get("f") or request.args.get("f") or "todos"
    return f if f in ("todos", "nuevos", "leidos") else "todos"


@app.get("/admin")
@login_required()
def admin_home():
    return redirect(url_for("mensajes"))


def _datos_mensajes():
    f = _filtro()
    where = {
        "todos": "WHERE COALESCE(finalizado, 0) = 0",
        "nuevos": "WHERE COALESCE(finalizado, 0) = 0 AND leido = 0",
        "leidos": "WHERE COALESCE(finalizado, 0) = 0 AND leido = 1",
    }[f]
    rows = q(f"SELECT * FROM mensajes {where} ORDER BY id DESC LIMIT 200")
    st = q("SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN leido = 0 THEN 1 ELSE 0 END), 0) AS nuevos "
           "FROM mensajes WHERE COALESCE(finalizado, 0) = 0", one=True)
    return dict(mensajes=rows, f=f, total=int(st["total"]), nuevos=int(st["nuevos"]))


@app.get("/admin/mensajes")
@login_required()
def mensajes():
    return render_template("admin_mensajes.html", active="mensajes", **_datos_mensajes())


@app.get("/admin/mensajes/lista")
@login_required()
def mensajes_lista():
    resp = app.make_response(render_template("_mensajes_lista.html", **_datos_mensajes()))
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _conv_admin(mid):
    m = q("SELECT * FROM mensajes WHERE id = ? AND COALESCE(finalizado, 0) = 0", (mid,), one=True)
    if not m:
        abort(404)
    return m


@app.get("/admin/chat/<int:mid>")
@login_required()
def admin_chat(mid):
    m = _conv_admin(mid)
    rows = q("SELECT id, autor, staff_nombre, texto, creado FROM chat WHERE mensaje_id = ? ORDER BY id", (mid,))
    q("UPDATE mensajes SET chat_nuevos = 0, leido = 1 WHERE id = ?", (mid,), commit=True)
    return render_template("admin_chat.html", m=m, chat=[_chat_row(r) for r in rows],
                           active="mensajes")


@app.get("/admin/chat/<int:mid>/nuevos")
@login_required()
def admin_chat_nuevos(mid):
    _conv_admin(mid)
    try:
        desde = int(request.args.get("desde", 0))
    except ValueError:
        desde = 0
    rows = q("SELECT id, autor, staff_nombre, texto, creado FROM chat "
             "WHERE mensaje_id = ? AND id > ? ORDER BY id LIMIT 200", (mid, desde))
    if rows:
        q("UPDATE mensajes SET chat_nuevos = 0 WHERE id = ?", (mid,), commit=True)
    resp = jsonify(ok=True, mensajes=[_chat_row(r) for r in rows])
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/admin/chat/<int:mid>/responder")
@login_required()
def admin_chat_responder(mid):
    _conv_admin(mid)
    texto = (request.form.get("texto") or "").strip()
    if not texto or len(texto) > 1000:
        return jsonify(ok=False, error="Escribe una respuesta de hasta 1000 caracteres."), 400
    q("INSERT INTO chat (mensaje_id, autor, staff_nombre, texto, creado) VALUES (?, 'staff', ?, ?, ?)",
      (mid, current_user()["nombre"], texto, ahora()), commit=True)
    return jsonify(ok=True)


@app.post("/admin/mensajes/<int:mid>/leido")
@login_required()
def mensaje_leido(mid):
    q("UPDATE mensajes SET leido = 1 - leido WHERE id = ?", (mid,), commit=True)
    return redirect(url_for("mensajes", f=_filtro()))


@app.post("/admin/mensajes/<int:mid>/eliminar")
@login_required(admin=True)
def mensaje_eliminar(mid):
    m = q("SELECT categoria FROM mensajes WHERE id = ?", (mid,), one=True)
    if m and m["categoria"] in ("queja", "reclamo"):
        flash("Las hojas de reclamación deben conservarse al menos 2 años.", "error")
        return redirect(url_for("mensajes", f=_filtro()))
    q("DELETE FROM chat WHERE mensaje_id = ?", (mid,), commit=True)
    q("DELETE FROM mensajes WHERE id = ?", (mid,), commit=True)
    flash("Mensaje eliminado.", "ok")
    return redirect(url_for("mensajes", f=_filtro()))


init_db()
if not os.environ.get("GV12_SKIP_ADMIN"):
    ensure_admin()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
