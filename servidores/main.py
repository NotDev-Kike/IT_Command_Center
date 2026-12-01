import platform
import sqlite3
import subprocess
import sys
from pathlib import Path

import flet as ft

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import (
    actualizar_ticket_estado,
    agregar_bitacora,
    agregar_evento_agenda,
    agregar_tarea,
    agregar_ticket,
    boveda_configurada,
    completar_tarea,
    configurar_boveda,
    guardar_credencial,
    guardar_documento,
    guardar_equipo as db_guardar_equipo,
    inicializar_bd,
    obtener_bitacora,
    obtener_credencial,
    obtener_credenciales,
    obtener_documentacion,
    obtener_eventos_agenda,
    obtener_inventario,
    obtener_tareas,
    obtener_tickets,
    desbloquear_boveda,
)


def main(page: ft.Page):
    inicializar_bd()
    page.title = "IT Command Center"
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 1280
    page.window.height = 820
    page.padding = 16

    def notificar(mensaje):
        page.snack_bar = ft.SnackBar(content=ft.Text(mensaje))
        page.snack_bar.open = True
        page.update()

    def coincide(busqueda, *valores):
        termino = (busqueda or "").strip().casefold()
        return not termino or any(
            termino in str(valor or "").casefold()
            for valor in valores
        )

    def abrir_modulo(indice):
        tabs.selected_index = indice
        page.update()

    def campo(label, width=None, multiline=False, password=False):
        return ft.TextField(
            label=label,
            width=width,
            multiline=multiline,
            min_lines=3 if multiline else None,
            max_lines=6 if multiline else None,
            password=password,
            can_reveal_password=password,
        )

    resumen = ft.Row(wrap=True, spacing=12)

    def refrescar_resumen():
        pendientes = sum(1 for t in obtener_tareas() if t[3] != "Completado")
        inventario = len(obtener_inventario())
        tickets_abiertos = sum(1 for t in obtener_tickets() if t[5] != "Resuelto")
        resumen.controls = [
            ft.Card(content=ft.Container(padding=18, content=ft.Column([
                ft.Text("Tareas pendientes", size=14),
                ft.Text(str(pendientes), size=28, weight=ft.FontWeight.BOLD),
            ]))),
            ft.Card(content=ft.Container(padding=18, content=ft.Column([
                ft.Text("Equipos registrados", size=14),
                ft.Text(str(inventario), size=28, weight=ft.FontWeight.BOLD),
            ]))),
            ft.Card(content=ft.Container(padding=18, content=ft.Column([
                ft.Text("Tickets sin resolver", size=14),
                ft.Text(str(tickets_abiertos), size=28, weight=ft.FontWeight.BOLD),
            ]))),
        ]
        page.update()

    # Agenda y tareas
    evento_titulo = campo("Evento o cita", width=420)
    evento_fecha = campo("Fecha y hora (YYYY-MM-DD HH:MM)", width=250)
    evento_detalle = campo("Detalle de la agenda")
    evento_busqueda = campo("Buscar eventos")
    eventos_ui = ft.Column(scroll=ft.ScrollMode.AUTO, height=180)
    tarea_titulo = campo("Tarea o pendiente", width=420)
    tarea_fecha = campo("Vencimiento (YYYY-MM-DD)", width=210)
    tarea_busqueda = campo("Buscar tareas", width=300)
    tarea_prioridad = ft.Dropdown(
        label="Prioridad",
        width=150,
        value="Media",
        options=[ft.dropdown.Option(x) for x in ("Alta", "Media", "Baja")],
    )
    tarea_filtro = ft.Dropdown(
        label="Mostrar",
        width=170,
        value="Pendientes",
        options=[ft.dropdown.Option(x) for x in ("Pendientes", "Completadas", "Todas")],
    )
    tareas_ui = ft.Column(scroll=ft.ScrollMode.AUTO, height=300)

    def refrescar_eventos_agenda():
        eventos_ui.controls.clear()
        for evento_id, titulo, fecha_hora, detalle in obtener_eventos_agenda():
            if not coincide(evento_busqueda.value, titulo, fecha_hora, detalle):
                continue
            eventos_ui.controls.append(ft.Card(content=ft.Container(
                padding=10,
                content=ft.Row([
                    ft.Icon(ft.Icons.EVENT),
                    ft.Column([
                        ft.Text(titulo, weight=ft.FontWeight.BOLD),
                        ft.Text(f"{fecha_hora} | {detalle}", size=12, color=ft.Colors.GREY_400),
                    ], expand=True),
                ]),
            )))
        if not eventos_ui.controls:
            eventos_ui.controls.append(ft.Text("No hay eventos que coincidan."))
        page.update()

    def agregar_evento_agenda_ui(e):
        titulo = (evento_titulo.value or "").strip()
        fecha_hora = (evento_fecha.value or "").strip()
        if not titulo or not fecha_hora:
            notificar("Completa el título y la fecha/hora del evento.")
            return
        try:
            agregar_evento_agenda(titulo, fecha_hora, (evento_detalle.value or "").strip())
        except ValueError:
            notificar("Usa el formato de fecha y hora YYYY-MM-DD HH:MM.")
            return
        evento_titulo.value = ""
        evento_fecha.value = ""
        evento_detalle.value = ""
        refrescar_eventos_agenda()

    def refrescar_tareas():
        tareas_ui.controls.clear()
        for item in obtener_tareas():
            tarea_id, titulo, prioridad, estado, creado, vencimiento = item
            busqueda_ok = coincide(tarea_busqueda.value, titulo, prioridad, vencimiento)
            estado_ok = (
                tarea_filtro.value == "Todas"
                or tarea_filtro.value == "Completadas" and estado == "Completado"
                or tarea_filtro.value == "Pendientes" and estado != "Completado"
            )
            if not busqueda_ok or not estado_ok:
                continue
            tareas_ui.controls.append(ft.Card(content=ft.Container(
                padding=10,
                content=ft.Row([
                    ft.Icon(ft.Icons.CIRCLE, size=12, color=(
                        ft.Colors.RED_400 if prioridad == "Alta"
                        else ft.Colors.AMBER_400 if prioridad == "Media"
                        else ft.Colors.GREEN_400
                    )),
                    ft.Column([
                        ft.Text(titulo, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            f"{prioridad} | {estado} | Creada: {creado}"
                            + (f" | Vence: {vencimiento}" if vencimiento else ""),
                            size=12,
                            color=ft.Colors.GREY_400,
                        ),
                    ], expand=True),
                    ft.ElevatedButton(
                        "Completar",
                        icon=ft.Icons.CHECK,
                        disabled=estado == "Completado",
                        on_click=lambda e, row_id=tarea_id: marcar_tarea(row_id),
                    ),
                ]),
            )))
        if not tareas_ui.controls:
            tareas_ui.controls.append(ft.Text("No hay tareas en esta vista."))
        page.update()

    evento_busqueda.on_change = lambda e: refrescar_eventos_agenda()
    tarea_busqueda.on_change = lambda e: refrescar_tareas()
    tarea_filtro.on_change = lambda e: refrescar_tareas()

    def agregar_tarea_ui(e):
        titulo = (tarea_titulo.value or "").strip()
        if not titulo:
            notificar("Escribe el nombre de la tarea.")
            return
        agregar_tarea(titulo, tarea_prioridad.value or "Media", (tarea_fecha.value or "").strip())
        tarea_titulo.value = ""
        tarea_fecha.value = ""
        refrescar_tareas()
        refrescar_resumen()

    def marcar_tarea(tarea_id):
        completar_tarea(tarea_id)
        refrescar_tareas()
        refrescar_resumen()

    vista_agenda = ft.Column([
        ft.Text("Agenda operativa", size=22, weight=ft.FontWeight.BOLD),
        ft.Row(wrap=True, controls=[
            evento_titulo,
            evento_fecha,
            ft.ElevatedButton("Agendar", icon=ft.Icons.EVENT, on_click=agregar_evento_agenda_ui),
        ]),
        evento_detalle,
        evento_busqueda,
        eventos_ui,
        ft.Divider(),
        ft.Text("Tareas diarias", size=18, weight=ft.FontWeight.BOLD),
        ft.Row(wrap=True, controls=[
            tarea_titulo,
            tarea_prioridad,
            tarea_fecha,
            ft.ElevatedButton("Agregar", icon=ft.Icons.ADD, on_click=agregar_tarea_ui),
        ]),
        ft.Row([tarea_busqueda, tarea_filtro]),
        ft.Divider(),
        tareas_ui,
    ], expand=True, scroll=ft.ScrollMode.AUTO)

    # Inventario
    equipo_id_seleccionado = None
    equipo_tipo = campo("Tipo", width=170)
    equipo_modelo = campo("Modelo", width=170)
    equipo_serial = campo("Número de serie", width=190)
    equipo_asignado = campo("Asignado a", width=180)
    equipo_ubicacion = campo("Ubicación", width=180)
    equipo_campana = campo("Área / campaña", width=180)
    equipo_estado = ft.Dropdown(
        label="Estado",
        width=160,
        value="Disponible",
        options=[ft.dropdown.Option(x) for x in ("Disponible", "Asignado", "Reparación", "Baja")],
    )
    equipo_notas = campo("Notas")
    inventario_busqueda = campo("Buscar por serie, equipo o asignación", width=360)
    inventario_filtro = ft.Dropdown(
        label="Estado",
        width=180,
        value="Todos",
        options=[ft.dropdown.Option(x) for x in ("Todos", "Disponible", "Asignado", "Reparación", "Baja")],
    )
    inventario_ui = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
    equipo_boton = ft.ElevatedButton("Guardar equipo", icon=ft.Icons.SAVE)

    def limpiar_equipo(e=None):
        nonlocal equipo_id_seleccionado
        equipo_id_seleccionado = None
        for control in (equipo_tipo, equipo_modelo, equipo_serial, equipo_asignado,
                        equipo_ubicacion, equipo_campana, equipo_notas):
            control.value = ""
        equipo_estado.value = "Disponible"
        equipo_boton.text = "Guardar equipo"
        page.update()

    def refrescar_inventario():
        inventario_ui.controls.clear()
        for row in obtener_inventario():
            item_id, tipo, modelo, serial, asignado, ubicacion, campana, estado, notas = row
            if not coincide(
                inventario_busqueda.value, tipo, modelo, serial, asignado, ubicacion, campana, notas
            ):
                continue
            if inventario_filtro.value != "Todos" and estado != inventario_filtro.value:
                continue
            inventario_ui.controls.append(ft.Card(content=ft.Container(
                padding=10,
                content=ft.Row([
                    ft.Column([
                        ft.Text(f"{tipo or 'Equipo'} {modelo}".strip(), weight=ft.FontWeight.BOLD),
                        ft.Text(
                            f"Serie: {serial or 'Sin serie'} | Estado: {estado or 'Sin estado'}"
                            f" | Asignado: {asignado or 'Sin asignar'}"
                            f" | Ubicación: {ubicacion or 'Sin ubicación'}"
                            f" | Área: {campana or 'Sin área'}",
                            size=12,
                            color=ft.Colors.GREY_400,
                        ),
                        ft.Text(notas or "", size=12),
                    ], expand=True),
                    ft.ElevatedButton(
                        "Editar",
                        icon=ft.Icons.EDIT,
                        on_click=lambda e, equipment=row: editar_equipo(equipment),
                    ),
                ]),
            )))
        if not inventario_ui.controls:
            inventario_ui.controls.append(ft.Text("No hay equipos que coincidan."))
        page.update()

    def editar_equipo(row):
        nonlocal equipo_id_seleccionado
        (equipo_id_seleccionado, tipo, modelo, serial, asignado, ubicacion,
         campana, estado, notas) = row
        equipo_tipo.value = tipo or ""
        equipo_modelo.value = modelo or ""
        equipo_serial.value = serial or ""
        equipo_asignado.value = asignado or ""
        equipo_ubicacion.value = ubicacion or ""
        equipo_campana.value = campana or ""
        equipo_estado.value = estado or "Disponible"
        equipo_notas.value = notas or ""
        equipo_boton.text = "Actualizar equipo"
        page.update()

    inventario_busqueda.on_change = lambda e: refrescar_inventario()
    inventario_filtro.on_change = lambda e: refrescar_inventario()

    def guardar_equipo_ui(e):
        nonlocal equipo_id_seleccionado
        tipo = (equipo_tipo.value or "").strip()
        if not tipo:
            notificar("Indica el tipo de equipo.")
            return
        try:
            db_guardar_equipo(
                equipo_id_seleccionado,
                tipo,
                (equipo_modelo.value or "").strip(),
                (equipo_serial.value or "").strip(),
                (equipo_asignado.value or "").strip(),
                (equipo_ubicacion.value or "").strip(),
                (equipo_campana.value or "").strip(),
                equipo_estado.value or "Disponible",
                (equipo_notas.value or "").strip(),
            )
        except sqlite3.IntegrityError:
            notificar("Ese número de serie ya está registrado.")
            return
        limpiar_equipo()
        refrescar_inventario()
        refrescar_resumen()

    equipo_boton.on_click = guardar_equipo_ui
    vista_inventario = ft.Column([
        ft.Text("Inventario de equipos", size=22, weight=ft.FontWeight.BOLD),
        ft.Row([equipo_tipo, equipo_modelo, equipo_serial], wrap=True),
        ft.Row([equipo_asignado, equipo_ubicacion, equipo_campana, equipo_estado], wrap=True),
        equipo_notas,
        ft.Row([equipo_boton, ft.TextButton("Limpiar", on_click=limpiar_equipo)]),
        ft.Row([inventario_busqueda, inventario_filtro], wrap=True),
        ft.Divider(),
        inventario_ui,
    ], expand=True, scroll=ft.ScrollMode.AUTO)

    # Mesa de ayuda
    ticket_titulo = campo("Asunto")
    ticket_descripcion = campo("Descripción del problema", multiline=True)
    ticket_solicitante = campo("Solicitante", width=220)
    ticket_asignado = campo("Asignado a", width=220)
    ticket_prioridad = ft.Dropdown(
        label="Prioridad",
        width=160,
        value="Media",
        options=[ft.dropdown.Option(x) for x in ("Crítica", "Alta", "Media", "Baja")],
    )
    ticket_busqueda = campo("Buscar tickets", width=360)
    ticket_filtro = ft.Dropdown(
        label="Estado",
        width=180,
        value="Todos",
        options=[ft.dropdown.Option(x) for x in ("Todos", "Abierto", "En progreso", "Resuelto")],
    )
    tickets_ui = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)

    def refrescar_tickets():
        tickets_ui.controls.clear()
        for row in obtener_tickets():
            ticket_id, titulo, descripcion, solicitante, prioridad, estado, asignado, creado = row
            if not coincide(ticket_busqueda.value, titulo, descripcion, solicitante, asignado, prioridad):
                continue
            if ticket_filtro.value != "Todos" and estado != ticket_filtro.value:
                continue
            siguiente = {"Abierto": "En progreso", "En progreso": "Resuelto", "Resuelto": "Abierto"}[estado]
            tickets_ui.controls.append(ft.Card(content=ft.Container(
                padding=12,
                content=ft.Row([
                    ft.Column([
                        ft.Text(titulo, weight=ft.FontWeight.BOLD),
                        ft.Text(descripcion or "", size=13),
                        ft.Text(
                            f"{prioridad} | {estado} | Solicitante: {solicitante or 'N/D'}"
                            f" | Responsable: {asignado or 'Sin asignar'} | {creado}",
                            size=12,
                            color=ft.Colors.GREY_400,
                        ),
                    ], expand=True),
                    ft.ElevatedButton(
                        siguiente,
                        on_click=lambda e, row_id=ticket_id, status=siguiente: cambiar_ticket(row_id, status),
                    ),
                ]),
            )))
        if not tickets_ui.controls:
            tickets_ui.controls.append(ft.Text("No hay tickets que coincidan."))
        page.update()

    ticket_busqueda.on_change = lambda e: refrescar_tickets()
    ticket_filtro.on_change = lambda e: refrescar_tickets()

    def crear_ticket_ui(e):
        titulo = (ticket_titulo.value or "").strip()
        if not titulo:
            notificar("Escribe el asunto del ticket.")
            return
        agregar_ticket(
            titulo,
            (ticket_descripcion.value or "").strip(),
            (ticket_solicitante.value or "").strip(),
            ticket_prioridad.value or "Media",
            (ticket_asignado.value or "").strip(),
        )
        for control in (ticket_titulo, ticket_descripcion, ticket_solicitante, ticket_asignado):
            control.value = ""
        refrescar_tickets()
        refrescar_resumen()

    def cambiar_ticket(ticket_id, estado):
        actualizar_ticket_estado(ticket_id, estado)
        refrescar_tickets()
        refrescar_resumen()

    vista_tickets = ft.Column([
        ft.Text("Tickets de soporte", size=22, weight=ft.FontWeight.BOLD),
        ticket_titulo,
        ticket_descripcion,
        ft.Row([ticket_solicitante, ticket_asignado, ticket_prioridad], wrap=True),
        ft.ElevatedButton("Crear ticket", icon=ft.Icons.ADD, on_click=crear_ticket_ui),
        ft.Row([ticket_busqueda, ticket_filtro], wrap=True),
        ft.Divider(),
        tickets_ui,
    ], expand=True, scroll=ft.ScrollMode.AUTO)

    # Bitácora operativa
    bitacora_area = campo("Área / servicio", width=240)
    bitacora_detalle = campo("Evento, falla o cambio", multiline=True)
    bitacora_solucion = campo("Acción / solución", multiline=True)
    bitacora_busqueda = campo("Buscar en bitácora", width=360)
    bitacora_ui = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)

    def refrescar_bitacora():
        bitacora_ui.controls.clear()
        for _, fecha, area, detalle, solucion in obtener_bitacora():
            if not coincide(bitacora_busqueda.value, fecha, area, detalle, solucion):
                continue
            bitacora_ui.controls.append(ft.Card(content=ft.Container(
                padding=10,
                content=ft.Column([
                    ft.Text(f"{area} | {fecha}", weight=ft.FontWeight.BOLD),
                    ft.Text(detalle),
                    ft.Text(f"Acción: {solucion or 'Pendiente'}", size=13),
                ]),
            )))
        if not bitacora_ui.controls:
            bitacora_ui.controls.append(ft.Text("No hay registros que coincidan."))
        page.update()

    bitacora_busqueda.on_change = lambda e: refrescar_bitacora()

    def guardar_bitacora_ui(e):
        area = (bitacora_area.value or "").strip()
        detalle = (bitacora_detalle.value or "").strip()
        if not area or not detalle:
            notificar("Completa el área y el detalle del evento.")
            return
        agregar_bitacora(area, detalle, (bitacora_solucion.value or "").strip())
        bitacora_area.value = ""
        bitacora_detalle.value = ""
        bitacora_solucion.value = ""
        refrescar_bitacora()

    vista_bitacora = ft.Column([
        ft.Text("Bitácora de operaciones e incidentes", size=22, weight=ft.FontWeight.BOLD),
        bitacora_area,
        bitacora_detalle,
        bitacora_solucion,
        ft.ElevatedButton("Registrar evento", icon=ft.Icons.ADD, on_click=guardar_bitacora_ui),
        bitacora_busqueda,
        ft.Divider(),
        bitacora_ui,
    ], expand=True, scroll=ft.ScrollMode.AUTO)

    # Documentación
    documento_id_seleccionado = None
    documento_titulo = campo("Título")
    documento_categoria = campo("Categoría", width=260)
    documento_contenido = campo("Procedimiento, nota o documentación", multiline=True)
    documento_busqueda = campo("Buscar por título, categoría o contenido", width=420)
    documentos_ui = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
    documento_boton = ft.ElevatedButton("Guardar documento", icon=ft.Icons.SAVE)

    def refrescar_documentos():
        documentos_ui.controls.clear()
        for row in obtener_documentacion():
            if not coincide(documento_busqueda.value, row[1], row[2], row[3]):
                continue
            documentos_ui.controls.append(ft.Card(content=ft.Container(
                padding=10,
                content=ft.Row([
                    ft.Column([
                        ft.Text(row[1], weight=ft.FontWeight.BOLD),
                        ft.Text(f"{row[2]} | Actualizado: {row[4]}", size=12, color=ft.Colors.GREY_400),
                        ft.Text(row[3], max_lines=3, overflow=ft.TextOverflow.ELLIPSIS),
                    ], expand=True),
                    ft.ElevatedButton(
                        "Editar",
                        icon=ft.Icons.EDIT,
                        on_click=lambda e, doc=row: editar_documento(doc),
                    ),
                ]),
            )))
        if not documentos_ui.controls:
            documentos_ui.controls.append(ft.Text("No hay documentos que coincidan."))
        page.update()

    documento_busqueda.on_change = lambda e: refrescar_documentos()

    def editar_documento(row):
        nonlocal documento_id_seleccionado
        documento_id_seleccionado = row[0]
        documento_titulo.value = row[1]
        documento_categoria.value = row[2]
        documento_contenido.value = row[3]
        documento_boton.text = "Actualizar documento"
        page.update()

    def limpiar_documento(e=None):
        nonlocal documento_id_seleccionado
        documento_id_seleccionado = None
        documento_titulo.value = ""
        documento_categoria.value = ""
        documento_contenido.value = ""
        documento_boton.text = "Guardar documento"
        page.update()

    def guardar_documento_ui(e):
        titulo = (documento_titulo.value or "").strip()
        if not titulo:
            notificar("Escribe el título del documento.")
            return
        guardar_documento(
            titulo,
            (documento_categoria.value or "").strip(),
            (documento_contenido.value or "").strip(),
            documento_id_seleccionado,
        )
        limpiar_documento()
        refrescar_documentos()

    documento_boton.on_click = guardar_documento_ui
    vista_documentacion = ft.Column([
        ft.Text("Documentación interna", size=22, weight=ft.FontWeight.BOLD),
        documento_titulo,
        documento_categoria,
        documento_contenido,
        ft.Row([documento_boton, ft.TextButton("Limpiar", on_click=limpiar_documento)]),
        documento_busqueda,
        ft.Divider(),
        documentos_ui,
    ], expand=True, scroll=ft.ScrollMode.AUTO)

    # Bóveda local cifrada
    vault_key = None
    vault_status = ft.Text()
    vault_master = campo("Clave maestra", width=320, password=True)
    vault_confirm = campo("Confirmar clave maestra", width=320, password=True)
    vault_unlock = campo("Clave maestra", width=320, password=True)
    vault_setup_row = ft.Row()
    vault_unlock_row = ft.Row()
    vault_service = campo("Servicio / sistema", width=250)
    vault_user = campo("Usuario", width=250)
    vault_password = campo("Contraseña", width=250, password=True)
    vault_url = campo("URL", width=300)
    vault_notes = campo("Notas", multiline=True)
    vault_search = campo("Buscar servicio", width=360)
    vault_entries = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
    vault_selected_id = None
    vault_form = ft.Column([
        ft.Row([vault_service, vault_user]),
        ft.Row([vault_password, vault_url]),
        vault_notes,
        ft.Row([
            ft.ElevatedButton("Guardar credencial", icon=ft.Icons.SAVE, on_click=lambda e: guardar_credencial_ui(e)),
            ft.TextButton("Nueva", on_click=lambda e: limpiar_credencial()),
            ft.TextButton("Bloquear bóveda", on_click=lambda e: bloquear_boveda()),
        ]),
        ft.Divider(),
        vault_search,
        vault_entries,
    ], visible=False, expand=True)

    def refrescar_credenciales():
        vault_entries.controls.clear()
        for entry_id, servicio, actualizado in obtener_credenciales():
            if not coincide(vault_search.value, servicio):
                continue
            vault_entries.controls.append(ft.Card(content=ft.Container(
                padding=8,
                content=ft.Row([
                    ft.Column([
                        ft.Text(servicio, weight=ft.FontWeight.BOLD),
                        ft.Text(f"Actualizado: {actualizado}", size=12, color=ft.Colors.GREY_400),
                    ], expand=True),
                    ft.ElevatedButton(
                        "Cargar",
                        on_click=lambda e, item_id=entry_id: cargar_credencial(item_id),
                    ),
                ]),
            )))
        if not vault_entries.controls:
            vault_entries.controls.append(ft.Text("No hay credenciales que coincidan."))
        page.update()

    vault_search.on_change = lambda e: refrescar_credenciales()

    def actualizar_estado_boveda():
        configured = boveda_configurada()
        vault_setup_row.visible = not configured
        vault_unlock_row.visible = configured and vault_key is None
        vault_form.visible = vault_key is not None
        if not configured:
            vault_status.value = "Crea una clave maestra de al menos 12 caracteres. Si la olvidas, no se podrán recuperar las credenciales."
        elif vault_key is None:
            vault_status.value = "Bóveda bloqueada. Introduce tu clave maestra para abrirla."
        else:
            vault_status.value = "Bóveda desbloqueada. Las credenciales se cifran antes de guardarse."
        page.update()

    def configurar_boveda_ui(e):
        nonlocal vault_key
        master = vault_master.value or ""
        if master != (vault_confirm.value or ""):
            notificar("Las claves maestras no coinciden.")
            return
        try:
            vault_key = configurar_boveda(master)
        except ValueError as error:
            notificar(str(error))
            return
        vault_master.value = ""
        vault_confirm.value = ""
        actualizar_estado_boveda()
        refrescar_credenciales()

    def desbloquear_boveda_ui(e):
        nonlocal vault_key
        try:
            vault_key = desbloquear_boveda(vault_unlock.value or "")
        except ValueError as error:
            notificar(str(error))
            return
        vault_unlock.value = ""
        if vault_key is None:
            notificar("Clave maestra incorrecta.")
            return
        actualizar_estado_boveda()
        refrescar_credenciales()

    def bloquear_boveda():
        nonlocal vault_key
        vault_key = None
        limpiar_credencial()
        actualizar_estado_boveda()

    def limpiar_credencial():
        nonlocal vault_selected_id
        vault_selected_id = None
        for control in (vault_service, vault_user, vault_password, vault_url, vault_notes):
            control.value = ""
        page.update()

    def cargar_credencial(entry_id):
        if vault_key is None:
            notificar("Desbloquea la bóveda para acceder a las credenciales.")
            return
        payload = obtener_credencial(entry_id, vault_key)
        if payload is None:
            notificar("La credencial ya no está disponible.")
            return
        nonlocal vault_selected_id
        vault_selected_id = entry_id
        servicio = next((row[1] for row in obtener_credenciales() if row[0] == entry_id), "")
        vault_service.value = servicio
        vault_user.value = payload["usuario"]
        vault_password.value = payload["password"]
        vault_url.value = payload["url"]
        vault_notes.value = payload["notas"]
        page.update()

    def guardar_credencial_ui(e):
        if vault_key is None:
            notificar("Desbloquea la bóveda antes de guardar.")
            return
        servicio = (vault_service.value or "").strip()
        if not servicio:
            notificar("Escribe el nombre del servicio.")
            return
        guardar_credencial(
            servicio,
            vault_user.value or "",
            vault_password.value or "",
            vault_url.value or "",
            vault_notes.value or "",
            vault_key,
            vault_selected_id,
        )
        limpiar_credencial()
        refrescar_credenciales()

    vault_setup_row.controls = [
        vault_master,
        vault_confirm,
        ft.ElevatedButton("Crear bóveda", icon=ft.Icons.LOCK, on_click=configurar_boveda_ui),
    ]
    vault_unlock_row.controls = [
        vault_unlock,
        ft.ElevatedButton("Desbloquear", icon=ft.Icons.LOCK_OPEN, on_click=desbloquear_boveda_ui),
    ]
    vista_boveda = ft.Column([
        ft.Text("Bóveda de contraseñas", size=22, weight=ft.FontWeight.BOLD),
        vault_status,
        vault_setup_row,
        vault_unlock_row,
        vault_form,
    ], expand=True, scroll=ft.ScrollMode.AUTO)
    actualizar_estado_boveda()

    # Monitor de conectividad de destinos conocidos.
    resultados_red = ft.Column()

    def probar_enlaces(e):
        resultados_red.controls.clear()
        nodos = {
            "DNS Google (salida a Internet)": "8.8.8.8",
            "Cloudflare (conectividad)": "1.1.1.1",
            "Gateway local": "192.168.1.1",
        }
        parametro = "-n" if platform.system().lower() == "windows" else "-c"
        for nombre, direccion in nodos.items():
            try:
                resultado = subprocess.run(
                    ["ping", parametro, "1", direccion],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    check=False,
                )
                en_linea = resultado.returncode == 0
            except subprocess.TimeoutExpired:
                en_linea = False
            resultados_red.controls.append(ft.ListTile(
                leading=ft.Icon(
                    ft.Icons.CHECK_CIRCLE if en_linea else ft.Icons.ERROR,
                    color=ft.Colors.GREEN if en_linea else ft.Colors.RED,
                ),
                title=ft.Text(nombre),
                subtitle=ft.Text(f"{direccion} - {'EN LÍNEA' if en_linea else 'SIN RESPUESTA'}"),
            ))
        page.update()

    vista_red = ft.Column([
        ft.Text("Monitor de conectividad", size=22, weight=ft.FontWeight.BOLD),
        ft.Text("Prueba destinos de red predefinidos desde este equipo."),
        ft.ElevatedButton("Ejecutar prueba", icon=ft.Icons.NETWORK_CHECK, on_click=probar_enlaces),
        ft.Divider(),
        resultados_red,
    ], expand=True)

    tabs = ft.Tabs(
        selected_index=0,
        expand=True,
        tabs=[
            ft.Tab(text="Resumen", icon=ft.Icons.DASHBOARD, content=ft.Container(
                ft.Column([
                    ft.Text("Centro de control de IT", size=24, weight=ft.FontWeight.BOLD),
                    ft.Text("Vista rápida de las operaciones registradas en este equipo."),
                    resumen,
                    ft.Text("Accesos rápidos", size=18, weight=ft.FontWeight.BOLD),
                    ft.Row(wrap=True, controls=[
                        ft.ElevatedButton("Agenda y tareas", icon=ft.Icons.TASK_ALT, on_click=lambda e: abrir_modulo(1)),
                        ft.ElevatedButton("Inventario", icon=ft.Icons.COMPUTER, on_click=lambda e: abrir_modulo(2)),
                        ft.ElevatedButton("Nuevo ticket", icon=ft.Icons.SUPPORT_AGENT, on_click=lambda e: abrir_modulo(3)),
                        ft.ElevatedButton("Documentación", icon=ft.Icons.DESCRIPTION, on_click=lambda e: abrir_modulo(5)),
                    ]),
                    ft.Text(
                        "Los datos se guardan localmente en SQLite. Realiza copias de seguridad del archivo it_data.db.",
                        size=12,
                        color=ft.Colors.GREY_400,
                    ),
                ], spacing=16),
                padding=20,
            )),
            ft.Tab(text="Agenda", icon=ft.Icons.TASK_ALT, content=ft.Container(vista_agenda, padding=15)),
            ft.Tab(text="Inventario", icon=ft.Icons.COMPUTER, content=ft.Container(vista_inventario, padding=15)),
            ft.Tab(text="Tickets", icon=ft.Icons.SUPPORT_AGENT, content=ft.Container(vista_tickets, padding=15)),
            ft.Tab(text="Bitácora", icon=ft.Icons.BOOK, content=ft.Container(vista_bitacora, padding=15)),
            ft.Tab(text="Documentación", icon=ft.Icons.DESCRIPTION, content=ft.Container(vista_documentacion, padding=15)),
            ft.Tab(text="Contraseñas", icon=ft.Icons.LOCK, content=ft.Container(vista_boveda, padding=15)),
            ft.Tab(text="Red", icon=ft.Icons.ROUTER, content=ft.Container(vista_red, padding=15)),
        ],
    )

    page.add(tabs)
    refrescar_resumen()
    refrescar_eventos_agenda()
    refrescar_tareas()
    refrescar_inventario()
    refrescar_tickets()
    refrescar_bitacora()
    refrescar_documentos()


if __name__ == "__main__":
    ft.app(target=main)
