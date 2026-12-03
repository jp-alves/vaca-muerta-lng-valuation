# Can Vaca Muerta gas survive an LNG glut?

A probabilistic valuation of **Argentina LNG**, the US$51bn project approved by YPF, Eni and XRG on 30 November 2026. It goes from public well data to decline curves, a drilling schedule, a discounted cash flow under Argentina's RIGI regime, and a 10,000-scenario Monte Carlo.

![NPV distribution](images/npv_distribution.png)

## Results

Real 2026 US dollars, 10% discount rate, whole project, before financing.

| | Result |
|---|---|
| Breakeven LNG price, base case | 7.7 US$/MMBtu FOB, 8.9 delivered |
| Base case NPV at US$8 delivered | -US$2.6bn (IRR 8.3%) |
| Probability of losing value, US$8 long-run price | 78% in a glut (74% to 83% under other modelling choices), 62% starting from today's price |
| Probability of losing value, US$12 long-run price | 41% and 31% |
| Prices return to 2025 level by 2030 (LNG 11.6, Brent 68) | NPV US$7.4bn, IRR 14.2%, 45% probability of loss |
| Prices return to 2015-19 level in real terms (LNG 10.1, Brent 74) | NPV US$4.1bn, IRR 12.4%, 55% probability of loss |
| Value of RIGI at US$8 | US$4.5bn (about 2.5 if the general regime had no export duty) |
| Biggest drivers | LNG price, condensate yield, well quality, infrastructure capex |

The sponsors' contracts, costs and liquids volumes are private. Treat this as an outside-in estimate. The model gives US$6.4bn of revenue in 2033 (reported: 9), 1,169 wells (1,416) and US$45.7bn of capex (50.7). It was not tuned to match.

## Run it

```
conda env create -f environment.yml
conda activate vaca-muerta
python -m pytest
jupyter notebook vaca_muerta_lng.ipynb
```

The raw data is not in the repository because its licence is unclear. `data/SOURCES.md` says where each file came from, with checksums. Put them in `data/raw/`. The saved notebook already shows all results.

## Files

| File | Content |
|---|---|
| `vaca_muerta_lng.ipynb` | The analysis |
| `model.py` | Data cleaning, decline curves, cash flow, tax, simulation |
| `test_model.py` | Tests, many against hand calculations |
| `data/SOURCES.md` | Where the data came from |

## Main limitations

- Opex, shipping, liquids and part of the tax regime are my assumptions, labelled in the notebook.
- The 8% export duty in the general regime is unconfirmed.
- The type curve comes from two comparable blocks, because the project blocks have only a few young wells. One of the two is drier than the project blocks; using only the wetter one gives a lower NPV.
- Financing, dividend tax, import duties, VAT relief and abandonment are not modelled.

Educational project. Not investment advice. Well data: Secretaría de Energía, Argentina. Prices: World Bank.

Code: MIT licence (`LICENSE`). The licence does not cover the third-party data, see `data/SOURCES.md`.
