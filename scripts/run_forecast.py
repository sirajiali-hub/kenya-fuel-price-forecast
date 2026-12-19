"""Monthly forecast for the Kenya Fuel Price Forecast. Run after scripts/update_data.py.

What it does, using the same method as notebooks 06, 07 and 08:
1. Records EPRA's real prices in fuel_forecast_log.csv for any forecast whose cycle has now been announced.
2. Forecasts the next EPRA cycle for diesel, petrol and kerosene in Nairobi:
   two month delay model, hold rule learned from the last three years,
   crude oil for diesel, world gasoline for petrol, world jet fuel for kerosene.
3. Gives a likely range from past misses, a forecast for all 47 counties, and a three month outlook.
4. Saves the chart and updates the forecast section of README.md.

Run from the project folder: python scripts/run_forecast.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOG = ROOT / "fuel_forecast_log.csv"
INPUT = {"diesel": "crude_kes_litre", "petrol": "petrol_ref_kes_litre", "kerosene": "kerosene_ref_kes_litre"}
INPUT_NAME = {"diesel": "crude", "petrol": "refined", "kerosene": "refined"}
EPRA_COL = {"diesel": "diesel", "petrol": "petrol", "kerosene": "kerosene"}
COLS = ["input_1m_ago", "input_2m_ago"]
FUELS = ["diesel", "petrol", "kerosene"]


def fred_monthly(name):
    d = pd.read_csv(DATA / "fred" / f"{name}.csv", parse_dates=["date"])
    return d.set_index("date")["value"].resample("MS").mean()


# Data
fuel = pd.read_csv(DATA / "fuel_data.csv", index_col=0, parse_dates=True)
for f, name in [("diesel", "DDFUELUSGULF"), ("petrol", "DGASUSGULF"), ("kerosene", "DJFUELUSGULF")]:
    fuel[f + "_ref_kes_litre"] = fred_monthly(name).reindex(fuel.index) * fuel["kes_per_usd"] / 3.785
fuel["crude_kes_litre"] = fuel["brent_usd"] * fuel["kes_per_usd"] / 159
towns = pd.read_csv(DATA / "epra_pump_prices_all_towns.csv", parse_dates=["from_date"])
towns = towns.sort_values("from_date").drop_duplicates(["cycle_month", "town"], keep="last")
nbi = towns[towns["town"] == "Nairobi"].copy()
nbi.index = pd.to_datetime(nbi["cycle_month"])
last_cycle = nbi.index.max()
target = last_cycle + pd.DateOffset(months=1)
print(f"Latest EPRA cycle: {last_cycle:%B %Y}. Forecasting: {target:%B %Y} (announced on 14 {target:%B %Y})")

# 1. Record real prices for earlier forecasts
if LOG.exists():
    log = pd.read_csv(LOG, dtype={"cycle": str})
    log = log.rename(columns={"december_price": "last_price", "january_forecast": "forecast"})
    if "epra_actual" not in log:
        log["epra_actual"] = np.nan
    for i, r in log.iterrows():
        c = pd.Timestamp(r["cycle"] + "-01")
        if pd.isna(r["epra_actual"]) and c in nbi.index:
            log.loc[i, "epra_actual"] = nbi.loc[c, EPRA_COL[r["fuel"]]]
            print(f"Recorded EPRA's real {r['fuel']} price for {c:%b %Y}: {log.loc[i, 'epra_actual']:.2f} (forecast {r['forecast']:.2f})")
else:
    log = pd.DataFrame()


def build(f):
    inp = fuel[INPUT[f]].pct_change(fill_method=None) * 100
    X = pd.DataFrame(index=fuel.index)
    X["chg"] = fuel[f].pct_change(fill_method=None) * 100
    X["input_1m_ago"] = inp.shift(1)
    X["input_2m_ago"] = inp.shift(2)
    return X, inp


def best_threshold(model, recent):
    pred = model.predict(recent[COLS])
    best_t, best_miss = 0.0, None
    for t in np.arange(0, 6.01, 0.25):
        miss = np.abs(recent["chg"] - np.where(np.abs(pred) < t, 0, pred)).mean()
        if best_miss is None or miss < best_miss:
            best_t, best_miss = t, miss
    return best_t


def forecast_path(f, origin, months=3):
    """Forecast `months` cycles from `origin`. World price changes after the last known month are set to zero."""
    X, inp = build(f)
    o = pd.Timestamp(origin)
    train = X.loc["2012":o - pd.DateOffset(months=1)].dropna(subset=COLS + ["chg"])
    model = LinearRegression().fit(train[COLS], train["chg"])
    t = best_threshold(model, train.loc[str(o.year - 3):])
    known = inp.loc[:o - pd.DateOffset(months=1)].dropna()
    out = []
    for h in range(1, months + 1):
        m = o + pd.DateOffset(months=h - 1)
        x = {name: [known.get(m - pd.DateOffset(months=k), 0.0)] for k, name in [(1, "input_1m_ago"), (2, "input_2m_ago")]}
        raw = model.predict(pd.DataFrame(x))[0]
        out.append({"cycle": m, "model_change_%": raw, "hold_threshold_%": t, "change_%": 0.0 if abs(raw) < t else raw,
                    "input_1m_ago_%": x["input_1m_ago"][0], "input_2m_ago_%": x["input_2m_ago"][0]})
    return out


def error_ranges(f, last_month):
    """Past errors one, two and three months ahead, from every starting month since 2015."""
    rows = []
    for o in pd.date_range("2015-01-01", last_month, freq="MS"):
        base = fuel[f].get(o - pd.DateOffset(months=1))
        if pd.isna(base):
            continue
        level = 1.0
        for h, step in enumerate(forecast_path(f, o), 1):
            level *= 1 + step["change_%"] / 100
            actual = fuel[f].get(step["cycle"])
            if step["cycle"] > pd.Timestamp(last_month) or pd.isna(actual):
                continue
            rows.append({"h": h, "err": (actual / base - level) * 100})
    r = pd.DataFrame(rows)
    return r.groupby("h")["err"].quantile([0.1, 0.9]).unstack()


# 2 and 3. Forecast, ranges and outlook
last_known = fuel.dropna(subset=["diesel"]).index.max()
rows, outlook = [], []
for f in FUELS:
    ranges = error_ranges(f, last_known)
    start = float(nbi.loc[last_cycle, EPRA_COL[f]])
    price = start
    for h, step in enumerate(forecast_path(f, target), 1):
        price *= 1 + step["change_%"] / 100
        lo, hi = price + ranges.loc[h, 0.1] / 100 * start, price + ranges.loc[h, 0.9] / 100 * start
        outlook.append({"fuel": f, "cycle": step["cycle"].strftime("%Y-%m"), "forecast": round(price, 2),
                        "low": round(lo, 2), "high": round(hi, 2)})
        if h == 1:
            rows.append({"made_on": pd.Timestamp.today().strftime("%Y-%m-%d"), "cycle": target.strftime("%Y-%m"), "fuel": f,
                         "input": INPUT_NAME[f], "input_1m_ago_%": round(step["input_1m_ago_%"], 2),
                         "input_2m_ago_%": round(step["input_2m_ago_%"], 2), "model_change_%": round(step["model_change_%"], 2),
                         "hold_threshold_%": step["hold_threshold_%"], "last_price": start, "forecast": round(price, 2),
                         "range_low": round(lo, 2), "range_high": round(hi, 2), "epra_actual": np.nan})
new = pd.DataFrame(rows)
print("This run's forecast:")
print(new[["fuel", "input", "model_change_%", "hold_threshold_%", "last_price", "forecast", "range_low", "range_high"]].to_string(index=False))
# Every run is kept as a new dated row, so the track record shows what was forecast and when.
# A second run on the same day does not replace that day's forecast.
log = pd.concat([log, new], ignore_index=True).drop_duplicates(["made_on", "cycle", "fuel"], keep="first")
log.to_csv(LOG, index=False)
pd.DataFrame(outlook).to_csv(ROOT / "fuel_outlook_3_months.csv", index=False)
# The forecast shown everywhere is the latest one in the log for this cycle
new = (log[log["cycle"] == target.strftime("%Y-%m")].sort_values("made_on")
       .drop_duplicates("fuel", keep="last").set_index("fuel").loc[FUELS].reset_index())

# Counties: county price = county's latest price + Nairobi's forecast change
cmap = pd.read_csv(DATA / "epra_town_county_map.csv")
ct = towns.merge(cmap, on="town", how="left").dropna(subset=["county"])
county_last = ct[ct["cycle_month"] == last_cycle.strftime("%Y-%m")].groupby("county")[FUELS].median()
change = new.set_index("fuel")["forecast"] - new.set_index("fuel")["last_price"]
county_fc = (county_last + change[FUELS].values).round(2).sort_values("diesel")
county_fc.insert(0, "cycle", target.strftime("%Y-%m"))
county_fc.to_csv(ROOT / "county_forecast.csv")
print(f"Counties: {len(county_fc)}")

# 4. Chart
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = "DejaVu Sans"
colours = {"diesel": ("#1f3b57", "Diesel"), "petrol": ("#2a9d8f", "Petrol"), "kerosene": ("#e08a2c", "Kerosene")}
hist = nbi.loc[last_cycle - pd.DateOffset(months=15):last_cycle]
fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
lows = []
for f in FUELS:
    col, lab = colours[f]
    s = hist[EPRA_COL[f]]
    r = new.set_index("fuel").loc[f]
    ax.step(list(s.index) + [target], list(s.values) + [s.iloc[-1]], where="post", color=col, lw=2.6)
    xs = [target, target + pd.DateOffset(months=1)]
    ax.fill_between(xs, [r["range_low"]] * 2, [r["range_high"]] * 2, step="post", color=col, alpha=0.10, lw=0)
    ax.step([target] + xs, [s.iloc[-1], r["forecast"], r["forecast"]], where="post", color=col, lw=2.6, ls=(0, (4, 2)))
    lows.append(r["range_low"])
order = new.set_index("fuel")["forecast"].sort_values()
offsets = {f: 0 for f in order.index}
for lower, higher in zip(order.index[:-1], order.index[1:]):
    if order[higher] - order[lower] < 6:  # labels would overlap, so push them apart
        offsets[lower] -= 15
        offsets[higher] += 15
for f in order.index:
    col, lab = colours[f]
    dy = offsets[f]
    ax.annotate(f"{lab}\n{order[f]:.2f}", (target + pd.DateOffset(months=1), order[f]), xytext=(8, dy),
                textcoords="offset points", va="center", fontsize=10.5, fontweight="bold", color=col)
ax.axvline(target, color="#bbb", lw=1, ls=":")
ax.set_title(f"Kenya pump prices: what EPRA may announce\non 14 {target:%B %Y}", fontsize=18, fontweight="bold", loc="left", color="#1f3b57", pad=28)
ax.text(0, 1.02, "Nairobi, KSh per litre. Shaded areas show the likely range", transform=ax.transAxes, fontsize=11, color="#555")
for sp in ["top", "right"]:
    ax.spines[sp].set_visible(False)
ax.grid(axis="y", color="#eee")
ax.set_xlim(hist.index.min() - pd.DateOffset(days=10), target + pd.DateOffset(months=4))
ax.set_ylim(min(lows + list(hist[FUELS].min())) - 10, max(new["range_high"].max(), hist[FUELS].max().max()) + 15)
ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b\n%Y"))
ax.set_xticks(pd.date_range(hist.index.min(), target, freq="3MS"))
words = ", ".join(f"{f} {'about KSh ' + format(abs(c), '.0f') + (' up' if c > 0 else ' down') if abs(c) >= 0.005 else 'no change'}" for f, c in change.items())
fig.text(0.02, 0.035, f"Expected from 15 {target:%B}: {words}.", fontsize=10, color="#444")
fig.text(0.02, 0.012, "Data: EPRA, FRED, KNBS.  Model: Siraj Barre Ali", fontsize=9.5, color="#777")
fig.tight_layout(rect=(0, 0.05, 1, 1))
(ROOT / "images").mkdir(exist_ok=True)
fig.savefig(ROOT / "images" / "latest_forecast.png")
print("Chart saved: images/latest_forecast.png")

# README section between the markers
readme = ROOT / "README.md"
start_tag, end_tag = "<!-- latest forecast start -->", "<!-- latest forecast end -->"
lines = [start_tag, "", f"## Latest forecast: {target:%B %Y}", "",
         f"Made on {pd.Timestamp(new['made_on'].max()):%d %B %Y}, before EPRA's announcement on 14 {target:%B %Y}. Nairobi prices in KSh per litre:", "",
         f"![Latest forecast](images/latest_forecast.png)", "",
         f"| Fuel | {last_cycle:%B %Y} | {target:%B %Y} forecast | Likely range |", "|---|---|---|---|"]
for _, r in new.iterrows():
    lines.append(f"| {r['fuel'].capitalize()} | {r['last_price']:.2f} | **{r['forecast']:.2f}** | {r['range_low']:.2f} to {r['range_high']:.2f} |")
done = log.dropna(subset=["epra_actual"]).sort_values("made_on").drop_duplicates(["cycle", "fuel"], keep="last")
if len(done):
    lines += ["", "**Track record so far:**", "", "| Cycle | Fuel | Forecast | EPRA actual | Miss |", "|---|---|---|---|---|"]
    for _, r in done.iterrows():
        lines.append(f"| {r['cycle']} | {r['fuel'].capitalize()} | {r['forecast']:.2f} | {r['epra_actual']:.2f} | {r['epra_actual'] - r['forecast']:+.2f} |")
lines += ["", "This section is updated automatically every month.", "", end_tag]
text = readme.read_text(encoding="utf-8")
block = "\n".join(lines)
if start_tag in text and end_tag in text:
    text = text[:text.index(start_tag)] + block + text[text.index(end_tag) + len(end_tag):]
else:
    first_break = text.index("\n\n", text.index("\n\n") + 2)
    text = text[:first_break] + "\n\n" + block + text[first_break:]
readme.write_text(text, encoding="utf-8")
print("README updated")
