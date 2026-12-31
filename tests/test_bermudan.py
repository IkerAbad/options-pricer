from __future__ import annotations

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.integrate import quad
from scipy.optimize import brentq

from options_pricer.american import bermudan, binomial
from options_pricer.black_scholes import OptionType, price

SPOT = 100.0
STRIKE = 100.0
RATE = 0.05
VOL = 0.20
EXPIRY = 1.0


def one_date_reference(
    option_type: OptionType, strike: float, time: float, dividend: float
) -> float:
    """Integrate max(exercise, Black-Scholes) over the lognormal law at the only early date."""
    sign = 1.0 if option_type == "call" else -1.0
    drift = (RATE - dividend - 0.5 * VOL**2) * time
    width = VOL * math.sqrt(time)

    def exercise(z: float) -> float:
        return sign * (SPOT * math.exp(drift + width * z) - strike)

    def hold(z: float) -> float:
        # A yield q is a spot of S exp(-q tau) without dividends.
        tau = EXPIRY - time
        spot = SPOT * math.exp(drift + width * z - dividend * tau)
        return price(option_type, spot, strike, RATE, VOL, tau)

    def integrand(z: float) -> float:
        density = math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
        return max(exercise(z), hold(z)) * density

    boundary = brentq(lambda z: exercise(z) - hold(z), -8.0, 8.0)
    below = quad(integrand, -8.0, boundary, epsabs=1e-10)[0]
    above = quad(integrand, boundary, 8.0, epsabs=1e-10)[0]
    return math.exp(-RATE * time) * (below + above)


@pytest.mark.parametrize("strike", [90.0, 100.0, 110.0])
@pytest.mark.parametrize("time", [0.25, 0.5, 0.75])
@pytest.mark.parametrize(("option_type", "dividend"), [("put", 0.0), ("put", 0.03), ("call", 0.08)])
def test_one_early_date_matches_the_integral(
    option_type: OptionType, dividend: float, time: float, strike: float
) -> None:
    result = bermudan(
        option_type, SPOT, strike, RATE, VOL, EXPIRY, [time], steps=1_000, dividend_yield=dividend
    )
    reference = one_date_reference(option_type, strike, time, dividend)
    assert result.bermudan == pytest.approx(reference, abs=0.005)
    assert result.premium > 0.0


def test_every_step_as_a_date_is_the_american_option() -> None:
    times = [step * EXPIRY / 200 for step in range(200)]
    result = bermudan("put", SPOT, STRIKE, RATE, VOL, EXPIRY, times, steps=200)
    assert result.bermudan == result.american


@pytest.mark.parametrize("times", [[], [EXPIRY]])
def test_expiry_alone_is_the_european_option(times: list[float]) -> None:
    result = bermudan("put", SPOT, STRIKE, RATE, VOL, EXPIRY, times, steps=200)
    assert result.bermudan == result.european
    assert result.premium == 0.0


def test_exercise_today_is_worth_at_least_the_intrinsic_value() -> None:
    result = bermudan("put", 50.0, STRIKE, RATE, VOL, EXPIRY, [0.0], steps=200)
    assert result.european < 50.0
    assert result.bermudan == pytest.approx(50.0, abs=1e-12)


def test_nested_schedules_approach_the_american_price() -> None:
    values = [
        bermudan(
            "put", SPOT, STRIKE, RATE, VOL, EXPIRY, [i / n for i in range(1, n)], steps=960
        ).bermudan
        for n in (2, 4, 8, 32, 96)
    ]
    american = binomial("put", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=960).american
    assert values == sorted(values)
    assert 0.0 < american - values[-1] < 0.01


def test_call_without_dividends_gains_nothing_from_early_dates() -> None:
    result = bermudan("call", SPOT, STRIKE, RATE, VOL, EXPIRY, [0.25, 0.5, 0.75], steps=400)
    assert result.premium == pytest.approx(0.0, abs=1e-10)


@settings(max_examples=60, deadline=None)
@given(
    st.sampled_from(["call", "put"]),
    st.floats(50.0, 150.0),
    st.floats(-0.02, 0.10),
    st.floats(0.0, 0.10),
    st.floats(0.10, 0.80),
    st.floats(0.1, 2.0),
    st.sets(st.integers(0, 60)),
)
def test_price_lies_between_european_and_american(
    option_type: OptionType,
    spot: float,
    rate: float,
    dividend: float,
    vol: float,
    expiry: float,
    dates: set[int],
) -> None:
    times = [expiry * (date / 60) for date in dates]
    result = bermudan(
        option_type, spot, STRIKE, rate, vol, expiry, times, steps=60, dividend_yield=dividend
    )
    assert result.european - 1e-10 <= result.bermudan <= result.american + 1e-10


@pytest.mark.parametrize("time", [-0.1, 1.1, math.nan])
def test_times_outside_the_life_of_the_option_are_rejected(time: float) -> None:
    with pytest.raises(ValueError, match="between zero and expiry"):
        bermudan("put", SPOT, STRIKE, RATE, VOL, EXPIRY, [time])


def test_dates_that_share_a_step_are_rejected() -> None:
    with pytest.raises(ValueError, match="increase the number of steps"):
        bermudan("put", SPOT, STRIKE, RATE, VOL, EXPIRY, [0.50, 0.51], steps=10)


def test_invalid_market_inputs_are_rejected() -> None:
    with pytest.raises(ValueError):
        bermudan("put", 0.0, STRIKE, RATE, VOL, EXPIRY, [0.5])
    with pytest.raises(ValueError):
        bermudan("put", SPOT, STRIKE, RATE, VOL, 0.0, [0.5])
