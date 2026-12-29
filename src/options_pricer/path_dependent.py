"""Path-dependent options priced by Monte Carlo over full price paths.

The paths are simulated under the risk-neutral geometric Brownian motion with
exact log increments, so there is no discretisation bias in the terminal
distribution. Barrier monitoring is discrete: the barrier is checked at the same
steps used to build the path, which is stated in the README.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .black_scholes import OptionType
from .monte_carlo import standard_error

BarrierKind = str

BARRIER_KINDS = ("up-and-out", "up-and-in", "down-and-out", "down-and-in")


@dataclass(frozen=True)
class PathResult:
    price: float
    standard_error: float
    ci_low: float
    ci_high: float
    paths: int
    steps: int


@dataclass(frozen=True)
class PathGreeks:
    price: float
    delta: float
    vega: float
    theta: float


def simulate_paths(
    spot: float,
    rate: float,
    vol: float,
    expiry: float,
    steps: int = 100,
    paths: int = 50_000,
    seed: int = 42,
    antithetic: bool = False,
) -> np.ndarray:
    """Matrix of shape (paths, steps + 1) with the spot in column zero.

    With antithetic sampling the path count is rounded down to an even number,
    because each draw is paired with its mirror image.
    """
    if spot <= 0.0 or vol <= 0.0 or expiry <= 0.0:
        raise ValueError("spot, volatility and expiry must be positive")
    if steps < 1 or paths < 2:
        raise ValueError("steps must be at least 1 and paths at least 2")
    if antithetic and paths < 4:
        raise ValueError("antithetic sampling needs at least 4 paths")

    dt = expiry / steps
    rng = np.random.default_rng(seed)

    if antithetic:
        half = paths // 2
        base = rng.standard_normal((half, steps))
        shocks = np.concatenate([base, -base], axis=0)
    else:
        shocks = rng.standard_normal((paths, steps))

    increments = (rate - 0.5 * vol * vol) * dt + vol * math.sqrt(dt) * shocks
    log_paths = np.cumsum(increments, axis=1)

    return spot * np.exp(np.hstack([np.zeros((shocks.shape[0], 1), dtype=float), log_paths]))


def _summarise(
    payoff: np.ndarray, rate: float, expiry: float, steps: int, antithetic: bool
) -> PathResult:
    discounted = math.exp(-rate * expiry) * payoff
    estimate = float(discounted.mean())
    error = standard_error(discounted, antithetic)
    return PathResult(
        price=estimate,
        standard_error=error,
        ci_low=estimate - 1.96 * error,
        ci_high=estimate + 1.96 * error,
        paths=int(discounted.size),
        steps=steps,
    )


def _intrinsic(option_type: OptionType, terminal: np.ndarray, strike: float) -> np.ndarray:
    if option_type == "call":
        return np.maximum(terminal - strike, 0.0)
    if option_type == "put":
        return np.maximum(strike - terminal, 0.0)
    raise ValueError("option_type must be 'call' or 'put'")


def asian_price(
    option_type: OptionType,
    spot: float,
    strike: float,
    rate: float,
    vol: float,
    expiry: float,
    steps: int = 100,
    paths: int = 50_000,
    seed: int = 42,
    antithetic: bool = False,
) -> PathResult:
    """Arithmetic-average Asian option, averaging the prices after inception."""
    matrix = simulate_paths(spot, rate, vol, expiry, steps, paths, seed, antithetic)
    average = matrix[:, 1:].mean(axis=1)
    payoff = _intrinsic(option_type, average, strike)
    return _summarise(payoff, rate, expiry, steps, antithetic)


def barrier_price(
    option_type: OptionType,
    spot: float,
    strike: float,
    rate: float,
    vol: float,
    expiry: float,
    barrier: float,
    kind: BarrierKind = "up-and-out",
    steps: int = 100,
    paths: int = 50_000,
    seed: int = 42,
    antithetic: bool = False,
    continuous: bool = False,
) -> PathResult:
    """Barrier option with discrete monitoring at the simulation steps.

    With continuous=True the gap between steps is handled with a Brownian bridge
    crossing probability, which approximates continuous monitoring without
    refining the time grid.
    """
    if kind not in BARRIER_KINDS:
        raise ValueError(f"kind must be one of {BARRIER_KINDS}")
    if barrier <= 0.0:
        raise ValueError("barrier must be positive")

    matrix = simulate_paths(spot, rate, vol, expiry, steps, paths, seed, antithetic)
    path_max = matrix.max(axis=1)
    path_min = matrix.min(axis=1)

    if kind.startswith("up"):
        crossed = path_max >= barrier
    else:
        crossed = path_min <= barrier

    terminal_payoff = _intrinsic(option_type, matrix[:, -1], strike)
    knocked_out = kind.endswith("out")

    if not continuous:
        if knocked_out:
            weight = np.where(crossed, 0.0, 1.0)
        else:
            weight = np.where(crossed, 1.0, 0.0)
    else:
        dt = expiry / steps
        if kind.startswith("up"):
            log_ratio = np.log(barrier / matrix)
        else:
            log_ratio = np.log(matrix / barrier)

        exponent = -2.0 * log_ratio[:, :-1] * log_ratio[:, 1:] / (vol * vol * dt)
        crossing_probability = np.exp(np.clip(exponent, -700.0, 0.0))
        survival = np.prod(1.0 - crossing_probability, axis=1)

        if knocked_out:
            weight = np.where(crossed, 0.0, survival)
        else:
            weight = np.where(crossed, 1.0, 1.0 - survival)

    payoff = weight * terminal_payoff
    return _summarise(payoff, rate, expiry, steps, antithetic)


def barrier_greeks(
    option_type: OptionType,
    spot: float,
    strike: float,
    rate: float,
    vol: float,
    expiry: float,
    barrier: float,
    kind: BarrierKind = "up-and-out",
    steps: int = 100,
    paths: int = 200_000,
    seed: int = 42,
    bump: float = 0.01,
    continuous: bool = False,
) -> PathGreeks:
    """Delta, vega and theta by bump and reprice with common random numbers.

    Every repricing uses the same seed, so the Monte Carlo noise cancels in the
    finite difference. Gamma is not returned: the second difference is the same
    order as the remaining noise unless the path count is much larger.
    """
    if bump <= 0.0:
        raise ValueError("bump must be positive")
    if expiry <= bump:
        raise ValueError("expiry must be larger than the bump for theta")

    def price_at(new_spot: float, new_vol: float, new_expiry: float) -> float:
        return barrier_price(
            option_type,
            new_spot,
            strike,
            rate,
            new_vol,
            new_expiry,
            barrier,
            kind,
            steps,
            paths,
            seed,
            continuous=continuous,
        ).price

    base = price_at(spot, vol, expiry)
    up_spot = price_at(spot * (1.0 + bump), vol, expiry)
    down_spot = price_at(spot * (1.0 - bump), vol, expiry)
    up_vol = price_at(spot, vol + bump, expiry)
    down_vol = price_at(spot, vol - bump, expiry)
    up_time = price_at(spot, vol, expiry + bump)
    down_time = price_at(spot, vol, expiry - bump)

    return PathGreeks(
        price=base,
        delta=(up_spot - down_spot) / (2.0 * spot * bump),
        vega=(up_vol - down_vol) / (2.0 * bump),
        theta=-(up_time - down_time) / (2.0 * bump),
    )
