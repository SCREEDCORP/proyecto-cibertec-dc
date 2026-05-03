"""Tests para src/transformation/cleaning.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.transformation.cleaning import (
    normalize_string,
    remove_diacritics,
    drop_duplicates_logged,
    fill_missing_with_strategy,
    detect_outliers_iqr,
)


class TestNormalizeString:
    def test_strip_y_colapsa_espacios(self):
        assert normalize_string("  hola   mundo  ") == "hola mundo"

    def test_none_devuelve_none(self):
        assert normalize_string(None) is None

    def test_nan_devuelve_none(self):
        assert normalize_string(float("nan")) is None

    def test_mantiene_tildes(self):
        assert normalize_string("España") == "España"


class TestRemoveDiacritics:
    def test_quita_tildes(self):
        assert remove_diacritics("España") == "Espana"
        assert remove_diacritics("Perú") == "Peru"

    def test_none_devuelve_none(self):
        assert remove_diacritics(None) is None


class TestDropDuplicates:
    def test_remueve_duplicados_y_reporta_conteo(self):
        df = pd.DataFrame({"a": [1, 1, 2, 3], "b": ["x", "x", "y", "z"]})
        clean, n = drop_duplicates_logged(df, subset=["a", "b"])
        assert len(clean) == 3
        assert n == 1

    def test_sin_duplicados(self):
        df = pd.DataFrame({"a": [1, 2, 3]})
        clean, n = drop_duplicates_logged(df)
        assert len(clean) == 3
        assert n == 0


class TestFillMissing:
    def test_estrategia_median(self):
        s = pd.Series([1.0, 2.0, np.nan, 4.0])
        result = fill_missing_with_strategy(s, "median")
        assert result.isna().sum() == 0
        assert result.iloc[2] == 2.0  # mediana de [1,2,4]

    def test_estrategia_constant(self):
        s = pd.Series([1.0, np.nan, 3.0])
        result = fill_missing_with_strategy(s, "constant", fill_value=0)
        assert result.iloc[1] == 0

    def test_estrategia_invalida(self):
        s = pd.Series([1.0, 2.0])
        with pytest.raises(ValueError):
            fill_missing_with_strategy(s, "estrategia_inexistente")


class TestDetectOutliers:
    def test_detecta_outliers(self):
        s = pd.Series([10, 11, 12, 13, 14, 100])  # 100 es outlier
        outliers = detect_outliers_iqr(s)
        assert outliers.iloc[-1] == True
        assert outliers.iloc[:-1].sum() == 0

    def test_sin_outliers(self):
        s = pd.Series([10, 11, 12, 13, 14])
        outliers = detect_outliers_iqr(s)
        assert outliers.sum() == 0
