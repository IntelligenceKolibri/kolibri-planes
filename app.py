"""App de planes de negocio de Kolibri (Streamlit).

Local:   streamlit run app.py
Secretos (opcionales, en .streamlit/secrets.toml o en la nube):
  APP_PASSWORD         clave de Kolibri para crear y listar negocios (si falta, todos son administradores)
  DRIVE_FOLDER_ID      carpeta de Drive donde se guardan los negocios
  GOOGLE_SERVICE_ACCOUNT   credenciales de la cuenta de servicio (tabla TOML o texto JSON)
Sin DRIVE_FOLDER_ID y credenciales, se guarda en la carpeta local data/.
"""
import base64
import json

import streamlit as st

from kolibri_planes.backup import BackupError, all_to_zip, business_to_bytes, parse_business, parse_zip, restore_into
from kolibri_planes.finance import build_plan, money
from kolibri_planes.pdf import build_pdf
from kolibri_planes.questions import SECTIONS, completeness, visible_questions
from kolibri_planes.storage import empty_business, get_storage, new_id, normalize_id, valid_id

st.set_page_config(page_title="Plan de negocio · Kolibri", page_icon="🐦", layout="wide")

NAR = "#F14821"
st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;700&display=swap');
html, body, [class*="css"], h1, h2, h3, h4, button, input, textarea, label {{ font-family: Poppins, sans-serif !important; }}
.stApp {{ background: #FFFFFF; }}
h1 {{ font-weight: 700; letter-spacing: -0.5px; color: #060606; }}
h2, h3 {{ font-weight: 700; color: #060606; }}
/* Panel lateral negro, como la barra del sitio */
[data-testid="stSidebar"] {{ background: #060606; border-right: 1px solid rgba(255,255,255,.08); }}
[data-testid="stSidebar"] * {{ color: #F6F2EE; }}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] {{ background: #161616 !important; border: 1px solid #3a3a3a !important; border-radius: 14px !important; }}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] *:not(svg):not(path) {{ background: transparent !important; border-color: transparent !important; box-shadow: none !important; }}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] input {{ color: #FFFFFF !important; }}
[data-testid="stSidebar"] input::placeholder {{ color: #9a9a9a !important; opacity: 1; }}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] svg {{ fill: #F6F2EE !important; color: #F6F2EE !important; }}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"]:focus-within {{ border-color: {NAR} !important; }}
[data-testid="stSidebar"] [data-testid="stExpander"] {{ border: 1px solid #2a2a2a; border-radius: 14px; background: #0e0e0e; }}
/* Botones naranjas redondeados con brillo */
.stButton > button, .stDownloadButton > button {{ border-radius: 999px; font-weight: 700; padding: 10px 24px; background: {NAR} !important; color: #FFFFFF !important; border: 2px solid {NAR} !important; box-shadow: 0 6px 18px rgba(241,72,33,.28); transition: transform .2s, box-shadow .2s; }}
.stButton > button p, .stDownloadButton > button p {{ color: #FFFFFF !important; font-weight: 700; }}
.stButton > button:hover, .stDownloadButton > button:hover {{ background: #EA6B4B !important; border-color: #EA6B4B !important; transform: translateY(-2px); box-shadow: 0 10px 26px rgba(241,72,33,.38); }}
/* Pestañas y tarjetas */
.stTabs [data-baseweb="tab"] {{ font-weight: 500; }}
.stTabs [aria-selected="true"] {{ color: {NAR}; }}
[data-testid="stMetric"] {{ background: #F6F2EE; border: 1px solid #e8e2dc; border-radius: 22px; padding: 16px 20px; }}
[data-testid="stExpander"] {{ border-radius: 14px; }}
.stProgress > div > div > div > div {{ background-color: {NAR}; }}
</style>""", unsafe_allow_html=True)


def _secrets() -> dict:
    try:
        return dict(st.secrets)
    except Exception:
        return {}


def _revision(sec: dict) -> str:
    """Datos no secretos para encontrar errores de configuración (sin mostrar los secretos)."""
    o = sec.get("GOOGLE_OAUTH")
    if not o:
        return " | No hay [GOOGLE_OAUTH] en Secrets."
    o = dict(o)
    cid, cs, rt = str(o.get("client_id", "")), str(o.get("client_secret", "")), str(o.get("refresh_token", ""))
    return (f" | client_id termina en ...{cid[-28:]} | secreto: empieza {cs[:6]!r}, {len(cs)} caracteres"
            f" | token: empieza {rt[:3]!r}, {len(rt)} caracteres, espacios={rt != rt.strip() or ' ' in rt}"
            f" | claves={sorted(o.keys())}")


@st.cache_resource
def _storage():
    try:
        return get_storage(_secrets()), None
    except Exception as e:  # Drive mal configurado: no tirar la app, avisar y guardar en disco
        return get_storage({}), f"{type(e).__name__}: {e}" + _revision(_secrets())


storage, drive_error = _storage()


def guardar(b) -> bool:
    """Guarda sin tumbar la app si Drive falla un momento; avisa y reintenta en el siguiente cambio."""
    try:
        storage.save(b)
        return True
    except Exception as e:
        st.error(f"No se pudo guardar en este momento ({type(e).__name__}). Tus cambios siguen en pantalla; "
                 "intenta de nuevo y descarga un respaldo desde la pestaña Respaldo. Detalle: " + str(e)[:200])
        return False

if drive_error:
    st.warning("No se pudo conectar con Google Drive, así que por ahora se guarda solo en el servidor "
               "(se puede perder al reiniciar). Revisa los secretos de Drive. Detalle: " + drive_error[:700])
secrets = _secrets()
password = secrets.get("APP_PASSWORD")

# ---------- Acceso ----------
with st.sidebar:
    st.image("assets/logo_blanco.png", width=160)
    st.caption("Plan de negocio")
    es_admin = False
    if password:
        clave = st.text_input("Acceso Kolibri", type="password", help="Solo para el equipo de Kolibri.")
        es_admin = clave == password
        if clave and not es_admin:
            st.error("Clave incorrecta.")
    else:
        es_admin = True

    st.subheader("Abrir un negocio")
    id_in = st.text_input("ID del negocio", placeholder="KOL-XXXXXX")
    if st.button("Abrir", use_container_width=True):
        bid = normalize_id(id_in)
        if not valid_id(bid):
            st.error("El ID no tiene el formato correcto (KOL- y 6 caracteres).")
        else:
            biz = storage.load(bid)
            if biz is None:
                st.error("No encontramos ese ID.")
            else:
                st.session_state["biz"] = biz
                st.session_state["admin"] = es_admin

    if es_admin:
        st.subheader("Nuevo negocio")
        if st.button("Crear negocio nuevo", use_container_width=True, type="primary"):
            biz = empty_business(new_id())
            if guardar(biz):
                st.session_state["biz"] = biz
                st.session_state["admin"] = True
        with st.expander("Negocios guardados"):
            try:
                for b in storage.list_all():
                    st.write(f"**{b['id']}** {b['nombre']}")
            except Exception as e:
                st.error(f"No se pudo leer la lista ({type(e).__name__}).")
        with st.expander("Respaldo de todos los negocios"):
            st.caption("Descarga un .zip con todos los negocios, o restaura uno que guardaste antes. Hazlo seguido si Drive aún no está conectado.")
            if st.button("Preparar respaldo", use_container_width=True, key="prep_zip"):
                todos = [b for b in (storage.load(x["id"]) for x in storage.list_all()) if b]
                st.session_state["zip_all"] = all_to_zip(todos) if todos else None
                st.session_state["zip_n"] = len(todos)
            if st.session_state.get("zip_all"):
                st.download_button(f"Descargar respaldo ({st.session_state['zip_n']} negocios)", data=st.session_state["zip_all"],
                                   file_name="Respaldo_Kolibri_negocios.zip", mime="application/zip", use_container_width=True)
            elif "zip_n" in st.session_state:
                st.info("Todavía no hay negocios para respaldar.")
            up_all = st.file_uploader("Restaurar desde .zip o .json", type=["zip", "json"], key="up_all")
            if up_all is not None and st.button("Restaurar negocios", use_container_width=True, key="restore_all"):
                try:
                    datos = up_all.getvalue()
                    lista = parse_zip(datos) if up_all.name.lower().endswith(".zip") else [parse_business(datos)]
                    for b in lista:
                        storage.save(b)
                    st.success(f"Se restauraron {len(lista)} negocio(s): " + ", ".join(b["id"] for b in lista))
                except BackupError as e:
                    st.error(str(e))

biz = st.session_state.get("biz")
if not biz:
    st.title("Plan de negocio")
    st.write("Abre un negocio con su ID en el panel izquierdo" + (" o crea uno nuevo." if es_admin else "."))
    st.stop()

a = biz["answers"]
bid = biz["id"]
snapshot = json.dumps(biz, sort_keys=True, ensure_ascii=False)

st.title(a.get("nombre_negocio") or "Negocio sin nombre")
c1, c2 = st.columns([3, 1])
c1.caption(f"ID: **{bid}**. Guarda este ID: con él puedes volver y seguir editando.")


def _widget(q):
    k = f"{bid}_{q.key}"
    cur = a.get(q.key, q.default)
    if q.kind == "long":
        return st.text_area(q.label, value=cur or "", help=q.help or None, key=k, height=120)
    if q.kind == "number":
        return st.number_input(q.label, value=float(cur or 0.0), min_value=0.0, step=1.0, help=q.help or None, key=k)
    if q.kind == "select":
        opts = ["— elige —"] + list(q.options)
        idx = opts.index(cur) if cur in opts else 0
        v = st.selectbox(q.label, opts, index=idx, help=q.help or None, key=k)
        return "" if v == opts[0] else v
    if q.kind == "multi":
        return st.multiselect(q.label, q.options, default=[x for x in (cur or []) if x in q.options], help=q.help or None, key=k)
    return st.text_input(q.label, value=cur or "", help=q.help or None, key=k)


tabs = st.tabs([s.title for s in SECTIONS] + ["Marca", "Plan financiero", "PDF", "Respaldo"])

for tab, sec in zip(tabs, SECTIONS):
    with tab:
        st.caption(sec.intro)
        for q in visible_questions(sec, a):
            a[q.key] = _widget(q)

with tabs[len(SECTIONS)]:
    st.caption("Logotipo y paleta de colores del negocio. Puedes agregarlos otro día.")
    brand = biz.setdefault("brand", {"colors": [], "logo_b64": None, "logo_name": None})
    up = st.file_uploader("Logotipo (PNG o JPG, máximo 2 MB)", type=["png", "jpg", "jpeg"], key=f"{bid}_logo")
    if up is not None:
        data = up.getvalue()
        if len(data) > 2 * 1024 * 1024:
            st.error("El archivo pesa más de 2 MB.")
        else:
            brand["logo_b64"] = base64.b64encode(data).decode()
            brand["logo_name"] = up.name
    if brand.get("logo_b64"):
        st.image(base64.b64decode(brand["logo_b64"]), width=200, caption=brand.get("logo_name"))
    n = st.number_input("¿Cuántos colores tiene la paleta?", 0, 6, value=len(brand.get("colors") or []), key=f"{bid}_ncol")
    cols = list(brand.get("colors") or []) + ["#F14821"] * 6
    new_cols = []
    row = st.columns(6)
    for i in range(int(n)):
        new_cols.append(row[i].color_picker(f"Color {i + 1}", value=cols[i], key=f"{bid}_col{i}"))
    brand["colors"] = new_cols

plan = build_plan(a)
with tabs[len(SECTIONS) + 1]:
    if not plan.ready:
        st.info("Faltan datos para calcular el plan financiero: " + ", ".join(plan.missing) + ". Llénalos en las pestañas Lo que vendes y Tus números.")
    else:
        m1, m2, m3 = st.columns(3)
        m1.metric("Margen por venta", f"{plan.margin_pct}%")
        m2.metric("Punto de equilibrio (ventas/mes)", f"{plan.break_even_units:,.0f}" if plan.break_even_units else "No se alcanza")
        m3.metric("Recuperas la inversión", f"Mes {plan.payback_month}" if plan.payback_month else f"No en {plan.years} años")
        st.dataframe([{"Año": r["anio"], "Ventas": round(r["ventas"]), "Ingresos": money(r["ingresos"]), "Costo directo": money(r["costo_variable"]),
                       "Gastos fijos": money(r["gastos_fijos"]), "Utilidad": money(r["utilidad"]), "Acumulado": money(r["acumulado"])} for r in plan.annual],
                     hide_index=True, use_container_width=True)
        st.line_chart({"Acumulado (MXN)": [r["acumulado"] for r in plan.monthly]})
        st.caption("Estimación antes de impuestos con los supuestos que capturaste.")

av = completeness(a)
with tabs[len(SECTIONS) + 2]:
    st.progress(av["pct"] / 100, text=f"Avance del cuestionario: {av['pct']}%")
    st.write("Puedes descargar el PDF aunque esté incompleto: lo que falta aparece como **Pendiente**.")
    st.download_button("Descargar PDF", data=build_pdf(biz), file_name=f"Plan_{bid}.pdf", mime="application/pdf", type="primary")

with tabs[len(SECTIONS) + 3]:
    st.write("Guarda una copia de este negocio en tu computadora, o regrésalo a como estaba con un respaldo.")
    st.download_button("Descargar respaldo de este negocio", data=business_to_bytes(biz), file_name=f"Respaldo_{bid}.json",
                       mime="application/json", key=f"{bid}_dl_backup")
    up_b = st.file_uploader("Restaurar desde un respaldo (.json)", type=["json"], key=f"{bid}_up_backup")
    st.caption(f"Lo que hay ahora en {bid} se reemplaza por el contenido del respaldo. El ID no cambia.")
    if up_b is not None and st.button("Restaurar este negocio", key=f"{bid}_do_restore"):
        try:
            nuevo = restore_into(biz, parse_business(up_b.getvalue()))
        except BackupError as e:
            st.error(str(e))
        else:
            storage.save(nuevo)
            for k in [k for k in st.session_state if str(k).startswith(f"{bid}_")]:
                del st.session_state[k]  # que los campos tomen los valores restaurados
            st.session_state["biz"] = nuevo
            st.rerun()

c2.progress(av["pct"] / 100, text=f"{av['pct']}%")

# ---------- Autoguardado ----------
if json.dumps(biz, sort_keys=True, ensure_ascii=False) != snapshot:
    if guardar(biz):
        st.toast("Guardado")
