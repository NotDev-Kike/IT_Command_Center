import base64
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def _database_path(is_frozen=None, executable=None, local_app_data=None):
    if is_frozen is None:
        is_frozen = getattr(sys, "frozen", False)
    if not is_frozen:
        return Path(__file__).with_name("it_data.db")

    executable_path = Path(executable or sys.executable).resolve()
    app_data = Path(
        local_app_data or os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    )
    data_directory = app_data / "ITCommandCenter"
    data_directory.mkdir(parents=True, exist_ok=True)
    database_path = data_directory / "it_data.db"

    if not database_path.exists():
        legacy_locations = (
            executable_path.parent / "it_data.db",
            executable_path.parent.parent / "it_data.db",
        )
        for legacy_path in legacy_locations:
            if legacy_path.is_file() and legacy_path.resolve() != database_path.resolve():
                shutil.copy2(legacy_path, database_path)
                break

    return database_path


DB_NAME = _database_path()
_VAULT_ITERATIONS = 600_000
_VAULT_CHECK = b"IT Command Center vault check"


def conectar():
    return sqlite3.connect(DB_NAME)


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _execute(query, params=()):
    conn = conectar()
    try:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _execute_batch(statements):
    conn = conectar()
    try:
        for query, params in statements:
            conn.execute(query, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _fetchall(query, params=()):
    conn = conectar()
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def _ensure_columns(conn, table, columns):
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def inicializar_bd():
    conn = conectar()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tareas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                prioridad TEXT,
                estado TEXT DEFAULT 'Pendiente',
                fecha TEXT
            );
            CREATE TABLE IF NOT EXISTS agenda (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                fecha_hora TEXT NOT NULL,
                detalle TEXT NOT NULL DEFAULT '',
                creado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS inventario (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tipo TEXT,
                serial TEXT UNIQUE,
                asignado_a TEXT,
                campana TEXT,
                estado TEXT
            );
            CREATE TABLE IF NOT EXISTS incidencias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT,
                campana TEXT,
                detalle TEXT,
                solucion TEXT
            );
            CREATE TABLE IF NOT EXISTS bitacora (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                area TEXT NOT NULL,
                detalle TEXT NOT NULL,
                solucion TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                descripcion TEXT NOT NULL DEFAULT '',
                solicitante TEXT NOT NULL DEFAULT '',
                prioridad TEXT NOT NULL DEFAULT 'Media',
                estado TEXT NOT NULL DEFAULT 'Abierto',
                asignado_a TEXT NOT NULL DEFAULT '',
                creado_en TEXT NOT NULL,
                actualizado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS documentacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                categoria TEXT NOT NULL DEFAULT '',
                contenido TEXT NOT NULL DEFAULT '',
                creado_en TEXT NOT NULL,
                actualizado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS credenciales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                servicio TEXT NOT NULL,
                payload_cifrado TEXT NOT NULL,
                actualizado_en TEXT NOT NULL
            );
        """)
        _ensure_columns(conn, "tareas", {"vencimiento": "TEXT NOT NULL DEFAULT ''"})
        _ensure_columns(conn, "inventario", {
            "modelo": "TEXT NOT NULL DEFAULT ''",
            "ubicacion": "TEXT NOT NULL DEFAULT ''",
            "notas": "TEXT NOT NULL DEFAULT ''",
        })
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def agregar_tarea(titulo, prioridad, vencimiento=""):
    fecha = _now()
    return _execute(
        "INSERT INTO tareas (titulo, prioridad, fecha, vencimiento) VALUES (?, ?, ?, ?)",
        (titulo, prioridad, fecha, vencimiento),
    )


def obtener_tareas():
    return _fetchall(
        "SELECT id, titulo, prioridad, estado, fecha, vencimiento "
        "FROM tareas ORDER BY estado = 'Completado', id DESC"
    )


def completar_tarea(tarea_id):
    _execute("UPDATE tareas SET estado = 'Completado' WHERE id = ?", (tarea_id,))


def agregar_evento_agenda(titulo, fecha_hora, detalle=""):
    datetime.strptime(fecha_hora, "%Y-%m-%d %H:%M")
    return _execute(
        "INSERT INTO agenda (titulo, fecha_hora, detalle, creado_en) VALUES (?, ?, ?, ?)",
        (titulo, fecha_hora, detalle, _now()),
    )


def obtener_eventos_agenda():
    return _fetchall(
        "SELECT id, titulo, fecha_hora, detalle FROM agenda "
        "ORDER BY CASE WHEN fecha_hora >= ? THEN 0 ELSE 1 END, fecha_hora ASC",
        (_now(),),
    )


def guardar_equipo(equipo_id, tipo, modelo, serial, asignado_a, ubicacion, campana, estado, notas):
    values = (tipo, modelo, serial or None, asignado_a, ubicacion, campana, estado, notas)
    if equipo_id is None:
        return _execute(
            "INSERT INTO inventario "
            "(tipo, modelo, serial, asignado_a, ubicacion, campana, estado, notas) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            values,
        )
    _execute(
        "UPDATE inventario SET tipo=?, modelo=?, serial=?, asignado_a=?, ubicacion=?, "
        "campana=?, estado=?, notas=? WHERE id=?",
        values + (equipo_id,),
    )
    return equipo_id


def obtener_inventario():
    return _fetchall(
        "SELECT id, tipo, modelo, serial, asignado_a, ubicacion, campana, estado, notas "
        "FROM inventario ORDER BY id DESC"
    )


def agregar_ticket(titulo, descripcion, solicitante, prioridad, asignado_a):
    now = _now()
    return _execute(
        "INSERT INTO tickets "
        "(titulo, descripcion, solicitante, prioridad, asignado_a, creado_en, actualizado_en) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (titulo, descripcion, solicitante, prioridad, asignado_a, now, now),
    )


def obtener_tickets():
    return _fetchall(
        "SELECT id, titulo, descripcion, solicitante, prioridad, estado, asignado_a, creado_en "
        "FROM tickets ORDER BY CASE estado WHEN 'Abierto' THEN 0 "
        "WHEN 'En progreso' THEN 1 ELSE 2 END, id DESC"
    )


def actualizar_ticket_estado(ticket_id, estado):
    _execute(
        "UPDATE tickets SET estado = ?, actualizado_en = ? WHERE id = ?",
        (estado, _now(), ticket_id),
    )


def agregar_bitacora(area, detalle, solucion):
    return _execute(
        "INSERT INTO bitacora (fecha, area, detalle, solucion) VALUES (?, ?, ?, ?)",
        (_now(), area, detalle, solucion),
    )


def obtener_bitacora():
    return _fetchall(
        "SELECT id, fecha, area, detalle, solucion FROM bitacora "
        "UNION ALL "
        "SELECT id, fecha, COALESCE(campana, ''), COALESCE(detalle, ''), "
        "COALESCE(solucion, '') FROM incidencias "
        "ORDER BY fecha DESC, id DESC"
    )


def guardar_documento(titulo, categoria, contenido, documento_id=None):
    now = _now()
    if documento_id is None:
        return _execute(
            "INSERT INTO documentacion "
            "(titulo, categoria, contenido, creado_en, actualizado_en) VALUES (?, ?, ?, ?, ?)",
            (titulo, categoria, contenido, now, now),
        )
    _execute(
        "UPDATE documentacion SET titulo=?, categoria=?, contenido=?, actualizado_en=? WHERE id=?",
        (titulo, categoria, contenido, now, documento_id),
    )
    return documento_id


def obtener_documentacion():
    return _fetchall(
        "SELECT id, titulo, categoria, contenido, actualizado_en "
        "FROM documentacion ORDER BY actualizado_en DESC, id DESC"
    )


def _config_value(key):
    rows = _fetchall("SELECT valor FROM configuracion WHERE clave = ?", (key,))
    return rows[0][0] if rows else None


def boveda_configurada():
    return _config_value("vault_salt") is not None and _config_value("vault_check") is not None


def _derivar_clave(master_password, salt):
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=_VAULT_ITERATIONS,
    )
    return base64.urlsafe_b64encode(kdf.derive(master_password.encode("utf-8")))


def configurar_boveda(master_password):
    if len(master_password) < 12 or not master_password.strip():
        raise ValueError("La clave maestra debe tener al menos 12 caracteres.")
    if boveda_configurada():
        raise ValueError("La bóveda ya está configurada.")
    salt = os.urandom(16)
    key = _derivar_clave(master_password, salt)
    verifier = Fernet(key).encrypt(_VAULT_CHECK).decode("ascii")
    _execute_batch([
        ("INSERT INTO configuracion (clave, valor) VALUES (?, ?)", ("vault_salt", salt.hex())),
        ("INSERT INTO configuracion (clave, valor) VALUES (?, ?)", ("vault_check", verifier)),
    ])
    return key


def desbloquear_boveda(master_password):
    salt_value = _config_value("vault_salt")
    verifier = _config_value("vault_check")
    if salt_value is None or verifier is None:
        raise ValueError("La bóveda todavía no está configurada.")
    key = _derivar_clave(master_password, bytes.fromhex(salt_value))
    try:
        valid = Fernet(key).decrypt(verifier.encode("ascii")) == _VAULT_CHECK
    except InvalidToken:
        return None
    return key if valid else None


def obtener_credenciales():
    return _fetchall(
        "SELECT id, servicio, actualizado_en FROM credenciales ORDER BY servicio COLLATE NOCASE"
    )


def obtener_credencial(credencial_id, key):
    rows = _fetchall(
        "SELECT payload_cifrado FROM credenciales WHERE id = ?",
        (credencial_id,),
    )
    if not rows:
        return None
    payload = Fernet(key).decrypt(rows[0][0].encode("ascii"))
    return json.loads(payload.decode("utf-8"))


def guardar_credencial(servicio, usuario, password, url, notas, key, credencial_id=None):
    payload = json.dumps(
        {"usuario": usuario, "password": password, "url": url, "notas": notas},
        ensure_ascii=False,
    ).encode("utf-8")
    encrypted = Fernet(key).encrypt(payload).decode("ascii")
    now = _now()
    if credencial_id is None:
        return _execute(
            "INSERT INTO credenciales (servicio, payload_cifrado, actualizado_en) VALUES (?, ?, ?)",
            (servicio, encrypted, now),
        )
    _execute(
        "UPDATE credenciales SET servicio=?, payload_cifrado=?, actualizado_en=? WHERE id=?",
        (servicio, encrypted, now, credencial_id),
    )
    return credencial_id
