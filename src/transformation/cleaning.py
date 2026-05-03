"""Funciones de limpieza reutilizables.

Trabajan sobre DataFrames de pandas y aplican transformaciones estándar:
- Normalización de strings (mayúsculas, espacios, tildes).
- Conversión robusta de fechas.
- Eliminación de duplicados con criterio explícito.
- Imputación de valores faltantes con reglas documentadas.
"""
from __future__ import annotations

import unicodedata
from typing import Iterable

import numpy as np
import pandas as pd


def normalize_string(s: str | None) -> str | None:
    """Normaliza un string: trim, colapsa espacios múltiples, capitaliza correctamente.

    Mantiene tildes y caracteres especiales (importante para nombres de países).
    """
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    s = str(s).strip()
    s = " ".join(s.split())  # colapsar espacios múltiples
    return s


def remove_diacritics(s: str | None) -> str | None:
    """Quita tildes para usar en claves de búsqueda."""
    if s is None:
        return None
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def to_date(series: pd.Series) -> pd.Series:
    """Convierte a date de Python (no Timestamp) para mejor consistencia."""
    return pd.to_datetime(series, errors="coerce").dt.date


def drop_duplicates_logged(
    df: pd.DataFrame,
    subset: Iterable[str] | None = None,
    keep: str = "first",
    name: str = "dataset",
) -> tuple[pd.DataFrame, int]:
    """Elimina duplicados y retorna también el conteo de duplicados removidos."""
    n_before = len(df)
    df_clean = df.drop_duplicates(subset=list(subset) if subset else None, keep=keep)
    n_dropped = n_before - len(df_clean)
    return df_clean, n_dropped


def fill_missing_with_strategy(
    series: pd.Series,
    strategy: str = "median",
    fill_value: float | str | None = None,
) -> pd.Series:
    """Imputa valores faltantes con una estrategia explícita.

    Args:
        series: Serie a imputar.
        strategy: 'median' | 'mean' | 'mode' | 'constant' | 'forward' | 'backward'.
        fill_value: usado solo si strategy='constant'.
    """
    if strategy == "median":
        return series.fillna(series.median())
    if strategy == "mean":
        return series.fillna(series.mean())
    if strategy == "mode":
        moda = series.mode()
        return series.fillna(moda.iloc[0] if not moda.empty else None)
    if strategy == "constant":
        return series.fillna(fill_value)
    if strategy == "forward":
        return series.ffill()
    if strategy == "backward":
        return series.bfill()
    raise ValueError(f"Estrategia desconocida: {strategy}")


def detect_outliers_iqr(series: pd.Series, factor: float = 1.5) -> pd.Series:
    """Retorna una máscara booleana marcando outliers según IQR."""
    q1, q3 = series.quantile([0.25, 0.75])
    iqr = q3 - q1
    lo, hi = q1 - factor * iqr, q3 + factor * iqr
    return (series < lo) | (series > hi)
