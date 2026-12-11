"""06 - Uygulamanın kullandığı tüm katmanları app/data altına hazırlar.
Uygulama çalışırken hiçbir dış API / harita sunucusu çağırmaz: altlık harita da
kendi Sentinel-2 görüntümüzden üretilen bir JPEG'dir.
"""
import json, os, shutil
import numpy as np, rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from PIL import Image

A = "app/data"; os.makedirs(A, exist_ok=True); os.makedirs("app/models", exist_ok=True)
os.makedirs(f"{A}/indir", exist_ok=True)

# --- altlık: Sentinel-2 RGB -> EPSG:4326, ilçe çevresine kırp, 8 bit JPEG
stack = rasterio.open("data/layers/features_stack.tif")
with rasterio.open("data/gee/nilufer_s2_rgb_20m.tif") as s:
    W0, S0, E0, N0 = rasterio.warp.transform_bounds(stack.crs, "EPSG:4326", *stack.bounds)
    tr, w, h = calculate_default_transform(s.crs, "EPSG:4326", s.width, s.height, *s.bounds)
    dst = np.zeros((3, h, w), "float32")
    for b in range(3):
        reproject(rasterio.band(s, b + 1), dst[b], dst_transform=tr, dst_crs="EPSG:4326",
                  resampling=Resampling.bilinear)
    col0, row0 = ~tr * (W0, N0); col1, row1 = ~tr * (E0, S0)
    r0, r1, c0, c1 = int(row0), int(np.ceil(row1)), int(col0), int(np.ceil(col1))
    img = dst[:, r0:r1, c0:c1]
    lo, hi = np.percentile(img[img > 0], [2, 98])
    img = np.clip((img - lo) / (hi - lo), 0, 1) ** 0.9
    im = Image.fromarray((img.transpose(1, 2, 0) * 255).astype("uint8"))
    im.thumbnail((2000, 2000)); im.save(f"{A}/s2_altlik.jpg", quality=85)
    wb, nb = tr * (c0, r0); eb, sb = tr * (c1, r1)
    json.dump({"bounds": [[sb, wb], [nb, eb]], "kaynak": "Sentinel-2 L2A medyan, 2026-06-02/2026-09-25"},
              open(f"{A}/s2_altlik.json", "w"))

# --- mahalle bazında endeks (zonal istatistik)
import geopandas as gpd, pandas as pd
from rasterio import features as rfeat
mah = gpd.read_file("data/layers/mahalleler.geojson").to_crs(stack.crs).reset_index(drop=True)
zon = rfeat.rasterize([(g, i + 1) for i, g in enumerate(mah.geometry)], out_shape=stack.shape,
                      transform=stack.transform, fill=0, dtype="int32")
rows = []
for sen in ["tarim", "konut"]:
    e = rasterio.open(f"outputs/grid/endeks_{sen}_30m.tif").read(1)
    f = rasterio.open(f"outputs/grid/fiyat_{sen}_30m.tif").read(1)
    for i, ad in enumerate(mah.name):
        sel = (zon == i + 1) & np.isfinite(e)
        if sel.sum() > 20:
            rows.append({"senaryo": sen, "mahalle": ad.replace(" Mahallesi", ""),
                         "endeks_medyan": np.median(e[sel]), "TL_m2_medyan": np.median(f[sel]),
                         "alan_km2": sel.sum() * 900 / 1e6})
pd.DataFrame(rows).round(1).to_csv(f"{A}/mahalle_endeks.csv", index=False)
shutil.copy("outputs/cv_tahminleri.csv", A)

# --- özellik rasterı: GitHub tarayıcı sınırı (25 MB) için 3 parçaya bölünür
nm = list(stack.descriptions); arr = stack.read(); prof = stack.profile.copy()
for i, (b0, b1) in enumerate([(0, 10), (10, 19), (19, len(nm))], 1):
    q = prof.copy(); q.update(count=b1 - b0)
    with rasterio.open(f"{A}/features_stack_{i}.tif", "w", **q) as d:
        d.write(arr[b0:b1])
        for j in range(b1 - b0):
            d.set_band_description(j + 1, nm[b0 + j])

# --- kopyalanacaklar
for f in ["data/layers/nilufer_mask.tif",
          "data/layers/nilufer_sinir.geojson", "data/layers/mahalleler.geojson",
          "data/layers/feature_groups.json", "outputs/value_points.geojson",
          "outputs/regression_dataset.csv"]:
    shutil.copy(f, A)
for f in ["models/model_v1.joblib", "models/model_v1.json"]:
    shutil.copy(f, "app/models")
reg = {"aktif": "v1", "versiyonlar": [json.load(open("models/model_v1.json"))]}
json.dump(reg, open("app/models/registry.json", "w"), indent=1, ensure_ascii=False)
for f in ["outputs/value_points.csv", "outputs/value_points.gpkg", "outputs/regression_dataset.csv",
          "outputs/model_karsilastirma.csv", "outputs/shap_onem.csv", "outputs/moran_sonuclari.json",
          "outputs/lisa_kumeleri.geojson", "outputs/grid/endeks_tarim_30m.tif",
          "outputs/grid/endeks_konut_30m.tif", "outputs/grid/fiyat_tarim_30m.tif",
          "outputs/grid/fiyat_konut_30m.tif", "data_dictionary.md"]:
    if os.path.exists(f):
        shutil.copy(f, f"{A}/indir")
for f in os.listdir("outputs/figures"):
    shutil.copy(f"outputs/figures/{f}", f"{A}/indir")
print(sorted(os.listdir(A)))
