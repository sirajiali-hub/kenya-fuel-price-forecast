# Kenya Fuel Price Forecast

On the 14th of every month, the Energy and Petroleum Regulatory Authority (EPRA) announces new pump prices for diesel, petrol and kerosene. They apply from the 15th to the 14th of the next month.

<!-- latest forecast start -->

## Latest forecast: January 2027

Made on 19 December 2026, before EPRA's announcement on 14 January 2027. Nairobi prices in KSh per litre:

![Latest forecast](images/latest_forecast.png)

| Fuel | December 2026 | January 2027 forecast | Likely range |
|---|---|---|---|
| Diesel | 224.76 | **214.00** | 206.43 to 225.23 |
| Petrol | 223.96 | **216.08** | 210.18 to 223.40 |
| Kerosene | 195.24 | **181.61** | 171.32 to 194.57 |

This section is updated automatically every month.

<!-- latest forecast end -->

This project predicts those prices **before EPRA announces them**, for Nairobi and for all 47 counties, using only information that is already public.

![January 2027 fuel price forecast](images/fuel_forecast_jan2027.png)

## The forecast for January 2027

Made on 19 December 2026, before EPRA's announcement on 14 January 2027. Nairobi prices in KSh per litre:

| Fuel | December 2026 | January 2027 forecast | Likely range |
|---|---|---|---|
| Diesel | 224.76 | **214.00** (cut of about KSh 11) | 206.43 to 225.23 |
| Petrol | 223.96 | **216.08** (cut of about KSh 8) | 210.18 to 223.40 |
| Kerosene | 195.24 | **181.61** (cut of about KSh 14) | 171.32 to 194.57 |

**Why cuts are expected:** world oil prices fell sharply in November 2026, by about 23%. Oil takes one to two months to reach Kenya's pumps, so that fall should show up in January.

**One honest caveat:** the diesel forecast is very close to the line between a cut and no change. The model predicts a fall of 4.79%, and it treats anything smaller than 4.75% as no change. So a cut is likely, but EPRA keeping diesel unchanged is almost as possible.

On 14 January I will compare these numbers with EPRA's real prices in `fuel_forecast_log.csv`.

### Every county

Each town's price is the Nairobi price plus the cost of transporting fuel there, and that gap barely changes. So every county gets its own forecast. A few examples for January 2027:

| County | Petrol | Diesel | Kerosene |
|---|---|---|---|
| Mombasa (cheapest) | 213.10 | 211.03 | 178.64 |
| Kwale | 213.32 | 211.24 | 178.86 |
| Marsabit | 228.39 | 226.30 | 193.91 |
| Wajir | 229.58 | 227.49 | 195.10 |
| Mandera (most expensive) | 234.86 | 232.78 | 200.38 |

Fuel lands at the port of Mombasa, so the coast pays least. Mandera, over 1,000 km away, pays about KSh 19 more per litre than Nairobi. All 47 counties are in `county_january_forecast.csv`.

### Looking further ahead

The project also gives an outlook to March 2027 in `fuel_outlook_3_months.csv`. It assumes world prices stay at their mid December level, so it is less certain than the January forecast. In short: diesel and petrol are expected to hold after January, and kerosene may fall again in February.

## How it works, in plain words

1. **Oil reaches the pump after one to two months.** EPRA prices fuel from what Kenya paid to import it, and that fuel was bought one to two months earlier. So last month's world prices, which are already known, point to next month's pump price.
2. **Only part of an oil price change reaches the pump.** The cost of crude oil is about 41% of the diesel pump price. The rest is taxes, levies, transport and margins, which mostly stay fixed. So a 20% fall in oil means a much smaller fall at the pump.
3. **EPRA often keeps prices unchanged.** Before 2021, EPRA changed prices almost every month. Since 2021 it has kept them unchanged in a quarter to over half of all months. So the model includes a **hold rule**: if the predicted change is small, it forecasts no change. The size of "small" is learned from the last three years, because EPRA's behaviour has changed.
4. **Each fuel follows its own world price.** Kenya imports ready made fuel, not crude oil. Petrol follows world gasoline prices and kerosene follows world jet fuel prices better than they follow crude oil. Diesel stays on crude oil, because world diesel prices did not beat crude on both tests.

## Is it accurate?

I tested the model the same way it is used in real life: each forecast only uses information available at the time. I compared it with the simplest guess, "the price stays the same as last month".

| Fuel | Test | Model's average miss | Simple guess's average miss | Model is better by |
|---|---|---|---|---|
| Diesel | 2015 to 2024 | 2.37% | 3.05% | 22% |
| Diesel | 2025 to 2026 | 2.05% | 2.57% | 20% |
| Petrol | 2015 to 2024 | 2.14% | 2.67% | 20% |
| Petrol | 2025 to 2026 | 1.15% | 1.63% | 30% |
| Kerosene | 2015 to 2024 | 3.93% | 4.41% | 11% |
| Kerosene | 2025 to 2026 | 2.48% | 2.33% | worse by 6% |

The 2025 to 2026 months were kept aside and checked only once at the end, so the model could not be tuned to fit them.

A miss of 2% on diesel is about KSh 4 to 5 per litre. **Kerosene is the hardest fuel to predict**, and on 2025 to 2026 it did not beat the simple guess, so its forecasts deserve the most caution.

## What it cannot predict

1. **Government decisions.** In November 2026 oil prices had risen and the model expected diesel to go up by about 7%, but EPRA kept prices unchanged. A decision like that cannot be seen in oil prices.
2. **Changes in the middle of a cycle.** In April 2026 EPRA changed prices on 15 April, revised them the next day, and changed them again on 19 May instead of the 15th. Months like these produce the biggest misses.
3. **Tax changes.** For example, VAT on fuel doubled to 16% in July 2023.

## What I tested that did not help

1. **More complex models.** Random forests and gradient boosting did worse than a simple straight line model, because there are only about 150 months of data. On 2025 to 2026, both did worse than the simple guess.
2. **Treating price rises and falls separately.** No improvement.
3. **A three month delay** and **the number of months since the last change.** No improvement.
4. **Updating the forecast with refined diesel prices.** Much better on 2025 to 2026, but slightly worse on 2015 to 2024. I set the rule before testing: switch only if it wins both tests. It did not, so diesel stays on crude oil.

## The data

| Data | Source | Covers |
|---|---|---|
| Pump prices for about 230 towns | EPRA monthly price lists | November 2024 to December 2026 |
| National pump prices for petrol, diesel and kerosene | KNBS monthly CPI reports (Table 3) | November 2011 to November 2026 |
| Brent crude oil | FRED (Federal Reserve Bank of St. Louis) | Daily |
| US Gulf Coast diesel, gasoline and jet fuel | FRED | Daily |
| Shilling to US dollar exchange rate | Monthly averages from my own data files | Monthly |
| Which county each town is in | GeoNames, checked by hand | 230 towns, 47 counties |

The KNBS prices follow EPRA's prices closely, about KSh 1 above Nairobi because they are a national average, and they go back to 2011, so they are what the model learns from.

## The notebooks

| Notebook | What it does |
|---|---|
| `01_target_and_benchmark.ipynb` | How pump prices move, the simple benchmark, and how long oil takes to reach the pump |
| `02_fresh_data.ipynb` | Brent crude from FRED, and choosing the pump price series that matches EPRA |
| `03_first_model.ipynb` | The first model, using oil prices from one and two months earlier |
| `04_hold_rule.ipynb` | How often EPRA keeps prices unchanged, and the hold rule |
| `05_live_forecast.ipynb` | The first January 2027 forecast |
| `06_county_prices.ipynb` | Prices and forecasts for all 47 counties |
| `07_refined_fuel.ipynb` | World diesel, gasoline and jet fuel prices instead of crude oil, and the final January forecast |
| `08_three_month_outlook.ipynb` | The outlook to March 2027, and how accuracy drops further ahead |

Run notebook 07 before notebook 06, because the county forecast reads the final January forecast from `fuel_forecast_log.csv`.

## Every month

1. Early in the month, download the latest daily prices from FRED and rerun notebooks 07, 06 and 08.
2. Publish the forecast before EPRA's announcement on the 14th.
3. After the announcement, add EPRA's real prices to the `epra_actual` column of `fuel_forecast_log.csv`.

## Related project

This project links to my [Kenya Inflation Nowcast](https://github.com/sirajiali-hub/kenya-inflation-nowcast), which estimates Kenya's monthly inflation about two weeks before KNBS publishes it. Fuel feeds into almost every price in Kenya, so a fuel forecast can improve the inflation outlook, which currently assumes fuel prices stay the same in future months.

Built by Siraj Barre Ali, Nairobi.
