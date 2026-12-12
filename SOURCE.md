# Data and model provenance

The demo reads four CSVs containing public aggregate central bank balances, Treasury cash totals and federal debt auction statistics. It contains no customer accounts, private financial records or personal holdings. The download manifest records December 9, 2026, 12:40 local time. Each row represents an observation or an auction. Dates describe the underlying records, and the files contain no historical release timestamps. A replay with assumed reporting lags can still incorporate later revisions.

| File | Public source | Rows | First and last dates | Conversion to USD billions |
| --- | --- | ---: | --- | --- |
| walcl.csv | [Federal Reserve assets via FRED](https://fred.stlouisfed.org/series/WALCL) | 675 | 2014-01-01 to 2026-12-02 | Millions divided by 1,000 |
| rrp.csv | [Overnight reverse repos via FRED](https://fred.stlouisfed.org/series/RRPONTSYD) | 3,223 | 2014-01-02 to 2026-12-08 | Already in billions |
| tga.csv | [Treasury daily operating cash balance](https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance) | 2,996 | 2015-01-02 to 2026-12-07 | Millions divided by 1,000 |
| auctions.csv | [Treasury auction records](https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query) | 4,575 | Announcements from 2014-05-22 to 2026-10-15 | Dollars divided by 1 billion |

**Coverage warning.** The final auction issue date is October 30, 2026. On five rows with missing awards, the model substitutes offering amounts. The auction feed ends well before the other series. A recent download timestamp alone cannot establish that a forecast uses fresh inputs.

## Preparing a separate snapshot

The checked-in data are sufficient for the demo and tests. To process a new set of raw downloads, place the following files in a separate folder. Run `python prepare_data.py RAW_FOLDER --output new_data`. Refreshed data can change the results.

- [fred_WALCL.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=WALCL&cosd=2014-01-01) and [fred_RRPONTSYD.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=RRPONTSYD&cosd=2014-01-01) use an observation date and the series ID. Missing observations are omitted.
- Save [DTS pages](https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance?filter=record_date:gte:2015-01-01&fields=record_date,account_type,open_today_bal,close_today_bal&page%5Bsize%5D=10000&page%5Bnumber%5D=1) as `dts_operating_cash_balance_p1.json`, `..._p2.json` and so on through the last page. The parser accepts legacy Federal Reserve Account and TGA rows plus rows labeled Closing Balance. It takes close_today_bal first and falls back to open_today_bal on those rows when the close field is empty.
- Save [auction pages](https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=issue_date:gte:2014-06-01&fields=announcemt_date,issue_date,maturity_date,security_type,offering_amt,total_accepted,soma_accepted&page%5Bsize%5D=10000&page%5Bnumber%5D=1) as `auctions_query_p1.json` and increment the page number as required. Public awards equal total accepted minus SOMA accepted. Missing SOMA values count as zero. Weekend issue and maturity dates roll to Monday. Treasury spells the announcement field `announcemt_date`.

## What the existing model supplies

The Python standard-library port follows the November 2, 2026 offline copy of the author's Treasury model, `s04_tga_lib.py`, adapted from `tga_calendar.py` and `liquidity_model.py`. It uses historical replay mode with no live upcoming-auction feed. The anchor is the latest permitted TGA observation. The calling agent decides which anchor is available and whether to issue a forecast.

1. The calendar path adds net Treasury issuance and estimated non-debt flows each weekday. Only issues announced by the anchor supply future offering amounts. Maturities use debt already issued. Without a bill announcement the model assumes a full rollover. Coupon issuance uses the larger of announced supply and the most recent comparable settlement within 100 days. Month-end settlements share one group. Mid-month settlements match the same month within a quarter.
2. Historical non-debt flow equals the TGA change less public issuance net of maturities. The forecast averages three preceding years of comparable dates, aligning first and last weekdays to the corresponding first and last DTS records. Historical debt cash flows on non-reporting dates roll into the following DTS observation.
3. The seasonal path adds the median of the three prior years' changes over the same number of DTS observations from each anniversary. The blend averages the two TGA levels with equal weights. Forecast steps count Monday through Friday, including federal holidays. This approximation can shift comparisons near holidays.

## Port verification

During development the original offline module and this port ran on the same snapshot. The comparison used every twentieth DTS observation from January 2019 through October 15, 2026, plus 2020-02-28, 2024-02-29, 2026-09-30, 2026-10-15 and 2026-12-07. Across 103 runs and 2,060 forecast steps the dates matched and the largest absolute difference in calendar, seasonal, blend, debt or non-debt outputs was below 1e-9 billion dollars. The December case checks arithmetic on stale inputs only. Agreement with existing software measures implementation fidelity. Forecast accuracy requires comparison with subsequent observations.

Run `python -m unittest -v test_model` for bundled reference values and a separate test that removes future records and changes unpublished award values. The original private module is unnecessary for these checks.


## Attribution

WALCL is published by the Board of Governors of the Federal Reserve System. RRPONTSYD is published by the Federal Reserve Bank of New York. Both series were retrieved through FRED, Federal Reserve Bank of St. Louis. Source links and conversions are in the table above. The [Daily Treasury Statement](https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/) explains the April 2022 change to TGA closing balances. [TreasuryDirect](https://www.treasurydirect.gov/auctions/how-auctions-work/) distinguishes an announced offering from its later issue. The [H.4.1 release schedule](https://www.federalreserve.gov/releases/h41/) documents the weekly timing and holiday exceptions. The program uses simplified lags for historical replay.

The original calendar and seasonal methods came from the student's pre-existing liquidity research. Codex assisted with the Python port, data preparation, tests, experimental analysis and documentation. The separate synthetic prompts in the second evaluation were generated after the planner was frozen. Qwen weights are not distributed here.
