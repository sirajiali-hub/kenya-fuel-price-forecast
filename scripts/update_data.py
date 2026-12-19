"""Monthly data update for the Kenya Fuel Price Forecast.

What it does:
1. Downloads daily world prices from FRED (Brent crude, US Gulf Coast diesel, gasoline and jet fuel)
   and saves them in data/fred/. If a download fails, the copy already in the repo is kept.
2. Reads EPRA's full pump price list (about 230 towns) and adds any new cycles to
   data/epra_pump_prices_all_towns.csv and data/epra_pump_prices.csv (12 main towns).
3. Adds the latest shilling to dollar rate for any month that does not have one yet.
4. Extends data/fuel_data.csv to the latest month:
   world prices as monthly averages, and new national pump prices.

New national pump prices: KNBS publishes its national average only at the end of the month,
so new months are extended with EPRA's Nairobi change. KNBS sits about KSh 1 above Nairobi
and moves with it, so the monthly percentage change is the same.

Uses pandas only. Run from the project folder: python scripts/update_data.py
"""
import io, re, sys, urllib.request
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FRED_DIR = DATA / "fred"
FRED_DIR.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
FRED_SERIES = ["DCOILBRENTEU", "DDFUELUSGULF", "DGASUSGULF", "DJFUELUSGULF"]
EPRA_URL = "https://www.epra.go.ke/pump-prices"
MAIN_TOWNS = ["Eldoret", "Garissa", "Isiolo", "Kisumu", "Lodwar", "Mandera", "Marsabit",
              "Mombasa", "Moyale", "Nairobi", "Nakuru", "Wajir"]
problems = []


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def read_fred_local(name):
    """Daily prices from data/fred/NAME.csv, or from the files downloaded by hand in the notebooks."""
    for path in [FRED_DIR / f"{name}.csv", DATA / f"{name}.csv", DATA / f"{name}.xlsx"]:
        if path.exists():
            d = pd.read_excel(path, sheet_name="Daily") if path.suffix == ".xlsx" else pd.read_csv(path, na_values=".")
            d = d.iloc[:, :2]
            d.columns = ["date", "value"]
            d["date"] = pd.to_datetime(d["date"])
            d["value"] = pd.to_numeric(d["value"], errors="coerce")
            return d.dropna()
    return None


# 1. FRED world prices
for name in FRED_SERIES:
    old = read_fred_local(name)
    try:
        raw = fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={name}")
        new = pd.read_csv(io.BytesIO(raw), na_values=".")
        new = new.iloc[:, :2]
        new.columns = ["date", "value"]
        new["date"] = pd.to_datetime(new["date"])
        new["value"] = pd.to_numeric(new["value"], errors="coerce")
        new = new.dropna()
        if old is not None and new["date"].max() < old["date"].max():
            raise ValueError("download is older than the copy in the repo")
        new.to_csv(FRED_DIR / f"{name}.csv", index=False)
        print(f"FRED {name}: downloaded, last day {new['date'].max():%d %b %Y}")
    except Exception as e:
        problems.append(f"FRED {name} not downloaded ({e}); kept the existing copy")
        if old is not None:
            old.to_csv(FRED_DIR / f"{name}.csv", index=False)
            print(f"FRED {name}: download failed, using existing copy to {old['date'].max():%d %b %Y}")
        else:
            print(f"FRED {name}: download failed and no copy exists")

# 2. EPRA pump prices
ROW = re.compile(r"(\d{2}-\d{2}-\d{4})\s+(\d{2}-\d{2}-\d{4})\s+([A-Za-z][A-Za-z'\. ]*?)\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)")
towns_file = DATA / "epra_pump_prices_all_towns.csv"
towns = pd.read_csv(towns_file, parse_dates=["from_date", "to_date"])
try:
    html = fetch(EPRA_URL).decode("utf-8", "ignore")
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;|&#160;", " ", text)
    text = re.sub(r"&#039;|&#39;|&apos;", "'", text)
    text = re.sub(r"\s+", " ", text)
    rows = ROW.findall(text)
    page = pd.DataFrame(rows, columns=["from_date", "to_date", "town", "petrol", "diesel", "kerosene"])
    if len(page) < 100:
        raise ValueError(f"only {len(page)} price rows found on the page")
    page["from_date"] = pd.to_datetime(page["from_date"], dayfirst=True)
    page["to_date"] = pd.to_datetime(page["to_date"], dayfirst=True)
    page["town"] = page["town"].str.strip()
    for c in ["petrol", "diesel", "kerosene"]:
        page[c] = page[c].astype(float)
    page["cycle_month"] = page["from_date"].dt.strftime("%Y-%m")
    key = ["from_date", "to_date", "town"]
    before = len(towns)
    towns = pd.concat([towns, page]).drop_duplicates(key, keep="last").sort_values(["from_date", "town"])
    towns.to_csv(towns_file, index=False, date_format="%Y-%m-%d")
    print(f"EPRA: {len(page)} rows on the page, {len(towns) - before} new rows added, latest cycle starts {towns['from_date'].max():%d %b %Y}")
except Exception as e:
    problems.append(f"EPRA page not read ({e}); kept the existing prices")
    print(f"EPRA: could not read the page ({e})")

main = towns[towns["town"].isin(MAIN_TOWNS)].copy()
main = main.rename(columns={"petrol": "super_pms", "diesel": "diesel_ago", "kerosene": "kerosene_ik"})
main["revised_mid_cycle"] = main.duplicated(["cycle_month", "town"], keep="last")
main = main.sort_values(["from_date", "town"], ascending=[False, True])
main[["from_date", "to_date", "town", "super_pms", "diesel_ago", "kerosene_ik", "revised_mid_cycle", "cycle_month"]].to_csv(
    DATA / "epra_pump_prices.csv", index=False, date_format="%Y-%m-%d")

# 3 and 4. Extend the monthly fuel table
fuel = pd.read_csv(DATA / "fuel_data.csv", index_col=0, parse_dates=True)
nbi = towns[towns["town"] == "Nairobi"].sort_values("from_date").drop_duplicates("cycle_month", keep="last").copy()
nbi.index = pd.to_datetime(nbi["cycle_month"])
brent = read_fred_local("DCOILBRENTEU").set_index("date")["value"].resample("MS").mean()
today = pd.Timestamp.today().normalize()
last_month = max(nbi.index.max(), brent.index.max())
for m in pd.date_range(fuel.index.min(), last_month, freq="MS"):
    if m not in fuel.index:
        fuel.loc[m] = pd.NA
fuel = fuel.sort_index()
fuel["brent_usd"] = brent.reindex(fuel.index).combine_first(fuel["brent_usd"])

# National pump prices for months KNBS has not published yet: follow EPRA's Nairobi change
for f, col in [("petrol", "petrol"), ("diesel", "diesel"), ("kerosene", "kerosene")]:
    for m in fuel.index:
        if pd.isna(fuel.loc[m, f]):
            prev = m - pd.DateOffset(months=1)
            if prev in fuel.index and pd.notna(fuel.loc[prev, f]) and m in nbi.index and prev in nbi.index:
                fuel.loc[m, f] = fuel.loc[prev, f] * nbi.loc[m, col] / nbi.loc[prev, col]

# Exchange rate: fill the current month from a live rate, other gaps from the month before
missing = fuel.index[fuel["kes_per_usd"].isna()]
if len(missing):
    rate = None
    try:
        import json
        j = json.loads(fetch("https://open.er-api.com/v6/latest/USD"))
        rate = float(j["rates"]["KES"])
        print(f"Exchange rate: {rate:.2f} KSh per dollar today")
    except Exception as e:
        problems.append(f"exchange rate not downloaded ({e}); used the previous month's rate")
    for m in missing:
        if rate is not None and m == today.replace(day=1):
            fuel.loc[m, "kes_per_usd"] = rate
        else:
            fuel.loc[m, "kes_per_usd"] = fuel["kes_per_usd"].loc[:m].ffill().iloc[-1]

fuel["crude_kes_litre"] = fuel["brent_usd"] * fuel["kes_per_usd"] / 159
fuel.index.name = "month"
fuel.to_csv(DATA / "fuel_data.csv")
print(f"Fuel table: {fuel.index.min():%b %Y} to {fuel.index.max():%b %Y}")
print(fuel.tail(3).round(2).to_string())

if problems:
    print("\nPROBLEMS:")
    for p in problems:
        print(" -", p)
    Path(ROOT / "last_run_problems.txt").write_text("\n".join(problems))
else:
    Path(ROOT / "last_run_problems.txt").write_text("none")
