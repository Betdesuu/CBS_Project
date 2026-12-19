"""Adil fiyat kontrolü (±%15) – tek ilan ve veri setindeki tüm ilanlar."""
import pandas as pd, streamlit as st, plotly.express as px
import core as C

C.sayfa_ust("⚖️ Adil Fiyat Kontrolü")
st.markdown("Bir ilanın istenen fiyatı, modelin tahmininin **±%15** bandı içindeyse **MAKUL**, "
            "üstündeyse **PAHALI**, altındaysa **UCUZ** sayılır.")

t1, t2 = st.tabs(["Tek ilan kontrolü", "Veri setindeki ilanlar"])
with t1:
    c = st.columns(4)
    lat = c[0].number_input("Enlem", value=40.181, format="%.6f")
    lon = c[1].number_input("Boylam", value=28.876, format="%.6f")
    imar = c[2].selectbox("İmar", list(C.IMAR_GRUP))
    m2 = c[3].number_input("m²", 100, 100_000, 1000, 50)
    c = st.columns(4)
    tapu = c[0].selectbox("Tapu", C.TAPU)
    kimden = c[1].selectbox("Kimden", C.KIMDEN)
    emsal = c[2].number_input("Emsal (0 = bilinmiyor)", 0.0, 3.0, 0.0, 0.05)
    fiyat = c[3].number_input("İstenen toplam fiyat (TL)", 0, value=4_000_000, step=50_000)
    if st.button("Kontrol et", type="primary"):
        r = C.tahmin(lat, lon, m2, imar, tapu, kimden, emsal or None)
        if r is None:
            st.error("Koordinat Nilüfer sınırı dışında.")
        else:
            karar, oran = C.adil_fiyat(fiyat, r["toplam"])
            a, b, d = st.columns(3)
            a.metric("Tahmini değer", C.tl(r["toplam"]))
            b.metric("İstenen", C.tl(fiyat), f"%{oran*100:+.1f}", delta_color="inverse")
            d.metric("Karar", karar)
            st.caption(f"Adil bant: {C.tl(r['toplam']*0.85)} – {C.tl(r['toplam']*1.15)}")

with t2:
    st.markdown("Her ilan için tahmin, **o ilanı görmemiş** modelden alınmıştır (mekânsal blok "
                "çapraz doğrulama), yani kendi fiyatını ezberlemiş bir modelle kıyaslanmaz.")
    cv = pd.read_csv(C.DATA / "cv_tahminleri.csv")
    vp = pd.DataFrame(C.value_points().drop(columns="geometry")).merge(cv, on="point_id")
    vp["fark_%"] = (vp.gercek_TL_m2 / vp.tahmin_TL_m2_cv - 1) * 100
    vp["karar"] = pd.cut(vp["fark_%"], [-1e9, -15, 15, 1e9], labels=["UCUZ", "MAKUL", "PAHALI"])
    k = vp.karar.value_counts()
    a, b, d = st.columns(3)
    a.metric("MAKUL", int(k.get("MAKUL", 0))); b.metric("PAHALI", int(k.get("PAHALI", 0)))
    d.metric("UCUZ", int(k.get("UCUZ", 0)))
    fig = px.scatter(vp, x="tahmin_TL_m2_cv", y="gercek_TL_m2", color="karar", log_x=True,
                     log_y=True, hover_data=["point_id", "mahalle", "imar_durumu", "m2"],
                     color_discrete_map={"MAKUL": "#2ca02c", "PAHALI": "#d62728", "UCUZ": "#1f77b4"},
                     labels={"tahmin_TL_m2_cv": "Model tahmini (TL/m²)",
                             "gercek_TL_m2": "İlan fiyatı (TL/m²)"})
    st.plotly_chart(fig, width="stretch")
    st.dataframe(vp[["point_id", "mahalle", "imar_durumu", "m2", "gercek_TL_m2",
                     "tahmin_TL_m2_cv", "fark_%", "karar"]].round(1), hide_index=True,
                 width="stretch")
C.sayfa_alt()
