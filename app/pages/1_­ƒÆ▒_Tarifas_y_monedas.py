"""Página 2: Tarifas y monedas.

Comparador interactivo de tarifas oficiales por circuito + conversor
multimoneda en tiempo real usando el TC más reciente del dataset.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.data_loader import load_tarifas, load_exchange
from app.components.ui import section_header, format_currency

st.set_page_config(page_title="Tarifas y monedas", page_icon="💱", layout="wide")

st.title("Tarifas y monedas")
st.caption("Compara tarifas oficiales por circuito y simula precios en distintas monedas")
st.divider()

# Datos
tarifas = load_tarifas()
exchange = load_exchange()

# TC actual: promedio de los últimos 7 días
tc_recientes = (
    exchange.sort_values("date").groupby("currency").tail(7)
    .groupby("currency")["rate"].mean()
)
tc_pen = float(tc_recientes.get("PEN", 3.7))

# =====================================================================
# Sección 1: Conversor de moneda
# =====================================================================
section_header("Conversor multimoneda", f"TC referencial actual: USD/PEN = {tc_pen:.4f}")

col1, col2, col3 = st.columns([2, 1, 2])

with col1:
    circuito_sel = st.selectbox(
        "Circuito / ruta",
        options=sorted(tarifas["circuito"].unique()),
        index=1,
    )
    tipo_sel = st.selectbox(
        "Tipo de visitante",
        options=tarifas[tarifas["circuito"] == circuito_sel]["tipo_visitante"].unique(),
    )

with col2:
    moneda_destino = st.selectbox(
        "Convertir a",
        options=["USD", "EUR", "GBP", "BRL"],
        index=0,
    )

# Buscar la tarifa
fila = tarifas[
    (tarifas["circuito"] == circuito_sel) &
    (tarifas["tipo_visitante"] == tipo_sel)
]

if not fila.empty:
    tarifa_pen = float(fila.iloc[0]["tarifa_pen"])
    tc_destino = float(tc_recientes.get(moneda_destino, 1.0))
    tarifa_usd = tarifa_pen / tc_pen
    tarifa_destino = tarifa_usd * tc_destino if moneda_destino != "USD" else tarifa_usd

    with col3:
        st.markdown(
            f"""
            <div style='background:#F5F5F5; padding:1rem 1.25rem; border-radius:8px; margin-top:6px;'>
              <div style='font-size:13px; color:#666;'>Tarifa convertida</div>
              <div style='font-size:26px; font-weight:500; margin-top:4px;'>
                {format_currency(tarifa_destino, moneda_destino, decimals=2)}
              </div>
              <div style='font-size:12px; color:#888; margin-top:4px;'>
                Equivale a {format_currency(tarifa_pen, "PEN")} · {format_currency(tarifa_usd, "USD", 2)}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown("")

# =====================================================================
# Sección 2: Tabla comparativa de tarifas
# =====================================================================
section_header(
    "Tabla comparativa de tarifas oficiales",
    "Tarifas vigentes según RM del MINCUL, expresadas en PEN, USD y EUR",
)

tabla = tarifas.copy()
tabla["USD"] = (tabla["tarifa_pen"] / tc_pen).round(2)
tabla["EUR"] = (tabla["USD"] * float(tc_recientes.get("EUR", 0.92))).round(2)

tabla_display = tabla[["circuito", "tipo_visitante", "tarifa_pen", "USD", "EUR"]].rename(
    columns={
        "circuito": "Circuito",
        "tipo_visitante": "Tipo de visitante",
        "tarifa_pen": "PEN",
    }
)

st.dataframe(
    tabla_display,
    use_container_width=True,
    hide_index=True,
    column_config={
        "PEN": st.column_config.NumberColumn(format="S/ %.2f"),
        "USD": st.column_config.NumberColumn(format="$ %.2f"),
        "EUR": st.column_config.NumberColumn(format="€ %.2f"),
    },
)

# =====================================================================
# Sección 3: Visualización de tarifas por circuito
# =====================================================================
section_header(
    "Tarifas Adulto Extranjero por circuito",
    "Comparación visual de las tarifas más altas (segmento internacional)",
)

df_grafico = tarifas[
    tarifas["tipo_visitante"] == "Adulto Extranjero"
].sort_values("tarifa_pen", ascending=True)

fig = px.bar(
    df_grafico,
    x="tarifa_pen", y="circuito",
    orientation="h",
    labels={"tarifa_pen": "PEN", "circuito": ""},
    height=350,
    color="tarifa_pen",
    color_continuous_scale=["#AFA9EC", "#534AB7"],
)
fig.update_layout(
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
    coloraxis_showscale=False,
)
fig.update_xaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig, use_container_width=True)

# =====================================================================
# Sección 4: Volatilidad de TC en el último año
# =====================================================================
section_header(
    "Volatilidad del tipo de cambio (último año)",
    "Variación diaria del TC USD frente a las principales monedas",
)

ultimo_anio = exchange[exchange["date"] >= exchange["date"].max() - pd.Timedelta(days=365)]
ultimo_anio = ultimo_anio[ultimo_anio["currency"].isin(["PEN", "EUR", "GBP", "BRL"])]

# Normalizar al primer valor para comparar variaciones porcentuales
def normalizar(grupo: pd.DataFrame) -> pd.DataFrame:
    grupo = grupo.sort_values("date").copy()
    grupo["indice_100"] = grupo["rate"] / grupo["rate"].iloc[0] * 100
    return grupo

ultimo_anio_norm = ultimo_anio.groupby("currency", group_keys=False).apply(normalizar)

fig_volat = px.line(
    ultimo_anio_norm,
    x="date", y="indice_100", color="currency",
    labels={"date": "", "indice_100": "Índice (base 100)", "currency": "Moneda"},
    height=300,
)
fig_volat.update_layout(
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
    hovermode="x unified",
)
fig_volat.update_xaxes(showgrid=False)
fig_volat.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig_volat, use_container_width=True)

st.caption(
    "Una línea por encima de 100 indica que esa moneda se ha depreciado frente al USD "
    "en el período. Útil para anticipar el impacto en el precio en moneda local."
)
