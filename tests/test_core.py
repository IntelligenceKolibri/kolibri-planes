import base64
import io
import os

from PIL import Image

from kolibri_planes.finance import build_plan
from kolibri_planes.pdf import build_pdf
from kolibri_planes.questions import SECTIONS, completeness, visible_questions
from kolibri_planes.storage import LocalStorage, empty_business, new_id, normalize_id, valid_id

COMPLETO = {
    "nombre_negocio": "Dulce Casa", "tipo_negocio": "Producto físico", "precio": 100.0, "costo_unitario": 40.0,
    "ventas_mes_inicial": 20.0, "crecimiento_mensual": 5.0, "crecimiento_anual": 12.0,
    "gastos_fijos": 800.0, "inversion_inicial": 5000.0, "horizonte": "5 años",
}


def _sec(key):
    return next(s for s in SECTIONS if s.key == key)


def test_preguntas_dinamicas():
    oferta = _sec("oferta")
    keys = lambda a: {q.key for q in visible_questions(oferta, a)}
    assert "inventario" in keys({"tipo_negocio": "Producto físico"})
    assert "inventario" not in keys({"tipo_negocio": "Servicio"})
    assert "horas_por_servicio" in keys({"tipo_negocio": "Servicio"})
    assert "horas_por_servicio" not in keys({"tipo_negocio": "Producto físico"})
    ventas = _sec("ventas")
    assert "tienda_plataforma" in {q.key for q in visible_questions(ventas, {"canales": ["Tienda en línea"]})}
    assert "tienda_plataforma" not in {q.key for q in visible_questions(ventas, {"canales": ["Instagram"]})}


def test_avance_cambia_con_respuestas():
    assert completeness({})["pct"] == 0
    assert completeness({"nombre_negocio": "X"})["pct"] > 0


def test_finanzas_incompleto():
    p = build_plan({"precio": 100})
    assert not p.ready and "Ventas esperadas el primer mes" in p.missing
    p = build_plan({"precio": 50, "costo_unitario": 60, "ventas_mes_inicial": 10})
    assert not p.ready and "Costo directo menor al precio" in p.missing


def test_finanzas_calculos():
    p = build_plan(COMPLETO)
    assert p.ready and p.years == 5 and len(p.monthly) == 60 and len(p.annual) == 5
    m1 = p.monthly[0]
    assert m1["ingresos"] == 2000 and m1["costo_variable"] == 800 and m1["utilidad"] == 400
    assert round(p.monthly[1]["ventas"], 6) == 21.0
    assert p.break_even_units == 800 / 60
    assert p.margin_pct == 60.0
    assert p.annual[0]["acumulado"] == p.monthly[11]["acumulado"]
    # el año 2 crece 12% anual respecto al mes 12
    assert round(p.monthly[23]["ventas"] / p.monthly[11]["ventas"], 4) == 1.12
    assert p.payback_month is not None


def test_capacidad_servicio():
    a = dict(COMPLETO, tipo_negocio="Servicio", ventas_mes_inicial=50.0, capacidad_servicios=10.0)
    p = build_plan(a)
    assert max(r["ventas"] for r in p.monthly) == 10


def test_ids():
    i = new_id()
    assert valid_id(i) and valid_id(i.lower()) and valid_id(i[4:])
    assert normalize_id(" kol-ab 12cd ") == "KOL-AB12CD"
    assert not valid_id("KOL-12") and not valid_id("")


def test_guardado_local(tmp_path):
    st = LocalStorage(str(tmp_path))
    b = empty_business(new_id())
    b["answers"]["nombre_negocio"] = "Café Ñandú ☕"
    st.save(b)
    again = st.load(b["id"])
    assert again["answers"]["nombre_negocio"] == "Café Ñandú ☕"
    assert st.load("KOL-NOEXIS") is None
    assert st.list_all()[0]["id"] == b["id"]


def _png_b64():
    im = Image.new("RGB", (200, 80), "#2B1A0C")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def test_pdf_vacio_y_completo():
    vacio = build_pdf(empty_business("KOL-AAAAAA"))
    assert vacio[:5] == b"%PDF-" and len(vacio) > 5000
    b = empty_business("KOL-BBBBBB")
    b["answers"] = dict(COMPLETO, descripcion="Línea 1 & <b>2</b>\nLínea 3", canales=["Instagram", "Otro"])
    b["brand"] = {"colors": ["#F14821", "#060606", "malo"], "logo_b64": _png_b64(), "logo_name": "x.png"}
    lleno = build_pdf(b)
    assert lleno[:5] == b"%PDF-" and len(lleno) > len(vacio) * 0.8


def test_pdf_logo_corrupto_no_rompe():
    b = empty_business("KOL-CCCCCC")
    b["brand"] = {"colors": [], "logo_b64": "no-es-base64!!", "logo_name": "x"}
    assert build_pdf(b)[:5] == b"%PDF-"


def test_eleccion_de_almacenamiento(monkeypatch, tmp_path):
    from kolibri_planes import storage as S
    llamadas = []
    monkeypatch.setattr(S.DriveStorage, "from_oauth", classmethod(lambda cls, info, folder=None: llamadas.append(("oauth", dict(info), folder)) or "drive-oauth"))
    monkeypatch.setattr(S.DriveStorage, "from_service_account", classmethod(lambda cls, info, folder: llamadas.append(("sa", dict(info), folder)) or "drive-sa"))
    assert isinstance(S.get_storage({}, str(tmp_path)), S.LocalStorage)
    assert S.get_storage({"GOOGLE_SERVICE_ACCOUNT": {"x": 1}}, str(tmp_path)).__class__ is S.LocalStorage  # sin carpeta no usa Drive
    assert S.get_storage({"GOOGLE_OAUTH": {"client_id": "a", "client_secret": "b", "refresh_token": "c"}}) == "drive-oauth"
    assert S.get_storage({"GOOGLE_SERVICE_ACCOUNT": '{"x": 1}', "DRIVE_FOLDER_ID": "F"}) == "drive-sa"
    assert llamadas[0][0] == "oauth" and llamadas[1] == ("sa", {"x": 1}, "F")


def test_respaldo_ida_y_vuelta():
    from kolibri_planes.backup import BackupError, all_to_zip, business_to_bytes, parse_business, parse_zip, restore_into
    import pytest
    b = empty_business("KOL-ABC234")
    b["answers"] = {"nombre_negocio": "Dulce Casa", "precio": 100.0}
    b["brand"]["colors"] = ["#F14821"]
    assert parse_business(business_to_bytes(b))["answers"]["nombre_negocio"] == "Dulce Casa"
    c = empty_business("KOL-ZZZ999")
    assert len(parse_zip(all_to_zip([b, c]))) == 2
    otro = empty_business("KOL-XYZ234")
    r = restore_into(otro, parse_business(business_to_bytes(b)))
    assert r["id"] == "KOL-XYZ234" and r["answers"]["precio"] == 100.0
    for malo in (b"no es json", b"[]", b'{"id": "X"}', b'{"id": "KOL-ABC234", "answers": []}'):
        with pytest.raises(BackupError):
            parse_business(malo)
    with pytest.raises(BackupError):
        parse_zip(b"no es zip")
