"""01 - Birleşik ilan tablosunu oluşturur, temizlik kurallarını uygular.
Girdi : data/ilanlar_ham.csv (iki toplayıcının birleşik tablosu)
        ilanlar.csv (1. bölüm; birleşikte eksik kalan 6 ilan buradan eklenir)
Çıktı : data/ilanlar_tum.csv       (tüm ilanlar + durum/sebep sütunları)
        data/ilanlar_temiz.csv     (modele girecek ilanlar)
        outputs/value_points.*     (GeoJSON, GPKG, SHP, CSV)
"""
import re
import numpy as np, pandas as pd, geopandas as gpd

ham = pd.read_csv("data/ilanlar_ham.csv", dtype={"ilan_no": str})
b1 = pd.read_csv("ilanlar.csv", dtype={"ilan_no": str})

# --- birleşikte eksik kalan ilanlar (koordinatı komşu parselden düzeltilmiş 5 ilan + 1 sağlam ilan)
KARAR = pd.read_csv("data/temizlik_kararlari_ozel.csv", dtype={"ilan_no": str})  # özel dosya (ilan no içerir)
EKLE = KARAR.loc[KARAR.karar == "EKLE", "ilan_no"].tolist()
add = b1[b1.ilan_no.isin(EKLE)].copy()
add["mahalle"] = add["not"].str.extract(r"^(.+?) Mh\.")[0]
add["ilan_tarihi"] = pd.to_datetime(add.ilan_tarihi).dt.strftime("%d.%m.%Y")
add = add.rename(columns={"kaks": "emsal", "ada": "ada_no", "parsel": "parsel_no",
                          "koordinat_kaynagi": "koord_kaynak"})
add["koord_kaynak"] = np.where(add["not"].str.contains("Eski kullanıcı koordinatı"),
                               "yaklasik_komsu_parsel", "ilan_haritasi")
add["toplama_tarihi"] = add["ilan_tarihi"]
add["toplayan"] = ham.toplayan.iloc[0]
add["not"] = "[bolum1] " + add["not"]
df = pd.concat([ham, add[ham.columns]], ignore_index=True)
assert not df.ilan_no.duplicated().any()

df["unit_tl_m2"] = (df.fiyat_tl / df.m2).round(2)

# --- temizlik kuralları ---------------------------------------------------
SEBEP = {}
def isaretle(nos, s):
    for n in nos:
        SEBEP.setdefault(n, s)

for r in KARAR[KARAR.karar != "EKLE"].itertuples():
    isaretle([r.ilan_no], r.karar)
for n in df.loc[df.m2 < 100, "ilan_no"]:
    isaretle([n], "çok küçük hisse/parsel (<100 m²)")

df["durum"] = np.where(df.ilan_no.isin(SEBEP), "cikarildi", "model")
df["cikarma_sebebi"] = df.ilan_no.map(SEBEP).fillna("")

# --- istatistiksel kontrol: imar grubunda log(birim fiyat) için 3*IQR -----
GRUP = {"Tarla": "tarim", "Bağ & Bahçe": "tarim", "Arazi": "tarim", "Tarla + Bağ": "tarim",
        "Konut": "konut", "Villa": "konut", "Toplu Konut": "konut",
        "Ticari": "ticari", "Ticari + Konut": "ticari", "Turizm + Ticari": "ticari",
        "Sanayi": "sanayi", "Depo & Antrepo": "sanayi",
        "Eğitim": "kamu", "Sağlık": "kamu", "Spor Alanı": "kamu"}
df["imar_grup"] = df.imar_durumu.map(GRUP)
assert df.imar_grup.notna().all(), df[df.imar_grup.isna()].imar_durumu.unique()
m = df.durum == "model"
lu = np.log(df.unit_tl_m2)
for gname, idx in df[m].groupby("imar_grup").groups.items():
    q1, q3 = lu[idx].quantile([.25, .75]); iqr = q3 - q1
    out = [i for i in idx if lu[i] < q1 - 3 * iqr or lu[i] > q3 + 3 * iqr]
    for i in out:
        df.loc[i, ["durum", "cikarma_sebebi"]] = ["cikarildi", "istatistiksel aykırı (3×IQR)"]

df.to_csv("data/ilanlar_tum.csv", index=False)
t = df[df.durum == "model"].copy()
t.to_csv("data/ilanlar_temiz.csv", index=False)

# --- value_points: yayımlanacak katman (URL ve ilan no YOK) ---------------
t = t.reset_index(drop=True)
t["point_id"] = [f"P{i+1:03d}" for i in range(len(t))]
vp = t[["point_id", "mahalle", "imar_durumu", "imar_grup", "m2", "fiyat_tl",
        "unit_tl_m2", "tapu_durumu", "latitude", "longitude", "koord_kaynak"]]
g = gpd.GeoDataFrame(vp, geometry=gpd.points_from_xy(vp.longitude, vp.latitude), crs=4326)
import os; os.makedirs("outputs/value_points_shp", exist_ok=True)
g.to_file("outputs/value_points.geojson", driver="GeoJSON")
g.to_file("outputs/value_points.gpkg", layer="value_points", driver="GPKG")
g.rename(columns={"imar_durumu": "imar", "imar_grup": "imar_grp", "unit_tl_m2": "unit_m2",
                  "tapu_durumu": "tapu", "koord_kaynak": "koord_src"}
         ).to_file("outputs/value_points_shp/value_points.shp", encoding="utf-8")
vp.to_csv("outputs/value_points.csv", index=False)
t[["ilan_no", "point_id"]].to_csv("data/eslestirme_ozel.csv", index=False)  # özel: rapor eki

print("toplam", len(df), "| model", (df.durum == "model").sum(), "| çıkarılan",
      (df.durum != "model").sum())
print(df[df.durum != "model"].cikarma_sebebi.value_counts().to_string())
print(t.imar_grup.value_counts().to_string())
