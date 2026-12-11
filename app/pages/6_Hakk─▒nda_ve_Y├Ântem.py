"""Yöntem, veri kaynakları ve model başarımı."""
import json
import pandas as pd, streamlit as st
import core as C

C.sayfa_ust("ℹ️ Hakkında ve Yöntem")
meta = C.aktif_model()["meta"]
mor = json.load(open(C.DATA / "indir" / "moran_sonuclari.json", encoding="utf-8"))
a, b, c, d = st.columns(4)
a.metric("Temiz ilan", meta["n_egitim"])
b.metric("Özellik sayısı", len(meta["ozellikler"]))
c.metric("R² (log, mekânsal CV)", f"{meta['cv_mekansal']['R2_log']:.2f}")
d.metric("Moran's I (k=8)", f"{mor['knn8']['I']:.2f}", f"p = {mor['knn8']['p_sim']}")

st.markdown(f"""
### İş akışı
1. **Veri toplama:** sahibinden.com'daki Nilüfer "Satılık Arsa" ilanları Aralık 2026'da **elle**
   (bot kullanılmadan) toplandı; konumlar ilan haritasından alındı. 329 ilandan 44'ü (yapılı arsa, kamu
   alanı, portföy ilanı, tutarsız/çok küçük hisse, istatistiksel aykırı) çıkarıldı.
2. **Özellikler (36):** ilan bilgileri (m², imar, emsal, tapu, kimden), Google Earth Engine'den uzaktan
   algılama (Sentinel-2 NDVI/NDBI/MNDWI, VIIRS gece ışığı, Copernicus DEM yükseklik/eğim, ESA
   WorldCover, GHSL yapılaşma ve değişimi, 500 m komşuluk ortalamaları) ve OpenStreetMap
   mesafeleri (okul, üniversite, hastane, market, AVM, durak, raylı sistem, otoyol, ana yol, sanayi,
   su, park, kent merkezi). Tümü 30 m UTM-35N ızgarasında.
3. **Mekânsal otokorelasyon:** Global Moran's I ve LISA (k=8 komşu, 999 permütasyon).
4. **Modeller:** Random Forest, XGBoost, LightGBM; hedef log(TL/m²). İç içe **mekânsal blok çapraz
   doğrulama** (3 km bloklar, dış 5 kat / iç 3 kat RandomizedSearch). Seçilen model:
   **{meta['model']}**. Yorumlama: **SHAP**.
5. **Tahmin yüzeyi:** 30 m ızgarada iki referans arsa için tahmin; ilçe medyanı = 100 olan
   **fiyat endeksi**.
6. **Uygulama:** tüm katmanlar sunucuda yerel dosyadır; çalışırken hiçbir dış API veya harita
   karo sunucusu çağrılmaz (altlık harita kendi Sentinel-2 görüntümüzdür).
""")
st.subheader("Model karşılaştırması")
st.dataframe(pd.read_csv(C.DATA / "indir" / "model_karsilastirma.csv"), hide_index=True,
             width="stretch")
c1, c2 = st.columns(2)
for col, f, cap in [(c1, "shap_ozet.png", "SHAP özet"), (c2, "moran_lisa.png", "Moran's I ve LISA"),
                    (c1, "gercek_vs_tahmin.png", "Gerçek – tahmin (mekânsal CV)"),
                    (c2, "shap_bagimlilik.png", "SHAP bağımlılık")]:
    p = C.DATA / "indir" / f
    if p.exists():
        col.image(str(p), caption=cap)
st.subheader("Aktif model parametreleri")
st.json(meta["parametreler"])
C.sayfa_alt()
