from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


HISTORY_RANGES = {"30": "30 ngày", "90": "90 ngày", "all": "Toàn bộ"}
HISTORY_LIMIT = 500


def history_chart(rows, selected_range):
    chart = {"points": ()}
    if not rows or (rows[0]["unit"], rows[0]["currency"], rows[0]["contract_code"]) != ("usd_cent_per_lb", "USD", ""):
        return chart

    end = rows[0]["effective_date"]
    days = None if selected_range == "all" else int(selected_range)
    points = [
        {"date": row["effective_date"], "value": row["value"]}
        for row in reversed(rows)
        if days is None or (end - row["effective_date"]).days < days
    ]
    start = points[0]["date"]
    span = (end - start).days
    period_start = rows[0]["history_start"] if days is None else date.fromordinal(max(1, end.toordinal() - days + 1))
    low = min(point["value"] for point in points)
    high = max(point["value"] for point in points)
    if low == high:
        padding = max(low / 100, Decimal("0.0001"))
        low -= padding
        high += padding

    for point in points:
        x = 84 + Decimal(568) * (point["date"] - start).days / span if span else 368
        y = 184 - Decimal(164) * (point["value"] - low) / (high - low)
        point.update(x=f"{x:.2f}", y=f"{y:.2f}")

    ticks = [
        {"y": y, "value": value}
        for y, value in ((20, high), (102, (high + low) / 2), (184, low))
    ]
    chart.update(
        points=points, start=start, end=end, period_start=period_start, ticks=ticks,
        line=" ".join(f'{point["x"]},{point["y"]}' for point in points),
        last=points[-1],
        total=rows[0]["history_total"] if selected_range == "all" else len(points),
    )
    if span >= 4:
        middle_offset = span // 2
        chart["middle_date"] = start + timedelta(days=middle_offset)
        chart["middle_position"] = f"{Decimal(100) * middle_offset / span:.2f}"
    return chart


def price_change(latest, previous):
    if not latest.is_finite() or not previous.is_finite() or latest <= 0 or previous <= 0:
        return None

    difference = latest - previous
    # SQL KPI-02 uses PostgreSQL numeric ROUND(..., 4), including away-from-zero ties.
    percentage = (difference / previous * 100).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )

    if difference > 0:
        direction = "increase"
    elif difference < 0:
        direction = "decrease"
    else:
        direction = "flat"

    return {
        "difference": difference,
        "percentage": percentage,
        "direction": direction,
    }
