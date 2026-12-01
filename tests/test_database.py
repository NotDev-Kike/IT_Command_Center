import sqlite3
import tempfile
import unittest
from pathlib import Path

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_name = database.DB_NAME
        database.DB_NAME = Path(self.temp_dir.name) / "test.db"
        database.inicializar_bd()

    def tearDown(self):
        database.DB_NAME = self.original_db_name
        self.temp_dir.cleanup()

    def test_existing_task_schema_is_migrated_without_losing_data(self):
        legacy_path = Path(self.temp_dir.name) / "legacy.db"
        conn = sqlite3.connect(legacy_path)
        conn.execute(
            "CREATE TABLE tareas (id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, "
            "prioridad TEXT, estado TEXT DEFAULT 'Pendiente', fecha TEXT)"
        )
        conn.execute(
            "INSERT INTO tareas (titulo, prioridad, estado, fecha) "
            "VALUES ('Revisar respaldo', 'Alta', 'Pendiente', '2026-01-01 09:00')"
        )
        conn.execute(
            "CREATE TABLE incidencias (id INTEGER PRIMARY KEY, fecha TEXT, campana TEXT, "
            "detalle TEXT, solucion TEXT)"
        )
        conn.execute(
            "INSERT INTO incidencias (fecha, campana, detalle, solucion) "
            "VALUES ('2026-01-02 10:00', 'Red', 'Enlace inestable', 'Se reinició el router')"
        )
        conn.commit()
        conn.close()
        database.DB_NAME = legacy_path

        database.inicializar_bd()

        self.assertEqual(database.obtener_tareas()[0][1], "Revisar respaldo")
        self.assertEqual(database.obtener_tareas()[0][5], "")
        self.assertEqual(database.obtener_bitacora()[0][2], "Red")

    def test_frozen_database_migrates_once_to_local_app_data(self):
        project_dir = Path(self.temp_dir.name) / "project"
        dist_dir = project_dir / "dist"
        dist_dir.mkdir(parents=True)
        legacy_database = project_dir / "it_data.db"
        database.DB_NAME = legacy_database
        database.inicializar_bd()
        database.agregar_tarea("Registro anterior", "Alta")

        app_data = Path(self.temp_dir.name) / "local-app-data"
        frozen_database = database._database_path(
            is_frozen=True,
            executable=dist_dir / "IT_Command_Center.exe",
            local_app_data=app_data,
        )
        database.DB_NAME = frozen_database
        self.assertEqual(database.obtener_tareas()[0][1], "Registro anterior")

        database.agregar_tarea("Cambio local", "Media")
        database.DB_NAME = legacy_database
        database.agregar_tarea("Cambio posterior", "Baja")
        self.assertEqual(
            database._database_path(
                is_frozen=True,
                executable=dist_dir / "IT_Command_Center.exe",
                local_app_data=app_data,
            ),
            frozen_database,
        )
        database.DB_NAME = frozen_database
        titulos = [tarea[1] for tarea in database.obtener_tareas()]
        self.assertIn("Cambio local", titulos)
        self.assertNotIn("Cambio posterior", titulos)

    def test_operations_and_vault_ciphertext(self):
        database.agregar_tarea("Actualizar switches", "Alta", "2026-12-10")
        self.assertEqual(database.obtener_tareas()[0][5], "2026-12-10")
        database.agregar_evento_agenda("Revisión de cambios", "2026-12-08 09:00", "Ventana de mantenimiento")
        self.assertEqual(database.obtener_eventos_agenda()[0][1], "Revisión de cambios")
        with self.assertRaises(ValueError):
            database.agregar_evento_agenda("Fecha inválida", "la próxima semana")

        equipo_id = database.guardar_equipo(
            None, "Laptop", "ThinkPad", "SERIAL-123", "Ana", "Piso 2",
            "Operaciones", "Asignado", "Con cargador",
        )
        self.assertEqual(database.obtener_inventario()[0][0], equipo_id)

        ticket_id = database.agregar_ticket(
            "Sin acceso a VPN", "Falla al iniciar sesión", "Luis", "Alta", "Mesa de ayuda"
        )
        database.actualizar_ticket_estado(ticket_id, "En progreso")
        self.assertEqual(database.obtener_tickets()[0][5], "En progreso")

        database.agregar_bitacora("Red", "Pérdida de conectividad", "Se reinició el switch")
        self.assertEqual(database.obtener_bitacora()[0][2], "Red")

        doc_id = database.guardar_documento("Restablecer VPN", "Redes", "Pasos del procedimiento")
        self.assertEqual(database.obtener_documentacion()[0][0], doc_id)

        key = database.configurar_boveda("una-clave-maestra-larga")
        self.assertIsNone(database.desbloquear_boveda("clave incorrecta"))
        self.assertEqual(database.desbloquear_boveda("una-clave-maestra-larga"), key)
        credential_id = database.guardar_credencial(
            "VPN corporativa",
            "usuario-prueba",
            "secreto-prueba",
            "https://vpn.example.invalid",
            "nota confidencial",
            key,
        )
        self.assertEqual(
            database.obtener_credencial(credential_id, key),
            {
                "usuario": "usuario-prueba",
                "password": "secreto-prueba",
                "url": "https://vpn.example.invalid",
                "notas": "nota confidencial",
            },
        )
        raw_database = Path(database.DB_NAME).read_bytes()
        self.assertNotIn(b"usuario-prueba", raw_database)
        self.assertNotIn(b"secreto-prueba", raw_database)
        self.assertNotIn(b"https://vpn.example.invalid", raw_database)


if __name__ == "__main__":
    unittest.main()
