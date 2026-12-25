# EduGrowth in Power BI

Extract the project into a short path such as `C:\EduGrowth`. Keep the report and semantic model beside the PBIP entry file. If you cloned the public repository, run the build commands in the root README to generate the local model first. The model embeds a snapshot containing individual observations. Keep the generated model, local caches and any PBIX exports private.

Open **EduGrowth.pbip** in current Power BI Desktop on Windows. Enable Power BI projects and the enhanced report format in Preview features if your version requires them. Refresh the report. Refresh reads the embedded snapshot. Run the Python build and generator again to change that snapshot. Back up manual report edits before regenerating.

## Demonstration

| Page | Action | Expected behaviour |
| --- | --- | --- |
| Admissions overview | Select Cycle 3 | 87 enquiries, 82 reached, 37 admissions. Compare volume alongside percentage. |
| Marketing | Select Google | 2,873 prospects. This page uses X Education only. |
| Engagement bands | Select No web activity | 2,189 prospects, 916 converted. Their scores are blank. |
| Funnel losses | Clear all filters | 358 attempts at lead level, 194 aware, 115 considering, 64 admissions. Each loss rate uses the previous stage. |
| Sales operations | Filter by representative | Call volume and elapsed time reflect the filtered leads. Watch rate excludes invalid readings. |
| Fee simulation | Set target to 30% and fee to ₹25,000 | 108 admissions and ₹1,100,000 more gross fees than the 64-admission baseline. The scenario is hypothetical. |
| Assignment cycles | Compare cycles 2 and 3 | Day 10 rates are 3.30% and 40.23%. Both the date and the mix of leads differ. |
| Call quality | Clear filters, then choose a month | All dates give 2,192 calls and 438 repeated rows. Month filters calls by event date. Gaps use the preceding call in the full history. |

Slicers apply within a page. Clear each selection before checking totals. Blank or ambiguous fee controls use the displayed defaults. The scenario assumes one fee for every admission. A zero-admission target leaves cost per acquisition undefined.

## Acceptance check

Paste [Acceptance.dax](Acceptance.dax) into Desktop's DAX query view and run it. Compare the first result with this row.

| Registered | Reached | Admissions | Day 10 | Rejects | Calls | Repeats | Prospects | Converted | Scored | Gross change |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 360 | 329 | 64 | 62 | 294 | 2,192 | 438 | 9,240 | 3,561 | 6,914 | ₹650,000 |

The second result should show 19, 3, 35 and 5 day-10 wins in order. The third checks the 30% scenario above. Inspect all eight pages for blank visuals, cut-off titles and inconsistent cross-filtering before saving a Desktop export. The Python tests validate metadata, geometry, relationships and source totals. Only Desktop can confirm the final rendered report and DAX behaviour in this workflow.
