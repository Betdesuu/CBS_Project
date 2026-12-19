"""Yeni ilan yükleme, doğrulama, modeli yeniden eğitme ve sürüm yönetimi."""
import io, json
import pandas as pd, streamlit as st
from streamlit_folium import st_folium
import core as C

C.sayfa_ust("📤 Veri Yükle ve Modeli Yeniden Eğit")
st.markdown("Yeni ilanları **CSV veya GeoJSON** olarak yükleyin. Her satır kurallara göre **doğrulanır**; geçerli "
            "satırlar için özellikler yerel katmanlardan okunur ve model **yeni bir sürüm** olarak "
            "yeniden eğitilir. Eski sürümler silinmez, istenen sürüm tekrar aktif yapılabilir.")

sablon = pd.DataFrame([{"mahalle": "Görükle", "imar_durumu": "Tarla", "m2": 850,
                        "fiyat_tl": 4_250_000, "tapu_durumu": "Müstakil Tapulu",
                        "kimden": "Emlak Ofisinden", "emsal": "", "latitude": 40.2385,
                        "longitude": 28.8452}])
c1, c2 = st.columns(2)
c1.download_button("Şablon CSV'yi indir", sablon.to_csv(index=False).encode("utf-8-sig"),
                   "yukleme_sablonu.csv")
gj = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {
      "type": "Point", "coordinates": [28.8452, 40.2385]}, "properties": {k: v for k, v in
      sablon.iloc[0].items() if k not in ("latitude", "longitude")}}]}
c2.download_button("Şablon GeoJSON'u indir", json.dumps(gj, ensure_ascii=False, default=str).encode(),
                   "yukleme_sablonu.geojson")
with st.expander("Kurallar"):
    st.markdown(f"""
- Zorunlu sütunlar: `{', '.join(C.ZORUNLU)}` (opsiyonel: `emsal`)
- İmar: {', '.join(C.IMAR_GRUP)} · Tapu: {', '.join(C.TAPU)} · Kimden: {', '.join(C.KIMDEN)}
- m² ≥ 100, birim fiyat 200–200.000 TL/m², koordinat Nilüfer sınırı içinde, dosya içinde mükerrer yok
- CSV'de ondalık ayırıcı nokta veya virgül olabilir; dosya UTF-8 olmalı
- GeoJSON'da her ilan bir **Point**; koordinat geometriden alınır (EPSG:4326 dışındaysa dönüştürülür)
- Öznitelikler (uydu, mesafe) yüklenen konum için **yerel katmanlardan** hesaplanır; ayrıca yüklenmez""")

up = st.file_uploader("CSV veya GeoJSON yükle", type=["csv", "geojson", "json"])
if up:
    df, hata0 = None, None
    try:
        if up.name.lower().endswith((".geojson", ".json")):
            df = C.geojson_tablo(up.getvalue())
        else:
            raw = up.getvalue().decode("utf-8-sig")
            sep = ";" if raw.splitlines()[0].count(";") > raw.splitlines()[0].count(",") else ","
            df = pd.read_csv(io.StringIO(raw), sep=sep)
    except Exception as e:
        hata0 = f"Dosya okunamadı: {e}"
    if hata0:
        st.error(hata0)
    else:
        d, hata = C.dogrula(df)
        if hata:
            st.error(" · ".join(hata))
        else:
            g = d[d.durum == "gecerli"]
            a, b = st.columns(2)
            a.metric("Geçerli satır", len(g))
            b.metric("Reddedilen satır", int((d.durum != "gecerli").sum()))
            st.dataframe(d, hide_index=True, width="stretch")
            if len(g):
                not_ = st.text_input("Sürüm notu", f"{len(g)} yeni ilan eklendi")
                if st.button(f"{len(g)} ilanla modeli yeniden eğit", type="primary"):
                    eski = C.aktif_model()
                    with st.spinner("Eğitiliyor (mekânsal blok CV), tahmin ve harita yeniden üretiliyor…"):
                        meta = C.yeniden_egit(C.egitim_satirlari(g), not_)
                        yeni = C.model_yukle(meta["versiyon"])
                        png1, med1 = C.endeks_haritasi(yeni, meta["versiyon"])
                    st.session_state.son_egitim = {"eski": eski["meta"], "yeni": meta,
                                                   "png": str(png1), "med": med1}

if "son_egitim" in st.session_state:
    e = st.session_state.son_egitim; o, n = e["eski"], e["yeni"]
    st.success(f"Yeni sürüm **{n['versiyon']}** oluşturuldu ({n['tarih']}). Aşağıdan aktif yapabilirsiniz.")
    st.subheader("Güncelleme öncesi ve sonrası")
    k = pd.DataFrame({
        "": ["Sürüm", "Tarih", "Eğitim ilanı", "R² (log, mekânsal CV)", "RMSE (log)", "MAPE %",
             "Endeks 100 = medyan (tarım, TL/m²)"],
        "Önce": [o["versiyon"], o["tarih"], o["n_egitim"], round(o["cv_mekansal"]["R2_log"], 3),
                 round(o["cv_mekansal"]["RMSE_log"], 3), round(o["cv_mekansal"]["MAPE_%"], 1),
                 round(C.grid_ist()["tarim"]["medyan_TL_m2"])],
        "Sonra": [n["versiyon"], n["tarih"], n["n_egitim"], round(n["cv_mekansal"]["R2_log"], 3),
                  round(n["cv_mekansal"]["RMSE_log"], 3), round(n["cv_mekansal"]["MAPE_%"], 1),
                  round(e["med"])]}).astype(str)
    st.dataframe(k, hide_index=True, width="stretch")
    st.markdown(f"**Güncellenmiş fiyat endeksi haritası ({n['versiyon']})**")
    st_folium(C.harita(endeks="tarim", endeks_dosya=e["png"]), height=440,
              use_container_width=True, returned_objects=[], key="yeni_endeks")
    st.download_button("Yeni endeks haritasını indir (PNG)", open(e["png"], "rb").read(),
                       f"endeks_tarim_{n['versiyon']}.png")

st.subheader("Model sürümleri")
reg = C.registry()
tab = pd.DataFrame([{"sürüm": v["versiyon"], "tarih": v["tarih"], "model": v["model"],
                     "n_eğitim": v["n_egitim"], "R²_log (mekânsal CV)": v["cv_mekansal"]["R2_log"],
                     "MAPE_%": v["cv_mekansal"].get("MAPE_%"), "not": v.get("not", "ilk sürüm")}
                    for v in reg["versiyonlar"]]).round(3)
st.dataframe(tab, hide_index=True, width="stretch")
c1, c2 = st.columns([1, 3])
sec = c1.selectbox("Aktif sürüm", tab["sürüm"], index=list(tab["sürüm"]).index(reg["aktif"]))
if c2.button("Seçili sürümü aktif yap") and sec != reg["aktif"]:
    C.aktif_yap(sec); st.success(f"{sec} aktif."); st.rerun()
m = C.MODELS / f"model_{sec}.joblib"
st.download_button(f"{sec} model dosyasını indir (.joblib)", m.read_bytes(), m.name)
st.info("Not: Streamlit Community Cloud'da dosya sistemi kalıcı değildir; uygulama yeniden "
        "başladığında yeni sürümler silinir. Kalıcı kayıt için model dosyasını indirip depoya "
        "ekleyin.")
C.sayfa_alt()
