# EduGrowth | EdTech admissions analytics

Where do prospective students leave the admissions process? EduGrowth follows 360 enquiries across four sales cycles. A separate analysis tests whether a website engagement score ranks 9,240 prospects in a useful order.

[Power BI guide](powerbi/README.md) · [DAX measures](powerbi/Measures.dax) · [Business review](docs/Business-Review.pdf) · [Six dashboard views](docs/Dashboard.pdf) · [Excel summary](docs/EduGrowth.xlsx) · [Notebook](Analysis.ipynb) · [SQL](sql/analysis.sql)

![Admissions overview](docs/overview.png)

## Findings that change the decision

- **Test the first invitation.** Of 358 leads with a call record, 164 did not reach awareness. At this stage, 56 wanted offline classes and 48 cited cost. Test explaining format and fees earlier. Compare demo participation and conversion by day 10 within each channel.
- **Check the sales cycle before changing the marketing budget.** By day 10, cycle 3 had converted 35 of 87 leads and cycle 2 had converted 3 of 91. The overall channel comparison was inconclusive at 5% (χ² = 7.41, df = 4, p = 0.116). Acquisition costs are unavailable.
- **Check what zero means.** Among 2,189 prospects with three recorded zeros, 916 converted. Removing these records from the low-activity band changes its rate from 38.73% to 8.44%. Those records remain in the overall denominator.
- **Keep a sensitivity check.** Removing all 438 repeated call rows moves the success rate from 85.13% to 81.64%. The logs lack exact timestamps and unique call identifiers.

## What explains the cycle gap?

Cycle 3 had 68 demos among 87 registrations (78.2%) and 7.47 recorded calls per enquiry. Cycle 2 had 39 demos among 91 (42.9%) and 5.19 calls per enquiry. All 16 representatives appear in both batches.

| Day 10 conversion | Cycle 2 | Cycle 3 |
|---|---:|---:|
| Observed | 3.30% | 40.23% |
| Same channel mix | 4.13% | 37.76% |
| Same representative mix | 3.13% | 40.14% |

Each adjustment uses overall group shares to weight the rates within each cycle. Neither adjustment alone explains the difference. Groups are small and every cycle began on a different date. Calls cover the full period and can occur after a decision. Check the invitation process and follow-up records before attributing the gap to staffing.

## Who should receive the next call?

Among 6,914 eligible X Education prospects, the analysis compares rankings at a fixed capacity of 277 per sample. In 300 overlapping random samples, time-focused scoring averaged 72.00% conversion in the selected group, balanced scoring 70.40%, and seconds alone 68.76%. The time-focused rule beat the balanced rule in 283 samples. The dashboard keeps the original balanced bands for comparison. Evaluate the alternative prospectively with activity measured before outreach. These historical differences do not measure the effect of a call.

## Open the report

Open [docs/index.html](docs/index.html) locally after downloading the repository. The page works offline. The four detail pages filter by channel. The Excel summary includes a cycle selector in Dashboard B3. Revenue scenarios use hypothetical prices and spend. No payment history is available.

For GitHub Pages, enable **GitHub Actions** under **Settings → Pages**. Run **Publish dashboard** manually in Actions. The workflow uploads only the dashboard and two PDFs. No site is deployed automatically.

## Reproduce

Use a new Python 3.11 or 3.12 environment. The first build downloads six public CSV files and checks their hashes. The full local bundle also includes the data. Published files under docs are separate snapshots.

```sh
python -m pip install -r requirements.txt
python build.py
python powerbi/generate.py
python -m unittest discover -s tests -v
```

- **SQL** — The default build runs 37 queries on SQLite. The funnel_by_lead view reconstructs stages from call events. Its results feed sales.csv after matching the Python calculations for each lead. The pipeline also checks engagement groups and writes four summary extracts into output/views. For MySQL 8, create an empty database called edugrowth and set EG_USER. Run `python mysql_load.py` and enter the password. EG_HOST, EG_PORT and EG_DB override the defaults. Use a dedicated database. The loader replaces the six tables’ contents and recreates six views. MySQL runs the same checks and writes its summaries to output/mysql. The loader was tested on MySQL 8.0.46. [Example plan](sql/explain.sql) uses the calls_timeline index for one lead's eight records.
- **Excel** — Open output/EduGrowth.xlsx in Excel 2021 or Microsoft 365. Select a cycle in Dashboard B3. Reconcile compares Excel formulas to the pipeline. On Windows with Excel installed, run `./excel/Pivots.ps1` in PowerShell to build a separate workbook with native PivotTables, cycle slicers and a rejection chart. In Power Query, paste excel/Sales.pq into a blank query's Advanced Editor and invoke it with the absolute path to output/sales.csv.
- **Power BI** — Open powerbi/EduGrowth.pbip on Windows after generating the project. Refresh to import embedded snapshots. The eight pages use three slicers each. See the [demonstration and acceptance queries](powerbi/README.md). Rebuild both the data and project when inputs change. Save edits separately before regenerating. The model includes a call fact table, four relationships and 43 [DAX measures](powerbi/Measures.dax). The Power BI simulator uses Sales Journey. The browser also supports X Education, ad attribution and comparison scenarios.
- **Tests** — The reference suite checks both populations, scoring, workbook values, SQL, invalid IDs and model structure. For browser tests run `python -m pip install playwright`, `python -m playwright install chromium`, then `python tests/browser_check.py`. The CI workflow includes MySQL 8. Desktop Excel automation, Desktop Power BI and hosted workflows still require verification in their target environments.
- **Refresh** — Inspect output/quality.csv, output/runs.jsonl and any failed.txt before publishing. Run `python publish.py` for the aggregate HTML and Excel summary. PDFs, screenshots, notebook outputs and findings are dated snapshots of the reference data. Review these manually when refreshing.

## Data flow

```mermaid
flowchart TD
 A[Six CSV inputs] --> B[Key and date checks]
 B --> C[Sales events]
 B --> D[Web prospects]
 C --> E[SQL views]
 D --> E
 C --> F[Python metrics]
 D --> F
 E --> G[Reconcile by cohort]
 F --> G
 G --> H[HTML and Excel]
 G --> I[Power BI snapshot]
```

[Data dictionary and relationships](docs/Model.md) · [Attribution](DATA.md) · [Scoring parameters](config/scoring.json)
