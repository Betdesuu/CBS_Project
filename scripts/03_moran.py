"""03 - Global Moran's I ve LISA (yerel Moran) – log(TL/m²) üzerinde.
Ağırlık matrisi: k=8 en yakın komşu (satır standardize). Duyarlılık için k=5/12 ve
2 km mesafe bandı da raporlanır. 999 permütasyon.
"""
import json, os
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from libpysal.weights import KNN, DistanceBand
from esda.moran import Moran, Moran_Local

os.makedirs("outputs/figures", exist_ok=True)
d = pd.read_csv("outputs/regression_dataset.csv")
xy = d[["x_utm", "y_utm"]].values
y = d.log_unit.values
np.random.seed(42)

res = {}
for name, w in [("knn5", KNN(xy, k=5)), ("knn8", KNN(xy, k=8)), ("knn12", KNN(xy, k=12)),
                ("band2km", DistanceBand(xy, threshold=2000, binary=True, silence_warnings=True))]:
    w.transform = "r"
    mi = Moran(y, w, permutations=999)
    res[name] = {"I": round(mi.I, 4), "E[I]": round(mi.EI, 4), "z": round(mi.z_sim, 2),
                 "p_sim": mi.p_sim}
    if name == "knn8":
        W8, MI8 = w, mi
print(json.dumps(res, indent=1))

lisa = Moran_Local(y, W8, permutations=999, seed=42)
lab = {1: "HH", 2: "LH", 3: "LL", 4: "HL"}
d["lisa_Ii"] = lisa.Is
d["lisa_p"] = lisa.p_sim
d["lisa_kume"] = [lab[q] if p < 0.05 else "anlamsiz" for q, p in zip(lisa.q, lisa.p_sim)]
res["lisa_kume_sayilari"] = d.lisa_kume.value_counts().to_dict()
json.dump(res, open("outputs/moran_sonuclari.json", "w"), indent=1, ensure_ascii=False)

g = gpd.GeoDataFrame(d[["point_id", "mahalle", "imar_grup", "unit_tl_m2", "lisa_Ii", "lisa_p",
                        "lisa_kume"]],
                     geometry=gpd.points_from_xy(d.longitude, d.latitude), crs=4326)
g.to_file("outputs/lisa_kumeleri.geojson", driver="GeoJSON")

# --- şekiller
sinir = gpd.read_file("data/layers/nilufer_sinir.geojson")
renk = {"HH": "#d7191c", "LL": "#2c7bb6", "HL": "#fdae61", "LH": "#abd9e9", "anlamsiz": "#cccccc"}
fig, ax = plt.subplots(1, 2, figsize=(13, 6))
sinir.boundary.plot(ax=ax[0], color="k", lw=.6)
for k, c in renk.items():
    s = g[g.lisa_kume == k]
    s.plot(ax=ax[0], color=c, markersize=18, label=f"{k} ({len(s)})", edgecolor="k", lw=.2)
ax[0].legend(title="LISA (p<0.05)", loc="lower left", fontsize=8); ax[0].set_title("LISA kümeleri – log(TL/m²)")
ax[0].set_axis_off()
z = (y - y.mean()) / y.std(); lag = W8.sparse @ z
ax[1].scatter(z, lag, s=12, alpha=.7)
b = np.polyfit(z, lag, 1); xx = np.linspace(z.min(), z.max(), 10)
ax[1].plot(xx, b[0] * xx + b[1], "r"); ax[1].axhline(0, c="k", lw=.5); ax[1].axvline(0, c="k", lw=.5)
ax[1].set_xlabel("log(TL/m²) (standart)"); ax[1].set_ylabel("Mekânsal gecikme")
ax[1].set_title(f"Moran saçılım grafiği  I={MI8.I:.3f}, p={MI8.p_sim:.3f} (k=8)")
plt.tight_layout(); plt.savefig("outputs/figures/moran_lisa.png", dpi=150)
print(res["lisa_kume_sayilari"])
