# Command line

Every command is available after `pip install options-pricer` and accepts
`--json` for machine-readable output, except where noted.

## price

```
options-pricer price --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1
```

Black-Scholes price and the eight Greeks. `--type put` switches to a put.

## mc

```
options-pricer mc --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --paths 1000000
```

Monte Carlo price with antithetic variates, standard error and a 95 % interval.
`--seed` fixes the draws.

## iv

```
options-pricer iv --spot 100 --strike 100 --rate 0.05 --expiry 1 --price 10.450584
```

Implied volatility from a quoted price. Prices below intrinsic value are
rejected.

## forward

```
options-pricer forward --forward 105.1271 --strike 100 --rate 0.05 --vol 0.2 --expiry 1
```

Black-76 price and forward Greeks for an option on a forward or future.

## american

```
options-pricer american --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type put
```

Cox-Ross-Rubinstein tree. `--steps` controls the tree, `--dividend` sets a
continuous yield. American and European prices come from the same tree.

`--cash-dividend YEARS AMOUNT` adds a discrete dividend and can be repeated, here and in
`bermudan`:

```
options-pricer american --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type call --cash-dividend 0.25 2 --cash-dividend 0.75 2
```

Each date moves to the nearest tree step. The amounts must add up to less than the spot.

## bermudan

```
options-pricer bermudan --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --type put --exercise 0.25 0.5 0.75
```

Bermudan price on the same tree. `--exercise` lists the early exercise times in
years, and expiry is always included. Each time moves to the nearest tree step. Two
times on the same step are an error, solved with more `--steps`. The American and
European prices are printed as bounds.

## asian

```
options-pricer asian --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1
```

Arithmetic-average Asian option. `--steps`, `--paths` and `--seed` control the
simulation.

## barrier

```
options-pricer barrier --spot 100 --strike 100 --rate 0.05 --vol 0.2 --expiry 1 --barrier 120
```

Barrier option with discrete monitoring. `--kind` takes `up-and-out`,
`up-and-in`, `down-and-out` or `down-and-in`. Add `--greeks` for delta, vega and
theta by bump and reprice. `--continuous` uses a Brownian bridge crossing
probability between steps, which approximates continuous monitoring without
refining the time grid.

## lookback

```
options-pricer lookback --spot 100 --rate 0.05 --vol 0.2 --expiry 1 --continuous
options-pricer lookback --spot 100 --strike 110 --rate 0.05 --vol 0.2 --expiry 1
```

Lookback option. The strike floats when `--strike` is missing. The extreme is
observed at the steps, or sampled from the Brownian bridge between them with
`--continuous`. The closed form for continuous monitoring is always printed as a
reference. `--steps`, `--paths` and `--seed` control the simulation.

## surface

```
options-pricer surface
options-pricer surface --all
```

Calibrates a synthetic SVI smile, or four expiries with `--all`. `--noise` sets
the relative price noise.

## ssvi

```
options-pricer ssvi
```

Calibrates a synthetic SSVI surface with three global parameters and reports
whether it is free of calendar arbitrage.

## bootstrap

```
options-pricer bootstrap --spot 100 --strike 100 --rate 0.03 --vol 0.2 --expiry 1 --samples 100
```

Bootstrap intervals for the five SVI parameters on a synthetic smile. `--noise`
controls the quote noise and `--seed` the resampling.

## real

```
options-pricer real --input data/binance_btc_options_2026-11-22.csv
```

Calibrates every expiry in a versioned snapshot, with spread weights and the
hard calendar constraint. Prints the forward, the number of quotes and the RMSE
per expiry.
