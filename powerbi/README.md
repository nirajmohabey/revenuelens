# RevenueLens in Power BI Desktop

Explore changes in U.S. retail and food services sales with two frozen U.S. Census releases. Sales levels are expressed in nominal USD millions. You can open the report locally on Windows and use its slicers and measures without an account, card or trial. [Download free Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop)

## Open the report

For the ready-to-use version, download and open [RevenueLens.pbix](https://revenuelens-five.vercel.app/downloads/RevenueLens.pbix). For editable project source, extract the **entire** project ZIP to a short local path such as `C:\BI\RevenueLens` and open `RevenueLens.pbip`. Keep the report and semantic model folders beside that file. Select **Home → Refresh** to load the embedded snapshots into the editable project. Refresh works offline and rereads the versions bundled with this release.

Readers on any device can use the [interactive browser dashboard](https://revenuelens-five.vercel.app/) or [view the Power BI pages as a PDF](https://revenuelens-five.vercel.app/downloads/RevenueLens-report.pdf). The interactive browser dashboard and the Windows Power BI report use the same November Census snapshot. The Power BI report also includes the archived October release for comparing revisions.

## A two-minute walkthrough

1. **Market overview.** Select the November 17 release, October 2026 and seasonally adjusted sales. The national estimate is **$748.220 billion**. Census reported a monthly change of **+0.2%**, with a 90% interval from **−0.2% to +0.6%**. Because the interval includes zero, the result does not establish a monthly increase.
2. **Sector drivers.** Compare the 13 broad industries for the same month and basis. Dollar contributions add to the national change when you include the residual. A percentage-point contribution divides a sector's dollar change by the prior **national** sales level.
3. **Source detail.** Inspect September 2026 national sales on a seasonally adjusted basis. The October 15 release reported **745,021** in `rs2609.xlsx`, worksheet `Table 1.`, cell **J12**. The November 17 release reported **746,637** in `marts_current.xlsx`, worksheet `Table 1.`, cell **K12**. Both are USD millions. The revision was **+$1.616 billion** for the same month. An empty comparison means the required observation was unavailable.

The older advance-release workbook includes only its published comparison months. The November snapshot contains longer history. The report uses one release and adjustment basis for each growth calculation. [Census historical releases](https://www.census.gov/retail/marts/historic_releases.html) · [Source files and calculation methods](https://github.com/nirajmohabey/revenuelens)

## Rebuild from the repository

With the pinned dependencies in `requirements.txt` installed, run these commands from the repository root. The generator reads the committed source data and recreates the semantic model. To ship a new official vintage, update and review its pinned inputs first.

```sh
python -m pipeline.powerbi
python -m pipeline.powerbi --check
python scripts/package_powerbi.py
python scripts/package_powerbi.py --check
```

Open the project in Desktop and refresh it after rebuilding. Save the refreshed report as a PBIX and export its pages as PDF when replacing the public downloads.
