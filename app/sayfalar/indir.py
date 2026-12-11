"""Veri, model ve harita çıktılarını indirme."""
import streamlit as st
import core as C

C.sayfa_ust("⬇️ İndir")
ACIKLAMA = {
    "value_points.csv": "Temizlenmiş ilan noktaları (CSV)",
    "value_points.gpkg": "Temizlenmiş ilan noktaları (GeoPackage)",
    "regression_dataset.csv": "Model veri seti (hedef + 36 özellik)",
    "data_dictionary.md": "Veri sözlüğü: tüm alanlar, kaynak, tarih, çözünürlük",
    "model_karsilastirma.csv": "RF / XGBoost / LightGBM – mekânsal ve rastgele CV metrikleri",
    "shap_onem.csv": "SHAP özellik önemleri",
    "moran_sonuclari.json": "Global Moran's I sonuçları",
    "lisa_kumeleri.geojson": "LISA kümeleri (HH, LL, HL, LH)",
    "fiyat_tarim_30m.tif": "30 m tahmin yüzeyi – tarım senaryosu (TL/m², GeoTIFF)",
    "fiyat_konut_30m.tif": "30 m tahmin yüzeyi – konut senaryosu (TL/m², GeoTIFF)",
    "endeks_tarim_30m.tif": "Fiyat endeksi – tarım (medyan = 100, GeoTIFF)",
    "endeks_konut_30m.tif": "Fiyat endeksi – konut (medyan = 100, GeoTIFF)",
}
d = C.DATA / "indir"
st.subheader("Veri ve sonuçlar")
for ad, ac in ACIKLAMA.items():
    f = d / ad
    if f.exists():
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"**{ad}** – {ac} ({f.stat().st_size/1e6:.1f} MB)")
        c2.download_button("İndir", f.read_bytes(), ad, key=ad)
st.subheader("Şekiller")
cols = st.columns(3)
for i, f in enumerate(sorted(d.glob("*.png"))):
    with cols[i % 3]:
        st.image(str(f), caption=f.name)
        st.download_button("İndir", f.read_bytes(), f.name, key=f.name)
C.sayfa_alt()
