"""02b - value_points katmanını TÜM özniteliklerle yeniden yazar (ödev: value_points.gpkg/.shp
tüm öznitelikleri içermeli). İlan no ve URL yayımlanmaz; tarih, fiyat, m², imar, koordinat yayımlanır.
Çıktı: outputs/value_points.{gpkg,geojson,csv}, outputs/value_points_shp/value_points.shp
"""
import os, json
import pandas as pd, geopandas as gpd

t = pd.read_csv("data/ilanlar_temiz.csv", dtype={"ilan_no": str})
pid = pd.read_csv("data/eslestirme_ozel.csv", dtype={"ilan_no": str})
t = t.merge(pid, on="ilan_no")
r = pd.read_csv("outputs/regression_dataset.csv")
fg = json.load(open("data/layers/feature_groups.json"))
base = t[["point_id", "ilan_tarihi", "mahalle", "imar_durumu", "m2", "fiyat_tl", "emsal",
          "gabari", "tapu_durumu", "kimden", "koord_kaynak"]]
vp = base.merge(r[["point_id", "imar_grup", "unit_tl_m2", "log_unit", "latitude", "longitude",
                   "x_utm", "y_utm"] + fg["ilan"] + fg["raster"]], on="point_id")
vp = vp.sort_values("point_id").reset_index(drop=True)
g = gpd.GeoDataFrame(vp, geometry=gpd.points_from_xy(vp.longitude, vp.latitude), crs=4326)
os.makedirs("outputs/value_points_shp", exist_ok=True)
g.to_file("outputs/value_points.gpkg", layer="value_points", driver="GPKG")
g.to_file("outputs/value_points.geojson", driver="GeoJSON")
vp.to_csv("outputs/value_points.csv", index=False)
# Shapefile alan adları en çok 10 karakter: kısaltma tablosu data_dictionary'de
kis = {c: c[:10] for c in vp.columns}
kis.update({"imar_durumu": "imar", "tapu_durumu": "tapu", "koord_kaynak": "koord_src",
            "ilan_tarihi": "tarih", "unit_tl_m2": "unit_m2", "nightlight_500m": "night_500",
            "yapi_orani_500m": "yapi_500", "dist_universite": "d_univ", "dist_hastane": "d_hast",
            "dist_market": "d_market", "dist_durak": "d_durak", "dist_rayli": "d_rayli",
            "dist_otoyol": "d_otoyol", "dist_anayol": "d_anayol", "dist_sanayi": "d_sanayi",
            "dist_su": "d_su", "dist_park": "d_park", "dist_merkez": "d_merkez",
            "dist_okul": "d_okul", "dist_avm": "d_avm", "built_change": "built_chg",
            "built_2020": "built_20", "built_500m": "built_500", "ndvi_500m": "ndvi_500",
            "imar_konut": "i_konut", "imar_ticari": "i_ticari", "imar_sanayi": "i_sanayi",
            "kooperatif": "koop", "sahibinden": "sahibind", "emsal_num": "emsal_num",
            "elevation": "elev", "landcover": "lc"})
assert len(set(kis.values())) == len(kis), "kısaltma çakışması"
g.rename(columns=kis).to_file("outputs/value_points_shp/value_points.shp", encoding="utf-8")
json.dump(kis, open("outputs/value_points_shp/alan_adlari.json", "w"), ensure_ascii=False, indent=1)
print(vp.shape, list(vp.columns)[:12])
