"""Quy tắc hỗ trợ quyết định. Các hàm không ghi dữ liệu."""

import math
from datetime import timedelta
import numpy as np
import pandas as pd

METHODS = ("Moving Average", "Random Forest", "LightGBM")


def sales_period_bounds(earliest, latest, days=None):
    """Inclusive historical dates, anchored to the last available observation."""
    if earliest is None or latest is None:
        return None, None
    if days is None:
        return earliest, latest
    if days < 1:
        raise ValueError("days must be positive")
    return max(earliest, latest - timedelta(days=days - 1)), latest


def validation_scores(metrics, horizon):
    """Chỉ nhận một WAPE hợp lệ cho từng phương pháp trong cùng kỳ."""
    rows = metrics.loc[
        metrics.split.eq("validation")
        & metrics.horizon.eq(horizon)
        & metrics.model.isin(METHODS)
    ].copy()
    rows["WAPE"] = pd.to_numeric(rows.WAPE, errors="coerce")
    rows = rows[np.isfinite(rows.WAPE) & rows.WAPE.ge(0)]
    return rows[~rows.model.duplicated(keep=False)].set_index("model").WAPE


def rank_forecasts(frame, metrics, horizon, first, recent):
    """Chọn chuỗi ngày trước, xếp hạng SKU sau. Không dùng tổng bán để chọn mô hình."""
    days = pd.date_range(first, periods=horizon)
    data = frame[frame.model.isin(METHODS)].copy()
    data["date"] = pd.to_datetime(data.date, errors="coerce").dt.normalize()
    data = data[data.date.isin(days)].copy()
    data["forecast"] = pd.to_numeric(data.forecast, errors="coerce")
    data["valid"] = np.isfinite(data.forecast) & data.forecast.ge(0)
    rows = data.groupby(["product_id", "model"], as_index=False).agg(
        count=("date", "size"),
        days=("date", "nunique"),
        valid=("valid", "all"),
        total=("forecast", "sum"),
    )
    rows = rows[
        rows.valid
        & rows.days.eq(horizon)
        & rows["count"].eq(horizon)
        & np.isfinite(rows.total)
    ].copy()
    rows["WAPE"] = rows.model.map(validation_scores(metrics, horizon))
    rows["fallback"] = rows.model.map({m: i for i, m in enumerate(METHODS)})
    rows = rows.sort_values(["WAPE", "fallback"]).drop_duplicates("product_id")
    rows["recent"] = rows.product_id.map(recent)
    return rows.sort_values(
        ["total", "recent", "product_id"], ascending=[False, False, True]
    ).set_index("product_id")


def suggested_limits(rate, lead, review=7, buffer=0.25):
    """Gợi ý theo MA tại kho. Quản lý quyết định có lưu hay không."""
    if (
        not lead
        or not np.isfinite(rate)
        or rate <= 0
        or lead < 1
        or review < 1
        or not 0 <= buffer <= 1
    ):
        return None
    safety = math.ceil(rate * (lead + review) * buffer)
    minimum = math.ceil(rate * lead) + safety
    target = max(minimum + 1, math.ceil(rate * (lead + review)) + safety)
    return minimum, target, safety


def change_text(label, current, previous):
    if not np.isfinite([current, previous]).all() or previous <= 0:
        return ""
    pct = (current - previous) * 100 / previous
    if abs(pct) < 0.005:
        return f"{label} gần như không đổi"
    direction = "tăng" if pct > 0 else "giảm"
    return f"{label} {direction} {abs(pct):.1f}%"
