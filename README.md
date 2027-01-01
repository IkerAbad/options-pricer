# options-pricer

[![ci](https://github.com/IkerAbad/options-pricer/actions/workflows/ci.yml/badge.svg)](https://github.com/IkerAbad/options-pricer/actions/workflows/ci.yml)
[![license](https://img.shields.io/badge/license-MIT-333?style=flat-square)](LICENSE)
[![pypi](https://img.shields.io/pypi/v/options-pricer?style=flat-square&color=333)](https://pypi.org/project/options-pricer/)

API reference: **https://ikerabad.github.io/options-pricer/**

European, American and path-dependent option pricing in Python: closed-form
Black-Scholes, Monte Carlo with antithetic variates, implied volatility by root
finding, SVI calibration across a term structure, a binomial tree for early
exercise and path simulation for Asians, barriers and lookbacks. Every number in this
README comes from a command you can run.

![Monte Carlo convergence](docs/monte_carlo_convergence.png)

![Volatility smile](docs/volatility_smile.png)

![Volatility surface](docs/volatility_surface.png)

![Early exercise](docs/early_exercise.png)

![Real volatility smile](docs/real_smile.png)

![Barrier curve](docs/barrier_curve.png)

![ETH volatility smile](docs/real_smile_eth.png)

![BTC implied volatility slices](docs/real_surface.png)

## Results

Reference case: spot 100, strike 100, rate 5%, volatility 20%, expiry 1 year.

| Quantity | Value |
| --- | --- |
| Black-Scholes call | 10.450584 |
| Delta | 0.636831 |
| Gamma | 0.018762 |
| Vega | 37.524035 |
| Theta | -6.414028 |
| Rho | 53.232482 |
| Vanna | -0.281430 |
| Volga | 9.850059 |
| Charm | -0.065667 |
| Monte Carlo, 1,000,000 paths | 10.456536 |
| Standard error, antithetic pairs | 0.010416 |
| 95% interval | [10.436120, 10.476951] |

The analytic price falls inside the Monte Carlo interval. The standard error
falls with the square root of the number of paths, which is what the first plot
shows.

SVI calibration on a synthetic smile with 0.1 % relative price noise:

| Parameter | True | Fitted |
| --- | --- | --- |
| a | 0.02 | 0.022490 |
| b | 0.15 | 0.144749 |
| rho | -0.4 | -0.423434 |
| m | -0.05 | -0.051059 |
| sigma | 0.15 | 0.138244 |

RMSE in implied volatility: 0.021 vol points.

Four expiries, calibrated from short to long and chained through the previous
slice. The quotes come from a synthetic term structure with 0.1 % price noise.

| Expiry | a | b | rho | m | sigma | RMSE |
| --- | --- | --- | --- | --- | --- | --- |
| 0.25 | 0.0072 | 0.0867 | -0.326 | -0.020 | 0.136 | 0.001431 |
| 0.50 | 0.0145 | 0.0985 | -0.347 | -0.042 | 0.151 | 0.000682 |
| 1.00 | 0.0251 | 0.1205 | -0.368 | -0.071 | 0.184 | 0.000832 |
| 2.00 | 0.0651 | 0.0954 | -0.346 | -0.075 | 0.153 | 0.000278 |

`a` grows with maturity because SVI is written in total variance, `vol^2 * T`,
which accumulates with time. At-the-money volatility itself falls with maturity
in this example.

## Options on a forward

Black-76 is the same model with the spot replaced by the forward. With
`F = 100 * exp(0.05) = 105.1271`, `K = 100`, `r = 5 %`, `vol = 20 %` and one
year:

| Quantity | Value |
| --- | --- |
| Call price | 10.450584 |
| Delta | 0.605772 |
| Gamma | 0.016977 |
| Vega | 37.524035 |

The price matches Black-Scholes when the forward is the theoretical one, which
is the consistency check in the tests.

## American options
Prices from a Cox-Ross-Rubinstein tree with 1,000 steps, same reference case:

| Option | American | European | Premium |
| --- | --- | --- | --- |
| Put | 6.089595 | 5.571527 | 0.518069 |
| Call, no dividend | 10.448584 | 10.448584 | 0.000000 |
| Call, 8% dividend yield | 6.541188 | 6.141112 | 0.400076 |

The put carries a real premium because waiting has a cost: the strike is
discounted and the downside is protected today. The call without dividends has
no premium, which is the standard no-arbitrage result. Adding a dividend yield
changes that, and the tree finds the value of the early exercise right.

### Bermudan exercise

A Bermudan option can be exercised on a list of dates and at expiry. The tree takes
the maximum with the intrinsic value only on those dates. The same put, with evenly
spaced dates:

| Exercise dates, expiry included | Price | Share of the American premium |
| --- | --- | --- |
| 1, the European option | 5.571527 | 0 % |
| 2 | 5.836592 | 51 % |
| 4 | 5.955468 | 74 % |
| 10 | 6.032617 | 89 % |
| 50 | 6.078056 | 98 % |
| Every step, the American option | 6.089595 | 100 % |

One date halfway already captures half of the premium. That case has an independent
reference: the larger of the exercise value and the Black-Scholes price, integrated
over the lognormal law on that date, gives 5.838710. Over 27 contracts with a single
early date, calls and puts, the largest difference with the tree is 0.0021.

### Cash dividends

A stock pays fixed amounts on known dates, not a continuous yield. The tree lowers the
spot by the cash amount on each date. The reference case with one dividend halfway:

| Option | Dividend | American | European | European, integral | Premium |
| --- | --- | --- | --- | --- | --- |
| Call | 2 | 9.322570 | 9.322570 | 9.321312 | 0.000000 |
| Call | 5 | 8.143922 | 7.774381 | 7.774040 | 0.369541 |
| Put | 2 | 6.926069 | 6.396133 | 6.394874 | 0.529937 |
| Put | 5 | 8.443082 | 7.773873 | 7.773532 | 0.669209 |

The call is only worth exercising just before the dividend, and only if the dividend is
larger than the interest earned by paying the strike later,
`K * (1 - exp(-r * tau)) = 2.47` here. That is why the dividend of 2 adds no premium.

The integral takes the Black-Scholes price at the lower spot over the lognormal law on
the dividend date. Over 36 combinations of date, amount and strike, the largest
difference is 0.0050, for European calls and puts and for American calls.

## Real market data

`data/binance_btc_options_2026-11-22.csv` is a snapshot of the Binance BTC
options chain, captured on 2026-11-22 at 20:22 UTC with the index at 60,637.68
USDT. It holds 446 quotes across three expiries, calls and puts, filtered to
positive bid and ask, mid above 1 USDT, a relative spread below 50 % and
moneyness between 0.5 and 2.

The forward for each expiry comes from put-call parity on the pair closest to
the index, with a zero rate. SVI is fitted directly to the market implied
volatilities, which avoids the quote conversion that an inverse contract would
need.

| Expiry | Days | Forward | Quotes | RMSE |
| --- | --- | --- | --- | --- |
| 2026-12-25 | 32.5 | 60,875.00 | 75 | 1.86 vol points |
| 2027-01-29 | 67.5 | 61,127.50 | 85 | 0.38 vol points |
| 2027-03-26 | 123.5 | 61,627.50 | 78 | 0.62 vol points |

Quotes are weighted by the inverse of their relative bid-ask spread, so the fit
leans on the liquid strikes instead of treating a tight quote and a wide one as
equally informative.

The short expiry is the hard one. A five-parameter SVI cannot follow the full
curvature of a 33-day crypto smile, and the fit leaves 1.86 vol points of RMSE.
That is visible in the real volatility smile figure.

The snapshot is downloaded by `scripts/fetch_binance.py` and versioned so the
repository works without network access. `scripts/real_smile.py` rebuilds the
figure from the CSV.

The same pipeline runs on ETH, with 200 quotes and RMSE between 0.43 and 1.53
vol points. The two extra figures show the ETH smile and the three BTC slices in
three dimensions.

Calibration time on one real slice, ten repetitions:

| Constraint | Median | Minimum | Maximum |
| --- | --- | --- | --- |
| Soft penalty | 14.80 ms | 14.72 ms | 14.92 ms |
| Hard SLSQP | 16.44 ms | 16.33 ms | 16.80 ms |

Monte Carlo throughput with one million paths, median of five runs:

| Mode | Median | Paths per second |
| --- | --- | --- |
| Antithetic | 21.17 ms | 47,235,763 |
| Plain | 24.04 ms | 41,603,222 |

Black-Scholes throughput, 100,000 prices with strikes from 80 to 120:

| Time | Prices per second |
| --- | --- |
| 84.9 ms | 1,178,285 |

The closed form uses `math.erfc` instead of `scipy.stats.norm.cdf`. The change
multiplied throughput by about a hundred. Prices agree to within 1e-13; they are
not bit-for-bit identical.

The vectorised path takes one million prices at once:

| Time | Prices per second |
| --- | --- |
| 30.2 ms | 33,087,603 |

The binomial tree with 1,000 steps takes 12.5 ms. The price vector is updated
incrementally as the tree walks back, instead of being rebuilt at every step,
which cut the time from 31.1 ms.

Out-of-sample error and bootstrap intervals on the real BTC snapshot. The model
is fitted on two thirds of the strikes and scored on the rest:

| Expiry | Train RMSE | Test RMSE | `a` interval | `b` interval |
| --- | --- | --- | --- | --- |
| 2026-12-25 | 0.014913 | 0.017500 | [-0.0500, -0.0148] | [0.1324, 0.1999] |
| 2027-01-29 | 0.002176 | 0.002023 | [-0.0500, 0.0056] | [0.1253, 0.1969] |
| 2027-03-26 | 0.003454 | 0.003798 | [-0.0368, 0.0245] | [0.1431, 0.2084] |

The test error stays close to the train error, so the fit generalises to strikes
it never saw. The interval for `a` hits the lower bound on two slices, which is
the honest reading: five SVI parameters are not uniquely identified even with
75 to 85 quotes per expiry, and `a` and `b` trade off against each other.

SSVI fits one surface with three parameters instead of five per expiry. On the
same snapshot:

| Expiry | SVI RMSE | SSVI RMSE |
| --- | --- | --- |
| 2026-12-25 | 0.018607 | 0.055685 |
| 2027-01-29 | 0.002250 | 0.017037 |
| 2027-03-26 | 0.003533 | 0.015304 |

SSVI is arbitrage free with rho -0.3318, eta 1.0639 and gamma 0.5000. It fits
worse, as expected: three parameters cannot follow three independent smiles. The
trade is consistency against accuracy, and the calibration is explicit about it.

## Multi-day calibration

Five daily BTC chains reconstructed from Binance option klines, 2026-11-19 to
2026-11-23, with SHA-256 and provenance in `data/history/manifest.json`.
Parameters for the 2026-12-25 expiry. RMSE in vol points.

| Date | Quotes | a | b | rho | m | sigma | RMSE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-19 | 41 | 0.0027 | 0.0870 | -0.190 | 0.043 | 0.162 | 3.55 |
| 2026-11-20 | 48 | 0.0109 | 0.0879 | -0.275 | 0.072 | 0.110 | 6.47 |
| 2026-11-21 | 57 | 0.0218 | 0.1492 | +0.224 | -0.008 | 0.017 | 30.23 |
| 2026-11-22 | 42 | 0.0130 | 0.1004 | -0.369 | -0.028 | 0.105 | 12.24 |
| 2026-11-23 | 48 | -0.0251 | 0.1258 | -0.063 | 0.078 | 0.325 | 4.33 |

The calibration is not stable over this series. Only `b` stays in a reasonable
band. `a`, `rho` and `m` change sign, `sigma` varies by a factor of 19, and
2026-11-21 ends with 30 vol points of RMSE because the smile explodes in the
wings.

The likely cause is the data, not the optimiser: daily closes are last trades,
not mids, and each day has 41 to 57 quotes for that expiry. Five SVI parameters
are not identified by that few points. The full analysis is in
`docs/time_series.md`.

![Multi-day calibration](docs/history_calibration.png)

## Path-dependent options

Asian and barrier options are priced by Monte Carlo over full price paths. The
table uses 200,000 paths and 100 steps.

| Option | Price | Standard error |
| --- | --- | --- |
| Asian call, arithmetic average | 5.797045 | 0.017937 |
| Up-and-out call, barrier 120 | 1.424428 | 0.007951 |
| Up-and-out call, barrier 150 | 7.854730 | 0.024648 |
| Up-and-out call, barrier 200 | 10.363996 | 0.032452 |
| European call | 10.450584 | analytic |

The Asian is much cheaper than the European because averaging removes variance.
The barrier converges to the European price as the level moves away, which is
what the barrier figure shows.

Barriers are monitored at the simulation steps, not continuously. That
overprices knock-outs slightly, because a path can cross and come back between
two steps. The code does not pretend otherwise.

### Lookbacks

A lookback pays on the maximum or the minimum of the path. A fixed strike
compares that extreme with the strike; a floating one compares it with the
terminal price. Same reference case, 200,000 paths and 100 steps:

| Option | Discrete | Continuous, simulated | Standard error | Closed form |
| --- | --- | --- | --- | --- |
| Floating call | 16.262511 | 17.196319 | 0.032625 | 17.216802 |
| Floating put | 13.038804 | 14.317413 | 0.022063 | 14.290568 |
| Fixed call, strike 100 | 17.896990 | 19.175598 | 0.034512 | 19.167625 |
| Fixed put, strike 100 | 11.404326 | 12.338134 | 0.019906 | 12.339745 |

The standard error is the one of the continuous column. Looking only at the 100
steps misses part of the extreme and undervalues these options by 6 to 9 %.
The continuous estimator draws the extreme between steps from the exact Brownian
bridge law, so it has no monitoring bias even with a single step. The four
simulated prices are within 1.3 standard errors of the closed form.

### Greeks

Delta, gamma and vega for Asians and barriers families come from two independent estimators.
Finite differences with common random numbers reprice with the same seed, so the
Monte Carlo noise cancels. The likelihood ratio keeps the payoff fixed and
differentiates the density instead.

| Option | Method | Delta | Gamma | Vega | Time |
| --- | --- | --- | --- | --- | --- |
| Asian call | FD, common paths | 0.15 % | 2.14 % | 0.26 % | 1.33 s |
| Asian call | FD, independent paths | 0.32 % | 123.55 % | 0.93 % | 1.29 s |
| Asian call | Likelihood ratio | 0.72 % | 0.44 % | 2.82 % | 4.60 s |
| Up-and-out, barrier 120 | FD, common paths | 50.33 % | 103.79 % | 5.77 % | 1.27 s |
| Up-and-out, barrier 120 | FD, independent paths | 43.01 % | 243.05 % | 7.84 % | 1.29 s |
| Up-and-out, barrier 120 | Likelihood ratio | 2.20 % | 13.13 % | 1.21 % | 4.27 s |

Errors are relative to a likelihood-ratio reference with 2,000,000 paths. The
continuous-monitoring and likelihood-ratio derivations are in `docs/math.md`.

The barrier is where the two methods separate. Finite differences differentiate
a discontinuous payoff, so a bump moves paths across the barrier and the
estimator does not converge. The likelihood ratio keeps the payoff fixed and
moves the density, so the discontinuity never enters. It costs more time and its
vega has a larger variance, which is why it uses a million paths here.

Delta, vega and theta for the barrier at 200 come from bump and reprice with
common random numbers: 0.623412, 33.576223 and -5.987842. Gamma is not reported
because the second difference is the same order as the Monte Carlo noise at
these path counts.

## No arbitrage
Two conditions are checked on every calibrated slice.

**Butterfly.** Gatheral's function

```
g(k) = (1 - k w' / (2 w))^2 - (w'^2 / 4) (1 / w + 1 / 4) + w'' / 2
```

must be non-negative at every log moneyness. A negative value means the implied
density is negative somewhere, which no arbitrage-free distribution can produce.

**Calendar.** Total variance must not decrease with maturity at a fixed log
moneyness: `w(k, T2) >= w(k, T1)` for `T2 > T1`.

On the real snapshot the three slices are butterfly-free: zero per cent of the
grid points violate `g >= 0`. Calendar is tighter. Fitting each expiry
independently leaves a gap between the first two expiries, so the long slice is
refitted with the constraint imposed by SLSQP. The gap becomes about -1e-13, which
is numerical noise, and the price is a worse fit: with weights and the hard
constraint, the last two slices land at 0.0038 and 0.0062 of RMSE.

The hard constraint is opt-in through `hard_calendar=True`. SLSQP can fail to
converge on a difficult slice, so the default remains the soft penalty. Even the
hard version is imposed on a grid of log-moneyness points, so it says nothing
formal about the space between them.

## What it does

- Black-Scholes prices and first and second order Greeks for European calls and
  puts.
- Vectorised Black-Scholes prices for arrays of spot and strike.
- Vectorised deltas and vegas for arrays.
- Black-76 prices, forward Greeks and implied volatility for options on a
  forward.
- Monte Carlo under the exact lognormal terminal distribution, not an Euler
  discretisation, with antithetic variates, standard error and a 95 % interval.
- Implied volatility by Brent root finding, with an explicit rejection of prices
  outside the no-arbitrage range.
- SVI total-variance calibration by bounded least squares with a soft L1 loss.
- One slice per expiry, chained in time and regularised towards the previous
  slice, plus a 3D surface by interpolation in log time.
- American and European prices on the same binomial tree, with the early
  exercise premium measured directly.
- Bermudan options on any list of exercise dates, on that same tree.
- Discrete cash dividends for American, Bermudan and European options on the tree.
- Asian and barrier options by Monte Carlo over simulated paths, with optional
  antithetic sampling and a Brownian bridge approximation for continuous
  monitoring.
- Fixed and floating lookbacks by Monte Carlo, discrete or with exact Brownian
  bridge extremes, plus the closed forms for continuous monitoring.
- Path-dependent Greeks by finite differences with common paths and by
  likelihood ratio, compared against each other.
- Barrier delta, vega and theta by bump and reprice with common random numbers.
- SVI calibration on a versioned real snapshot of the Binance BTC options
  chain, not only on synthetic data.
- Five daily BTC chains with a stability report that publishes the unstable days.
- Quotes weighted by the inverse relative bid-ask spread.
- SSVI and bootstrap intervals available from the command line.
- A `real` command that calibrates a versioned snapshot end to end.
- Dependency audit with pip-audit in CI.
- Butterfly and calendar diagnostics, plus a soft calendar penalty between
  consecutive expiries.
- Figures that regenerate from scripts.

## Install

```
pip install options-pricer
```

From the repository, with the development tools:

```
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## Use

```
python -m options_pricer price --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1
python -m options_pricer mc --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --paths 1000000
python -m options_pricer iv --spot 100 --strike 100 --rate 0.05 --expiry 1 --price 10.45
python -m options_pricer american --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type put
python -m options_pricer bermudan --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type put --exercise 0.25 0.5 0.75
python -m options_pricer american --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type call --cash-dividend 0.5 5
python -m options_pricer asian --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type call
python -m options_pricer barrier --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --barrier 120 --kind up-and-out
python -m options_pricer lookback --spot 100 --rate 0.05 --vol 0.2 --expiry 1 --type call --continuous
python -m options_pricer surface
python -m options_pricer surface --all
python -m options_pricer price --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --json
python scripts/make_figures.py
python scripts/bench_calibration.py
python scripts/bench_monte_carlo.py
```

As a library:

```python
from options_pricer import binomial, call_price, greeks, implied_volatility, price_european
from options_pricer.surface import (
    SviParams,
    calibrate,
    calibrate_surface,
    example_term_structure,
    synthetic_surface,
)

value = call_price(100, 100, 0.05, 0.20, 1.0)
vol = implied_volatility(value, 100, 100, 0.05, 1.0, "call")
result = price_european("call", 100, 100, 0.05, 0.20, 1.0, paths=1_000_000)
american = binomial("put", 100, 100, 0.05, 0.20, 1.0, steps=1_000)

structure = example_term_structure()
expiries = list(structure)
quotes = synthetic_surface(
    100, 0.03, expiries, [90, 95, 100, 105, 110], [structure[t] for t in expiries]
)
rows = calibrate_surface(100, 0.03, expiries, [90, 95, 100, 105, 110], quotes)
```

## Conventions

- Prices and strikes are in currency units.
- Rates, volatilities and expiries are annualised. Expiry is in years.
- Rates are continuously compounded.
- Vega is the derivative with respect to volatility in units (0.20, not 20).
- Theta is the derivative with respect to time, per year.
- The closed form and the binomial tree both take a continuous dividend yield,
  zero by default. The tree also takes cash dividends as (years, amount) pairs.
- The SVI form is the raw parametrisation,
  `w(k) = a + b * (rho * (k - m) + sqrt((k - m)^2 + sigma^2))`, with
  `k = ln(K / F)` and `w = vol^2 * T`.

## Validation

310 tests cover:

- Reference prices 10.4506 and 5.5735 with tolerance 1e-3.
- Put-call parity to 1e-10.
- Greeks at the reference point and their signs.
- Vanna, volga and charm matching central finite differences of delta and vega,
  and agreeing between calls and puts.
- Monte Carlo interval containing the analytic price.
- Exact put-call parity per path using the sample mean terminal price.
- Error shrinking as the square root of the number of paths.
- Implied volatility recovering the input to 1e-6.
- Rejection of prices below intrinsic value and above the attainable range.
- SVI calibration recovering a noiseless surface to 1e-4 RMSE and surviving
  quoted noise.
- One stable fit per expiry across a term structure, with a downward slope in
  at-the-money volatility.
- American calls without dividends matching European calls.
- A positive early exercise premium for American puts and for calls with a
  dividend yield.
- Binomial European prices converging to Black-Scholes.
- Deep in-the-money American puts close to intrinsic value.
- Bermudan prices with one early date matching a numerical integration, a five-date
  schedule matching QuantLib finite differences, the exact European and American
  limits, and the price always between both for random contracts and dates.
- Cash dividends matching a numerical integration with one dividend and QuantLib finite
  differences with four, put-call parity on the tree, and no early exercise of a call
  when the dividend is below the interest on the strike.
- Loading the versioned real snapshot, calibrating its three slices below three
  vol points and recovering the forward from put-call parity.
- Butterfly positivity on a regular slice, detection of a pathological one, and
  calendar gaps with the expected sign in both directions.
- Asian and barrier prices: a one-step Asian matching the European price, an
  Asian below the European, a far barrier matching the European, knock-in plus
  knock-out adding up to the European, and reproducibility from a seed.
- Lookback closed forms matching a numerical integration of the law of the extreme
  and QuantLib, staying continuous at a zero rate, and matched by the simulation
  with 1 and 25 steps.
- Property tests with Hypothesis: put-call parity, monotonicity in spot and
  strike, and Greek bounds over random valid inputs.
- Vectorised prices matching the scalar version element by element.
- Bootstrap intervals containing the point estimate, and an out-of-sample error
  below two vol points on a synthetic smile.

CI runs the suite and rebuilds the figures on Ubuntu and Windows, Python 3.12,
3.13 and 3.14.

## Documentation

- `docs/tutorial.md` for a complete pass over the package.
- `docs/math.md` for the formulas, the conventions and the no-arbitrage
  conditions.
- `docs/cli.md` for every command and flag.
- `docs/real_data.md` for the provenance and limits of the snapshots.
- `docs/time_series.md` for the five-day calibration and its stability.
- `https://ikerabad.github.io/options-pricer/` for the generated API reference.

## Development

```
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy src/options_pricer
pytest --cov=options_pricer --cov-report=term-missing
```

Coverage is 94 % with branches included. CI runs lint, format, types,
tests and coverage on Ubuntu and Windows with Python 3.12, 3.13 and 3.14.

## Limitations

- The American price comes from a binomial tree, not from the free boundary. The
  tree costs O(steps^2) and carries a discretisation error of about 0.002 at
  1,000 steps in the reference case. The premium is the difference between two trees, so that error
  partially cancels.
- Exotic payoffs beyond Asians, barriers and lookbacks: no cliquets.
- Bermudan dates move to the nearest tree step, so a date off the grid is displaced
  by up to half a step.
- Cash dividends also move to the nearest step, and their amounts are fixed: they do not
  depend on the spot. The volatility is that of the spot, not of the spot minus the
  present value of the dividends, so prices differ from models with that convention.
  The linear interpolation adds error with every dividend: with four, the difference
  with QuantLib is up to 0.009 at 1,000 steps and 0.003 at 4,000.
- The lookback closed forms price a new contract without dividends. They do not
  take an extreme already observed, and there are no lookback Greeks.
- Barrier monitoring is discrete at the simulation steps by default. The
  `--continuous` flag applies a Brownian bridge crossing probability between
  steps.
- Path-dependent Greeks are simulation estimates. The likelihood ratio vega needs
  about a million paths to be competitive, and the barrier gamma remains noisy.
- Black-Scholes assumes constant volatility and lognormal returns. The smile in
  the second figure exists because that assumption is false.
- The surface is an interpolation of the five SVI parameters in log time between
  calibrated expiries. It is not a continuous arbitrage-free model and it does
  not enforce calendar or butterfly constraints.
- SVI with five parameters is not uniquely identified by a handful of quotes.
  The chain and the ridge term stabilise it, and the fitted parameters are not
  meant to be read as ground truth.
- The hard calendar constraint uses SLSQP, which can fail to converge on a
  difficult slice. The fitted parameters are a local optimum, not a global one.
- The real data is small: one BTC and one ETH snapshot with bid and ask, and five
  daily BTC chains rebuilt from last trades. There are no execution costs.

## Español

Valoración de opciones europeas y americanas en Python: Black-Scholes cerrado,
Monte Carlo con variates antitéticas, volatilidad implícita por búsqueda de raíz,
calibración SVI encadenada a lo largo de la estructura temporal y árbol binomial
para el ejercicio anticipado.

Caso de referencia, con spot y strike 100, tipo 5 %, volatilidad 20 % y un año:
la call europea vale 10,450584. Con un millón de trayectorias, Monte Carlo da
10,456536 con un error estándar de 0,010416 y un intervalo al 95 % de 10,436120
a 10,476951.

En el árbol binomial con 1.000 pasos, la put americana vale 6,089595 frente a
5,571527 de la europea, con una prima de 0,518069. La call sin dividendos no
tiene prima, que es el resultado estándar de no arbitraje. Con un rendimiento por
dividendo del 8 %, la prima de la call sube a 0,400076.

Las bermudas solo se pueden ejercer en unas fechas dadas. Con una fecha a mitad de
plazo, además del vencimiento, la misma put vale 5,836592 y recoge el 51 % de la prima
americana; con 50 fechas, el 98 %. El caso de una sola fecha se comprueba integrando
numéricamente el valor en esa fecha, que da 5,838710.

El árbol admite también dividendos en efectivo con fecha e importe. Con un dividendo de 5
a mitad de plazo, la call americana vale 8,143922 y la europea 7,774381: compensa ejercer
justo antes del pago. Con un dividendo de 2 la prima es cero, porque no llega a los 2,47
de intereses que se ganan pagando el strike más tarde.

La calibración SVI se hace por vencimientos encadenados, de corto a largo, con
una regularización suave hacia la slice anterior. Con cuatro vencimientos entre
0,25 y 2 años y un 0,1 % de ruido en precio, el RMSE queda por debajo de 0,0015
en todas las slices. La superficie de la tercera figura es una interpolación de
los cinco parámetros en tiempo logarítmico, no un modelo continuo libre de
arbitraje.

El repositorio incluye además un snapshot real de opciones de BTC de Binance,
capturado el 22/11/2026 con el índice en 60.637,68 USDT. Son 446 cotizaciones en
tres vencimientos. El forward de cada vencimiento sale de la paridad put-call con
tipo cero, y el SVI se ajusta directamente a las volatilidades implícitas del
mercado, ponderando cada cotización por la inversa de su spread relativo. El RMSE
va de 0,38 puntos de volatilidad en el vencimiento a 67 días a 1,86 puntos en el
de 33 días. El vencimiento corto es el difícil: un SVI de cinco parámetros no
sigue toda la curvatura de una sonrisa de cripto a un mes.

El ajuste se comprueba contra dos condiciones de no arbitraje. La de mariposa,
con la función de Gatheral, no se viola en ningún punto de las tres slices. La de
calendario sí: calibrando cada vencimiento por separado, la varianza total cae al
alargar el plazo. Al reajustar la slice larga con la restricción impuesta por
SLSQP, la violación desaparece, el gap queda en torno a -1e-13, a cambio de empeorar
el ajuste: con pesos y restricción dura, los dos últimos vencimientos quedan en
0,0038 y 0,0062 de RMSE.

También hay opciones dependientes de la trayectoria. La asiática aritmética de
referencia vale 5,797045 con un error estándar de 0,017937, muy por debajo de la
europea porque promediar reduce la varianza. La up-and-out con barrera en 120
vale 1,424428, con barrera en 150 vale 7,854730 y con barrera en 200 se acerca a
la europea, 10,363996. La barrera se vigila en los pasos de simulación, no de
forma continua, y eso sobrevalora ligeramente las knock-out. Está escrito.

Las lookback pagan según el máximo o el mínimo de la trayectoria, con strike fijo
o flotante. Con vigilancia continua, la call flotante simulada vale 17,196319 y la
fórmula cerrada da 17,216802. Vigilar solo los 100 pasos infravalora estas
opciones entre un 6 y un 9 %.

Las griegas de la barrera en 200 salen de recalcular el precio con perturbaciones
y números aleatorios comunes: delta 0,623412, vega 33,576223 y theta -5,987842.
No se publica gamma porque la segunda diferencia queda al nivel del ruido de
Monte Carlo con este número de caminos.

También hay griegas para las opciones dependientes de la trayectoria, por dos
métodos independientes. Las diferencias finitas con caminos comunes reprecian con
la misma semilla y cancelan el ruido de Monte Carlo. El likelihood ratio mantiene
el payoff fijo y deriva la densidad. En la asiática, las diferencias finitas son
más baratas y precisas. En la barrera se rompen: el delta se desvía más del 40 %
porque el payoff es discontinuo y un bump mueve caminos de un lado al otro. El
likelihood ratio baja ese error al 2,2 %, a cambio de más tiempo y de una vega
con más varianza. La tabla completa y la derivación están en el README y en
`docs/math.md`.

Los 310 tests cubren los precios de referencia, la paridad put-call, las griegas
de primer y segundo orden, la convergencia del error como 1/√N, la recuperación
de la volatilidad implícita, la calibración de una sonrisa, la estabilidad de la
estructura temporal, las propiedades del ejercicio anticipado, la calibración del
snapshot real, los diagnósticos de mariposa y calendario, y las relaciones entre
asiáticas, barreras y europeas. Vanna, volga y charm se comprueban contra
diferencias finitas centrales de delta y vega. La cobertura es del 94 %
con ramas incluidas, y el CI ejecuta ruff, mypy, los tests y la cobertura en
Ubuntu y Windows con Python 3.12, 3.13 y 3.14.

El mismo proceso se aplica a ETH, con 200 cotizaciones y un RMSE de entre 0,43 y
1,53 puntos de volatilidad. El benchmark de calibración de una slice real da
14,80 ms de mediana con la penalización suave y 16,44 ms con la restricción dura
de SLSQP.

La validación fuera de muestra usa dos tercios de los strikes para calibrar y el
resto para medir. En el snapshot de BTC, el RMSE de test va de 0,0020 a 0,0175,
siempre cerca del de entrenamiento. Los intervalos bootstrap de los parámetros
SVI se solapan entre sí y el de `a` toca la cota inferior en dos vencimientos.
Eso no es un fallo del código: cinco parámetros no quedan identificados ni con
75 a 85 cotizaciones por vencimiento, y `a` y `b` se compensan.

También hay un ajuste SSVI de superficie completa con tres parámetros globales.
En el mismo snapshot queda libre de arbitraje, con rho -0,3318, eta 1,0639 y
gamma 0,5000, pero ajusta peor que un SVI por vencimiento: 5,57 puntos de RMSE en
el plazo corto frente a 1,86. Es el intercambio entre consistencia y precisión, y
está escrito tal cual.

## License

MIT. See [LICENSE](LICENSE).
