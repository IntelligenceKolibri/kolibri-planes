# Kolibri Planes

App para armar el plan de negocio y el plan financiero de un emprendedor con un cuestionario dinámico.
Cada negocio tiene un ID (`KOL-XXXXXX`): con él se vuelve a entrar para editar, agregar logotipo y colores,
y descargar el PDF con la plantilla de Kolibri, aunque esté incompleto (lo que falta sale como "Pendiente").

## Qué hace

- Cuestionario por secciones; algunas preguntas aparecen según lo que respondes (por ejemplo, inventario solo si vendes productos).
- Plan financiero a 3 o 5 años, calculado con las respuestas (`kolibri_planes/finance.py` explica los supuestos). Antes de impuestos.
- Pestaña Marca: logotipo y paleta de colores del negocio.
- PDF con logo, colores y tipografía de Kolibri.
- Guardado automático. En Drive si hay credenciales; si no, en la carpeta local `data/`.

## Correr en tu computadora

```
pip install -r requirements.txt
streamlit run app.py
```

## Guardar en Drive

1. En Google Cloud, crea una cuenta de servicio y activa la API de Google Drive.
2. Crea una carpeta en tu Drive y compártela con el correo de la cuenta de servicio, como editora.
3. Guarda estos secretos (`.streamlit/secrets.toml` o los secretos de la nube; nunca en GitHub):

```
APP_PASSWORD = "clave-del-equipo"
DRIVE_FOLDER_ID = "id-de-la-carpeta"
GOOGLE_SERVICE_ACCOUNT = '''{ ...contenido del JSON de la cuenta de servicio... }'''
```

`APP_PASSWORD` protege crear negocios y ver la lista. Quien tenga un ID puede abrir solo ese negocio.

## Pruebas

```
python -m pytest -q
```

Cubren preguntas dinámicas, cálculos financieros, IDs, guardado local y generación del PDF.
Pendiente de probar con datos reales: la pantalla de Streamlit y el guardado en Drive.
