"""Argentina LNG valuation: well data, decline curves, cash flow, tax and Monte Carlo.

Money is in million real 2026 US dollars unless a name says otherwise.
"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq, least_squares

MMSCF_PER_KM3 = 0.0353147  # thousand m3 of gas -> million standard cubic feet
BBL_PER_M3 = 6.2898
REF_LATERAL_M = 2500.0


# --- Data -------------------------------------------------------------------

def load_raw_production(path):
    """Monthly production per unconventional well (Capitulo IV)."""
    prod = pd.read_csv(path, low_memory=False, encoding="utf-8-sig")
    prod["date"] = pd.to_datetime({"year": prod.anio, "month": prod.mes, "day": 1})
    return prod


def clean_gas_wells(prod, frac):
    """Vaca Muerta horizontal gas wells, with rates scaled linearly to REF_LATERAL_M."""
    lateral = frac.groupby("idpozo").longitud_rama_horizontal_m.max().rename("lateral")
    df = prod[(prod.formacion.str.lower() == "vaca muerta") & (prod.sub_tipo_recurso == "SHALE")]
    df = df.sort_values(["idpozo", "date"])
    df = df[df.groupby("idpozo").tipopozo.transform("last") == "Gasífero"]
    df = df.join(lateral, on="idpozo")
    df = df[df.lateral >= 1000]

    df = df[(df.prod_gas > 0) & (df.prod_pet >= 0)]
    first = df.groupby("idpozo").date.transform("min")
    df = df[first >= "2016-01-01"]
    df = df[df.tef >= 10]

    scale = REF_LATERAL_M / df.lateral
    df = df.assign(rate=df.prod_gas * MMSCF_PER_KM3 / df.tef * scale,
                   cond=df.prod_pet * BBL_PER_M3)
    local_median = df.groupby("idpozo").rate.transform(
        lambda s: s.rolling(5, center=True, min_periods=1).median())
    df = df[df.rate >= 0.5 * local_median]  # months held back by low demand

    first = df.groupby("idpozo").date.transform("min")
    months = (df.date.dt.year - first.dt.year) * 12 + df.date.dt.month - first.dt.month
    df = df.assign(t=(months + 0.5) / 12, area=df.areapermisoconcesion.str.strip())
    return df[["idpozo", "area", "t", "rate", "cond", "lateral"]].reset_index(drop=True)


def load_prices(path):
    """Monthly LNG (50/50 Europe and Japan, US$/MMBtu) and Brent (US$/bbl)."""
    raw = pd.read_excel(path, sheet_name="Monthly Prices", header=4, skiprows=[5], index_col=0)
    raw.index = pd.to_datetime(raw.index, format="%YM%m")
    cols = ["Natural gas, Europe", "Liquefied natural gas, Japan", "Crude oil, Brent"]
    raw = raw[cols].apply(pd.to_numeric, errors="coerce")
    return pd.DataFrame({"lng": (raw[cols[0]] + raw[cols[1]]) / 2, "brent": raw[cols[2]]}).dropna()


# --- Decline curves ---------------------------------------------------------

def _hyperbolic_cum(t, qi, di, b):
    b = np.where(np.abs(b - 1) < 1e-8, 1 + 1e-8, b)  # the b = 1 limit, without dividing by zero
    return qi * np.expm1(np.log1p(b * di * t) * (b - 1) / b) / (di * (b - 1))


def _switch(qi, di, b, dterm):
    """Time and rate at which hyperbolic decline has slowed to dterm."""
    ts = np.maximum(di / dterm - 1, 0) / (b * di)
    return ts, qi * (1 + b * di * ts) ** (-1 / b)


def arps_rate(t, qi, di, b, dterm=0.08):
    """Modified hyperbolic rate (MMscf/d); t in years, declines nominal per year."""
    t, qi, di, b = map(np.asarray, (t, qi, di, b))
    ts, qs = _switch(qi, di, b, dterm)
    hyperbolic = qi * (1 + b * di * np.minimum(t, ts)) ** (-1 / b)
    return np.where(t <= ts, hyperbolic, qs * np.exp(-dterm * np.maximum(t - ts, 0)))


def arps_cum(t, qi, di, b, dterm=0.08):
    """Cumulative volume (MMscf) to time t in years."""
    t, qi, di, b = map(np.asarray, (t, qi, di, b))
    ts, qs = _switch(qi, di, b, dterm)
    tail = -qs * np.expm1(-dterm * np.maximum(t - ts, 0)) / dterm
    return 365.25 * (_hyperbolic_cum(np.minimum(t, ts), qi, di, b) + tail)


def fit_arps(t, rate):
    """Robust fit on log rate; returns (qi, di, b)."""
    t, rate = np.asarray(t, float), np.asarray(rate, float)
    fit = least_squares(
        lambda x: np.log(arps_rate(t, np.exp(x[0]), np.exp(x[1]), x[2])) - np.log(rate),
        x0=[np.log(np.clip(rate[0], 0.02, 90)), np.log(1.0), 1.0],
        bounds=([np.log(0.01), np.log(0.05), 0.05], [np.log(100), np.log(20), 1.8]),
        loss="soft_l1", f_scale=0.1)
    return float(np.exp(fit.x[0])), float(np.exp(fit.x[1])), float(fit.x[2])


def _from_peak(well):
    """History from the peak month (searched in the first year), and the peak time."""
    start = well[well.t < 1].rate.idxmax() if (well.t < 1).any() else well.index[0]
    t0 = well.t[start]
    return well[well.t >= t0], t0


def fit_wells(wells, min_months=24):
    rows = []
    for (idpozo, area), well in wells.groupby(["idpozo", "area"]):
        if len(well) < min_months:
            continue
        hist, t0 = _from_peak(well)
        rows.append((idpozo, area, *fit_arps(hist.t - t0, hist.rate), t0, len(well)))
    return pd.DataFrame(rows, columns=["idpozo", "area", "qi", "di", "b", "t0", "n"])


def annual_volumes(fits, years=24):
    """Volume (MMscf) in each year since peak, shape (n_wells, years)."""
    edges = np.arange(years + 1)
    cum = arps_cum(edges, *(fits[c].to_numpy()[:, None] for c in ("qi", "di", "b")))
    return np.diff(cum, axis=1)


COMPARABLE_BLOCKS = ["FORTIN DE PIEDRA", "LA CALERA"]


def type_curve(fits, blocks=COMPARABLE_BLOCKS):
    """Mean well: volume (MMscf) per year on production. The mean drives project volume."""
    missing = set(blocks) - set(fits.area)
    if missing:
        raise ValueError(f"no fitted wells in {sorted(missing)}")
    return annual_volumes(fits[fits.area.isin(blocks)]).mean(axis=0)


def quality_sigma(fits, min_wells=10):
    """Spread of average well quality between blocks (std of log mean 24-year volume)."""
    blocks = pd.Series(annual_volumes(fits).sum(axis=1), index=fits.index).groupby(fits.area).agg(["size", "mean"])
    return float(np.log(blocks[blocks["size"] >= min_wells]["mean"]).std())


def backtest(wells, train=24, test=24):
    """Fit on the first `train` months, then predicted / actual volume over the next `test`."""
    ratios = {}
    end_train, end_test = train / 12, (train + test) / 12
    for idpozo, well in wells.groupby("idpozo"):
        fit_part = well[well.t < end_train]
        held_out = well[(well.t >= end_train) & (well.t < end_test)]
        if well.t.max() < end_test - 0.1 or len(fit_part) < 0.75 * train or held_out.empty:
            continue
        hist, t0 = _from_peak(fit_part)
        predicted = arps_rate(held_out.t - t0, *fit_arps(hist.t - t0, hist.rate)).sum()
        ratios[idpozo] = predicted / held_out.rate.sum()
    return pd.Series(ratios, dtype=float)


# --- Project inputs ---------------------------------------------------------

YEARS = np.arange(2027, 2051)
T = len(YEARS)
WELL_CAP = 1416
MMBTU_PER_T = 52.0
MMBTU_PER_MMSCF = 1037.0
LNG_PROFILE_MT = np.r_[0, 0, 0, 3, 9, np.full(T - 5, 12.0)]  # mid-2030 and mid-2031 starts
INFRA_SPREAD = np.r_[0.15, 0.25, 0.35, 0.25, np.zeros(T - 4)]  # 2027-2030, assumption
FLNG_CAPEX, FLNG_HIRE = 7000.0, 2.2  # US$M; US$/MMBtu (Southern Energy benchmark)

ASSUMPTIONS = pd.DataFrame([
    ("well_cost", 16, 20, 26, "US$M per well, all-in", "benchmark", "YPF northern hub and Argentina LNG phase 2 programme totals"),
    ("infra_capex", 20139, 22377, 31328, "US$M", "reported", "Phase 1 total less 200 wells; range -10%/+40% is an assumption"),
    ("uptime", 0.82, 0.90, 1.00, "share of calendar days", "benchmark", "Actual calendar volume / fitted producing-day volume, 165 comparable wells"),
    ("loss", 0.08, 0.10, 0.13, "share of feed gas", "assumption", "Fuel, shrinkage and losses"),
    ("opex_up", 0.6, 0.9, 1.3, "US$/MMBtu feed gas", "assumption", "Lifting and processing"),
    ("opex_mid", 0.2, 0.3, 0.5, "US$/MMBtu LNG", "assumption", "Pipelines"),
    ("opex_flng", 0.6, 0.8, 1.2, "US$/MMBtu LNG", "assumption", "Liquefaction"),
    ("shipping", 0.8, 1.2, 1.8, "US$/MMBtu LNG", "assumption", "Argentina to Europe or Asia"),
    ("cgr", 20, 40, 90, "bbl condensate/MMscf", "benchmark", "Seven Vaca Muerta gas wells in the project blocks, lowered for decline"),
    ("ngl", 0, 20, 50, "bbl/MMscf", "assumption", "Propane, butane, ethane"),
    ("cond_disc", 2, 5, 10, "US$/bbl below Brent", "assumption", "Condensate discount"),
    ("ngl_frac", 0.30, 0.40, 0.50, "share of Brent", "assumption", "NGL price"),
    ("royalty", 0.12, 0.12, 0.18, "share of wellhead value", "benchmark", "Neuquen general rate; 2026 tenders 15-18%"),
    ("wellhead_gas", 2.0, 3.0, 4.0, "US$/MMBtu", "assumption", "Gas value for royalty"),
], columns=["name", "low", "base", "high", "unit", "label", "source"])


def base_params():
    p = dict(zip(ASSUMPTIONS.name, ASSUMPTIONS.base.astype(float)))
    return {**p, "well_quality": 1.0, "delay": 0, "flng_chartered": False, "capex_slips": False}


# --- Volumes and pre-tax cash flow -------------------------------------------

def drilling(tc, feed, cap=WELL_CAP):
    """Wells (by first production year) and gas needed to meet feed, within the well cap.

    tc is (T,) or (n, T) MMscf per well-year; feed is (n, T). Well numbers are continuous.
    Gas a year's wells could produce above feed is not carried forward.
    """
    n, years = feed.shape
    tc = np.broadcast_to(tc, (n, years))
    wells, gas = np.zeros((n, years)), np.zeros((n, years))
    for y in range(years):
        existing = (wells[:, :y] * tc[:, y:0:-1]).sum(axis=1)
        need = np.maximum(feed[:, y] - existing, 0) / tc[:, 0]
        wells[:, y] = np.minimum(need, cap - wells.sum(axis=1))
        gas[:, y] = np.minimum(existing + wells[:, y] * tc[:, 0], feed[:, y])
    return wells, gas


def pre_tax(p, tc, lng, brent):
    """Volumes, revenue and costs as (n, T) arrays. lng is the delivered price, US$/MMBtu."""
    n = lng.shape[0]
    q = {k: np.broadcast_to(np.asarray(v)[..., None], (n, 1)) for k, v in p.items()}
    shifted = np.arange(T) - q["delay"]
    target = np.where(shifted >= 0, LNG_PROFILE_MT[np.maximum(shifted, 0)], 0)
    feed = target * 1e6 * MMBTU_PER_T / MMBTU_PER_MMSCF / (1 - q["loss"])
    wells, gas = drilling(tc * q["well_quality"] * q["uptime"], feed)

    lng_mt = target * np.divide(gas, feed, out=np.zeros_like(gas), where=feed > 0)
    lng_mmbtu = lng_mt * MMBTU_PER_T  # million MMBtu
    liquids = gas * (q["cgr"] * (brent - q["cond_disc"]) + q["ngl"] * q["ngl_frac"] * brent) / 1e6
    gas_mmbtu = gas * MMBTU_PER_MMSCF / 1e6
    hire = np.where(q["flng_chartered"], FLNG_HIRE, 0)
    owned_infra = q["infra_capex"] - np.where(q["flng_chartered"], FLNG_CAPEX, 0)
    spend_year = np.arange(T) - np.where(q["capex_slips"], q["delay"], 0)
    spread = np.where(spend_year >= 0, INFRA_SPREAD[np.maximum(spend_year, 0)], 0)
    return {
        "lng_mt": lng_mt, "gas": gas, "wells": wells,
        "revenue_lng": lng_mmbtu * (lng - q["shipping"]),
        "revenue_liq": liquids,
        "opex": gas_mmbtu * q["opex_up"] + lng_mmbtu * (q["opex_mid"] + q["opex_flng"] + hire),
        "royalty": q["royalty"] * (gas_mmbtu * q["wellhead_gas"] + liquids),
        "capex_infra": owned_infra * spread,
        "capex_wells": np.c_[wells[:, 1:], np.zeros(n)] * q["well_cost"],  # year before production
    }


# --- Tax and valuation ------------------------------------------------------

# RIGI: Law 27.742 arts. 183 and 191; infrastructure = 60% of an assumed 20-year life.
RIGI = dict(rate=0.25, movable_years=2, infra_years=12, loss_years=None, export_duty=0.0)
# General: 35%, 5-year losses and 10-year machinery per PwC and Deloitte.
# The 20-year infrastructure life and the 8% export duty are assumptions.
GENERAL = dict(rate=0.35, movable_years=10, infra_years=20, loss_years=5, export_duty=0.08)
MOVABLE_SHARE = 0.30  # assumption


def income_tax(profit, rate, loss_years=None):
    """Tax on (n, T) profit. Losses carry forward, oldest first; loss_years=None never expires.

    rate and loss_years may also be one value per year.
    """
    losses, tax = np.maximum(-profit, 0), np.zeros_like(profit)
    years = profit.shape[1]
    rate = np.broadcast_to(rate, years)
    loss_years = np.broadcast_to(years if loss_years is None else loss_years, years)
    for y in range(years):
        taxable = np.maximum(profit[:, y], 0)
        for v in range(max(0, y - loss_years[y]), y):
            used = np.minimum(losses[:, v], taxable)
            losses[:, v] -= used
            taxable = taxable - used
        tax[:, y] = rate[y] * taxable
    return tax


def depreciation(capex, regime, first_year):
    """Straight-line from the year each asset is in service, not before first_year."""
    n, years = capex.shape
    start_min = np.broadcast_to(np.asarray(first_year) - YEARS[0], (n,))
    dep = np.zeros((n, years))
    for v in range(years):
        age = np.arange(years) - np.maximum(v, start_min)[:, None]
        for share, life in ((MOVABLE_SHARE, regime["movable_years"]),
                            (1 - MOVABLE_SHARE, regime["infra_years"])):
            dep += capex[:, [v]] * share / life * ((age >= 0) & (age < life))
    return dep


def cash_flow(p, tc, lng, brent, regime=RIGI, switch_year=None):
    """Unlevered project cash flow after tax; the pre_tax keys plus duty, dep, tax and fcf.

    From switch_year on, the general regime applies whatever `regime` is.
    """
    out = pre_tax(p, tc, lng, brent)
    revenue = out["revenue_lng"] + out["revenue_liq"]
    capex = out["capex_infra"] + out["capex_wells"]
    first_year = 2030 + np.asarray(p["delay"])
    after = YEARS >= (YEARS[-1] + 1 if switch_year is None else switch_year)

    def by_year(key):
        values = [T if r[key] is None else r[key] for r in (GENERAL, regime)]
        return np.where(after, *values)

    out["duty"] = by_year("export_duty") * revenue
    operating = revenue - out["opex"] - out["royalty"] - out["duty"]
    dep = depreciation(capex, regime, first_year)
    if after.any():
        # shortcut: after the switch, the general schedule capped at undepreciated capex in total,
        # track each asset's tax book value if this scenario becomes a headline result
        general = depreciation(capex, GENERAL, first_year)
        for y in np.flatnonzero(after):
            left = capex[:, :y + 1].sum(axis=1) - dep[:, :y].sum(axis=1)
            dep[:, y] = np.minimum(general[:, y], left)
    out["dep"] = dep
    out["tax"] = income_tax(operating - dep, by_year("rate"), by_year("loss_years"))
    out["fcf"] = operating - out["tax"] - capex
    return out


def npv(fcf, r=0.10):
    """Value at 1 January 2027 with mid-year discounting."""
    return fcf @ (1 + r) ** -(np.arange(fcf.shape[-1]) + 0.5)


def irr(fcf):
    low, high = -0.5, 1.0
    if npv(fcf, low) * npv(fcf, high) >= 0:
        return float("nan")
    return brentq(lambda r: npv(fcf, r), low, high)


def payback(fcf):
    """First calendar year with non-negative cumulative cash flow."""
    paid = np.cumsum(fcf) >= 0
    return float(YEARS[paid.argmax()]) if paid.any() else float("nan")


def breakeven_fob(p, tc, brent, regime=RIGI, r=0.10):
    """Flat FOB price (US$/MMBtu) at which NPV is zero; nan if none between 0 and 60."""
    def value(fob):
        lng = np.full_like(brent, fob + p["shipping"], dtype=float)
        return npv(cash_flow(p, tc, lng, brent, regime)["fcf"], r)[0]
    return brentq(value, 0, 60) if value(0) * value(60) < 0 else float("nan")


# --- Prices and Monte Carlo -------------------------------------------------

LNG_LEVELS = (7, 8, 10, 12)  # long-run delivered price scenarios, US$/MMBtu
BRENT_LEVEL = 70.0
Z90 = 1.2816


def calibrate(prices, start="2010"):
    """Annualised log-OU parameters from monthly prices: kappa (2,), sigma (2,), rho."""
    x = np.log(prices.loc[start:, ["lng", "brent"]].to_numpy())
    kappa, sigma, resid = np.zeros(2), np.zeros(2), []
    for i in range(2):
        phi, const = np.polyfit(x[:-1, i], x[1:, i], 1)
        if not 0 < phi < 1:
            raise ValueError("prices do not mean-revert in this sample")
        e = x[1:, i] - const - phi * x[:-1, i]
        kappa[i] = -12 * np.log(phi)
        sigma[i] = e.std(ddof=2) * np.sqrt(2 * kappa[i] / (1 - phi**2))
        resid.append(e)
    return dict(kappa=kappa, sigma=sigma, rho=float(np.corrcoef(resid)[0, 1]))


def simulate_prices(start, level, cal, n, rng):
    """Annual (lng, brent) paths, each (n, T), reverting to a long-run mean price `level`."""
    k, s = cal["kappa"], cal["sigma"]
    mean_log = np.log(level) - s**2 / (4 * k)  # so that the long-run mean price equals level
    step = s * np.sqrt((1 - np.exp(-2 * k)) / (2 * k))
    z = rng.standard_normal((T, n, 2))
    z[..., 1] = cal["rho"] * z[..., 0] + np.sqrt(1 - cal["rho"] ** 2) * z[..., 1]
    x, paths = np.log(start) * np.ones((n, 2)), np.empty((T, n, 2))
    for y in range(T):
        x = mean_log + (x - mean_log) * np.exp(-k) + step * z[y]
        paths[y] = x
    return np.exp(paths[..., 0]).T, np.exp(paths[..., 1]).T


def price_path(start, level, year):
    """Price falling (or rising) at a constant rate from `start` in 2026 to `level` in `year`, flat after."""
    progress = np.clip((YEARS - 2026) / (year - 2026), 0, 1)
    return (start * (level / start) ** progress)[None, :]


def sample_params(n, sigma_quality, rng):
    p = {r.name: rng.triangular(r.low, r.base, r.high, n) for r in ASSUMPTIONS.itertuples()}
    p["well_quality"] = rng.lognormal(-sigma_quality**2 / 2, sigma_quality, n)
    p["delay"] = rng.choice(3, n, p=[0.50, 0.35, 0.15])
    p["flng_chartered"] = p["capex_slips"] = False
    return p


def risk_summary(value):
    """P90 is the low case (90% chance of exceeding it), as in petroleum practice."""
    value = np.sort(np.asarray(value, float))
    p90, p50, p10 = np.percentile(value, [10, 50, 90])
    tail = max(1, int(round(0.05 * len(value))))
    return dict(mean=value.mean(), p90=p90, p50=p50, p10=p10,
                prob_loss=(value < 0).mean(), cvar5=value[:tail].mean())


def tornado(tc, sigma_quality, lng, brent):
    """NPV with one input at a time at its low and high value, largest swing first."""
    def value(lng=lng, brent=brent, **change):
        return npv(cash_flow({**base_params(), **change}, tc, lng, brent)["fcf"])[0]
    rows = [(r.name, value(**{r.name: r.low}), value(**{r.name: r.high})) for r in ASSUMPTIONS.itertuples()]
    low_q, high_q = np.exp(-sigma_quality**2 / 2 + np.array([-Z90, Z90]) * sigma_quality)
    rows += [
        ("well_quality", value(well_quality=low_q), value(well_quality=high_q)),
        ("delay", value(delay=0), value(delay=2)),
        ("lng_price", value(lng=np.full_like(lng, 7.0)), value(lng=np.full_like(lng, 12.0))),
        ("brent_price", value(brent=np.full_like(brent, 60.0)), value(brent=np.full_like(brent, 80.0))),
    ]
    out = pd.DataFrame(rows, columns=["name", "npv_low", "npv_high"])
    order = (out.npv_high - out.npv_low).abs().sort_values(ascending=False).index
    return out.loc[order].reset_index(drop=True)
