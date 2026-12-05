"""Cuestionario dinámico del plan de negocio.

Cada pregunta tiene una clave (key), una etiqueta, un tipo y, opcionalmente,
una condición `show_if` que decide si se muestra según las respuestas previas.
Las respuestas se guardan en un diccionario plano: {key: valor}.
"""
from dataclasses import dataclass
from typing import Callable, Optional

TIPOS_NEGOCIO = ["Servicio", "Producto físico", "Producto digital", "Comercio (reventa)", "Mixto"]
CANALES = ["Instagram", "Facebook", "WhatsApp", "Tienda en línea", "Marketplace", "Recomendación", "Venta directa", "Otro"]
ETAPAS = ["Solo es una idea", "Ya vendí algo", "Vendo de forma constante"]


@dataclass
class Question:
    key: str
    label: str
    kind: str = "text"  # text | long | number | select | multi
    help: str = ""
    options: Optional[list] = None
    default: object = None
    show_if: Optional[Callable[[dict], bool]] = None
    required_for_plan: bool = False


@dataclass
class Section:
    key: str
    title: str
    intro: str
    questions: list


def _es_producto(a):
    return a.get("tipo_negocio") in ("Producto físico", "Producto digital", "Comercio (reventa)", "Mixto")


def _es_servicio(a):
    return a.get("tipo_negocio") in ("Servicio", "Mixto")


SECTIONS = [
    Section("negocio", "Tu negocio", "Lo básico para que cualquiera entienda qué haces.", [
        Question("nombre_negocio", "Nombre del negocio", required_for_plan=True),
        Question("responsable", "Nombre de la persona responsable"),
        Question("ciudad", "Ciudad o zona donde operas", help="Si es 100% en línea, escribe 'En línea' y el país."),
        Question("tipo_negocio", "¿Qué vendes principalmente?", "select", options=TIPOS_NEGOCIO, required_for_plan=True),
        Question("etapa", "¿En qué etapa estás?", "select", options=ETAPAS),
        Question("descripcion", "Cuéntanos tu negocio con tus palabras", "long",
                 help="Escribe con calma: qué haces, cómo empezó la idea y qué te diferencia.", required_for_plan=True),
    ]),
    Section("cliente", "Tu cliente y el problema", "Quién te compra y por qué.", [
        Question("cliente_ideal", "¿Quién es tu cliente ideal?", "long",
                 help="Edad aproximada, a qué se dedica, qué le preocupa.", required_for_plan=True),
        Question("problema", "¿Qué problema le resuelves?", "long", required_for_plan=True),
        Question("propuesta_valor", "¿Por qué te elegirían a ti y no a otro?", "long", required_for_plan=True),
        Question("competencia", "¿Quién más ofrece algo parecido y cuánto cobra?", "long"),
    ]),
    Section("oferta", "Lo que vendes", "Productos o servicios y sus precios.", [
        Question("oferta", "Lista de productos o servicios", "long", help="Uno por línea, con su precio si ya lo tienes."),
        Question("precio", "Precio promedio por venta (MXN)", "number", default=0.0, required_for_plan=True),
        Question("costo_unitario", "Costo directo de cada venta (MXN)", "number", default=0.0,
                 help="Lo que te cuesta producir o entregar una venta: materiales, comisiones, pago a quien lo hace.",
                 required_for_plan=True),
        Question("costo_produccion", "¿Dónde produces o de dónde lo compras?", "long", show_if=_es_producto),
        Question("inventario", "¿Cuánto inventario necesitas tener antes de vender?", "text", show_if=_es_producto),
        Question("horas_por_servicio", "¿Cuántas horas te lleva cada servicio?", "number", default=0.0, show_if=_es_servicio),
        Question("capacidad_servicios", "¿Cuántos servicios puedes entregar al mes?", "number", default=0.0, show_if=_es_servicio),
    ]),
    Section("ventas", "Cómo vas a vender", "Canales y primeras acciones.", [
        Question("canales", "¿Por dónde te van a encontrar?", "multi", options=CANALES),
        Question("canal_otro", "¿Cuál otro canal?", show_if=lambda a: "Otro" in (a.get("canales") or [])),
        Question("tienda_plataforma", "¿En qué plataforma está tu tienda en línea?", show_if=lambda a: "Tienda en línea" in (a.get("canales") or [])),
        Question("primeras_acciones", "¿Qué harás en tus primeros 30 días para conseguir clientes?", "long"),
        Question("presupuesto_marketing", "Presupuesto mensual de promoción (MXN)", "number", default=0.0),
    ]),
    Section("numeros", "Tus números", "Con esto calculamos el plan financiero. Si no sabes algo, pon tu mejor estimación.", [
        Question("ventas_mes_inicial", "¿Cuántas ventas esperas el primer mes?", "number", default=0.0, required_for_plan=True),
        Question("crecimiento_mensual", "¿Cuánto crees que crezcan tus ventas cada mes durante el primer año? (%)", "number", default=5.0,
                 help="Una cifra prudente suele estar entre 3 y 8 por ciento.", required_for_plan=True),
        Question("crecimiento_anual", "¿Y cada año después del primero? (%)", "number", default=15.0),
        Question("gastos_fijos", "Gastos fijos mensuales (MXN)", "number", default=0.0,
                 help="Lo que pagas aunque no vendas: renta, internet, herramientas, sueldos fijos.", required_for_plan=True),
        Question("inversion_inicial", "Inversión inicial (MXN)", "number", default=0.0, required_for_plan=True),
        Question("horizonte", "¿Proyección a cuántos años?", "select", options=["3 años", "5 años"], default="3 años"),
    ]),
    Section("legal", "Lo legal", "Para ordenar el arranque formal.", [
        Question("registro_marca", "¿Ya registraste tu marca?", "select", options=["Sí", "No", "En proceso"]),
        Question("regimen", "¿Cómo vas a tributar?", "select", options=["Aún no lo sé", "RESICO persona física", "Persona moral", "Otro"]),
        Question("razon_social", "Razón social o nombre fiscal (si ya existe)", show_if=lambda a: a.get("regimen") in ("RESICO persona física", "Persona moral", "Otro")),
    ]),
    Section("metas", "Metas y riesgos", "A dónde quieres llegar y qué podría salir mal.", [
        Question("meta_6_meses", "¿Dónde quieres estar en 6 meses?", "long"),
        Question("meta_12_meses", "¿Y en 12 meses?", "long"),
        Question("riesgos", "¿Qué podría impedirte lograrlo?", "long"),
        Question("apoyo", "¿Qué apoyo necesitas?", "long"),
    ]),
]


def visible_questions(section: Section, answers: dict) -> list:
    return [q for q in section.questions if q.show_if is None or q.show_if(answers)]


def all_questions() -> list:
    return [q for s in SECTIONS for q in s.questions]


def is_filled(value) -> bool:
    if value is None:
        return False
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) > 0
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip() != ""


def completeness(answers: dict) -> dict:
    """Avance del cuestionario: por sección y total (solo cuenta preguntas visibles)."""
    per = {}
    total = filled = 0
    for s in SECTIONS:
        qs = visible_questions(s, answers)
        f = sum(1 for q in qs if is_filled(answers.get(q.key)))
        per[s.key] = (f, len(qs))
        total += len(qs)
        filled += f
    return {"sections": per, "filled": filled, "total": total, "pct": round(100 * filled / total) if total else 0}
