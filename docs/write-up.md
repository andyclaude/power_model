# Victorian transmission network map: write-up

Status: first version, November 2026. Covers Victoria only.

## What this is

An interactive map of Victoria's high-voltage electricity network, built from open Geoscience Australia data. A Python script pulls the data and saves it as GeoJSON (a plain-text format for geographic features). A static web page, with no server code, reads those files and draws them on a map using Leaflet (a small open-source JavaScript mapping library).

The map is the first stage of a larger power system modelling project. At this stage it only displays the network. It does not calculate anything about how electricity flows through it (see Limitations).

## What the map shows

- **Power lines**, coloured and sized by voltage class using the `capacity_kv` property: 500 kV, 330-400 kV, 220-275 kV, 110-132 kV, and below 110 kV.
- **Substations** as yellow circles.
- **Cross-border features** (tagged `NSW` in the source data) in purple, with lines dashed.
- A popup on every feature giving its name and voltage, a legend, and an attribution footer.

## Data source

Geoscience Australia's Electricity Infrastructure map service (2026 version):
`https://services.ga.gov.au/gis/rest/services/Electricity_Infrastructure/MapServer`

Two layers are used: 0 (Substations, drawn as points) and 2 (Power Lines, drawn as polylines, meaning chains of connected straight segments). The service also has a Major Power Stations layer (1), which is not used yet. An older service, National_Electricity_Infrastructure, uses different field names and should not be used.

Coordinates in the source are in GDA2020 (EPSG:7844), the current Australian geodetic datum. The requests ask the server for WGS84 (EPSG:4326, the longitude/latitude system used by web maps) through the `outSR` parameter, so no conversion is done locally.

The server does that conversion, so the exact transformation it applies is not documented here. GDA2020 and WGS84 coincided in 2020, and have since drifted apart by a few centimetres a year as the Australian plate moves. WGS84 as used in web mapping is itself only accurate to a few metres (see [NSW Spatial Services](https://www.nsw.gov.au/environment-land-and-water/surveying/geodesy-and-geocentric-datum-of-australia/gda2020)), so the offset is far below anything visible at state scale.

The GeoJSON output has lowercase property names (`feature_name`, `capacity_kv`, `voltage_kv`, `state`), even though the service's own field list is uppercase. The map code and tests rely on the lowercase names.

## Method

`pull.py` does four things:

1. **Query each layer** for a bounding box around Victoria (`140.9,-39.3,150.1,-33.9`, in longitude/latitude) and request all fields as GeoJSON. The service returns at most 2000 features per request. At the time of the November 2026 run the box held 484 substations and 918 lines, so no paging was needed.
2. **Drop columns whose names contain a bracket**, such as `st_length(shape)`, which some tools cannot handle.
3. **Decide which features count as Victorian.** A feature is kept if it is tagged `VIC` or if its geometry intersects the Victoria polygon from Natural Earth (a public-domain world map dataset, here the 1:10 million admin-1 states layer).
4. **Write the results** to `data/substations_vic.geojson` and `data/power_lines_vic.geojson`, and record the time of the pull (UTC) in `data/pull_info.json`. The files are committed to the repository, so the map and tests work without downloading anything; re-run the script to refresh them.

### Why the border test exists

Filtering on `state == 'VIC'` alone misses features that cross the border. The `state` tag appears to record a single originating state rather than every state a feature touches. The geometric test recovers them. It adds six features, all tagged `NSW`, all near the Murray River, which forms most of the border:

| Layer | Feature |
|---|---|
| Substation | Hume |
| Power line | Albury to Hume |
| Power line | Hume Hydro Power Station to Hume |
| Power line | Mildura 66 |
| Power line | Mildura 66 83u |
| Power line | Buronga to Red Cliffs |

Result: 327 substations (1 tagged `NSW`) and 658 power lines (5 tagged `NSW`).

## The map page

`map/index.html` is a single static file. It loads Leaflet 1.9.4 from a public content delivery network (CDN), draws OpenStreetMap tiles as the base map, fetches the two GeoJSON files and the pull record, fits the view to the extent of the power lines, and shows the pull date in the footer.

Styling lives in small named constants at the top of the script (`LINE_CLASSES`, `CROSS_BORDER_COLOR`, `SUBSTATION_COLOR`), so changing a voltage class or colour is a one-line edit. The line data file is about 5 MB, which loads quickly enough for a static page but would be worth simplifying or serving in tiles if the area grows.

## Tests and continuous integration

Tests use pytest. `tests/test_geojson.py` checks that each GeoJSON file parses, is a `FeatureCollection`, is not empty, and that every feature carries the lowercase properties the map relies on (`feature_name`, `state`, and `capacity_kv` or `voltage_kv`). `tests/test_smoke.py` is a placeholder that keeps the test run non-empty.

GitHub Actions (continuous integration, CI: a check that runs automatically on every change) runs `pytest` on Python 3.12 for every push and pull request.

What is not tested: the pull itself (it needs the live service), the border selection logic, whether data values are sensible, and the map page. The tests guard the shape of the data files, not the correctness of their contents ([issue #3](https://github.com/andyclaude/power_model/issues/3)).

## Limitations

- **No electrical properties.** The data has voltage but no impedance (how strongly a line resists current flow) or other values a power flow calculation needs. It supports mapping and measuring, not network simulation. A simulation would need a separate source, or a small hand-built test network.
- **Coarse border.** The Natural Earth border is generalised at 1:10 million. That is fine for a rough outline, but too coarse to be sure about a feature sitting right on the river. Hume substation is the doubtful case: it may be an artefact of the border's precision. The planned fix is the Australian Bureau of Statistics state boundary.
- **No paging or checks.** The script makes one request per layer and assumes fewer than 2000 results. If a layer ever exceeded that, the response would be silently truncated ([issue #2](https://github.com/andyclaude/power_model/issues/2)).
- **Snapshot, not a live feed.** The committed GeoJSON is the output of one pull and nothing refreshes it automatically. Results can change as Geoscience Australia updates the service, so the pull date is recorded in `data/pull_info.json` and shown on the map. The script writes this file on every run; the date for the files currently committed (23 November 2026) was entered by hand, because they were pulled before the script recorded it. The counts in this write-up are from that run.
- **Victoria only.** The bounding box is hard-coded.
- **Missing capacity.** A line with no `capacity_kv` is drawn in the lowest voltage class and its popup says "unknown".
- **Base map.** The page uses the public OpenStreetMap tile server, which is suitable for light use only.

## Licence and attribution

Power line and substation data: (c) Commonwealth of Australia (Geoscience Australia) 2026, Electricity Infrastructure, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data was filtered to Victoria and reprojected from GDA2020 for web display. It is not endorsed by Geoscience Australia, is indicative only, and is not a substitute for Dial Before You Dig.

The Victoria border used to select features comes from Natural Earth (public domain); it is not drawn on the map. Base map tiles are (c) OpenStreetMap contributors.

Any new data source needs its own attribution check before it is published.

## Planned, not yet built

- A weather layer from the Bureau of Meteorology's regional reanalysis (a gridded reconstruction of past weather), for wind and solar resource.
- A PostGIS backend (PostgreSQL with a spatial extension) holding the network data, so the map can read from a database.
- The ABS state boundary in place of Natural Earth.
- Static hosting for the map (S3 with CloudFront, or GitHub Pages).

## Running it

Refresh the data (optional, since the files are committed; needs internet access):

```bash
pip install -r requirements.txt
python pull.py
```

Run the tests:

```bash
pytest
```

View the map. It must be served over HTTP, not opened as a file, because it loads the data with `fetch`:

```bash
python -m http.server
```

Then open <http://localhost:8000/map/>.
