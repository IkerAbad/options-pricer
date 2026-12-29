"""Lookback options by Monte Carlo, with closed forms for continuous monitoring.

With a strike the payoff uses the extreme against it: max(M - K, 0) for a call
and max(K - m, 0) for a put, where M and m are the maximum and the minimum of the
path. Without a strike it floats: S_T - m for a call and M - S_T for a put. The
initial spot counts as an observation.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.special import log_ndtr

from .black_scholes import OptionType
from .path_dependent import PathResult, _intrinsic, _summarise, simulate_paths

# Below this ratio of drift to variance the closed form divides two rounding
# errors, so the zero-rate limit is used instead.
_SMALL_RATIO = 1e-8


def _validate(option_type: OptionType, strike: float | None) -> None:
    if option_type not in ("call", "put"):
        raise ValueError("option_type must be 'call' or 'put'")
    if strike is not None and strike <= 0.0:
        raise ValueError("strike must be positive")


def _bridge_extreme(matrix: np.ndarray, variance: float, seed: int, maximum: bool) -> np.ndarray:
    """Exact draw of each path's continuous extreme, given its simulated points.

    Between two points the log price is a Brownian bridge, and the distribution of
    its maximum inverts in closed form. The uniforms come from their own stream.
    """
    sign = 1.0 if maximum else -1.0
    logs = sign * np.log(matrix)
    start, end = logs[:, :-1], logs[:, 1:]
    uniforms = 1.0 - np.random.default_rng([seed, 1]).random(start.shape)
    peaks = 0.5 * (start + end + np.sqrt((end - start) ** 2 - 2.0 * variance * np.log(uniforms)))
    return np.exp(sign * peaks.max(axis=1))


def lookback_price(
    option_type: OptionType,
    spot: float,
    strike: float | None,
    rate: float,
    vol: float,
    expiry: float,
    steps: int = 100,
    paths: int = 50_000,
    seed: int = 42,
    antithetic: bool = False,
    continuous: bool = False,
) -> PathResult:
    """Lookback option by Monte Carlo. A strike of None means a floating strike.

    The extreme is observed at the simulation steps. With continuous=True it is
    sampled from the Brownian bridge between them, which has no monitoring bias
    whatever the number of steps.
    """
    _validate(option_type, strike)
    matrix = simulate_paths(spot, rate, vol, expiry, steps, paths, seed, antithetic)

    # A fixed call and a floating put pay on the maximum, the other two on the minimum.
    maximum = (option_type == "call") == (strike is not None)
    if continuous:
        extreme = _bridge_extreme(matrix, vol * vol * expiry / steps, seed, maximum)
    else:
        extreme = matrix.max(axis=1) if maximum else matrix.min(axis=1)

    if strike is None:
        payoff = np.abs(matrix[:, -1] - extreme)
    else:
        payoff = _intrinsic(option_type, extreme, strike)
    return _summarise(payoff, rate, expiry, steps, antithetic)


def _fixed_strike(
    sign: float, spot: float, strike: float, rate: float, vol: float, expiry: float
) -> float:
    """Conze-Viswanathan price at inception, with sign +1 for a call and -1 for a put."""
    discount = math.exp(-rate * expiry)
    if sign * (spot - strike) > 0.0:
        # Already in the money: the intrinsic value at inception is locked in.
        locked = discount * sign * (spot - strike)
        return locked + _fixed_strike(sign, spot, spot, rate, vol, expiry)

    deviation = vol * math.sqrt(expiry)
    log_ratio = math.log(spot / strike)
    d1 = (log_ratio + rate * expiry) / deviation + 0.5 * deviation
    d2 = d1 - deviation
    cdf_d1 = math.exp(log_ndtr(sign * d1))
    cdf_d2 = math.exp(log_ndtr(sign * d2))
    vanilla = sign * (spot * cdf_d1 - strike * discount * cdf_d2)

    ratio = 2.0 * rate / (vol * vol)
    if abs(ratio) < _SMALL_RATIO:
        density = math.exp(-0.5 * d1 * d1) / math.sqrt(2.0 * math.pi)
        drift = log_ratio + 0.5 * deviation * deviation
        return vanilla + spot * (sign * drift * cdf_d1 + deviation * density)

    # The power and the normal tail are combined in logs because the first can
    # overflow while the second underflows.
    reflected = math.exp(
        -ratio * log_ratio - rate * expiry + log_ndtr(sign * (d1 - ratio * deviation))
    )
    return vanilla + sign * spot / ratio * (cdf_d1 - reflected)


def lookback_closed_form(
    option_type: OptionType,
    spot: float,
    strike: float | None,
    rate: float,
    vol: float,
    expiry: float,
) -> float:
    """Lookback price at inception under continuous monitoring, without dividends.

    Fixed strikes follow Conze and Viswanathan. Floating strikes follow from them:
    the expected extreme is the only unknown, and a fixed strike at the spot has it.
    A strike of None means a floating strike.
    """
    _validate(option_type, strike)
    if spot <= 0.0 or vol <= 0.0 or expiry <= 0.0:
        raise ValueError("spot, volatility and expiry must be positive")

    if strike is not None:
        sign = 1.0 if option_type == "call" else -1.0
        return _fixed_strike(sign, spot, strike, rate, vol, expiry)

    carry = spot * -math.expm1(-rate * expiry)
    if option_type == "call":
        return carry + _fixed_strike(-1.0, spot, spot, rate, vol, expiry)
    return _fixed_strike(1.0, spot, spot, rate, vol, expiry) - carry
