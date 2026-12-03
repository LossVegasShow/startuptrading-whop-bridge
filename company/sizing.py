"""Position sizing from the stop: the math behind /size and the calculator page.

Contract specs match the setup page. Results are planned risk only.
"""
import math

# symbol: (name, tick size, dollars per tick)
SPECS = {
    'ES': ('E-mini S&P 500', 0.25, 12.50), 'MES': ('Micro E-mini S&P 500', 0.25, 1.25),
    'NQ': ('E-mini Nasdaq-100', 0.25, 5.00), 'MNQ': ('Micro E-mini Nasdaq-100', 0.25, 0.50),
    'YM': ('E-mini Dow', 1.0, 5.00), 'MYM': ('Micro E-mini Dow', 1.0, 0.50),
    'RTY': ('E-mini Russell 2000', 0.10, 5.00), 'M2K': ('Micro E-mini Russell 2000', 0.10, 0.50),
    'CL': ('Crude Oil', 0.01, 10.00), 'MCL': ('Micro Crude Oil', 0.01, 1.00),
    'GC': ('Gold', 0.10, 10.00), 'MGC': ('Micro Gold', 0.10, 1.00),
}
RISK_LINE = 'Futures trading involves substantial risk of loss. Education only, not financial advice.'


def size(symbol, risk_dollars, stop_ticks=None, stop_points=None):
    """Contracts that keep the planned loss at or under risk_dollars. Raises ValueError on bad input."""
    sym = (symbol or '').upper().strip()
    if sym not in SPECS:
        raise ValueError('Pick one of: ' + ', '.join(SPECS))
    name, tick, per_tick = SPECS[sym]
    if stop_ticks is None and stop_points is not None:
        stop_ticks = round(float(stop_points) / tick, 6)
    if not stop_ticks or float(stop_ticks) <= 0:
        raise ValueError('Give the stop distance in ticks or points')
    if not risk_dollars or float(risk_dollars) <= 0:
        raise ValueError('Give the dollars you plan to risk on the trade')
    per_contract = float(stop_ticks) * per_tick
    contracts = math.floor(float(risk_dollars) / per_contract + 1e-9)
    return {'symbol': sym, 'name': name, 'stop_ticks': float(stop_ticks), 'risk_per_contract': round(per_contract, 2),
            'contracts': contracts, 'planned_risk': round(contracts * per_contract, 2)}


def explain(r, risk_dollars):
    if r['contracts'] < 1:
        micro = {'ES': 'MES', 'NQ': 'MNQ', 'YM': 'MYM', 'RTY': 'M2K', 'CL': 'MCL', 'GC': 'MGC'}.get(r['symbol'])
        tip = f' Try {micro}, the micro contract.' if micro else ' Tighten nothing: skip the trade or size down.'
        return (f"A {r['stop_ticks']:g}-tick stop on {r['symbol']} risks ${r['risk_per_contract']:,.2f} per contract, "
                f"more than your ${float(risk_dollars):,.2f}.{tip}\n{RISK_LINE}")
    return (f"{r['contracts']} {r['symbol']} contract(s). A {r['stop_ticks']:g}-tick stop risks "
            f"${r['risk_per_contract']:,.2f} per contract, so the planned risk is ${r['planned_risk']:,.2f} "
            f"of your ${float(risk_dollars):,.2f}.\n{RISK_LINE}")
