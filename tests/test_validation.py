"""Tests para src/transformation/schemas.py y validation.py"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.transformation.schemas import (
    ExchangeRateRow, TarifaRow, VisitanteRow, TurismoRow,
)
from src.transformation.validation import (
    validate_dataframe, validar_aforo_visitantes, AFORO_MENSUAL_MAX,
)
from pydantic import ValidationError


class TestExchangeRateSchema:
    def test_fila_valida(self):
        row = ExchangeRateRow(date=date(2024, 1, 1), base="USD", currency="PEN", rate=3.75)
        assert row.rate == 3.75

    def test_rate_negativo_falla(self):
        with pytest.raises(ValidationError):
            ExchangeRateRow(date=date(2024, 1, 1), base="USD", currency="PEN", rate=-1.0)

    def test_currency_largo_invalido(self):
        with pytest.raises(ValidationError):
            ExchangeRateRow(date=date(2024, 1, 1), base="USD", currency="PESO", rate=3.75)


class TestTarifaSchema:
    def test_fila_valida(self):
        row = TarifaRow(
            circuito="Circuito 2", categoria="Clásico",
            tipo_visitante="Adulto Extranjero", tarifa_pen=152.0,
            vigencia_desde=date(2024, 1, 1), fuente="RM",
        )
        assert row.tarifa_pen == 152.0

    def test_tipo_visitante_invalido(self):
        with pytest.raises(ValidationError):
            TarifaRow(
                circuito="Circuito 2", categoria="Clásico",
                tipo_visitante="Tipo Inventado", tarifa_pen=100.0,
                vigencia_desde=date(2024, 1, 1), fuente="X",
            )

    def test_tarifa_excesiva(self):
        with pytest.raises(ValidationError):
            TarifaRow(
                circuito="Circuito 2", categoria="Clásico",
                tipo_visitante="Adulto Extranjero", tarifa_pen=10000.0,
                vigencia_desde=date(2024, 1, 1), fuente="X",
            )


class TestVisitanteSchema:
    def test_fila_valida(self):
        row = VisitanteRow(
            anio=2024, mes=7, fecha=date(2024, 7, 1),
            nacionalidad="Extranjero", visitantes=80000, fuente="MINCUL",
        )
        assert row.visitantes == 80000

    def test_mes_fuera_de_rango(self):
        with pytest.raises(ValidationError):
            VisitanteRow(
                anio=2024, mes=13, fecha=date(2024, 1, 1),
                nacionalidad="Extranjero", visitantes=100, fuente="X",
            )


class TestValidateDataframe:
    def test_separa_validas_e_invalidas(self):
        df = pd.DataFrame({
            "anio": [2024, 2024],
            "mes": [7, 99],  # segunda fila tiene mes inválido
            "fecha": [date(2024, 7, 1), date(2024, 1, 1)],
            "nacionalidad": ["Extranjero", "Extranjero"],
            "visitantes": [1000, 2000],
            "fuente": ["X", "X"],
        })
        validas, invalidas = validate_dataframe(df, VisitanteRow, name="test")
        assert len(validas) == 1
        assert len(invalidas) == 1


class TestAforo:
    def test_marca_filas_que_exceden_aforo(self):
        # 200K visitantes en un mes excede el aforo de 173,600
        df = pd.DataFrame({
            "anio": [2024, 2024],
            "mes": [7, 7],
            "nacionalidad": ["Extranjero", "Nacional"],
            "visitantes": [150_000, 60_000],  # suma 210K > aforo
        })
        result = validar_aforo_visitantes(df)
        assert result["excede_aforo"].all()

    def test_no_marca_si_dentro_de_aforo(self):
        df = pd.DataFrame({
            "anio": [2024, 2024],
            "mes": [3, 3],
            "nacionalidad": ["Extranjero", "Nacional"],
            "visitantes": [40_000, 20_000],  # suma 60K < aforo
        })
        result = validar_aforo_visitantes(df)
        assert not result["excede_aforo"].any()
