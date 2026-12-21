import math
import numpy as np


def recommendation(
    stock, daily, lead=7, review=7, safety=0, incoming=0, periodic=False
):
    """Day-based ROP recommendation; order only when position has reached ROP.

    Incoming reduces the position gap. Without arrival dates, stockout risk is
    conservatively calculated from physical on-hand stock, with no assumed receipt.
    """
    if (
        not isinstance(lead, int)
        or not isinstance(review, int)
        or lead < 1
        or review < 1
    ):
        raise ValueError("Lead/review must be positive integer days")
    if (
        not np.isfinite([stock, safety, incoming]).all()
        or min(stock, safety, incoming) < 0
    ):
        raise ValueError("Known non-negative inventory and buffer required")
    if not np.isfinite(daily).all():
        raise ValueError("Finite forecast required")
    daily = np.maximum(0, np.asarray(daily, dtype=float))
    if daily.ndim != 1 or len(daily) < lead + review:
        raise ValueError("Forecast must cover lead + review days")
    rop = math.ceil(daily[:lead].sum() + safety)
    target = math.ceil(daily[: lead + review].sum() + safety)
    days = np.flatnonzero(np.cumsum(daily) > stock)
    day = int(days[0] + 1) if len(days) else None
    risk = (
        "Cao"
        if day is not None and day <= lead
        else "Trung bình" if day is not None and day <= lead + review else "Thấp"
    )
    when = np.flatnonzero(stock + incoming - np.r_[0, np.cumsum(daily)] <= rop)
    gap = max(0, math.ceil(target - stock - incoming))
    empty = np.flatnonzero(np.cumsum(daily) >= stock)
    return dict(
        empty_day=0 if stock == 0 else int(empty[0] + 1) if len(empty) else None,
        coverage_days=day - 1 if day else len(daily),
        position=stock + incoming,
        rop=rop,
        target=target,
        order=gap if periodic or stock + incoming <= rop else 0,
        replenishment_gap=gap,
        risk=risk,
        excess_units=max(0, math.floor(stock + incoming - target)),
        stockout_day=day,
        order_in_days=(
            (0 if gap else None) if periodic else (int(when[0]) if len(when) else None)
        ),
    )


def simulate(
    actual,
    forecast,
    stock,
    unit_cost,
    safety,
    lead=1,
    holding_rate=0.2,
    shortage_rate=0.5,
    order_cost=5,
    policy="order_up_to",
    minimum=None,
    maximum=None,
    initial_incoming=None,
    protection=None,
):
    """Weekly lost-sales simulation. Receive, review/order, sell, charge end stock.

    Each forecast is a weekly total; lead is whole weeks. These are different
    units from recommendation(), whose path and lead are daily.
    """
    if not isinstance(lead, int) or lead < 1 or len(actual) != len(forecast):
        raise ValueError("Lead must be positive integer weeks; arrays must align")
    if (
        not np.isfinite(
            [stock, unit_cost, safety, holding_rate, shortage_rate, order_cost]
        ).all()
        or min(stock, unit_cost, safety, holding_rate, shortage_rate, order_cost) < 0
    ):
        raise ValueError("Non-negative finite parameters required")
    if (
        not np.isfinite(actual).all()
        or not np.isfinite(forecast).all()
        or np.any(np.asarray(actual) < 0)
        or np.any(np.asarray(forecast) < 0)
    ):
        raise ValueError("Non-negative finite sales and forecasts required")
    if policy not in ("order_up_to", "min_max"):
        raise ValueError("Unknown policy")
    if policy == "min_max" and (
        minimum is None
        or maximum is None
        or not np.isfinite([minimum, maximum]).all()
        or not 0 <= minimum <= maximum
    ):
        raise ValueError("Min-Max requires 0 <= min <= max")
    if protection is not None and (
        len(protection) != len(actual)
        or not np.isfinite(protection).all()
        or np.any(np.asarray(protection) < 0)
    ):
        raise ValueError("Invalid protection forecasts")
    pipeline = dict(initial_incoming or {})
    if any(
        not isinstance(t, int) or t < 0 or not np.isfinite(q) or q < 0
        for t, q in pipeline.items()
    ):
        raise ValueError("Incoming needs non-negative arrival weeks and quantities")
    stock = float(stock)
    rows = []
    for t, (d, p) in enumerate(zip(actual, forecast)):
        received = pipeline.pop(t, 0)
        stock += received
        opening = stock
        position = stock + sum(pipeline.values())
        demand = protection[t] if protection is not None else p * (lead + 1)
        target = demand + safety if policy == "order_up_to" else maximum
        q = (
            max(0, math.ceil(target - position))
            if policy == "order_up_to" or position <= minimum
            else 0
        )
        pipeline[t + lead] = pipeline.get(t + lead, 0) + q
        filled = min(stock, d)
        stock -= filled
        missing = d - filled
        h = stock * unit_cost * holding_rate / 52
        sh = missing * unit_cost * shortage_rate
        o = order_cost * (q > 0)
        rows.append(
            dict(
                week=t + 1,
                demand=d,
                filled=filled,
                shortage_units=missing,
                order=q,
                ending_stock=stock,
                incoming=sum(pipeline.values()),
                holding=h,
                shortage=sh,
                ordering=o,
                cost=h + sh + o,
                received=received,
                opening_stock=opening,
                inventory_position=position,
                arrival_week=t + lead + 1 if q else None,
                shortage_week=t + 1 if missing else None,
            )
        )
    return rows
