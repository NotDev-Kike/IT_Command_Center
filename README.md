# IT Command Center

Aplicación local de escritorio para organizar tareas, inventario, tickets de soporte, bitácora, documentación, credenciales y pruebas básicas de conectividad.

## Inicio

Desde la carpeta del proyecto, instala las dependencias y ejecuta:

```powershell
python -m pip install -r requirements.txt
python .\servidores\main.py
```

En modo desarrollo, la aplicación usa `it_data.db` en la carpeta del proyecto. El ejecutable guarda sus datos en `%LOCALAPPDATA%\ITCommandCenter\it_data.db`; en su primer inicio copia allí la base existente junto al EXE o en la carpeta superior, si la encuentra. Conserva y respalda esa base; no la compartas porque contiene información operativa.

## Ejecutable de Windows

Ejecuta `.\build_exe.ps1` desde PowerShell. El archivo queda en `dist\IT_Command_Center.exe`; la base de datos personal no se incluye dentro del EXE.

Para reconstruirlo al guardar cambios en el código, ejecuta `.\watch_exe.ps1` y deja esa ventana abierta. El vigilante espera a que cierres el programa antes de reemplazar el EXE; luego debes abrirlo de nuevo para cargar la versión actualizada.

## Bóveda de contraseñas

La primera vez, crea una clave maestra de al menos 12 caracteres. Los nombres de servicio y las fechas de actualización se guardan para listar las entradas; el usuario, la contraseña, la URL y las notas se cifran con Fernet y una clave derivada de la clave maestra mediante PBKDF2-HMAC-SHA256. La clave maestra no se guarda. Si la olvidas, las credenciales no se pueden recuperar.

La bóveda protege el contenido cifrado en la base de datos, pero no sustituye un gestor corporativo de secretos, el cifrado del disco ni los controles de acceso del sistema operativo. Mantén copias de seguridad protegidas.

## Módulos

- Resumen de tareas pendientes, equipos y tickets sin resolver.
- Agenda con eventos fechados y tareas diarias con prioridad y vencimiento.
- Inventario editable de equipos, asignación, ubicación y estado.
- Tickets con estados Abierto, En progreso y Resuelto.
- Bitácora de eventos, fallas y acciones.
- Documentación interna editable.
- Bóveda local cifrada con bloqueo manual.
- Pruebas de conectividad a destinos de red predefinidos.
- Búsqueda y filtros por módulo, formularios adaptables y accesos rápidos desde el resumen.

La base de datos es local y no sincroniza datos entre usuarios o equipos.
