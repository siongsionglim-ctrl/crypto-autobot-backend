def calc_position_size(entry_price: float, stop_price: float, capital_usdt: float, risk_pct: float) -> float:
    risk_amount = capital_usdt * (risk_pct / 100.0)
    risk_per_unit = abs(entry_price - stop_price)
    if risk_per_unit <= 0:
        return 0.0
    return risk_amount / risk_per_unit