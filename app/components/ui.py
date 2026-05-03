"""Componentes UI reutilizables para la Data App.

Encapsulan patrones que se repiten entre páginas: KPI cards, formateadores
de números, conversores de moneda. Centralizar acá hace el código de las
páginas más limpio y consistente.
"""
from __future__ import annotations

import streamlit as st


def format_int(n: float | int) -> str:
    """Formato de enteros con separadores de miles."""
    return f"{int(n):,}".replace(",", " ")


def format_currency(n: float | int, currency: str = "PEN", decimals: int = 0) -> str:
    """Formato de moneda con prefijo según código."""
    prefijo = {"PEN": "S/", "USD": "US$", "EUR": "€", "GBP": "£", "BRL": "R$"}.get(currency, currency)
    return f"{prefijo} {n:,.{decimals}f}".replace(",", " ")


def format_compact(n: float | int) -> str:
    """Formato compacto: 1.2M, 350K, etc."""
    if abs(n) >= 1e9:
        return f"{n/1e9:.1f}B"
    if abs(n) >= 1e6:
        return f"{n/1e6:.2f}M"
    if abs(n) >= 1e3:
        return f"{n/1e3:.0f}K"
    return f"{n:.0f}"


def kpi_row(kpis: list[dict]) -> None:
    """Renderiza una fila de KPI cards usando st.metric.

    Args:
        kpis: lista de dicts con keys 'label', 'value', 'delta' (opcional),
              'help' (opcional).
    """
    cols = st.columns(len(kpis))
    for col, kpi in zip(cols, kpis):
        col.metric(
            label=kpi["label"],
            value=kpi["value"],
            delta=kpi.get("delta"),
            help=kpi.get("help"),
        )


def section_header(titulo: str, subtitulo: str | None = None) -> None:
    """Encabezado consistente para secciones de cada página."""
    st.markdown(f"### {titulo}")
    if subtitulo:
        st.caption(subtitulo)
