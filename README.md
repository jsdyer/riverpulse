# River Pulse

A public Canadian hydrometric field notebook for [CoolCode.ca](https://coolcode.ca/riverpulse/). Search ECCC's station catalogue for Canada and selected cross-border gauges, fetch any gauge's recent observations, compare archived years, and keep dated receipts with source queries and qualifiers.

<!-- coolcode:guide -->
On the Nicomekl in Langley, two days in 2024 both averaged 1.23 cubic metres per second. Step forward one day, then three. The lead changes hands. Select a reading to find its date in the observation table or switch to the Sackville River in Bedford.
For a different gauge, search by station name or ECCC number. Choose **Find archive dates** and **Use available years** for a closed station, then **Fetch this station**.

Save a JSON receipt to reopen later, export the station's observations as CSV, or import a receipt into the current tab. Dated published captures can be compared for changed values and qualifiers at overlapping observation times. A first capture establishes a record; it does not invent earlier history. Use the linked official station for source context. Water levels are not comparable flood-risk scores across stations.

To expand the automatically collected stations, edit `stationIds` and `defaultStation` in `web/config.json`; no code or API key is needed. Change `historicalYears` and `realtimeDays` there as well. The refresh workflow runs daily, manually, and after configuration/collector changes on main. Every successful capture is retained. A failed refresh preserves the previous public data.

Choose Urula in Norway and compare two years of daily discharge. Jump to the peak of each year, then check the selected day for unchecked, interpolated or corrected data.

In New South Wales, select a month to compare storage at Carcoar, Burrendong and Burrinjuck with the same month a year earlier. Switch between the percentage of accessible capacity and megalitres to see how dam size changes the comparison.

<!-- /coolcode:guide -->

## Three days down the river

[Replay two starts at 203 Street](https://coolcode.ca/riverpulse/?flow=08MH155.2024-08-26.2024-10-16.0&capture=20261225T164929Z-9dd44b6c.json#flow-replay). The [December 25 capture](web/data/captures/20261225T164929Z-9dd44b6c.json) includes ECCC daily means retrieved December 23. In the [original 2024 series](https://api.weather.gc.ca/collections/hydrometric-daily-mean/items?STATION_NUMBER=08MH155&datetime=2024-01-01%2F2024-12-31&limit=366&sortby=DATE&f=json), check DATE and DISCHARGE. August 26 and October 16 both average 1.23 m³/s. A day later August leads 3.89 to 0.915. By day three October leads 41.3 to 0.401, about 103 times the August rate. These are daily averages at one gauge. They cannot identify a cause.

The replay searches each published gauge’s daily series in the selected capture. It compares non-overlapping four-day runs starting with identical stored discharge, excludes duplicates, missing days, non-positive readings and flow flags, and ranks differing finishes by larger divided by smaller on day three. Each step rescales both bars together. Press a value to inspect the row. Open **How these dates match** to choose any pair. **Link to this day** includes the capture, gauge, two start dates and offset. Live queries and private imports stay outside this feature. Change the default station or years in web/config.json and collect as described below to expand the available matches.

## What is implemented

- Searchable local catalogue of 8,057 stations from the initial ECCC source capture, including active, discontinued and selected cross-border stations in the source catalogue. This count changes as the source changes. Station search is not limited to the three defaults.
- Genuine initial data: `08MH155` Nicomekl River at 203 Street, Langley (BC); `08MF005` Fraser River at Hope (BC); `01EJ001` Sackville River at Bedford (NS). Each initial receipt includes three recent days and all available daily observations from 2024 and 2023.
- **Find archive dates** checks the earliest measured date and the newest 367 measured daily rows with two bounded ECCC requests, cached per station for this tab. Its count includes dates with at least one non-null level or discharge. The optional **Use available years** shortcut fills up to two years actually represented in those rows; it neither assumes continuous coverage nor changes the displayed capture until you fetch. A one-year archive uses that same year in both controls and fetches it once.
- Explicit live lookup for any catalogue station, 1–30 recent days and any two years from 1850 onward. A missing period is reported, never synthesized. Discontinued stations may have historical data without recent readings.
- Separate recent-unit and archived-daily charts. Calendar-day seasonal alignment uses a leap reference year, preserving February 29. Missing values and long intervals break the line.
- Exact source symbols retained in the observation table and exports. GeoMet's selected collections provide text qualifiers, not the separate Datamart QA/QC flags; the app does not infer approval grades.
- Immutable dated JSON captures, provenance URLs, downloadable CSV/JSON, local imports, and overlapping-record revision comparisons. New readings are additions, not revisions. Windows that no longer overlap are not treated as deletions.
- Last-good preservation: collection completes before replacing `data/index.json`. Partial, malformed, incomplete or failed source requests do not replace the current capture.

## Add or change scheduled stations

Edit [`web/config.json`](web/config.json), for example:

```json
"stationIds": ["08MH155", "08MF005", "01EJ001", "01EJ004"],
"defaultStation": "08MH155",
"realtimeDays": 3,
"historicalYears": [2024, 2023]
```

Use **the station ID**, not a river nickname. Find IDs in the public app or [ECCC's station search](https://wateroffice.ec.gc.ca/search/real_time_e.html). Adding a station extends the scheduled published captures; visitors can already fetch arbitrary catalogue stations without editing the config. Changes pushed to main automatically trigger `River Pulse · Refresh observations`. You can also run it from **Actions → River Pulse · Refresh observations → Run workflow**.

`maxStations` defaults to 20 and can be raised to 100. `historicalYears` accepts 1–4 unique years. The live form offers two years; all configured years in retained captures are displayed. `pageSize` defaults to 3,000 (ECCC maximum 10,000), and `maxPages` to 4 per series. For a long recent period at a frequently sampled gauge, increase `maxPages`. The collector fails instead of silently truncating a result. `catalogueRefreshDays` defaults to seven. `historicalRefreshDays` defaults to 30, reusing prior daily-mean series between updates while retaining each series’ original `retrievedAt`. Lower it to check historical revisions more often. Changes to the requested years automatically fetch those new periods. `requestGapSeconds` spaces page/station requests. Collection IDs and the base URL are explicit in config but must match the supported ECCC adapter; a different provider needs a new adapter and tests.

There are **no secrets or registration requirements** for these public ECCC services. The Canadian collector uses only ECCC endpoints. Urula uses a separate scheduled NVE request. No river location is inferred from a visitor's device.

## Refresh, retention and publishing

The `refresh.yml` workflow runs daily at **09:43 UTC**, via manual dispatch, and when `web/config.json`, `scripts/refresh.py` or the refresh workflow changes on main. GitHub schedules may run late. It collects data, validates it and commits only `web/data/`. A successful refresh triggers the Pages workflow through `workflow_run`; this is necessary because a bot commit does not trigger an ordinary push workflow. Main pushes and manual Pages runs also rebuild. PRs validate without publishing.

- `web/data/stations.json`: normalized source catalogue, refreshed weekly by default.
- `web/data/captures/<timestamp>-<digest>.json`: immutable source receipts. Existing captures are never rewritten or pruned automatically.
- `web/data/index.json`: newest-first capture manifest with SHA-256 of each receipt file's bytes.
- A capture date tells you **when River Pulse assembled the receipt**; each series’ `retrievedAt` tells you when ECCC was queried. An observation date tells you **when the gauge measured it**. Provider response timestamps are also retained.
- Scheduled capture windows are bounded. This records revisions to observations still present in an overlapping recent window or configured historical years; it does not promise a complete archive of every provisional revision at ECCC.
- Live visitor fetches/imports stay in tab memory. **Save receipt** downloads the selected station's data; it does not silently write to GitHub or the visitor's storage. All published scheduled captures remain accessible in the selector. The local comparison UI displays up to 100 changed measurement/qualifier pairs, with full data in exports.
- Growing retention uses repository space. To keep a larger long-term archive elsewhere, move old receipt files deliberately and update the manifest/source path implementation together. No default retention cutoff silently discards them.

Local maintenance (network required only for refresh):

```sh
python3 scripts/refresh.py
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
```

Builds are offline and copy only `web/` to `dist/`. GitHub Actions runs the Playwright browser smoke test at a project subpath and saves desktop/mobile screenshots. `dist/` and browser test artifacts are not committed. The public app uses relative asset URLs for `/riverpulse/` hosting.

## Measurements and source caveats

**Water level:** metres above the station's reference datum. An assumed datum is local and arbitrary; level is not river depth or elevation above sea level. Datum changes can affect a station's historical comparisons. Never compare levels at different gauges as flood risk.

**Discharge:** cubic metres per second (m³/s). Recent data are unit readings, often at short intervals. HYDAT daily mean values average the day's unit values; comparing these with instantaneous observations as if they were the same statistic would be misleading. They are charted separately.

**Dates:** GeoMet recent `DATETIME` is UTC. The original `DATETIME_LST` is retained unchanged in receipts and CSV; it represents source-provided local standard time and can differ from daylight-saving or civil-clock expectations. Historical `DATE` is a calendar day and is not converted to another timezone. Chart/table timestamps for recent readings are shown in UTC. ECCC has posted timezone-transition notices; the tool preserves the source's timestamps rather than guessing corrections.

**Qualifiers and gaps:** `LEVEL_SYMBOL_EN` / `DISCHARGE_SYMBOL_EN` are retained verbatim. No symbol does not establish approval. Nulls remain null, not zero. Recent plotted gaps over two hours and historical gaps over 36 hours break lines. Only reported values are counted. Source precision is retained in JSON/CSV; display values use at most three decimals.

The app is an independent observation explorer, not a flood forecasting or warning service. For safety decisions, consult current official local advisories.

## Source documentation and attribution

Data: **Environment and Climate Change Canada, MSC GeoMet / Water Survey of Canada / HYDAT**, retrieved at the date shown in each receipt. Station contributor metadata is preserved. Adapted for display; this site is not endorsed by ECCC.

- [GeoMet OGC API guide and pagination](https://eccc-msc.github.io/open-data/msc-geomet/ogc_api_en/)
- [Hydrometric collection documentation](https://eccc-msc.github.io/open-data/msc-data/obs_hydrometric/readme_hydrometric_en/)
- [Stations](https://api.weather.gc.ca/collections/hydrometric-stations), [recent observations](https://api.weather.gc.ca/collections/hydrometric-realtime), [historical daily means](https://api.weather.gc.ca/collections/hydrometric-daily-mean)
- [Water Survey FAQ: assumed datum, provisional readings and citation](https://wateroffice.ec.gc.ca/contactus/faq_e.html)
- [MSC open-data end-user licence](https://eccc-msc.github.io/open-data/licence/readme_en/)
- [MSC service usage policy](https://eccc-msc.github.io/open-data/usage-policy/readme_en/)

This app retrieves bounded periods for a selected set of stations and caches historical data. ECCC recommends MSC Datamart for bulk local archives; use that mechanism if expanding this into a whole-network raw-data archive.

## Privacy and external requests

A station search reads the shipped catalogue locally. Fetching readings or checking archive dates sends station IDs, date ranges and the browser's ordinary connection information to ECCC. No account, key, precise visitor position or uploaded file is sent. Imported JSON is processed only in the current tab and is labelled unverified; exports include source queries. The app does not save form values or receipts in browser storage. CoolCode's shared visit counter may run on published pages; it is independent of receipt contents. External source links open the official sites only when selected.

<!-- schedule-reliability -->
## Schedule reliability

GitHub Actions schedules refreshes through [refresh.yml](.github/workflows/refresh.yml). GitHub can disable public schedules after 60 days of inactivity. The weekly [schedule guard](.github/workflows/schedule-guard.yml) asks GitHub to keep the listed workflows and the guard itself enabled. It can restore workflows disabled for inactivity, respects manual disables and never collects data.

The [CoolCode VPS watchdog](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog) checks the central registry every five minutes. With GitHub App access, it can request an overdue run through GitHub Actions after a grace period. A dispatch alone does not confirm publication. Compare the [run history](https://github.com/jsdyer/riverpulse/actions) with the [published freshness data](https://coolcode.ca/riverpulse/data/index.json).
<!-- /schedule-reliability -->

## NVE observations and failed checks

[NVE HydAPI](https://hydapi.nve.no/UserDocumentation/) supplies daily mean discharge (1001) at Urula, Norway (12.209.0), under the Norwegian Licence for Open Government Data. Preserve quality and correction codes and omit rejected and invalid values. A new copy requires at least 90% of the expected days and a recent reading.

Add `NVE_HYDAPI_KEY` under Settings → Secrets and variables → Actions → Repository secrets.
Open the [comparison](https://coolcode.ca/riverpulse/norway/).
The Pages workflow runs `scripts/provider.py` after successful Canadian updates and on main builds. After replacing a key, run
`pages.yml` manually on main. Check the workflow summary and the public
[`api-health.json`](https://coolcode.ca/riverpulse/api-health.json) receipt. Each row reports
a secret name, status, UTC check time and last successful capture time. A missing
or rejected credential, quota limit, provider outage or invalid response produces
an error annotation. The workflow can still deploy the receipt and last validated
observations. No private value or raw error message belongs in those files.
Local builds and tests do not need the credentials. Run `python3 tests/provider_browser.py`
with Playwright and Chromium after building to check both widths and a simulated rejection.
Set `LIVE=1` to check the public comparison without simulating an outage.

## Monthly reservoir storage in New South Wales

[Compare the dams](https://coolcode.ca/riverpulse/nsw/) using [WaterNSW WaterInsights](https://api.nsw.gov.au/Product/Index/26). © State of New South Wales through WaterNSW. See the [source notice](https://www.waternsw.com.au/copyright).

Set both `NSW_WATER_API_KEY` and `NSW_WATER_API_SECRET` as repository Actions secrets. Only the trusted main refresh step exchanges these for a short-lived token. Each run requests the dam directory and one date range per dam. Redirects are refused. The check publishes the two credential names with the same timestamps. If one is missing, its partner is pending. Any failure retains the earlier file. Norway and NSW refresh independently.

The dashboard pairs each of twelve recent months with the same month a year earlier. It excludes the current month using the UTC capture date. The directory supplies dam IDs and maximum accessible volumes for Carcoar (412106), Burrendong (421078) and Burrinjuck (410131). The monthly resources endpoint supplies storage volume in ML and percent full. Rows in `web/nsw.json` are [dam ID, monthly label, accessible ML, percent full]. A date on the first of the month labels the entire month. A missing value stays blank and contributes no change. The source may revise the historical series.

Checks require matching identities, unique months, at least 22 observations per metric and site in the 24-month window, and data through at least the penultimate complete month. A discrepancy over half a percentage point between published fullness and volume divided by directory capacity requires review. The display keeps the source percentage. Changes in fullness use percentage points, while volume changes use ML. The three charts share a single scale for the selected measure. Month selection and chart settings are local to the page.
