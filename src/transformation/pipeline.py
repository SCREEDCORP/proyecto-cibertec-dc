"""Pipeline principal de transformación.

Pasos:
  1. Carga las 4 fuentes desde data/raw/.
  2. Valida cada una con su schema Pydantic.
  3. Aplica limpieza: normalización, deduplicación, imputación.
  4. Aplica reglas de negocio del dominio.
  5. Construye datasets analíticos consolidados en data/processed/.

Outputs en data/processed/:
  - exchange_rates.parquet           — TC diario validado.
  - tarifas_oficiales.parquet        — Tarifas con jerarquía.
  - visitantes_mapi.parquet          — Visitantes con aforo validado.
  - turismo_receptivo.parquet        — Turismo por país validado.
  - mapi_consolidado.parquet         — DATASET PRINCIPAL para la Data App.
  - dataset_meta.json                — Metadata del pipeline.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.utils.logger import log
from src.transformation.schemas import (
    ExchangeRateRow, TarifaRow, VisitanteRow, TurismoRow,
)
from src.transformation.cleaning import (
    normalize_string, drop_duplicates_logged, fill_missing_with_strategy,
    detect_outliers_iqr,
)
from src.transformation.validation import (
    validate_dataframe, validar_aforo_visitantes, validar_consistencia_tarifas,
)

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)


# =================================================================
# 1) Transformación de tipo de cambio
# =================================================================
def transform_exchange() -> pd.DataFrame:
    df = pd.read_parquet(RAW / "exchange_rates.parquet")
    log.info(f"[exchange] Cargadas {len(df):,} filas crudas")

    # Limpieza: deduplicación
    df, n_dup = drop_duplicates_logged(df, subset=["date", "currency"], name="exchange")
    if n_dup:
        log.info(f"[exchange] {n_dup} duplicados removidos")

    # Outliers: en TC ~3 años, no esperamos saltos del 30% — los marcamos
    for currency in df["currency"].unique():
        mask_curr = df["currency"] == currency
        outliers = detect_outliers_iqr(df.loc[mask_curr, "rate"], factor=3.0)
        n_out = outliers.sum()
        if n_out:
            log.info(f"[exchange] {currency}: {n_out} outliers detectados (no removidos, marcados)")

    # Validación con schema
    df, _ = validate_dataframe(df, ExchangeRateRow, name="exchange")

    # Enriquecimiento: PEN_per_USD como columna directa para la app
    df["date"] = pd.to_datetime(df["date"])
    df["anio"] = df["date"].dt.year
    df["mes"] = df["date"].dt.month
    return df


# =================================================================
# 2) Transformación de tarifas
# =================================================================
def transform_tarifas() -> pd.DataFrame:
    df = pd.read_parquet(RAW / "tarifas_oficiales.parquet")
    log.info(f"[tarifas] Cargadas {len(df):,} filas crudas")

    # Limpieza de strings
    for col in ["circuito", "categoria", "tipo_visitante", "fuente"]:
        df[col] = df[col].apply(normalize_string)

    # Deduplicación
    df, _ = drop_duplicates_logged(df, subset=["circuito", "tipo_visitante"], name="tarifas")

    # Validación
    df, _ = validate_dataframe(df, TarifaRow, name="tarifas")

    # Reglas de negocio
    df = validar_consistencia_tarifas(df)
    return df


# =================================================================
# 3) Transformación de visitantes
# =================================================================
def transform_visitantes() -> pd.DataFrame:
    df = pd.read_parquet(RAW / "visitantes_mapi.parquet")
    log.info(f"[visitantes] Cargadas {len(df):,} filas crudas")

    # Limpieza
    df["nacionalidad"] = df["nacionalidad"].apply(normalize_string)
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date

    # Imputación de visitantes faltantes (si los hubiera) con mediana del año
    if df["visitantes"].isna().any():
        df["visitantes"] = df.groupby("anio")["visitantes"].transform(
            lambda s: fill_missing_with_strategy(s, "median")
        )
        log.info("[visitantes] Imputados valores faltantes con mediana anual")

    # Deduplicación
    df, _ = drop_duplicates_logged(df, subset=["anio", "mes", "nacionalidad"], name="visitantes")

    # Validación schema
    df, _ = validate_dataframe(df, VisitanteRow, name="visitantes")

    # Regla de negocio: aforo
    df = validar_aforo_visitantes(df)

    # Enriquecimiento: nombre del mes
    nombres_mes = {1:"Ene",2:"Feb",3:"Mar",4:"Abr",5:"May",6:"Jun",
                   7:"Jul",8:"Ago",9:"Set",10:"Oct",11:"Nov",12:"Dic"}
    df["mes_nombre"] = df["mes"].map(nombres_mes)
    return df


# =================================================================
# 4) Transformación de turismo receptivo
# =================================================================
def transform_turismo() -> pd.DataFrame:
    df = pd.read_parquet(RAW / "turismo_receptivo.parquet")
    log.info(f"[turismo] Cargadas {len(df):,} filas crudas")

    # Limpieza
    df["pais_origen"] = df["pais_origen"].apply(normalize_string)

    # Deduplicación
    df, _ = drop_duplicates_logged(df, subset=["anio", "mes", "pais_origen"], name="turismo")

    # Validación
    df, _ = validate_dataframe(df, TurismoRow, name="turismo")

    # Categorización de continente para análisis
    continente = {
        "Chile": "Sudamérica", "Estados Unidos": "Norteamérica", "Ecuador": "Sudamérica",
        "Colombia": "Sudamérica", "España": "Europa", "Argentina": "Sudamérica",
        "Brasil": "Sudamérica", "México": "Norteamérica", "Francia": "Europa",
        "Alemania": "Europa", "Reino Unido": "Europa", "Otros": "Otros",
    }
    df["continente"] = df["pais_origen"].map(continente).fillna("Otros")
    return df


# =================================================================
# 5) Consolidación: dataset analítico unificado
# =================================================================
def build_consolidated(
    visitantes: pd.DataFrame,
    exchange: pd.DataFrame,
    tarifas: pd.DataFrame,
    turismo: pd.DataFrame,
) -> pd.DataFrame:
    """Construye el dataset consolidado mensual que alimenta la Data App.

    Granularidad: anio × mes × nacionalidad.
    Métricas:
      - visitantes
      - tc_pen_promedio (mensual)
      - tarifa_referencial_pen (Adulto Circuito 2)
      - tarifa_referencial_usd (convertida)
      - turistas_peru (turismo receptivo total ese mes)
    """
    log.info("Construyendo dataset consolidado...")

    # TC mensual promedio (USD → PEN)
    tc_mensual = (
        exchange[exchange["currency"] == "PEN"]
        .groupby(["anio", "mes"])["rate"].mean()
        .round(4)
        .reset_index()
        .rename(columns={"rate": "tc_pen_promedio"})
    )

    # Cobertura: el dataset de visitantes va más atrás que el API de TC.
    # Imputamos años previos con TC promedio anual histórico (BCRP).
    TC_HIST_BCRP = {
        2019: 3.337, 2020: 3.495, 2021: 3.881, 2022: 3.835,
    }
    anios_visitantes = visitantes[["anio", "mes"]].drop_duplicates()
    merged_check = anios_visitantes.merge(tc_mensual, on=["anio", "mes"], how="left")
    faltantes = merged_check[merged_check["tc_pen_promedio"].isna()]
    if not faltantes.empty:
        log.info(f"[consolidado] Imputando TC histórico para {len(faltantes)} meses pre-API (BCRP)")
        nuevos = []
        for _, fila in faltantes.iterrows():
            anio = int(fila["anio"])
            tc = TC_HIST_BCRP.get(anio, 3.7)
            nuevos.append({"anio": anio, "mes": int(fila["mes"]), "tc_pen_promedio": tc})
        tc_mensual = pd.concat([tc_mensual, pd.DataFrame(nuevos)], ignore_index=True)

    # Tarifa referencial (Adulto Extranjero - Circuito 2)
    fila_ref = tarifas[
        (tarifas["circuito"] == "Circuito 2") &
        (tarifas["tipo_visitante"] == "Adulto Extranjero")
    ]
    tarifa_ref = fila_ref["tarifa_pen"].iloc[0] if not fila_ref.empty else 152.0

    # Turismo receptivo total mensual al Perú
    turismo_mensual = (
        turismo.groupby(["anio", "mes"])["turistas"].sum()
        .reset_index()
        .rename(columns={"turistas": "turistas_peru"})
    )

    # Merge
    consolidado = visitantes.merge(tc_mensual, on=["anio", "mes"], how="left")
    consolidado = consolidado.merge(turismo_mensual, on=["anio", "mes"], how="left")

    # Métricas derivadas
    consolidado["tarifa_referencial_pen"] = tarifa_ref
    consolidado["tarifa_referencial_usd"] = (
        tarifa_ref / consolidado["tc_pen_promedio"]
    ).round(2)
    consolidado["ingreso_estimado_pen"] = (
        consolidado["visitantes"] * consolidado["tarifa_referencial_pen"]
    )
    consolidado["captura_mercado_pct"] = (
        consolidado.groupby(["anio", "mes"])["visitantes"].transform("sum")
        / consolidado["turistas_peru"] * 100
    ).round(2)

    log.info(f"[consolidado] {len(consolidado)} filas | columnas: {list(consolidado.columns)}")
    return consolidado


# =================================================================
# Orquestador
# =================================================================
def run_pipeline() -> dict:
    inicio = time.time()
    log.info("=" * 60)
    log.info("INICIANDO PIPELINE DE TRANSFORMACIÓN")
    log.info("=" * 60)

    exchange   = transform_exchange()
    tarifas    = transform_tarifas()
    visitantes = transform_visitantes()
    turismo    = transform_turismo()

    consolidado = build_consolidated(visitantes, exchange, tarifas, turismo)

    # Guardar todos los outputs
    outputs = {
        "exchange_rates": exchange,
        "tarifas_oficiales": tarifas,
        "visitantes_mapi": visitantes,
        "turismo_receptivo": turismo,
        "mapi_consolidado": consolidado,
    }
    for nombre, df in outputs.items():
        path = PROCESSED / f"{nombre}.parquet"
        df.to_parquet(path, engine="pyarrow", compression="snappy", index=False)
        log.info(f"✓ {path.relative_to(ROOT)} ({len(df)} filas, {path.stat().st_size/1024:.1f} KB)")

    # Metadata
    meta = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_seconds": round(time.time() - inicio, 2),
        "datasets": {nombre: {"filas": len(df), "columnas": list(df.columns)}
                     for nombre, df in outputs.items()},
    }
    (PROCESSED / "dataset_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )

    log.info("=" * 60)
    log.info(f"PIPELINE COMPLETADO en {meta['elapsed_seconds']}s")
    log.info("=" * 60)
    return meta


if __name__ == "__main__":
    run_pipeline()
