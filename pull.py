import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import requests

BASE = "https://services.ga.gov.au/gis/rest/services/Electricity_Infrastructure/MapServer"
LAYERS = {"substations": 0, "power_lines": 2}
BOX = "140.9,-39.3,150.1,-33.9"
STATES_URL = "https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_1_states_provinces.zip"
OUT = Path("data")


def pull(layer_id):
    r = requests.get(
        f"{BASE}/{layer_id}/query",
        params={
            "where": "1=1",
            "geometry": BOX,
            "geometryType": "esriGeometryEnvelope",
            "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "*",
            "outSR": 4326,
            "f": "geojson",
        },
    )
    gdf = gpd.GeoDataFrame.from_features(r.json()["features"], crs="EPSG:4326")
    return gdf[[c for c in gdf.columns if "(" not in c]]


au = gpd.read_file(STATES_URL).query("admin == 'Australia'")
vic = au[au["name"] == "Victoria"].geometry.union_all()

OUT.mkdir(exist_ok=True)
data = {}

# pulls layers from GA and decides whether each line/substation is at least partly in VIC
for name, layer_id in LAYERS.items():
    gdf = pull(layer_id)
    keep = gdf[(gdf["state"] == "VIC") | gdf.intersects(vic)]
    keep.to_file(OUT / f"{name}_vic.geojson", driver="GeoJSON")
    data[name] = keep
    print(f"{name}: {len(gdf)} in box, {len(keep)} kept, {(keep['state'] != 'VIC').sum()} tagged other states")

pulled_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
(OUT / "pull_info.json").write_text(json.dumps({"pulled_utc": pulled_utc, "source": BASE}))

print(data["power_lines"].query("state != 'VIC'")[["feature_name", "state", "capacity_kv"]])
print(data["substations"].query("state != 'VIC'")[["feature_name", "state", "voltage_kv"]])
