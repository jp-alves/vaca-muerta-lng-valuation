import numpy as np
import pandas as pd
import pytest
from pytest import approx

import model as m


# --- Task 1: data -----------------------------------------------------------

def prod_frame(gas, tef=30.0, idpozo=1):
    n = len(gas)
    dates = pd.date_range("2020-01-01", periods=n, freq="MS")
    return pd.DataFrame({
        "idpozo": idpozo, "anio": dates.year, "mes": dates.month, "date": dates,
        "prod_gas": np.asarray(gas, float), "prod_pet": 1.0, "tef": tef,
        "formacion": "vaca muerta", "sub_tipo_recurso": "SHALE",
        "tipopozo": "Gasífero", "areapermisoconcesion": "TEST",
    })


def frac_frame(*laterals, idpozo=1):
    return pd.DataFrame({"idpozo": idpozo, "longitud_rama_horizontal_m": laterals})


def test_rate_units():
    prod = prod_frame([3000.0] * 3)
    out = m.clean_gas_wells(prod, frac_frame(2500.0))
    assert out.rate.to_numpy() == approx(100 * 0.0353147)
    half = m.clean_gas_wells(prod, frac_frame(1250.0))
    assert half.rate.to_numpy() == approx(200 * 0.0353147)


def test_bad_months_dropped():
    prod = prod_frame([3000, 3000, 3000, -5, 0, 3000.0], tef=[30, 0, 5, 30, 30, 30.0])
    out = m.clean_gas_wells(prod, frac_frame(2500.0))
    assert len(out) == 2
    assert np.isfinite(out.rate).all()


def test_curtailed_month_dropped():
    out = m.clean_gas_wells(prod_frame([3000, 3000, 900, 3000, 3000.0]), frac_frame(2500.0))
    assert len(out) == 4


def test_duplicate_frac_rows():
    out = m.clean_gas_wells(prod_frame([3000.0] * 3), frac_frame(1500.0, 2500.0))
    assert len(out) == 3
    assert (out.lateral == 2500).all()


# --- Task 2: decline curves -------------------------------------------------

def test_arps_limits():
    assert m.arps_rate(0, 10, 1, 0.9) == approx(10)
    t_switch = (1 / 0.08 - 1) / 0.9  # decline 1/(1 + b t) reaches 8%
    assert m.arps_rate(t_switch - 1e-9, 10, 1, 0.9) == approx(m.arps_rate(t_switch + 1e-9, 10, 1, 0.9), abs=1e-6)


@pytest.mark.parametrize("b", [0.5, 0.999999, 1.0, 1.3])
def test_cum_matches_integral(b):
    from scipy.integrate import quad
    area, _ = quad(lambda t: float(m.arps_rate(t, 10, 1.5, b)), 0, 20, limit=200)
    assert m.arps_cum(20, 10, 1.5, b) == approx(area * 365.25, rel=1e-4)


def test_fit_recovers():
    t = (np.arange(48) + 0.5) / 12
    assert m.fit_arps(t, m.arps_rate(t, 8, 1.2, 0.9)) == approx((8, 1.2, 0.9), rel=0.02)


def synthetic_wells(months=48):
    t = (np.arange(months) + 0.5) / 12
    return pd.DataFrame({"idpozo": 1, "area": "TEST", "t": t, "rate": m.arps_rate(t, 8, 1.2, 0.9)})


def test_annual_volumes_sum_to_cumulative():
    fits = m.fit_wells(synthetic_wells())
    vol = m.annual_volumes(fits)
    assert vol.shape == (1, 24)
    row = fits.iloc[0]
    assert vol.sum() == approx(m.arps_cum(24, row.qi, row.di, row.b))


def test_backtest_perfect_on_exact_curve():
    assert m.backtest(synthetic_wells()).iloc[0] == approx(1, abs=0.02)


def test_short_wells_not_fitted():
    assert len(m.fit_wells(synthetic_wells(12))) == 0


def test_block_names_stripped():
    prod = prod_frame([3000.0] * 3)
    prod["areapermisoconcesion"] = "FORTIN DE PIEDRA "
    assert set(m.clean_gas_wells(prod, frac_frame(2500.0)).area) == {"FORTIN DE PIEDRA"}


def test_type_curve_is_mean_and_rejects_missing_block():
    fits = pd.DataFrame({"area": ["A", "B", "C"], "qi": [10.0, 20.0, 99.0], "di": 1.0, "b": 0.9})
    tc = m.type_curve(fits, ["A", "B"])
    assert tc == approx(m.annual_volumes(fits.assign(qi=15.0))[0])
    with pytest.raises(ValueError, match="NOPE"):
        m.type_curve(fits, ["A", "NOPE"])


def test_quality_sigma_from_block_means():
    fits = pd.DataFrame({"area": ["A"] * 10 + ["B"] * 10 + ["C"] * 2,
                         "qi": [10.0] * 10 + [20.0] * 10 + [500.0] * 2, "di": 1.0, "b": 0.9})
    assert m.quality_sigma(fits) == approx(np.std([0, np.log(2)], ddof=1))  # C has too few wells


# --- Task 3: volumes, capex, pre-tax ----------------------------------------

T = 24
BIG_TC = np.geomspace(4000, 130, T)  # MMscf per well-year
FLAT = np.ones((1, T))


def test_feed_gas():
    out = m.pre_tax(m.base_params(), BIG_TC, 9.2 * FLAT, 70 * FLAT)
    assert out["gas"][0, -1] == approx(12e6 * 52 / 1.037 / 0.9 / 1e3)


def test_drilling_meets_feed():
    tc = np.r_[10.0, 5.0, np.full(22, 2.0)]
    feed = np.full((1, T), 100.0)
    wells, gas = m.drilling(tc, feed)
    assert gas == approx(feed)
    assert (wells >= 0).all()
    assert wells[0, :2] == approx([10, 5])  # 100/10, then (100 - 10*5)/10


def test_cap_binds():
    p = m.base_params()
    out = m.pre_tax(p, BIG_TC / 10, 9.2 * FLAT, 70 * FLAT)
    assert out["wells"].sum() == approx(1416)
    assert (out["gas"] >= 0).all()
    assert out["lng_mt"][0, -1] < 12
    assert (out["lng_mt"] >= 0).all()


def test_capex_ties():
    out = m.pre_tax(m.base_params(), BIG_TC / 10, 9.2 * FLAT, 70 * FLAT)
    total = (out["capex_infra"] + out["capex_wells"]).sum()
    assert total == approx(50697)
    assert total == approx(50749, rel=0.002)


def test_revenue_by_hand():
    out = m.pre_tax(m.base_params(), BIG_TC, 9.2 * FLAT, 70 * FLAT)
    assert out["revenue_lng"][0, -1] == approx(12e6 * 52 * 8 / 1e6)  # 4,992


def test_costs_and_liquids_by_hand():
    out = m.pre_tax(m.base_params(), BIG_TC, 9.2 * FLAT, 70 * FLAT)
    gas = out["gas"][0, -1]
    liquids = gas * (40 * 65 + 20 * 0.4 * 70) / 1e6
    assert out["revenue_liq"][0, -1] == approx(liquids)
    assert out["opex"][0, -1] == approx((gas * 1037 * 0.9 + 624e6 * 1.1) / 1e6)
    assert out["royalty"][0, -1] == approx(0.12 * (gas * 1037 * 3 / 1e6 + liquids))


def test_lng_profile_and_delay():
    p = m.base_params()
    out = m.pre_tax(p, BIG_TC, 9.2 * FLAT, 70 * FLAT)
    assert out["lng_mt"][0, 2:6] == approx([0, 3, 9, 12])  # 2029-2032
    p["delay"] = np.array([0, 2])
    out = m.pre_tax(p, BIG_TC, 9.2 * np.ones((2, T)), 70 * np.ones((2, T)))
    assert out["lng_mt"][1, 2:8] == approx([0, 0, 0, 3, 9, 12])


def test_well_capex_one_year_before_production():
    out = m.pre_tax(m.base_params(), BIG_TC, 9.2 * FLAT, 70 * FLAT)
    assert out["capex_wells"][0, 2] == approx(20 * out["wells"][0, 3])


def test_chartered_flng():
    p = m.base_params()
    own = m.pre_tax(p, BIG_TC, 9.2 * FLAT, 70 * FLAT)
    hire = m.pre_tax({**p, "flng_chartered": True}, BIG_TC, 9.2 * FLAT, 70 * FLAT)
    assert (own["capex_infra"] - hire["capex_infra"]).sum() == approx(7000)
    assert hire["opex"][0, -1] - own["opex"][0, -1] == approx(624 * 2.2)


# --- Task 4: tax and valuation ----------------------------------------------

def test_tax_rigi_by_hand():
    assert m.income_tax(np.array([[-100.0, 60, 80]]), 0.25)[0] == approx([0, 0, 10])


def test_loss_expiry():
    profit = np.array([[-100.0, 0, 0, 0, 0, 0, 50]])
    assert m.income_tax(profit, 0.35, loss_years=5)[0, -1] == approx(17.5)
    assert m.income_tax(profit, 0.35)[0, -1] == approx(0)


def test_losses_used_oldest_first():
    profit = np.array([[-100.0, -100, 0, 0, 0, 100, 100]])
    # year 5 uses the year-0 loss and year 6 the year-1 loss
    assert m.income_tax(profit, 0.35, loss_years=5)[0] == approx(0)


def test_depreciation_total():
    capex = np.zeros((1, T))
    capex[0, 3] = 1000.0  # 2030
    dep = m.depreciation(capex, m.RIGI, 2030)
    assert dep[0, :15].sum() == approx(1000)  # 2027-2041
    assert dep[0, 3] == approx(300 / 2 + 700 / 12)
    early = np.zeros((1, T))
    early[0, 0] = 1000.0
    assert m.depreciation(early, m.RIGI, 2030)[0, :3].sum() == 0  # not yet in service
    assert (m.depreciation(np.ones((1, T)), m.GENERAL, 2030).sum() <= T)


def test_npv_by_hand():
    flow = np.zeros((1, T))
    flow[0, 1] = 110.0
    assert m.npv(flow)[0] == approx(110 / 1.1**1.5)


def test_irr():
    flow = np.zeros(T)
    flow[:2] = -100, 110
    assert m.irr(flow) == approx(0.10)
    assert np.isnan(m.irr(-np.ones(T)))


def test_payback():
    flow = np.zeros(T)
    flow[:3] = -100, 60, 60
    assert m.payback(flow) == 2029
    assert np.isnan(m.payback(-np.ones(T)))


def test_cash_flow_identity():
    out = m.cash_flow(m.base_params(), BIG_TC, 12 * FLAT, 70 * FLAT, m.GENERAL)
    expected = (out["revenue_lng"] + out["revenue_liq"] - out["opex"] - out["royalty"]
                - out["duty"] - out["tax"] - out["capex_infra"] - out["capex_wells"])
    assert out["fcf"] == approx(expected)
    assert out["duty"] == approx(0.08 * (out["revenue_lng"] + out["revenue_liq"]))


def test_breakeven():
    p = m.base_params()
    fob = m.breakeven_fob(p, BIG_TC, 70 * FLAT)
    out = m.cash_flow(p, BIG_TC, (fob + p["shipping"]) * FLAT, 70 * FLAT)
    assert abs(m.npv(out["fcf"])[0]) < 1


# --- Task 5: prices and Monte Carlo -----------------------------------------

CAL = dict(kappa=np.array([0.5, 0.4]), sigma=np.array([0.4, 0.3]), rho=0.4)


def test_calibrate_recovers_known_process():
    rng = np.random.default_rng(1)
    k, s, months = 0.8, 0.5, 60_000
    phi = np.exp(-k / 12)
    shock = rng.multivariate_normal([0, 0], [[1, 0.4], [0.4, 1]], months)
    x = np.zeros((months, 2))
    step = s * np.sqrt((1 - phi**2) / (2 * k))
    for i in range(1, months):
        x[i] = phi * x[i - 1] + step * shock[i]
    prices = pd.DataFrame(np.exp(x), columns=["lng", "brent"],
                          index=pd.period_range("2010-01", periods=months, freq="M"))
    cal = m.calibrate(prices)
    assert cal["kappa"] == approx(k, rel=0.1)
    assert cal["sigma"] == approx(s, rel=0.02)
    assert cal["rho"] == approx(0.4, abs=0.02)


def test_calibrate_rejects_explosive_prices():
    grow = np.exp(1.02 ** np.arange(200))
    prices = pd.DataFrame({"lng": grow, "brent": grow}, index=pd.date_range("2010-01", periods=200, freq="MS"))
    with pytest.raises(ValueError, match="mean-revert"):
        m.calibrate(prices)


def test_zero_vol():
    cal = {**CAL, "sigma": np.zeros(2)}
    rng = np.random.default_rng(0)
    lng, brent = m.simulate_prices((8, 70), (8, 70), cal, 3, rng)
    assert lng == approx(8 * np.ones((3, T)))
    p = m.base_params()
    mc = m.npv(m.cash_flow(p, BIG_TC, lng, brent)["fcf"])
    assert mc == approx(m.npv(m.cash_flow(p, BIG_TC, 8 * FLAT, 70 * FLAT)["fcf"])[0])
    lng, _ = m.simulate_prices((16, 70), (8, 70), cal, 1, rng)
    assert (np.diff(lng[0]) < 0).all() and lng[0, -1] == approx(8, rel=0.01)


def test_long_run_mean():
    lng, brent = m.simulate_prices((8, 70), (8, 70), CAL, 200_000, np.random.default_rng(0))
    assert lng[:, -1].mean() == approx(8, rel=0.02)
    assert brent[:, -1].mean() == approx(70, rel=0.02)


def test_price_correlation():
    lng, brent = m.simulate_prices((8, 70), (8, 70), CAL, 200_000, np.random.default_rng(0))
    assert np.corrcoef(np.log(lng[:, 0]), np.log(brent[:, 0]))[0, 1] == approx(0.4, abs=0.02)


def test_sample_params():
    p = m.sample_params(100_000, 0.5, np.random.default_rng(0))
    assert p["well_quality"].mean() == approx(1, abs=0.01)
    assert np.bincount(p["delay"]) / 1e5 == approx([0.5, 0.35, 0.15], abs=0.01)
    for row in m.ASSUMPTIONS.itertuples():
        assert row.low <= p[row.name].min() and p[row.name].max() <= row.high


def test_risk_summary():
    out = m.risk_summary(np.arange(1, 101))
    assert out["p90"] < out["p50"] < out["p10"]
    assert out["cvar5"] == approx(3.0)
    assert out["prob_loss"] == 0


def test_seed():
    def run():
        rng = np.random.default_rng(42)
        lng, brent = m.simulate_prices((8, 70), (8, 70), CAL, 50, rng)
        return m.npv(m.cash_flow(m.sample_params(50, 0.4, rng), BIG_TC, lng, brent)["fcf"])
    assert (run() == run()).all()


def test_tornado():
    out = m.tornado(BIG_TC, 0.4, 8 * FLAT, 70 * FLAT)
    swing = (out.npv_high - out.npv_low).abs()
    assert swing.is_monotonic_decreasing
    assert {"lng_price", "well_quality", "infra_capex"} <= set(out.name)
    row = out.set_index("name").loc["infra_capex"]
    assert row.npv_low > row.npv_high  # low cost, higher NPV


# --- Task 6: RIGI revoked ---------------------------------------------------

def test_switch_year_limits():
    p = m.base_params()
    args = (p, BIG_TC, 10 * FLAT, 70 * FLAT)
    rigi = m.cash_flow(*args)["fcf"]
    general = m.cash_flow(*args, m.GENERAL)["fcf"]
    assert m.cash_flow(*args, switch_year=2051)["fcf"] == approx(rigi)
    assert m.cash_flow(*args, switch_year=2027)["fcf"] == approx(general)
    middle = m.cash_flow(*args, switch_year=2035)["fcf"]
    assert middle[0, :8] == approx(rigi[0, :8])  # nothing changes before 2035
    assert m.npv(general)[0] < m.npv(middle)[0] < m.npv(rigi)[0]


def test_switch_never_depreciates_twice():
    out = m.cash_flow(m.base_params(), BIG_TC, 10 * FLAT, 70 * FLAT, switch_year=2035)
    capex = (out["capex_infra"] + out["capex_wells"]).cumsum(axis=1)
    assert (out["dep"].cumsum(axis=1) <= capex + 1e-6).all()


# --- Final review fixes -------------------------------------------------------

def test_uptime_and_quality_scale_wells_needed():
    p = {**m.base_params(), "uptime": 1.0}
    run = lambda **c: m.pre_tax({**p, **c}, BIG_TC * 3, 9.2 * FLAT, 70 * FLAT)["wells"]
    assert run(uptime=0.8) == approx(run() / 0.8)
    assert run(well_quality=2.0) == approx(run() / 2)
    assert m.base_params()["uptime"] == 0.90


def test_capex_slips_with_delay_only_when_asked():
    run = lambda **c: m.pre_tax({**m.base_params(), **c}, BIG_TC, 9.2 * FLAT, 70 * FLAT)["capex_infra"][0]
    assert run(delay=2) == approx(run())
    slipped = run(delay=2, capex_slips=True)
    assert slipped[:2] == approx(0)
    assert slipped[2:6] == approx(22377 * np.array([0.15, 0.25, 0.35, 0.25]))


@pytest.mark.parametrize("regime,rate,duty,lives", [
    (m.RIGI, 0.25, 0.0, (2, 12)), (m.GENERAL, 0.35, 0.08, (10, 20))])
def test_tax_through_cash_flow_by_hand(regime, rate, duty, lives):
    out = m.cash_flow(m.base_params(), BIG_TC, 30 * FLAT, 70 * FLAT, regime)  # 2030 losses used up by 2033
    capex = (out["capex_infra"] + out["capex_wells"])[0]
    for y in (6, 12, 18):  # 2033, 2039, 2045
        dep = sum(capex[v] * share / life for v in range(y + 1)
                  for share, life in ((0.3, lives[0]), (0.7, lives[1])) if y - max(v, 3) < life)
        revenue = out["revenue_lng"][0, y] + out["revenue_liq"][0, y]
        profit = revenue * (1 - duty) - out["opex"][0, y] - out["royalty"][0, y] - dep
        assert out["tax"][0, y] == approx(rate * profit)


def test_delay_postpones_depreciation():
    out = m.cash_flow({**m.base_params(), "delay": 2}, BIG_TC, 12 * FLAT, 70 * FLAT)
    assert (out["dep"][0, :5] == 0).all() and out["dep"][0, 5] > 0


def test_percentiles_exact():
    out = m.risk_summary(np.arange(101))
    assert (out["p90"], out["p50"], out["p10"]) == approx((10, 50, 90))


def test_load_prices_blend(tmp_path):
    rows = [[None] * 4] * 4 + [
        [None, "Crude oil, Brent", "Natural gas, Europe", "Liquefied natural gas, Japan"],
        [None, "($/bbl)", "($/mmbtu)", "($/mmbtu)"],
        ["2026M10", 125, 28.5, 16.2], ["2026M11", 95.3, 28.37, 16.66]]
    path = tmp_path / "prices.xlsx"
    pd.DataFrame(rows).to_excel(path, sheet_name="Monthly Prices", header=False, index=False)
    out = m.load_prices(path)
    assert out.lng.iloc[-1] == approx((28.37 + 16.66) / 2)
    assert out.brent.iloc[-1] == 95.3
    assert out.index[-1] == pd.Timestamp("2026-11-01")


def test_condensate_units():
    out = m.clean_gas_wells(prod_frame([3000.0] * 3), frac_frame(2500.0))
    assert out.cond.to_numpy() == approx(6.2898)


# --- Price normalisation ------------------------------------------------------

def test_price_path_returns_to_normal():
    path = m.price_path(16.0, 4.0, 2030)  # 2026 start, four equal steps in log terms
    assert path.shape == (1, T)
    assert path[0, :4] == approx([16 / 2**0.5, 8, 4 * 2**0.5, 4])
    assert path[0, 4:] == approx(4)
    assert m.price_path(16.0, 4.0, 2027)[0] == approx(4)
