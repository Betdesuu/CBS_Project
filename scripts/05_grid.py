"""05 - 30 m ızgarada fiyat tahmini ve fiyat endeksi (medyan = 100).
İki referans senaryo için yüzey üretilir (ilan özellikleri sabit, konum değişir):
  tarim : 1000 m², müstakil tapu, tarım (Tarla/Bağ), emsal 0.05
  konut : 500 m², müstakil tapu, konut imarlı, emsal 0.60
Çıktı: outputs/grid/fiyat_<senaryo>_30m.tif, endeks_<senaryo>_30m.tif,
       app/data/ altına web için 4326 PNG katmanları
"""
import json, os, sys
import numpy as np, joblib, rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import cm, colors

MODEL = sys.argv[1] if len(sys.argv) > 1 else "models/model_v1.joblib"
os.makedirs("outputs/grid", exist_ok=True); os.makedirs("app/data", exist_ok=True)
bundle = joblib.load(MODEL); model, meta = bundle["model"], bundle["meta"]
FEATS = meta["ozellikler"]

st = rasterio.open("data/layers/features_stack.tif")
names = list(st.descriptions)
mask = rasterio.open("data/layers/nilufer_mask.tif").read(1).astype(bool)
arr = st.read()                                   # (bands, H, W)
valid = mask & np.all(np.isfinite(arr), axis=0)
R = arr[:, valid].T                               # (n, bands)
print("ızgara hücresi:", valid.sum())

SENARYO = {
    "tarim": dict(log_m2=np.log(1000), hisseli=0, kooperatif=0, sahibinden=0, imar_konut=0,
                  imar_ticari=0, imar_sanayi=0, emsal_num=0.05),
    "konut": dict(log_m2=np.log(500), hisseli=0, kooperatif=0, sahibinden=0, imar_konut=1,
                  imar_ticari=0, imar_sanayi=0, emsal_num=0.60),
}
import pandas as pd
istat = {}
for sname, ilan in SENARYO.items():
    X = pd.DataFrame(R, columns=names)
    for k, v in ilan.items():
        X[k] = v
    pred = np.exp(model.predict(X[FEATS])) * meta["smearing"]
    out = np.full(mask.shape, np.nan, "float32"); out[valid] = pred
    med = float(np.nanmedian(pred))
    idx = (out / med * 100).astype("float32")
    istat[sname] = {"medyan_TL_m2": round(med), "p10": round(float(np.percentile(pred, 10))),
                    "p90": round(float(np.percentile(pred, 90)))}
    prof = st.profile.copy(); prof.update(count=1, dtype="float32", nodata=np.nan,
                                          compress="deflate")
    for nm, a in [(f"fiyat_{sname}_30m", out), (f"endeks_{sname}_30m", idx)]:
        with rasterio.open(f"outputs/grid/{nm}.tif", "w", **prof) as d:
            d.write(a, 1)
    # web katmanı: EPSG:4326'ya çevir, renklendir, PNG
    tr, w, h = calculate_default_transform(st.crs, "EPSG:4326", st.width, st.height, *st.bounds)
    dst = np.full((h, w), np.nan, "float32")
    reproject(idx, dst, src_transform=st.transform, src_crs=st.crs, dst_transform=tr,
              dst_crs="EPSG:4326", resampling=Resampling.bilinear, src_nodata=np.nan,
              dst_nodata=np.nan)
    norm = colors.LogNorm(vmin=25, vmax=400)
    rgba = matplotlib.colormaps["RdYlGn_r"](norm(np.clip(dst, 25, 400)))
    rgba[..., 3] = np.where(np.isfinite(dst), 0.75, 0)
    plt.imsave(f"app/data/endeks_{sname}.png", rgba)
    b = rasterio.transform.array_bounds(h, w, tr)   # (west, south, east, north)
    istat[sname]["bounds"] = [[b[1], b[0]], [b[3], b[2]]]  # folium: [[S, W], [N, E]]
    # rapor şekli
    fig, ax = plt.subplots(figsize=(8, 6.5))
    im = ax.imshow(idx, cmap="RdYlGn_r", norm=norm)
    plt.colorbar(im, ax=ax, label="Fiyat endeksi (Nilüfer medyanı = 100)", shrink=.8)
    ax.set_title(f"30 m tahmin – {sname} senaryosu (medyan {med:,.0f} TL/m²)")
    ax.set_axis_off(); plt.tight_layout()
    plt.savefig(f"outputs/figures/grid_{sname}.png", dpi=140); plt.close()
json.dump(istat, open("app/data/grid_istatistik.json", "w"), indent=1)
print(json.dumps(istat, indent=1))
