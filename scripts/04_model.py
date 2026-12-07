"""04 - RF / XGBoost / LightGBM, mekânsal blok çapraz doğrulama, ayar (tuning), SHAP.
Hedef: log(TL/m²).  Değerlendirme: iç içe (nested) mekânsal CV
  dış döngü : 5 kat, 3 km × 3 km bloklar (GroupKFold)
  iç döngü  : 3 kat mekânsal blok, RandomizedSearchCV (25 deneme)
Karşılaştırma: aynı modellerin rastgele KFold sonucu (mekânsal sızıntının etkisi).
Çıktı: outputs/model_karsilastirma.csv, models/model_v1.joblib, SHAP şekilleri
"""
import json, os, time, warnings
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold, KFold, RandomizedSearchCV
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_percentage_error
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
import shap
warnings.filterwarnings("ignore")
os.makedirs("models", exist_ok=True); os.makedirs("outputs/figures", exist_ok=True)

SEED = 42
BLOK = 3000  # m
d = pd.read_csv("outputs/regression_dataset.csv")
fg = json.load(open("data/layers/feature_groups.json"))
FEATS = fg["ilan"] + fg["raster"]
X, y = d[FEATS], d.log_unit.values
blok = (d.x_utm // BLOK).astype(int).astype(str) + "_" + (d.y_utm // BLOK).astype(int).astype(str)
groups = pd.factorize(blok)[0]
print("örnek", len(d), "özellik", len(FEATS), "blok", len(set(groups)))

MODELS = {
    "RandomForest": (RandomForestRegressor(random_state=SEED, n_jobs=1), {
        "n_estimators": [300, 500], "max_depth": [None, 8, 12, 16],
        "min_samples_leaf": [1, 2, 4, 6], "max_features": [0.3, 0.5, 0.7, 1.0]}),
    "XGBoost": (XGBRegressor(random_state=SEED, n_jobs=1, verbosity=0), {
        "n_estimators": [300, 600, 900], "learning_rate": [0.02, 0.05, 0.1],
        "max_depth": [2, 3, 4, 6], "subsample": [0.6, 0.8, 1.0],
        "colsample_bytree": [0.5, 0.7, 1.0], "min_child_weight": [1, 3, 5],
        "reg_lambda": [1, 5, 10]}),
    "LightGBM": (LGBMRegressor(random_state=SEED, n_jobs=1, verbose=-1), {
        "n_estimators": [300, 600, 900], "learning_rate": [0.02, 0.05, 0.1],
        "num_leaves": [7, 15, 31], "min_child_samples": [5, 10, 20],
        "subsample": [0.7, 0.9, 1.0], "subsample_freq": [1],
        "colsample_bytree": [0.5, 0.7, 1.0], "reg_lambda": [0, 1, 5]}),
}

def metr(yt, yp):
    t, p = np.exp(yt), np.exp(yp)
    return {"R2_log": r2_score(yt, yp), "RMSE_log": mean_squared_error(yt, yp) ** .5,
            "R2_TL": r2_score(t, p), "RMSE_TL_m2": mean_squared_error(t, p) ** .5,
            "MAPE_%": 100 * mean_absolute_percentage_error(t, p)}

def tune(est, grid, Xt, yt, gt):
    rs = RandomizedSearchCV(est, grid, n_iter=15, cv=GroupKFold(3), random_state=SEED,
                            scoring="neg_root_mean_squared_error", n_jobs=-1)
    rs.fit(Xt, yt, groups=gt)
    return rs.best_estimator_, rs.best_params_

outer_sp = list(GroupKFold(5).split(X, y, groups))
outer_rnd = list(KFold(5, shuffle=True, random_state=SEED).split(X))
rows, oof = [], {}
base = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 20)))
for cvname, folds in [("mekansal_blok", outer_sp), ("rastgele", outer_rnd)]:
    p = np.zeros(len(y))
    for tr, te in folds:
        p[te] = base.fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
    rows.append({"model": "Ridge (temel)", "cv": cvname, **metr(y, p)})
    for name, (est, grid) in MODELS.items():
        t0 = time.time(); p = np.zeros(len(y))
        for tr, te in folds:
            m, _ = tune(est, grid, X.iloc[tr], y[tr], groups[tr])
            p[te] = m.predict(X.iloc[te])
        rows.append({"model": name, "cv": cvname, **metr(y, p)})
        if cvname == "mekansal_blok":
            oof[name] = p
        print(cvname, name, round(rows[-1]["R2_log"], 3), f"{time.time()-t0:.0f}s")

res = pd.DataFrame(rows).round(4)
res.to_csv("outputs/model_karsilastirma.csv", index=False)
print(res.to_string())

sp = res[res.cv == "mekansal_blok"].set_index("model")
best = sp.drop("Ridge (temel)").R2_log.idxmax()
print("EN İYİ:", best)

# --- nihai model: tüm veride mekânsal-CV ile ayarla, tüm veride eğit ---------
est, grid = MODELS[best]
final, params = tune(est, grid, X, y, groups)
pd.DataFrame({"point_id": d.point_id, "gercek_TL_m2": d.unit_tl_m2,
              "tahmin_TL_m2_cv": np.exp(oof[best]).round(0)}).to_csv(
    "outputs/cv_tahminleri.csv", index=False)
# CV kalıntılarına göre güven aralığı (log ölçekte %10-%90)
resid = y - oof[best]
meta = {"versiyon": "v1", "tarih": time.strftime("%Y-%m-%d"), "model": best,
        "parametreler": {k: (v if not isinstance(v, np.generic) else v.item())
                         for k, v in params.items()},
        "ozellikler": FEATS, "n_egitim": int(len(d)), "blok_m": BLOK,
        "cv_mekansal": sp.loc[best].to_dict(),
        "resid_q10": float(np.quantile(resid, .1)), "resid_q90": float(np.quantile(resid, .9)),
        "smearing": float(np.mean(np.exp(resid)))}
joblib.dump({"model": final, "meta": meta}, "models/model_v1.joblib")
json.dump(meta, open("models/model_v1.json", "w"), indent=1, ensure_ascii=False)

# --- gözlenen vs tahmin
fig, ax = plt.subplots(figsize=(5.5, 5.5))
ax.scatter(np.exp(y), np.exp(oof[best]), s=12, alpha=.7)
lim = [400, 1.2e5]; ax.plot(lim, lim, "r--"); ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel("Gerçek (TL/m²)"); ax.set_ylabel("Tahmin – mekânsal CV (TL/m²)")
ax.set_title(f"{best}: R²(log)={sp.loc[best].R2_log:.2f}, MAPE=%{sp.loc[best]['MAPE_%']:.0f}")
plt.tight_layout(); plt.savefig("outputs/figures/gercek_vs_tahmin.png", dpi=150); plt.close()

# --- SHAP
expl = shap.TreeExplainer(final)
sv = expl.shap_values(X)
imp = pd.DataFrame({"ozellik": FEATS, "ortalama_abs_SHAP": np.abs(sv).mean(0)}).sort_values(
    "ortalama_abs_SHAP", ascending=False)
imp.round(4).to_csv("outputs/shap_onem.csv", index=False)
shap.summary_plot(sv, X, show=False, max_display=15)
plt.title(f"SHAP – {best} (log TL/m²)"); plt.tight_layout()
plt.savefig("outputs/figures/shap_ozet.png", dpi=150, bbox_inches="tight"); plt.close()
shap.summary_plot(sv, X, plot_type="bar", show=False, max_display=15)
plt.tight_layout(); plt.savefig("outputs/figures/shap_bar.png", dpi=150, bbox_inches="tight")
plt.close()
top = imp.ozellik.iloc[:4].tolist()
fig, axs = plt.subplots(1, 4, figsize=(18, 4))
for a, f in zip(axs, top):
    shap.dependence_plot(f, sv, X, ax=a, show=False, interaction_index=None)
plt.tight_layout(); plt.savefig("outputs/figures/shap_bagimlilik.png", dpi=130); plt.close()
print(imp.head(12).to_string())
