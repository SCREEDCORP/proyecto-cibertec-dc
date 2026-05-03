"""Página 4: Mercados emisores.

Drill-down por continente y país de origen del turismo receptivo al Perú.
Útil para identificar mercados objetivo para campañas de marketing de GOTRIP.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.data_loader import load_turismo
from app.components.ui import section_header, format_compact

st.set_page_config(page_title="Mercados emisores", page_icon="🌎", layout="wide")

st.title("Mercados emisores")
st.caption("¿De dónde vienen los turistas? Análisis por continente y país de origen")
st.divider()

# Datos
turismo = load_turismo()

# =====================================================================
# Filtros locales
# =====================================================================
with st.sidebar:
    st.markdown("### Filtros de mercados")
    anios = sorted(turismo["anio"].unique())
    rango = st.select_slider(
        "Rango de años", options=anios, value=(anios[0], anios[-1]),
    )
    continentes = st.multiselect(
        "Continente(s)",
        options=sorted(turismo["continente"].unique()),
        default=sorted(turismo["continente"].unique()),
    )

anio_min, anio_max = rango
df_f = turismo[
    (turismo["anio"].between(anio_min, anio_max)) &
    (turismo["continente"].isin(continentes))
].copy()

if df_f.empty:
    st.warning("No hay datos para los filtros seleccionados.")
    st.stop()


# =====================================================================
# KPIs de mercado
# =====================================================================
total_turistas = df_f["turistas"].sum()
n_paises = df_f["pais_origen"].nunique()
top1 = df_f.groupby("pais_origen")["turistas"].sum().idxmax()
share_top1 = df_f.groupby("pais_origen")["turistas"].sum().max() / total_turistas * 100

c1, c2, c3, c4 = st.columns(4)
c1.metric("Turistas totales", format_compact(total_turistas))
c2.metric("Países origen", str(n_paises))
c3.metric("Mercado #1", top1)
c4.metric("Share del #1", f"{share_top1:.1f}%")

st.markdown("")


# =====================================================================
# Distribución por continente (treemap)
# =====================================================================
section_header(
    "Distribución por continente y país",
    "Tamaño del rectángulo proporcional al volumen de turistas",
)

por_pais = df_f.groupby(["continente", "pais_origen"], as_index=False)["turistas"].sum()

fig_tree = px.treemap(
    por_pais,
    path=["continente", "pais_origen"],
    values="turistas",
    color="turistas",
    color_continuous_scale=["#FAEEDA", "#EF9F27", "#854F0B"],
    height=420,
)
fig_tree.update_layout(margin=dict(l=0, r=0, t=10, b=0))
st.plotly_chart(fig_tree, use_container_width=True)


# =====================================================================
# Evolución de los top 5 mercados
# =====================================================================
section_header(
    "Evolución de los principales mercados",
    "Series anuales de los 5 mercados con mayor volumen acumulado",
)

top5 = (
    df_f.groupby("pais_origen")["turistas"].sum()
    .sort_values(ascending=False).head(5).index.tolist()
)
df_top5 = df_f[df_f["pais_origen"].isin(top5)].groupby(
    ["anio", "pais_origen"], as_index=False
)["turistas"].sum()

fig_evol = px.line(
    df_top5, x="anio", y="turistas", color="pais_origen",
    markers=True,
    labels={"anio": "Año", "turistas": "Turistas", "pais_origen": "País"},
    height=380,
    color_discrete_sequence=px.colors.qualitative.Set2,
)
fig_evol.update_layout(
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
    hovermode="x unified",
)
fig_evol.update_xaxes(showgrid=False, dtick=1)
fig_evol.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig_evol, use_container_width=True)


# =====================================================================
# Estacionalidad por mercado
# =====================================================================
section_header(
    "Estacionalidad por mercado seleccionado",
    "Patrón mensual de llegadas para un país específico — útil para campañas",
)

pais_sel = st.selectbox(
    "País a analizar",
    options=sorted(df_f["pais_origen"].unique()),
    index=0,
)

df_pais = df_f[df_f["pais_origen"] == pais_sel].groupby("mes", as_index=False)["turistas"].sum()
nombres_mes = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
               "Jul", "Ago", "Set", "Oct", "Nov", "Dic"]
df_pais["mes_nombre"] = df_pais["mes"].apply(lambda m: nombres_mes[m - 1])

fig_estac = px.bar(
    df_pais.sort_values("mes"),
    x="mes_nombre", y="turistas",
    labels={"mes_nombre": "", "turistas": "Turistas (acum.)"},
    height=300,
)
fig_estac.update_traces(marker_color="#1D9E75")
fig_estac.update_layout(
    margin=dict(l=0, r=0, t=10, b=0),
    plot_bgcolor="white",
)
fig_estac.update_xaxes(showgrid=False, categoryorder="array", categoryarray=nombres_mes)
fig_estac.update_yaxes(showgrid=True, gridcolor="#F5F5F5")
st.plotly_chart(fig_estac, use_container_width=True)

# Insight automático
mes_pico_pais = df_pais.loc[df_pais["turistas"].idxmax()]
share_mes_pico = mes_pico_pais["turistas"] / df_pais["turistas"].sum() * 100
st.info(
    f"**Recomendación de marketing:** el mes más fuerte para "
    f"**{pais_sel}** es **{mes_pico_pais['mes_nombre']}** "
    f"({share_mes_pico:.1f}% del volumen anual). "
    f"Anticipar campañas 60-90 días antes maximiza conversión."
)


# =====================================================================
# Tabla detalle
# =====================================================================
with st.expander("Ver tabla completa por país"):
    tabla = (
        df_f.groupby("pais_origen", as_index=False)["turistas"].sum()
        .sort_values("turistas", ascending=False)
    )
    tabla["share_%"] = (tabla["turistas"] / tabla["turistas"].sum() * 100).round(2)
    st.dataframe(tabla, use_container_width=True, hide_index=True)
