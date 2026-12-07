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
- Respaldo manual: pestaña Respaldo (descargar y restaurar un negocio en .json) y, para el administrador, un .zip con todos los negocios en el panel izquierdo.
  Mientras Drive no esté conectado, la carpeta `data/` de la nube se borra al reiniciar la app: descarga respaldos seguido.

## Correr en tu computadora

```
pip install -r requirements.txt
streamlit run app.py
```

## Guardar en Drive

Se usa tu propia cuenta de Google (OAuth), así los archivos son tuyos y usan tu espacio. Con el permiso
`drive.file` la app solo ve lo que ella misma crea: una carpeta "Kolibri Planes - Negocios" con un archivo por negocio.

1. En Google Cloud, crea un proyecto y activa la API de Google Drive.
2. Configura la pantalla de consentimiento OAuth (externa) y publícala en producción, para que el token no caduque a los 7 días.
3. Crea unas credenciales OAuth de tipo "Aplicación web" con `https://developers.google.com/oauthplayground` como URI de redireccionamiento.
4. En OAuth Playground, usa tus credenciales, autoriza el alcance `https://www.googleapis.com/auth/drive.file` y obtén el refresh token.
5. Guarda estos secretos (en `.streamlit/secrets.toml` o en los secretos de la nube; nunca en GitHub):

```
APP_PASSWORD = "clave-del-equipo"

[GOOGLE_OAUTH]
client_id = "..."
client_secret = "..."
refresh_token = "..."
```

Alternativa con cuenta de servicio (`GOOGLE_SERVICE_ACCOUNT` y `DRIVE_FOLDER_ID`): solo funciona con unidades compartidas
de Google Workspace. En un Drive personal, Google no deja que la cuenta de servicio cree archivos.

`APP_PASSWORD` protege crear negocios y ver la lista. Quien tenga un ID puede abrir solo ese negocio.

## Pruebas

```
python -m pytest -q
```

Cubren preguntas dinámicas, cálculos financieros, IDs, guardado local y generación del PDF.
Pendiente de probar con datos reales: la pantalla de Streamlit y el guardado en Drive.
