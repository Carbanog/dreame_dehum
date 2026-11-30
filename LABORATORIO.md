# Laboratorio del DD20

Copia separada de [ha-dreame-dehum v0.1.7](https://github.com/vittorioallegra/ha-dreame-dehum/releases/tag/v0.1.7), revisión `2f67f6266328d2b3ef1da28579fe6fce38fc16fe`. Conserva `LICENSE` y `NOTICE`.

## Cambios de privacidad

- Las peticiones de autenticación e inventario/RPC rechazan redirecciones. Se valida la región y el formato de la ruta del dispositivo antes de construirla.
- Los errores de transporte, autenticación y RPC usan mensajes controlados. El cliente evita mostrar el texto de error enviado por el servidor.
- Los diagnósticos incluyen solo el modelo conocido y el estado del perfil. Las nuevas entradas dejan de guardar el MAC y el sondeo DD20 excluye el número de serie, la ubicación y las propiedades desconocidas.

## Instalación manual en el laboratorio

1. Descarga `dreame_dehum.zip` desde [Releases](https://github.com/Carbanog/dreame_dehum/releases) y descomprímelo. Copia `custom_components/dreame_dehum` al directorio `custom_components` de la configuración del Home Assistant de pruebas. Si ya existe otra carpeta `dreame_dehum` en ese entorno, deja la instalación pendiente para evitar reemplazarla.
2. Reinicia únicamente el Core de pruebas. En Ajustes → Dispositivos y servicios → Añadir integración, selecciona «Dreame Dehumidifier».
3. Introduce las credenciales de Dreamehome directamente en ese Home Assistant y elige Europa. Las credenciales se guardan en la entrada de configuración de ese Home Assistant.
4. Comprueba los sensores y controles de la versión instalada. Contrasta cada cambio con el equipo y espera la lectura de confirmación en Home Assistant.

Para retirar la copia, elimina la entrada de integración en el Home Assistant de pruebas, retira la carpeta que copiaste y reinicia ese Core.

## Alcance del laboratorio inicial

La copia inicial montaba únicamente las plataformas `sensor` y `binary_sensor` y aceptaba solo `get_properties`. Para el alcance actual, consulta el [README](README.md). El perfil incluye 12 propiedades contrastadas con la app y el estado de encendido `2.1` documentado por el proyecto de referencia para el DD20 exacto. En una transición observada, la propiedad valió `3` durante Precalentando y pasó a `1` al mostrar Encendido. Los dos sensores de encendido comparten esa lectura. El estado del prefiltro y la conexión local siguen pendientes. Véase [el perfil de referencia](https://github.com/vittorioallegra/ha-dreame-dehum/blob/2f67f6266328d2b3ef1da28579fe6fce38fc16fe/custom_components/dreame_dehum/profiles.py#L118-L125).

## Prueba aislada

Las pruebas de la copia inicial usaron una cuenta y un dispositivo simulados con Home Assistant Core 2026.11.3, `pytest-homeassistant` 2026.11.3 y Python 3.14.10, en un contenedor sin red. Comprobaron la instalación, la actualización de sensores y la descarga de la integración de solo lectura. También comprobaron el rechazo de redirecciones y rutas inesperadas, y la redacción de los diagnósticos.

Resultado del 26/11/2026 para `0.1.7+lab.1`: 23 pruebas superadas. Ruff, el formato, mypy y `pip check` también pasaron. Las cinco advertencias de deprecación proceden de Home Assistant y la dependencia `backoff`.

Comandos en un entorno desechable con las dependencias de desarrollo instaladas:

```bash
python -m pip install -r requirements_dev.txt
python -m ruff check .
python -m ruff format --check .
python -m mypy custom_components
python -m pytest -q
```
