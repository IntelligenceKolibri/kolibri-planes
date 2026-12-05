"""Plan financiero a 3 o 5 años a partir de las respuestas del cuestionario.

Supuestos (todo antes de impuestos):
- Ventas del mes 1 = `ventas_mes_inicial`. Durante el año 1 crecen `crecimiento_mensual` % cada mes.
- Desde el año 2, el crecimiento mensual equivale a `crecimiento_anual` % al año.
- Ingresos = ventas x precio. Costo variable = ventas x costo directo por venta.
- Gastos fijos y presupuesto de promoción son mensuales y constantes.
- Si el negocio es de servicios y hay capacidad máxima mensual, las ventas no la superan.
"""
from dataclasses import dataclass, field


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


@dataclass
class FinancePlan:
    ready: bool
    missing: list = field(default_factory=list)
    years: int = 3
    monthly: list = field(default_factory=list)   # una fila por mes
    annual: list = field(default_factory=list)    # una fila por año
    break_even_units: float | None = None
    payback_month: int | None = None
    margin_pct: float | None = None


def build_plan(answers: dict) -> FinancePlan:
    a = answers
    precio = _num(a.get("precio"))
    costo = _num(a.get("costo_unitario"))
    ventas0 = _num(a.get("ventas_mes_inicial"))
    gastos = _num(a.get("gastos_fijos")) + _num(a.get("presupuesto_marketing"))
    inversion = _num(a.get("inversion_inicial"))
    g_mes = _num(a.get("crecimiento_mensual"), 5.0) / 100
    g_anio = _num(a.get("crecimiento_anual"), 15.0) / 100
    years = 5 if str(a.get("horizonte", "3 años")).startswith("5") else 3
    capacidad = _num(a.get("capacidad_servicios"))
    es_servicio_puro = a.get("tipo_negocio") == "Servicio"

    missing = []
    if precio <= 0:
        missing.append("Precio promedio por venta")
    if ventas0 <= 0:
        missing.append("Ventas esperadas el primer mes")
    if not missing and costo >= precio:
        missing.append("Costo directo menor al precio")
    if missing:
        return FinancePlan(ready=False, missing=missing, years=years)

    g_mes_post = (1 + g_anio) ** (1 / 12) - 1
    monthly, ventas = [], ventas0
    acumulado = -inversion
    payback = None
    for m in range(1, years * 12 + 1):
        if m > 1:
            ventas *= 1 + (g_mes if m <= 12 else g_mes_post)
        v = ventas
        if es_servicio_puro and capacidad > 0:
            v = min(v, capacidad)
        ingresos = v * precio
        var = v * costo
        utilidad = ingresos - var - gastos
        acumulado += utilidad
        if payback is None and acumulado >= 0:
            payback = m
        monthly.append({"mes": m, "ventas": v, "ingresos": ingresos, "costo_variable": var,
                        "gastos_fijos": gastos, "utilidad": utilidad, "acumulado": acumulado})

    annual = []
    for y in range(years):
        rows = monthly[y * 12:(y + 1) * 12]
        annual.append({
            "anio": y + 1,
            "ventas": sum(r["ventas"] for r in rows),
            "ingresos": sum(r["ingresos"] for r in rows),
            "costo_variable": sum(r["costo_variable"] for r in rows),
            "gastos_fijos": sum(r["gastos_fijos"] for r in rows),
            "utilidad": sum(r["utilidad"] for r in rows),
            "acumulado": rows[-1]["acumulado"],
        })

    margen_unit = precio - costo
    return FinancePlan(
        ready=True, years=years, monthly=monthly, annual=annual,
        break_even_units=(gastos / margen_unit) if margen_unit > 0 else None,
        payback_month=payback,
        margin_pct=round(100 * margen_unit / precio, 1),
    )


def money(x) -> str:
    return f"${x:,.0f}" if x >= 0 else f"-${abs(x):,.0f}"
