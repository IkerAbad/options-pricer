from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import norm

from options_pricer import call_price, lookback_closed_form, lookback_price, put_price

SPOT = 100.0
RATE = 0.05
VOL = 0.20
EXPIRY = 1.0

CONTRACTS = [
    ("call", None),
    ("put", None),
    ("call", 90.0),
    ("call", 100.0),
    ("call", 115.0),
    ("put", 85.0),
    ("put", 100.0),
    ("put", 110.0),
]


def integrated_price(
    option_type: str, strike: float | None, rate: float, vol: float, expiry: float
) -> float:
    """Price by integrating the reflection-principle law of the extreme."""
    drift = rate - 0.5 * vol * vol
    deviation = vol * math.sqrt(expiry)
    maximum = (option_type == "call") == (strike is not None)
    sign = 1.0 if maximum else -1.0

    def beyond(level: float) -> float:
        """Probability that the extreme goes past the level."""
        distance = sign * math.log(level / SPOT)
        if distance <= 0.0:
            return 1.0
        signed_drift = sign * drift
        return norm.cdf((signed_drift * expiry - distance) / deviation) + math.exp(
            2.0 * signed_drift * distance / vol**2
        ) * norm.cdf((-distance - signed_drift * expiry) / deviation)

    def expected_excess(reference: float) -> float:
        bounds = (reference, SPOT * math.exp(12.0 * deviation)) if maximum else (1e-12, reference)
        points = [SPOT] if bounds[0] < SPOT < bounds[1] else None
        return quad(beyond, *bounds, points=points, limit=500, epsabs=1e-10)[0]

    discount = math.exp(-rate * expiry)
    if strike is not None:
        return discount * expected_excess(strike)
    forward_gap = SPOT * math.exp(rate * expiry) - SPOT
    return discount * (expected_excess(SPOT) - sign * forward_gap)


@pytest.mark.parametrize(("option_type", "strike"), CONTRACTS)
@pytest.mark.parametrize(
    ("rate", "vol", "expiry"),
    [(0.05, 0.2, 1.0), (-0.02, 0.35, 0.5), (0.0, 0.2, 1.0), (0.08, 0.1, 2.0)],
)
def test_closed_form_matches_numerical_integration(
    option_type, strike, rate: float, vol: float, expiry: float
) -> None:
    value = lookback_closed_form(option_type, SPOT, strike, rate, vol, expiry)
    assert value == pytest.approx(
        integrated_price(option_type, strike, rate, vol, expiry), abs=1e-7
    )


@pytest.mark.parametrize(("option_type", "strike"), CONTRACTS)
def test_closed_form_is_continuous_at_zero_rate(option_type, strike) -> None:
    limit = lookback_closed_form(option_type, SPOT, strike, 0.0, VOL, EXPIRY)
    for rate in (-1e-9, 1e-9, 1e-7):
        nearby = lookback_closed_form(option_type, SPOT, strike, rate, VOL, EXPIRY)
        assert nearby == pytest.approx(limit, abs=2e-5)


def test_closed_form_survives_a_very_low_volatility() -> None:
    # The maximum is the terminal price plus an overshoot of mean S vol^2 / (2 r).
    value = lookback_closed_form("call", SPOT, 101.0, RATE, 0.002, EXPIRY)
    overshoot = SPOT * 0.002**2 / (2.0 * RATE)
    expected = SPOT + overshoot - 101.0 * math.exp(-RATE * EXPIRY)
    assert value == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize(("option_type", "strike"), CONTRACTS)
@pytest.mark.parametrize("steps", [1, 25])
def test_continuous_monte_carlo_matches_the_closed_form(option_type, strike, steps: int) -> None:
    result = lookback_price(
        option_type,
        SPOT,
        strike,
        RATE,
        VOL,
        EXPIRY,
        steps=steps,
        paths=100_000,
        seed=7,
        continuous=True,
    )
    exact = lookback_closed_form(option_type, SPOT, strike, RATE, VOL, EXPIRY)
    assert abs(result.price - exact) < 4.0 * result.standard_error


@pytest.mark.parametrize(("option_type", "strike"), CONTRACTS)
def test_discrete_monitoring_approaches_the_closed_form_from_below(option_type, strike) -> None:
    exact = lookback_closed_form(option_type, SPOT, strike, RATE, VOL, EXPIRY)
    coarse, fine = (
        lookback_price(option_type, SPOT, strike, RATE, VOL, EXPIRY, steps, 40_000, seed=3).price
        for steps in (5, 100)
    )
    assert coarse < fine < exact


def test_one_step_floating_lookback_is_a_vanilla_at_the_spot() -> None:
    for option_type, vanilla in (("call", call_price), ("put", put_price)):
        result = lookback_price(
            option_type, SPOT, None, RATE, VOL, EXPIRY, steps=1, paths=200_000, seed=7
        )
        exact = vanilla(SPOT, SPOT, RATE, VOL, EXPIRY)
        assert abs(result.price - exact) < 4.0 * result.standard_error


def test_lookback_is_worth_more_than_the_vanilla() -> None:
    for strike in (80.0, 100.0, 120.0):
        assert lookback_closed_form("call", SPOT, strike, RATE, VOL, EXPIRY) > call_price(
            SPOT, strike, RATE, VOL, EXPIRY
        )
        assert lookback_closed_form("put", SPOT, strike, RATE, VOL, EXPIRY) > put_price(
            SPOT, strike, RATE, VOL, EXPIRY
        )


def test_antithetic_standard_error_matches_the_dispersion_across_seeds() -> None:
    results = [
        lookback_price(
            "put",
            SPOT,
            None,
            RATE,
            VOL,
            EXPIRY,
            steps=10,
            paths=1_000,
            seed=seed,
            antithetic=True,
            continuous=True,
        )
        for seed in range(2_000)
    ]
    dispersion = np.std([result.price for result in results], ddof=1)
    reported = np.mean([result.standard_error for result in results])
    assert reported == pytest.approx(dispersion, rel=0.08)


def test_same_seed_same_price() -> None:
    first, second = (
        lookback_price("call", SPOT, None, RATE, VOL, EXPIRY, seed=9, paths=5_000, continuous=True)
        for _ in range(2)
    )
    assert first == second


def test_invalid_inputs() -> None:
    for pricer in (lookback_price, lookback_closed_form):
        with pytest.raises(ValueError):
            pricer("straddle", SPOT, None, RATE, VOL, EXPIRY)
        with pytest.raises(ValueError):
            pricer("call", SPOT, 0.0, RATE, VOL, EXPIRY)
        with pytest.raises(ValueError):
            pricer("call", 0.0, None, RATE, VOL, EXPIRY)
        with pytest.raises(ValueError):
            pricer("call", SPOT, None, RATE, 0.0, EXPIRY)
        with pytest.raises(ValueError):
            pricer("call", SPOT, None, RATE, VOL, 0.0)
