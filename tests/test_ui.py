import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import flet as ft

import database
from servidores.main import main


def _controls(root):
    seen = set()
    stack = [root]
    while stack:
        control = stack.pop()
        if id(control) in seen:
            continue
        seen.add(id(control))
        yield control
        for attr in ("tabs", "controls"):
            children = getattr(control, attr, None)
            if children:
                stack.extend(children)
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, bytes)):
            stack.append(content)


class UserInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_name = database.DB_NAME
        database.DB_NAME = Path(self.temp_dir.name) / "ui-test.db"
        self.page = Mock()
        self.page.window = Mock()
        main(self.page)
        self.tabs = self.page.add.call_args.args[0]

    def tearDown(self):
        database.DB_NAME = self.original_db_name
        self.temp_dir.cleanup()

    def test_quick_navigation_and_task_search(self):
        controls = list(_controls(self.tabs))
        inventory_link = next(
            control for control in controls
            if isinstance(control, ft.ElevatedButton) and control.text == "Inventario"
        )
        inventory_link.on_click(None)
        self.assertEqual(self.tabs.selected_index, 2)

        controls = list(_controls(self.tabs))
        next(control for control in controls if getattr(control, "label", None) == "Tarea o pendiente").value = "Preparar informe"
        next(
            control for control in controls
            if isinstance(control, ft.ElevatedButton) and control.text == "Agregar"
        ).on_click(None)

        controls = list(_controls(self.tabs))
        search = next(control for control in controls if getattr(control, "label", None) == "Buscar tareas")
        search.value = "sin coincidencia"
        search.on_change(None)
        self.assertTrue(any(
            getattr(control, "value", None) == "No hay tareas en esta vista."
            for control in _controls(self.tabs)
        ))

        search.value = ""
        search.on_change(None)
        self.assertTrue(any(
            getattr(control, "value", None) == "Preparar informe"
            for control in _controls(self.tabs)
        ))


if __name__ == "__main__":
    unittest.main()
