# Data provenance

This directory contains the frozen public inputs used by the paper. Keeping the
input snapshots in the repository makes the reported July 1990--March 2026
sample reproducible even when upstream providers later revise their series.
SHA-256 hashes for the six files used by the authoritative experiment are
recorded in [`../cifer_results/manifest.json`](../cifer_results/manifest.json).

## Files used by `dro_portfolio.py`

| File | Provider | Role |
|---|---|---|
| `North_America_3_Factors.csv` | Kenneth French Data Library | North American market total-return proxy |
| `Europe_3_Factors.csv` | Kenneth French Data Library | European market total-return proxy |
| `Japan_3_Factors.csv` | Kenneth French Data Library | Japanese market total-return proxy |
| `Asia_Pacific_ex_Japan_3_Factors.csv` | Kenneth French Data Library | Asia-Pacific ex-Japan market total-return proxy |
| `GS10.csv` | FRED | 10-year Treasury yield used in the duration approximation |
| `BAA.csv` | FRED | Moody's seasoned Baa yield used in the duration approximation |

The equity proxy is `(Mkt-RF + RF) / 100`. Bond holding-period returns use
lagged yield income and contemporaneous yield changes:

```text
Treasury_t = GS10_{t-1} / 1200 - 7.5 * (GS10_t - GS10_{t-1}) / 100
Corporate_t = BAA_{t-1} / 1200 - 7.0 * (BAA_t - BAA_{t-1}) / 100
```

These are transparent duration-based proxies, not investable total-return
indexes. The exact transformations are implemented in
[`../dro_portfolio.py`](../dro_portfolio.py).

## Additional archived inputs

`Developed_3_Factors.csv`, `AAA.csv`, and the three `BAML*.csv` files were
examined during preliminary data validation but are not used in the final
experiment. They are retained to document the development history.

## Upstream sources

- Kenneth French Data Library: <https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html>
- FRED GS10: <https://fred.stlouisfed.org/series/GS10>
- FRED BAA: <https://fred.stlouisfed.org/series/BAA>

The repository intentionally uses the frozen files above for reproduction.
Replacing them with newer downloads changes the sample and therefore will not
be expected to reproduce the published tables exactly.
