"""Position sizing from the stop: the math behind /size and the calculator page.

Contract specs match the setup page and sales-site/src/calculator.html. A stop given in points
is rounded OUT to the next whole tick (a real stop sits on a tick), and contracts are rounded
DOWN, so the planned risk never exceeds the risk the trader chose. Results are planned risk only.
"""
import math

# symbol: (name, tick size in points, dollars per tick)
SPECS = {
    'ES': ('E-mini S&P 500', 0.25, 12.50), 'MES': ('Micro E-mini S&P 500', 0.25, 1.25),
    'NQ': ('E-mini Nasdaq-100', 0.25, 5.00), 'MNQ': ('Micro E-mini Nasdaq-100', 0.25, 0.50),
    'YM': ('E-mini Dow', 1.0, 5.00), 'MYM': ('Micro E-mini Dow', 1.0, 0.50),
    'RTY': ('E-mini Russell 2000', 0.10, 5.00), 'M2K': ('Micro E-mini Russell 2000', 0.10, 0.50),
    'CL': ('Crude Oil', 0.01, 10.00), 'MCL': ('Micro Crude Oil', 0.01, 1.00),
    'GC': ('Gold', 0.10, 10.00), 'MGC': ('Micro Gold', 0.10, 1.00),
}
MICRO = {'ES': 'MES', 'NQ': 'MNQ', 'YM': 'MYM', 'RTY': 'M2K', 'CL': 'MCL', 'GC': 'MGC'}
RISK_LINE = 'Futures trading involves substantial risk of loss. Education only, not financial advice.'
MAX_RISK = 1_000_000
MAX_STOP_TICKS = 100_000
EXAMPLE = 'Example: /size symbol:ES risk:300 stop:24 (ticks), or add unit:points for a stop in points.'


def _number(value, what):
    if value is None or value == '':
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{what} must be a number. {EXAMPLE}')
    if not math.isfinite(n):
        raise ValueError(f'{what} must be a number. {EXAMPLE}')
    return n


def size(symbol, risk_dollars, stop_ticks=None, stop_points=None):
    """Contracts that keep the planned loss at or under risk_dollars. Raises ValueError with a
    message written for the trader on bad input."""
    sym = (symbol or '').upper().strip()
    if sym not in SPECS:
        raise ValueError('Pick a contract from the list: ' + ', '.join(SPECS) + '.')
    name, tick, per_tick = SPECS[sym]

    risk = _number(risk_dollars, 'Risk')
    if risk is None or risk <= 0:
        raise ValueError(f'Add the dollars you plan to risk on the trade. {EXAMPLE}')
    if risk > MAX_RISK:
        raise ValueError(f'Risk looks too large. Enter the dollars for one trade, up to ${MAX_RISK:,}.')

    ticks, points = _number(stop_ticks, 'Stop'), _number(stop_points, 'Stop')
    if ticks is None and points is not None:
        if points <= 0:
            raise ValueError(f'The stop must be more than 0 points. {EXAMPLE}')
        ticks = points / tick
    if ticks is None or ticks <= 0:
        raise ValueError(f'Add your stop distance. {EXAMPLE}')
    # Round the stop out to a whole tick (same rule as the calculator page).
    ticks = math.ceil(ticks - 1e-9)
    if ticks > MAX_STOP_TICKS:
        raise ValueError('That stop is too wide to size. Check the unit: ticks or points?')

    per_contract = ticks * per_tick
    contracts = math.floor(risk / per_contract + 1e-9)
    return {'symbol': sym, 'name': name, 'tick_size': tick, 'tick_value': per_tick,
            'stop_ticks': ticks, 'stop_points': round(ticks * tick, 4),
            'risk_per_contract': round(per_contract, 2), 'contracts': contracts,
            'planned_risk': round(contracts * per_contract, 2), 'risk': risk}


def _money(x):
    return f'${x:,.2f}'


def explain(r, risk_dollars=None):
    """The /size reply. Plain text with light Discord markdown, always ending with the risk line."""
    risk = float(risk_dollars if risk_dollars is not None else r['risk'])
    stop = f"{r['stop_ticks']:g} ticks ({r['stop_points']:g} pts)"
    head = f"**{r['symbol']}** · {r['name']} · {_money(r['tick_value'])} per tick"
    micro = MICRO.get(r['symbol'])
    alt = ''
    if micro:
        m = size(micro, risk, stop_ticks=r['stop_ticks'])
        if m['contracts'] >= 1:
            alt = f"\nSame plan in {micro}: **{m['contracts']}** contract{'s' if m['contracts'] != 1 else ''}, planned risk {_money(m['planned_risk'])}."
    if r['contracts'] < 1:
        if alt:
            alt = alt.replace('Same plan in', 'Try')
        else:
            alt = '\nEven the smallest size is more than you planned to risk, so this trade doesn\'t fit. Skip it.'
        return (f"{head}\nA {stop} stop risks {_money(r['risk_per_contract'])} per contract, more than your "
                f"{_money(risk)}. **0 contracts.**{alt}\n_{RISK_LINE}_")
    n = r['contracts']
    return (f"{head}\n**{n} contract{'s' if n != 1 else ''}.** A {stop} stop risks {_money(r['risk_per_contract'])} "
            f"per contract, so the planned risk is **{_money(r['planned_risk'])}** of your {_money(risk)}."
            f"{alt}\n_{RISK_LINE}_")
