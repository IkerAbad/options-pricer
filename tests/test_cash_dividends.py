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


def one_dividend_reference(
    option_type: OptionType, strike: float, time: float, amount: float, early: bool
) -> float:
    """Integrate the value just before the only dividend over the lognormal law of the spot.

    After the dividend there is a Black-Scholes price at the lower spot. Without a yield
    and with a positive rate, an American call is only exercised just before the dividend,
    so `early` gives its exact price.
    """
    drift = (RATE - 0.5 * VOL**2) * time
    width = VOL * math.sqrt(time)
    tau = EXPIRY - time

    def spot(z: float) -> float:
        return SPOT * math.exp(drift + width * z)

    def hold(z: float) -> float:
        after = spot(z) - amount
        if after <= 0.0:
            return strike * math.exp(-RATE * tau) if option_type == "put" else 0.0
        return price(option_type, after, strike, RATE, VOL, tau)

    def integrand(z: float) -> float:
        value = max(hold(z), spot(z) - strike) if early else hold(z)
        return value * math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)

    points = [-8.0, 8.0]
    if early and (spot(8.0) - strike) > hold(8.0):
        points.insert(1, brentq(lambda z: spot(z) - strike - hold(z), -8.0, 8.0))
    pieces = zip(points[:-1], points[1:], strict=True)
    total = sum(quad(integrand, low, high, epsabs=1e-10)[0] for low, high in pieces)
    return math.exp(-RATE * time) * total


@pytest.mark.parametrize("strike", [90.0, 100.0, 110.0])
@pytest.mark.parametrize("amount", [2.0, 10.0])
@pytest.mark.parametrize("time", [0.01, 0.25, 0.5, 0.95])
def test_one_dividend_matches_the_integral(time: float, amount: float, strike: float) -> None:
    dividends = [(time, amount)]
    call = binomial("call", SPOT, strike, RATE, VOL, EXPIRY, dividends=dividends)
    put = binomial("put", SPOT, strike, RATE, VOL, EXPIRY, dividends=dividends)

    def reference(option_type: OptionType, early: bool) -> float:
        return one_dividend_reference(option_type, strike, time, amount, early)

    assert call.european == pytest.approx(reference("call", False), abs=0.01)
    assert put.european == pytest.approx(reference("put", False), abs=0.01)
    assert call.american == pytest.approx(reference("call", True), abs=0.01)


def test_put_call_parity_holds_on_the_tree() -> None:
    dividends = [(0.2, 1.5), (0.45, 2.0), (0.7, 2.5)]
    call = binomial("call", SPOT, 105.0, RATE, VOL, EXPIRY, steps=400, dividends=dividends)
    put = binomial("put", SPOT, 105.0, RATE, VOL, EXPIRY, steps=400, dividends=dividends)
    paid = sum(amount * math.exp(-RATE * time) for time, amount in dividends)
    forward_value = SPOT - paid - 105.0 * math.exp(-RATE * EXPIRY)
    assert call.european - put.european == pytest.approx(forward_value, abs=1e-8)


def test_call_is_only_exercised_just_before_the_dividend() -> None:
    dividends = [(0.5, 5.0)]
    on_date = bermudan(
        "call", SPOT, STRIKE, RATE, VOL, EXPIRY, [0.5], steps=400, dividends=dividends
    )
    after = bermudan(
        "call", SPOT, STRIKE, RATE, VOL, EXPIRY, [0.6, 0.8], steps=400, dividends=dividends
    )
    assert on_date.premium > 0.1
    assert on_date.bermudan == pytest.approx(on_date.american, abs=1e-10)
    assert after.premium == pytest.approx(0.0, abs=1e-10)


def test_a_vanishing_dividend_recovers_the_plain_tree() -> None:
    plain = binomial("put", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=400)
    tiny = binomial("put", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=400, dividends=[(0.5, 1e-9)])
    assert tiny.american == pytest.approx(plain.american, abs=1e-8)
    assert tiny.european == pytest.approx(plain.european, abs=1e-8)


def test_dividends_on_the_same_step_are_added() -> None:
    split = binomial(
        "put", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=200, dividends=[(0.5, 1.0), (0.5, 2.0)]
    )
    whole = binomial("put", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=200, dividends=[(0.5, 3.0)])
    assert split == whole


@settings(max_examples=60, deadline=None)
@given(
    st.sampled_from(["call", "put"]),
    st.floats(50.0, 150.0),
    st.floats(-0.02, 0.10),
    st.floats(0.10, 0.80),
    st.floats(0.1, 2.0),
    st.sets(st.integers(0, 60)),
    st.dictionaries(st.integers(1, 59), st.floats(0.01, 12.0), max_size=4),
)
def test_price_lies_between_european_and_american(
    option_type: OptionType,
    spot: float,
    rate: float,
    vol: float,
    expiry: float,
    dates: set[int],
    paid: dict[int, float],
) -> None:
    times = [expiry * (date / 60) for date in dates]
    dividends = ((expiry * (step / 60), amount) for step, amount in paid.items())
    result = bermudan(
        option_type, spot, STRIKE, rate, vol, expiry, times, steps=60, dividends=dividends
    )
    assert result.european - 1e-10 <= result.bermudan <= result.american + 1e-10


@pytest.mark.parametrize(
    ("dividend", "message"),
    [
        ((0.0, 1.0), "after zero and before expiry"),
        ((1.0, 1.0), "after zero and before expiry"),
        ((math.nan, 1.0), "after zero and before expiry"),
        ((0.5, 0.0), "must be positive"),
        ((0.5, math.nan), "must be positive"),
        ((0.5, 100.0), "less than the spot"),
        ((0.001, 1.0), "increase the number of steps"),
        ((0.999, 1.0), "increase the number of steps"),
    ],
)
def test_invalid_dividends_are_rejected(dividend: tuple[float, float], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        binomial("put", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=100, dividends=[dividend])


def test_small_dividend_does_not_trigger_exercise() -> None:
    """Exercise needs a dividend above the interest on the strike, K (1 - exp(-r tau))."""
    threshold = STRIKE * (1.0 - math.exp(-RATE * 0.5))

    def premium(amount: float) -> float:
        return binomial(
            "call", SPOT, STRIKE, RATE, VOL, EXPIRY, steps=400, dividends=[(0.5, amount)]
        ).premium

    assert premium(threshold - 0.1) == pytest.approx(0.0, abs=1e-10)
    assert premium(threshold + 1.0) > 1e-3
