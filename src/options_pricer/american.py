"""American, Bermudan and European option prices by a Cox-Ross-Rubinstein binomial tree.

The tree is built backwards from the terminal payoffs. At every node the
American value is the maximum of continuation and immediate exercise, while the
European value keeps only the continuation value. Running both on the same tree
gives the early exercise premium without discretisation noise between them.
A Bermudan option takes that maximum only at the steps of its exercise dates.

Cash dividends lower the spot by a fixed amount on their date. The lattice stays
recombining because the value before the dividend is read from the nodes after it, by
linear interpolation at the lower spot.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass

import numpy as np

from .black_scholes import OptionType


@dataclass(frozen=True)
class BinomialResult:
    american: float
    european: float
    premium: float
    steps: int


@dataclass(frozen=True)
class BermudanResult:
    bermudan: float
    american: float
    european: float
    premium: float
    steps: int


def _terminal_prices(
    spot: float, up: float, down: float, steps: int, extra_nodes: int
) -> np.ndarray:
    nodes = np.arange(steps + 1 + extra_nodes, dtype=float)
    return spot * np.power(up, steps - nodes) * np.power(down, nodes)


def _intrinsic(option_type: OptionType, prices: np.ndarray, strike: float) -> np.ndarray:
    if option_type == "call":
        return np.maximum(prices - strike, 0.0)
    return np.maximum(strike - prices, 0.0)


def _extra_nodes(spot: float, vol: float, expiry: float, steps: int, paid: float) -> int:
    """Nodes added below the tree so that an early dividend still lands on the lattice.

    They cover the fall of the spot by every dividend and six standard deviations more.
    """
    if paid == 0.0:
        return 0
    depth = 6.0 * vol * math.sqrt(expiry) - math.log1p(-paid / spot)
    return math.ceil(depth / (2.0 * vol * math.sqrt(expiry / steps)))


def _tree(
    option_type: OptionType,
    spot: float,
    strike: float,
    rate: float,
    vol: float,
    expiry: float,
    steps: int,
    dividend_yield: float,
    exercise_steps: Collection[int],
    dividend_steps: Mapping[int, float],
) -> float:
    dt = expiry / steps
    up = math.exp(vol * math.sqrt(dt))
    down = 1.0 / up
    growth = math.exp((rate - dividend_yield) * dt)
    probability = (growth - down) / (up - down)
    discount = math.exp(-rate * dt)

    if not 0.0 < probability < 1.0:
        raise ValueError("risk-neutral probability is outside (0, 1): increase the number of steps")

    extra = _extra_nodes(spot, vol, expiry, steps, sum(dividend_steps.values()))
    prices = _terminal_prices(spot, up, down, steps, extra)
    values = _intrinsic(option_type, prices, strike)
    # Value at a spot of zero, which closes the interpolation below the lowest node.
    exercise_at_zero = strike if option_type == "put" else 0.0
    value_at_zero = exercise_at_zero

    for step in range(steps - 1, -1, -1):
        values = discount * (probability * values[:-1] + (1.0 - probability) * values[1:])
        prices = prices[:-1] * down
        value_at_zero *= discount
        if step in exercise_steps:
            values = np.maximum(values, _intrinsic(option_type, prices, strike))
            value_at_zero = max(value_at_zero, exercise_at_zero)
        if step in dividend_steps:
            after = np.maximum(prices - dividend_steps[step], 0.0)
            values = np.interp(
                after, np.append(prices, 0.0)[::-1], np.append(values, value_at_zero)[::-1]
            )
            if step in exercise_steps:
                values = np.maximum(values, _intrinsic(option_type, prices, strike))

    return float(values[0])


def _check_inputs(
    option_type: OptionType, spot: float, strike: float, vol: float, expiry: float, steps: int
) -> None:
    if spot <= 0.0 or strike <= 0.0:
        raise ValueError("spot and strike must be positive")
    if vol <= 0.0:
        raise ValueError("volatility must be positive")
    if expiry <= 0.0:
        raise ValueError("expiry must be positive, in years")
    if steps < 1:
        raise ValueError("steps must be positive")
    if option_type not in ("call", "put"):
        raise ValueError("option_type must be 'call' or 'put'")


def _exercise_steps(exercise_times: Iterable[float], expiry: float, steps: int) -> set[int]:
    """Nearest tree step of every exercise date."""
    nearest: set[int] = set()
    for time in exercise_times:
        if not 0.0 <= time <= expiry:
            raise ValueError("exercise times must be between zero and expiry, in years")
        step = round(time / expiry * steps)
        if step in nearest:
            raise ValueError("two exercise times share a tree step: increase the number of steps")
        nearest.add(step)
    return nearest


def _dividend_steps(
    dividends: Iterable[tuple[float, float]], spot: float, expiry: float, steps: int
) -> dict[int, float]:
    """Cash paid at every tree step, with each date moved to the nearest one."""
    paid: dict[int, float] = {}
    for time, amount in dividends:
        if not 0.0 < time < expiry:
            raise ValueError("dividend times must be after zero and before expiry, in years")
        if not amount > 0.0:
            raise ValueError("dividend amounts must be positive")
        step = round(time / expiry * steps)
        if step in (0, steps):
            raise ValueError(
                "a dividend falls on the first or last tree step: increase the number of steps"
            )
        paid[step] = paid.get(step, 0.0) + amount
    if sum(paid.values()) >= spot:
        raise ValueError("dividends must add up to less than the spot")
    return paid


def binomial(
    option_type: OptionType,
    spot: float,
    strike: float,
    rate: float,
    vol: float,
    expiry: float,
    steps: int = 1_000,
    dividend_yield: float = 0.0,
    dividends: Iterable[tuple[float, float]] = (),
) -> BinomialResult:
    """Price an American option and its European twin on the same CRR tree.

    `dividends` holds (time in years, cash amount) pairs. The spot falls by the amount at
    the tree step nearest to each time, and the volatility is that of the spot itself.
    """
    _check_inputs(option_type, spot, strike, vol, expiry, steps)
    paid = _dividend_steps(dividends, spot, expiry, steps)

    def value(exercise_steps: Collection[int]) -> float:
        return _tree(
            option_type,
            spot,
            strike,
            rate,
            vol,
            expiry,
            steps,
            dividend_yield,
            exercise_steps,
            paid,
        )

    american_value = value(range(steps))
    european_value = value(())

    return BinomialResult(
        american=american_value,
        european=european_value,
        premium=american_value - european_value,
        steps=steps,
    )


def bermudan(
    option_type: OptionType,
    spot: float,
    strike: float,
    rate: float,
    vol: float,
    expiry: float,
    exercise_times: Iterable[float],
    steps: int = 1_000,
    dividend_yield: float = 0.0,
    dividends: Iterable[tuple[float, float]] = (),
) -> BermudanResult:
    """Price an option that can be exercised at the given times, in years, and at expiry.

    Each time moves to the nearest tree step, so a date off the grid is displaced by up
    to half a step. The American and European values come from the same tree. `dividends`
    works as in `binomial`. An exercise date on the step of a dividend allows exercise
    just before or just after it.
    """
    _check_inputs(option_type, spot, strike, vol, expiry, steps)
    dates = _exercise_steps(exercise_times, expiry, steps)
    cash = tuple(dividends)
    bounds = binomial(option_type, spot, strike, rate, vol, expiry, steps, dividend_yield, cash)
    paid = _dividend_steps(cash, spot, expiry, steps)
    value = _tree(option_type, spot, strike, rate, vol, expiry, steps, dividend_yield, dates, paid)

    return BermudanResult(
        bermudan=value,
        american=bounds.american,
        european=bounds.european,
        premium=value - bounds.european,
        steps=steps,
    )
