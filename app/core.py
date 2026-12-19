"""Uygulamanın ortak işlevleri: veri/model yükleme, nokta tahmini, doğrulama, yeniden eğitim."""
import json, time
from pathlib import Path
import numpy as np, pandas as pd, joblib, rasterio
import streamlit as st
from pyproj import Transformer

ROOT = Path(__file__).parent
DATA, MODELS = ROOT / "data", ROOT / "models"
CFG = json.load(open(ROOT / "config.json", encoding="utf-8"))

IMAR_GRUP = {"Tarla": "tarim", "Bağ & Bahçe": "tarim", "Arazi": "tarim", "Tarla + Bağ": "tarim",
             "Konut": "konut", "Villa": "konut", "Toplu Konut": "konut",
             "Ticari": "ticari", "Ticari + Konut": "ticari", "Turizm + Ticari": "ticari",
             "Sanayi": "sanayi", "Depo & Antrepo": "sanayi"}
TAPU = ["Müstakil Tapulu", "Hisseli Tapu", "Kooperatif Hisseli Tapu"]
KIMDEN = ["Emlak Ofisinden", "Sahibinden"]
EMSAL_VARSAYILAN = {"tarim": 0.05, "konut": 0.60, "ticari": 1.00, "sanayi": 1.00}
ADIL_BANT = 0.15


# ---------------------------------------------------------------- arayüz parçaları
def sayfa_ust(baslik):
    st.set_page_config(page_title=f"{baslik} | Nilüfer Arsa Değerleme", page_icon="🗺️",
                       layout="wide")
    st.title(baslik)
    with st.sidebar:
        st.markdown(f"**{CFG['proje']}**")
        st.caption(CFG["ders"])
        st.markdown("**Ekip**")
        for u in CFG["ekip"]:
            st.markdown(f"- {u}")
        st.caption(f"Danışman: {CFG['danisman']}")
        aktif = registry()["aktif"]
        st.caption(f"Aktif model: **{aktif}**")


def sayfa_alt():
    st.divider()
    st.caption("⚠️ **Sorumluluk reddi:** " + CFG["sorumluluk_reddi"])
    st.caption(" · ".join(CFG["ekip"]) + f" — {CFG['ders']}")


def tl(x):
    return f"{x:,.0f}".replace(",", ".") + " TL"


# ---------------------------------------------------------------- veri / model
@st.cache_resource
def stack():
    """Özellik rasterı GitHub'ın tarayıcı yükleme sınırı (25 MB) için 3 parçada tutulur."""
    parcalar = [rasterio.open(f) for f in sorted(DATA.glob("features_stack_*.tif"))]
    arr = np.concatenate([p.read() for p in parcalar], axis=0)
    names = [d for p in parcalar for d in p.descriptions]
    return parcalar[0], arr, names


@st.cache_resource
def maske():
    return rasterio.open(DATA / "nilufer_mask.tif").read(1)


@st.cache_resource
def _tf():
    return Transformer.from_crs("EPSG:4326", stack()[0].crs, always_xy=True)


def registry():
    return json.load(open(MODELS / "registry.json", encoding="utf-8"))


@st.cache_resource
def model_yukle(versiyon):
    """Önce joblib paketi; kurulu kütüphane sürümü farklı olduğu için açılamazsa
    XGBoost'un sürümden bağımsız JSON model dosyası + meta veriden yeniden kurulur."""
    try:
        return joblib.load(MODELS / f"model_{versiyon}.joblib")
    except Exception:
        from xgboost import XGBRegressor
        meta = json.load(open(MODELS / f"model_{versiyon}.json", encoding="utf-8"))
        m = XGBRegressor(random_state=42, n_jobs=1, verbosity=0, **meta["parametreler"])
        m.load_model(MODELS / f"model_{versiyon}_xgb.json")
        return {"model": m, "meta": meta}


def aktif_model():
    return model_yukle(registry()["aktif"])


@st.cache_data
def value_points():
    import geopandas as gpd
    return gpd.read_file(DATA / "value_points.geojson")


@st.cache_data
def geojson(ad):
    return json.load(open(DATA / ad, encoding="utf-8"))


def raster_ozellik(lats, lons):
    """Noktalardaki 30 m özellik değerleri. İlçe dışı/boş hücre için NaN satırı + içeride bilgisi."""
    s, arr, names = stack(); m = maske()
    x, y = _tf().transform(np.asarray(lons, float), np.asarray(lats, float))
    rows, cols = rasterio.transform.rowcol(s.transform, x, y)
    rows, cols = np.atleast_1d(rows), np.atleast_1d(cols)
    ok = (rows >= 0) & (rows < s.height) & (cols >= 0) & (cols < s.width)
    vals = np.full((len(rows), len(names)), np.nan, "float32")
    vals[ok] = arr[:, rows[ok], cols[ok]].T
    icerde = np.zeros(len(rows), bool); icerde[ok] = m[rows[ok], cols[ok]] > 0
    df = pd.DataFrame(vals, columns=names)
    df["x_utm"], df["y_utm"] = x, y
    return df, icerde


def ilan_ozellik(m2, imar, tapu, kimden, emsal=None):
    g = IMAR_GRUP[imar]
    e = emsal if (emsal is not None and not pd.isna(emsal) and emsal > 0) else EMSAL_VARSAYILAN[g]
    return {"log_m2": np.log(m2), "hisseli": int("Hisseli" in tapu),
            "kooperatif": int("Kooperatif" in tapu), "sahibinden": int(kimden == "Sahibinden"),
            "imar_konut": int(g == "konut"), "imar_ticari": int(g == "ticari"),
            "imar_sanayi": int(g == "sanayi"), "emsal_num": e}


def tahmin(lat, lon, m2, imar, tapu, kimden, emsal=None, bundle=None, degistir=None):
    """degistir: senaryo için raster özelliklerinin yeni değerleri, ör. {"dist_rayli": 350}."""
    bundle = bundle or aktif_model()
    model, meta = bundle["model"], bundle["meta"]
    R, icerde = raster_ozellik([lat], [lon])
    if not icerde[0] or R.drop(columns=["x_utm", "y_utm"]).isna().any(axis=None):
        return None
    if degistir:
        R = R.assign(**degistir)
    X = R.assign(**ilan_ozellik(m2, imar, tapu, kimden, emsal))[meta["ozellikler"]]
    lp = float(model.predict(X)[0])
    birim = np.exp(lp) * meta["smearing"]
    return {"birim": birim, "toplam": birim * m2,
            "alt": np.exp(lp + meta["resid_q10"]), "ust": np.exp(lp + meta["resid_q90"]),
            "endeks": birim / grid_ist()[("konut" if IMAR_GRUP[imar] != "tarim" else "tarim")][
                "medyan_TL_m2"] * 100,
            "X": X, "model": model}


def mesafe_m(lat1, lon1, lat2, lon2):
    """İki nokta arası UTM-35N düzleminde metre."""
    x1, y1 = _tf().transform(np.asarray(lon1, float), np.asarray(lat1, float))
    x2, y2 = _tf().transform(lon2, lat2)
    return np.hypot(np.asarray(x1) - x2, np.asarray(y1) - y2)


@st.cache_data
def deger_siniflari():
    """İlan noktaları + o ilanı görmemiş modelin (mekânsal CV) tahmini + değer sınıfı."""
    cv = pd.read_csv(DATA / "cv_tahminleri.csv")
    vp = pd.DataFrame(value_points().drop(columns="geometry")).merge(cv, on="point_id")
    vp["fark_%"] = (vp.gercek_TL_m2 / vp.tahmin_TL_m2_cv - 1) * 100
    vp["deger_sinifi"] = pd.cut(vp["fark_%"], [-1e9, -100 * ADIL_BANT, 100 * ADIL_BANT, 1e9],
                                labels=["UCUZ", "MAKUL", "PAHALI"]).astype(str)
    return vp


def endeks_haritasi(bundle, ad):
    """Verilen modelle 30 m ızgarada tarım senaryosu endeksini üretir (PNG + medyan).
    Yeniden eğitimden sonra 'güncellenmiş harita' için kullanılır."""
    import matplotlib, rasterio.warp as rw
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    s, arr, names = stack(); m = maske() > 0
    ok = m & np.all(np.isfinite(arr), axis=0)
    X = pd.DataFrame(arr[:, ok].T, columns=names)
    for k, v in ilan_ozellik(1000, "Tarla", "Müstakil Tapulu", "Emlak Ofisinden").items():
        X[k] = v
    meta = bundle["meta"]
    pred = np.exp(bundle["model"].predict(X[meta["ozellikler"]])) * meta["smearing"]
    med = float(np.median(pred))
    idx = np.full(m.shape, np.nan, "float32"); idx[ok] = pred / med * 100
    tr, w, h = rw.calculate_default_transform(s.crs, "EPSG:4326", s.width, s.height, *s.bounds)
    dst = np.full((h, w), np.nan, "float32")
    rw.reproject(idx, dst, src_transform=s.transform, src_crs=s.crs, dst_transform=tr,
                 dst_crs="EPSG:4326", resampling=rw.Resampling.bilinear, src_nodata=np.nan,
                 dst_nodata=np.nan)
    norm = matplotlib.colors.LogNorm(vmin=25, vmax=400)
    rgba = matplotlib.colormaps["RdYlGn_r"](norm(np.clip(dst, 25, 400)))
    rgba[..., 3] = np.where(np.isfinite(dst), 0.75, 0)
    out = MODELS / f"endeks_tarim_{ad}.png"
    plt.imsave(out, rgba)
    return out, med


def geojson_tablo(raw):
    """Yüklenen GeoJSON'u (nokta) şablon sütunlarına çevirir; koordinat geometriden gelir."""
    import geopandas as gpd, io
    g = gpd.read_file(io.BytesIO(raw))
    if g.crs is not None and g.crs.to_epsg() != 4326:
        g = g.to_crs(4326)
    if not (g.geometry.geom_type == "Point").all():
        raise ValueError("GeoJSON yalnızca nokta (Point) geometrisi içermeli.")
    df = pd.DataFrame(g.drop(columns="geometry"))
    df["latitude"], df["longitude"] = g.geometry.y.values, g.geometry.x.values
    return df


@st.cache_data
def grid_ist():
    return json.load(open(DATA / "grid_istatistik.json"))


def adil_fiyat(istenen, tahmini):
    oran = istenen / tahmini - 1
    if oran > ADIL_BANT:
        return "PAHALI", oran
    if oran < -ADIL_BANT:
        return "UCUZ (fırsat veya eksik bilgi)", oran
    return "MAKUL", oran


# ---------------------------------------------------------------- yükleme doğrulama
ZORUNLU = ["mahalle", "imar_durumu", "m2", "fiyat_tl", "tapu_durumu", "kimden", "latitude",
           "longitude"]


def dogrula(df):
    """Satır bazında hata listesi döndürür; geçerli satırlara durum='gecerli' yazar."""
    hatalar = []
    eksik = [c for c in ZORUNLU if c not in df.columns]
    if eksik:
        return df, [f"Eksik sütun(lar): {', '.join(eksik)}"]
    df = df.copy()
    if "emsal" not in df:
        df["emsal"] = np.nan
    for c in ["m2", "fiyat_tl", "latitude", "longitude", "emsal"]:
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ".", regex=False),
                              errors="coerce")
    df["sorun"] = ""
    def ekle(mask, msg):
        df.loc[mask, "sorun"] += msg + "; "
    ekle(df[["m2", "fiyat_tl", "latitude", "longitude"]].isna().any(axis=1), "sayısal alan boş/hatalı")
    ekle(~df.imar_durumu.isin(IMAR_GRUP), "imar durumu listede yok (kamu alanları kabul edilmez)")
    ekle(~df.tapu_durumu.isin(TAPU), "tapu durumu geçersiz")
    ekle(~df.kimden.isin(KIMDEN), "kimden geçersiz")
    ekle(df.m2 < 100, "m² < 100 (çok küçük hisse)")
    u = df.fiyat_tl / df.m2
    ekle((u < 200) | (u > 200_000), "birim fiyat makul aralık dışında (200–200.000 TL/m²)")
    ok = df[["latitude", "longitude"]].notna().all(axis=1)
    icerde = np.zeros(len(df), bool)
    if ok.any():
        _, ic = raster_ozellik(df.loc[ok, "latitude"], df.loc[ok, "longitude"])
        icerde[ok.values] = ic
    ekle(~icerde, "koordinat Nilüfer sınırı dışında")
    dup = df.duplicated(["latitude", "longitude", "m2", "fiyat_tl"], keep="first")
    ekle(dup, "dosya içinde mükerrer satır")
    df["durum"] = np.where(df.sorun == "", "gecerli", "reddedildi")
    return df, hatalar


def egitim_satirlari(df):
    """Doğrulanmış ilanları regression_dataset formatına çevirir."""
    R, _ = raster_ozellik(df.latitude, df.longitude)
    il = pd.DataFrame([ilan_ozellik(r.m2, r.imar_durumu, r.tapu_durumu, r.kimden, r.emsal)
                       for r in df.itertuples()])
    out = pd.concat([R.reset_index(drop=True), il], axis=1)
    out["point_id"] = [f"U{int(time.time())}_{i}" for i in range(len(df))]
    out["mahalle"] = df.mahalle.values
    out["imar_grup"] = df.imar_durumu.map(IMAR_GRUP).values
    out["unit_tl_m2"] = (df.fiyat_tl / df.m2).values
    out["log_unit"] = np.log(out.unit_tl_m2)
    out["latitude"], out["longitude"] = df.latitude.values, df.longitude.values
    return out


def yeniden_egit(ek_veri, not_metni=""):
    """Aktif modelin parametreleriyle yeni sürüm eğitir; mekânsal blok CV ile değerlendirir."""
    from sklearn.base import clone
    from sklearn.model_selection import GroupKFold
    from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_percentage_error
    reg = registry(); eski = aktif_model(); meta0 = eski["meta"]
    f = MODELS / f"egitim_verisi_{reg['aktif']}.csv"   # sürümler birikimli ilerler
    base = pd.read_csv(f if f.exists() else DATA / "regression_dataset.csv")
    d = pd.concat([base, ek_veri[base.columns.intersection(ek_veri.columns)]], ignore_index=True)
    F = meta0["ozellikler"]; X, y = d[F], d.log_unit.values
    B = meta0["blok_m"]
    g = pd.factorize((d.x_utm // B).astype(int).astype(str) + "_" +
                     (d.y_utm // B).astype(int).astype(str))[0]
    oof = np.zeros(len(y))
    for tr, te in GroupKFold(5).split(X, y, g):
        oof[te] = clone(eski["model"]).fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
    yeni = clone(eski["model"]).fit(X, y)
    resid = y - oof
    v = f"v{len(reg['versiyonlar']) + 1}"
    meta = {**meta0, "versiyon": v, "tarih": time.strftime("%Y-%m-%d %H:%M"),
            "n_egitim": int(len(d)), "ek_ilan": int(len(d) - len(base)), "not": not_metni,
            "cv_mekansal": {"R2_log": r2_score(y, oof), "RMSE_log": mean_squared_error(y, oof) ** .5,
                            "MAPE_%": 100 * mean_absolute_percentage_error(np.exp(y), np.exp(oof))},
            "resid_q10": float(np.quantile(resid, .1)), "resid_q90": float(np.quantile(resid, .9)),
            "smearing": float(np.mean(np.exp(resid))), "onceki": reg["aktif"]}
    joblib.dump({"model": yeni, "meta": meta}, MODELS / f"model_{v}.joblib")
    yeni.save_model(MODELS / f"model_{v}_xgb.json")
    json.dump(meta, open(MODELS / f"model_{v}.json", "w"), indent=1, ensure_ascii=False)
    d.to_csv(MODELS / f"egitim_verisi_{v}.csv", index=False)
    reg["versiyonlar"].append(meta)
    json.dump(reg, open(MODELS / "registry.json", "w"), indent=1, ensure_ascii=False)
    return meta


def aktif_yap(v):
    reg = registry(); reg["aktif"] = v
    json.dump(reg, open(MODELS / "registry.json", "w"), indent=1, ensure_ascii=False)


@st.cache_resource
def _leaflet_data_urls():
    import base64, re
    d = ROOT / "static"
    js = "data:text/javascript;base64," + base64.b64encode((d / "leaflet.js").read_bytes()).decode()
    css = (d / "leaflet.css").read_text(encoding="utf-8")
    def img(m):  # CSS içindeki images/*.png yollarını da gömer
        f = d / m.group(1)
        return ("url(data:image/png;base64," + base64.b64encode(f.read_bytes()).decode() + ")"
                if f.exists() else m.group(0))
    css = re.sub(r"url\((images/[^)]+\.png)\)", img, css)
    return js, "data:text/css;base64," + base64.b64encode(css.encode()).decode()


# ---------------------------------------------------------------- harita
def _img_url(ad):
    """ad: data/ içindeki dosya adı ya da tam yol."""
    import base64
    from pathlib import Path
    p = Path(ad) if Path(ad).is_absolute() else DATA / ad
    return _img_url_yol(str(p), p.stat().st_mtime)


@st.cache_data
def _img_url_yol(yol, _mtime):
    import base64
    ext = "jpeg" if yol.endswith("jpg") else "png"
    return f"data:image/{ext};base64," + base64.b64encode(open(yol, "rb").read()).decode()


def harita(endeks=None, noktalar=None, nokta_renk="unit_tl_m2", isaret=None, yukseklik=560,
           zoom=11, endeks_dosya=None, ek_noktalar=None):
    """Tamamen yerel katmanlardan folium haritası (dış karo/tile sunucusu yok)."""
    import folium
    # Leaflet, uygulamanın static klasöründeki dosyalardan data: URL olarak haritaya gömülür.
    # Böylece ne bir CDN'e ne de sunucunun adres yoluna (Cloud'da /~/+/) bağımlı kalır.
    js, css = _leaflet_data_urls()
    folium.Map.default_js = [("leaflet", js)]
    folium.Map.default_css = [("leaflet_css", css)]
    alt = geojson("s2_altlik.json")
    (s, w), (n, e) = alt["bounds"]
    m = folium.Map(location=[40.205, 28.86], zoom_start=zoom, tiles=None, min_zoom=10,
                   max_zoom=17, max_bounds=True, control_scale=True,
                   attribution_control=False)
    folium.raster_layers.ImageOverlay(_img_url("s2_altlik.jpg"), bounds=alt["bounds"],
                                      name="Sentinel-2 (2026 yaz)", opacity=1).add_to(m)
    if endeks:
        b = grid_ist()[endeks]["bounds"]
        folium.raster_layers.ImageOverlay(_img_url(str(endeks_dosya) if endeks_dosya
                                                   else f"endeks_{endeks}.png"), bounds=b,
                                          name=f"Fiyat endeksi ({endeks})", opacity=.8).add_to(m)
    folium.GeoJson(geojson("mahalleler.geojson"), name="Mahalleler",
                   style_function=lambda f: {"color": "#ffffff", "weight": .6, "fill": False},
                   tooltip=folium.GeoJsonTooltip(["name"], labels=False)).add_to(m)
    folium.GeoJson(geojson("nilufer_sinir.geojson"), name="Nilüfer sınırı",
                   style_function=lambda f: {"color": "#ffde59", "weight": 2.5, "fill": False}
                   ).add_to(m)
    if noktalar is not None and len(noktalar):
        fg = folium.FeatureGroup(name="İlan noktaları (value points)")
        v = np.log(noktalar[nokta_renk].clip(lower=1))
        lo, hi = np.percentile(v, [5, 95])
        import matplotlib
        cmap = matplotlib.colormaps["RdYlGn_r"]
        for r, vv in zip(noktalar.itertuples(), v):
            c = matplotlib.colors.to_hex(cmap(np.clip((vv - lo) / (hi - lo + 1e-9), 0, 1)))
            folium.CircleMarker([r.latitude, r.longitude], radius=5, color="#222", weight=.6,
                                fill=True, fill_color=c, fill_opacity=.95,
                                tooltip=f"{r.point_id} · {r.mahalle} · {r.imar_durumu} · "
                                        f"{r.m2:,.0f} m² · {r.unit_tl_m2:,.0f} TL/m²").add_to(fg)
        fg.add_to(m)
    for (la, lo, renk, ad) in (ek_noktalar or []):
        folium.CircleMarker([la, lo], radius=10, color="#ffffff", weight=3, fill=True,
                            fill_color=renk, fill_opacity=1, tooltip=ad).add_to(m)
    if isaret:
        folium.CircleMarker(isaret, radius=9, color="#ffffff", weight=3, fill=True,
                            fill_color="#1f6feb", fill_opacity=1).add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    m.fit_bounds([[40.09, 28.68], [40.31, 29.0]])
    return m
