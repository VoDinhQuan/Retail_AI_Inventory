"""Kiểm tra quy tắc bằng dữ liệu nhỏ, tách khỏi thực nghiệm."""

from datetime import date

import numpy as np
import pandas as pd
import pytest
from src.automation import METHODS, rank_forecasts, change_text, suggested_limits, sales_period_bounds

FIRST = pd.Timestamp("2025-01-01")


def sample():
    paths = pd.DataFrame(
        [
            (pid, method, day, value)
            for pid, value in [("Z", 0), ("C", 2), ("B", 2), ("A", 2)]
            for method in METHODS
            for day in pd.date_range(FIRST, periods=30)
        ],
        columns=["product_id", "model", "date", "forecast"],
    )
    metrics = pd.DataFrame(
        [
            ("validation", 7, "Random Forest", 10),
            ("validation", 7, "LightGBM", 11),
            ("test", 7, "Moving Average", 0),
            ("validation", 14, "LightGBM", 5),
        ],
        columns=["split", "horizon", "model", "WAPE"],
    )
    return paths, metrics


def test_rank_ties_and_validation():
    paths, metrics = sample()
    paths.loc[paths.model.eq("LightGBM"), "forecast"] *= 2
    result = rank_forecasts(paths, metrics, 7, FIRST, {"A": 2, "B": 3, "C": 3})
    assert list(result.index) == ["B", "C", "A", "Z"]
    assert result.model.eq("Random Forest").all()
    assert result.loc["Z", "total"] == 0
    assert rank_forecasts(paths, metrics, 14, FIRST, {}).model.eq("LightGBM").all()


@pytest.mark.parametrize("bad", [-1, np.nan, np.inf, "invalid"])
def test_bad_error(bad):
    paths, metrics = sample()
    metrics["WAPE"] = metrics.WAPE.astype(object)
    metrics.loc[0, "WAPE"] = bad
    assert rank_forecasts(paths, metrics, 7, FIRST, {}).model.eq("LightGBM").all()


def test_incomplete_forecast():
    paths, metrics = sample()
    mask = paths.model.eq("Random Forest") & paths.date.eq(FIRST)
    paths.loc[mask & paths.product_id.eq("A"), "forecast"] = -1
    paths.loc[mask & paths.product_id.eq("B"), "date"] = FIRST + pd.Timedelta(days=1)
    paths = paths[~(mask & paths.product_id.eq("C"))]
    ranked = rank_forecasts(paths, metrics, 7, FIRST, {})
    assert ranked.loc[["A", "B", "C"], "model"].eq("LightGBM").all()
    fallback = rank_forecasts(paths, metrics, 30, FIRST, {})
    assert fallback.WAPE.isna().all()
    assert fallback.model.eq("Moving Average").all()
    assert rank_forecasts(paths.iloc[:0], metrics, 7, FIRST, {}).empty


def test_limits_and_comparison():
    assert suggested_limits(2, 3, 7, 0.25) == (11, 25, 5)
    assert suggested_limits(0, 7) is None
    assert suggested_limits(2, None) is None
    assert change_text("A", 5, 0) == ""
    assert change_text("A", 4, 5) == "A giảm 20.0%"


@pytest.mark.parametrize("days,expected", [
    (7, date(2026, 4, 18)),
    (30, date(2026, 3, 26)),
    (90, date(2026, 1, 25)),
    (180, date(2025, 10, 27)),
    (365, date(2025, 4, 25)),
    (None, date(2024, 1, 1)),
])
def test_sales_period_bounds(days, expected):
    last = date(2026, 4, 24)
    assert sales_period_bounds(date(2024, 1, 1), last, days) == (expected, last)


def test_sales_period_short_or_empty_history():
    first, last = date(2026, 4, 20), date(2026, 4, 24)
    assert sales_period_bounds(first, last, 90) == (first, last)
    assert sales_period_bounds(last, last, 90) == (last, last)
    assert sales_period_bounds(None, None, 90) == (None, None)
