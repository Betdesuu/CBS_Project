"""02 - Özellik rasterlarını (30 m) üretir ve ilan noktalarında örnekler.
Tüm katmanlar GEE çıktısıyla aynı 30 m UTM-35N ızgarasında olur; böylece
hem eğitim noktaları hem de 30 m tahmin ızgarası aynı değerleri kullanır.
Çıktı: data/layers/features_stack.tif, data/layers/nilufer_mask.tif,
       outputs/regression_dataset.csv
"""
import os, json
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio import features as rfeat
from scipy import ndimage
from shapely.geometry import Point

os.makedirs("data/layers", exist_ok=True)
src = rasterio.open("data/gee/nilufer_features_30m.tif")
prof, T, H, W = src.profile, src.transform, src.height, src.width
gee = {d: src.read(i + 1).astype("float32") for i, d in enumerate(src.descriptions)}
CRS = src.crs
PIX = 30.0

# ---------------- OSM katmanları -----------------------------------------
osm = gpd.read_file("data/osm/nilufer_osm.geojson").to_crs(CRS)
def sel(**kw):
    m = np.zeros(len(osm), bool)
    for col, vals in kw.items():
        if col in osm:
            m |= osm[col].isin(vals if isinstance(vals, list) else [vals]).fillna(False).values
    return osm[m]

LAYERS = {
    "dist_okul":      sel(amenity=["school", "kindergarten"]),
    "dist_universite": sel(amenity=["university", "college"]),
    "dist_hastane":   sel(amenity=["hospital", "clinic"]),
    "dist_market":    sel(shop=["supermarket", "mall"]),
    "dist_avm":       sel(shop="mall"),
    "dist_durak":     sel(highway="bus_stop"),
    "dist_rayli":     sel(railway="station"),
    "dist_otoyol":    sel(highway=["motorway", "trunk"]),
    "dist_anayol":    sel(highway=["motorway", "trunk", "primary", "secondary"]),
    "dist_sanayi":    sel(landuse="industrial"),
    "dist_su":        sel(natural="water", waterway="river"),
    "dist_park":      sel(leisure="park"),
}

def dist_raster(gdf):
    shapes = [(geom, 1) for geom in gdf.geometry if geom is not None and not geom.is_empty]
    r = rfeat.rasterize(shapes, out_shape=(H, W), transform=T, fill=0, all_touched=True,
                        dtype="uint8")
    return (ndimage.distance_transform_edt(r == 0) * PIX).astype("float32")

stack = {}
for k, g in LAYERS.items():
    stack[k] = dist_raster(g)
    print(k, len(g))

# Bursa kent merkezi (Heykel) – sabit nokta, öklid mesafe
heykel = gpd.GeoSeries([Point(29.0617, 40.1833)], crs=4326).to_crs(CRS)[0]
cols, rows = np.meshgrid(np.arange(W), np.arange(H))
xs = T.c + (cols + .5) * T.a; ys = T.f + (rows + .5) * T.e
stack["dist_merkez"] = np.hypot(xs - heykel.x, ys - heykel.y).astype("float32")

# ---------------- GEE katmanları + komşuluk (≈500 m) ortalamaları --------
for k in ["ndvi", "ndbi", "mndwi", "nightlight", "elevation", "slope", "built_2020",
          "built_change"]:
    stack[k] = gee[k]
def focal(a, size=17):                      # 17 × 30 m ≈ 510 m pencere
    v = np.nan_to_num(a); w = np.isfinite(a).astype("float32")
    return (ndimage.uniform_filter(v, size) / np.maximum(ndimage.uniform_filter(w, size), 1e-6)
            ).astype("float32")
stack["ndvi_500m"] = focal(gee["ndvi"])
stack["built_500m"] = focal(gee["built_2020"])
stack["nightlight_500m"] = focal(gee["nightlight"])
lc = gee["landcover"]
stack["lc_yapi"] = (lc == 50).astype("float32")      # WorldCover: built-up
stack["lc_tarim"] = (lc == 40).astype("float32")     # cropland
stack["lc_agac"] = (lc == 10).astype("float32")      # tree cover
stack["yapi_orani_500m"] = focal(stack["lc_yapi"])
nan = ~np.isfinite(gee["ndvi"])
for k in stack:
    stack[k][nan] = np.nan

names = list(stack)
# boyutu küçültmek için yuvarla (mesafe 1 m, indeksler 0.001) – eğitim ve uygulama aynı değerleri kullanır
for k in names:
    dec = 0 if (k.startswith("dist") or k in ("elevation", "built_2020", "built_change",
                                              "built_500m")) else 3
    stack[k] = np.round(stack[k], dec).astype("float32")

# İlçe maskesi + ilçe çevresine (1.2 km pay) kırpma penceresi
nil = osm[(osm.admin_level == "6") & (osm.name == "Nilüfer")]
mask = rfeat.rasterize([(g, 1) for g in nil.geometry], out_shape=(H, W), transform=T,
                       fill=0, dtype="uint8")
rr_, cc_ = np.where(mask > 0); PAD = 40
r0, r1 = max(rr_.min() - PAD, 0), min(rr_.max() + PAD, H)
c0, c1 = max(cc_.min() - PAD, 0), min(cc_.max() + PAD, W)
from rasterio.windows import Window
win = Window(c0, r0, c1 - c0, r1 - r0); WT = rasterio.windows.transform(win, T)
p = prof.copy(); p.update(count=len(names), dtype="float32", nodata=np.nan, height=r1 - r0,
                          width=c1 - c0, transform=WT, compress="zstd", zstd_level=15,
                          predictor=3, tiled=True, blockxsize=256, blockysize=256)
with rasterio.open("data/layers/features_stack.tif", "w", **p) as dst:
    for i, k in enumerate(names):
        dst.write(stack[k][r0:r1, c0:c1], i + 1); dst.set_band_description(i + 1, k)
json.dump(names, open("data/layers/feature_names.json", "w"))
mp = p.copy(); mp.update(count=1, dtype="uint8", nodata=0, predictor=2)
with rasterio.open("data/layers/nilufer_mask.tif", "w", **mp) as dst:
    dst.write(mask[r0:r1, c0:c1], 1)
nil.to_crs(4326)[["name", "geometry"]].to_file("data/layers/nilufer_sinir.geojson",
                                               driver="GeoJSON")
mah = osm[(osm.admin_level == "8")]
mah = mah[mah.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
mah = mah[mah.intersects(nil.geometry.union_all().buffer(-200))]
mah.to_crs(4326)[["name", "geometry"]].to_file("data/layers/mahalleler.geojson",
                                               driver="GeoJSON")

# ---------------- noktalarda örnekleme -> regression_dataset -------------
t = pd.read_csv("data/ilanlar_temiz.csv", dtype={"ilan_no": str})
pid = pd.read_csv("data/eslestirme_ozel.csv", dtype={"ilan_no": str})
t = t.merge(pid, on="ilan_no")
g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.longitude, t.latitude), crs=4326).to_crs(CRS)
rr, cc = rasterio.transform.rowcol(T, g.geometry.x.values, g.geometry.y.values)
for k in names:
    t[k] = stack[k][rr, cc]
t["x_utm"], t["y_utm"] = g.geometry.x.values, g.geometry.y.values

# ilan özellikleri
t["log_m2"] = np.log(t.m2)
t["hisseli"] = t.tapu_durumu.str.contains("Hisseli").astype(int)
t["kooperatif"] = t.tapu_durumu.str.contains("Kooperatif").astype(int)
t["sahibinden"] = (t.kimden == "Sahibinden").astype(int)
for gname in ["konut", "ticari", "sanayi"]:
    t[f"imar_{gname}"] = (t.imar_grup == gname).astype(int)
t["emsal_num"] = pd.to_numeric(t.emsal, errors="coerce")
t["emsal_num"] = t.emsal_num.fillna(t.imar_grup.map({"tarim": 0.05})).fillna(
    t.groupby("imar_grup").emsal_num.transform("median"))
t["log_unit"] = np.log(t.unit_tl_m2)

ILAN = ["log_m2", "hisseli", "kooperatif", "sahibinden", "imar_konut", "imar_ticari",
        "imar_sanayi", "emsal_num"]
out = t[["point_id", "mahalle", "imar_grup", "unit_tl_m2", "log_unit", "latitude",
         "longitude", "x_utm", "y_utm"] + ILAN + names]
out.to_csv("outputs/regression_dataset.csv", index=False)
json.dump({"ilan": ILAN, "raster": names}, open("data/layers/feature_groups.json", "w"))
print(out.shape, "NaN:", int(out[ILAN + names].isna().sum().sum()))
