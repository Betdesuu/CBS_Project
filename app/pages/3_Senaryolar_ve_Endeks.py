"""Senaryo karşılaştırma ve fiyat endeksi (Nilüfer medyanı = 100)."""
import pandas as pd, streamlit as st, plotly.express as px
from streamlit_folium import st_folium
import core as C

C.sayfa_ust("🧪 Senaryolar ve Fiyat Endeksi")
t1, t2 = st.tabs(["Fiyat endeksi haritası", "Senaryo karşılaştırma"])

with t1:
    sen = st.radio("Referans arsa", ["tarim", "konut"], horizontal=True,
                   format_func={"tarim": "Tarım arazisi – 1000 m², müstakil",
                                "konut": "Konut imarlı – 500 m², emsal 0.60"}.get)
    g = C.grid_ist()[sen]
    a, b, c = st.columns(3)
    a.metric("Endeks 100 = medyan", C.tl(g["medyan_TL_m2"]) + "/m²")
    b.metric("Alt %10", C.tl(g["p10"]) + "/m²"); c.metric("Üst %10", C.tl(g["p90"]) + "/m²")
    l, r = st.columns([3, 2])
    with l:
        st_folium(C.harita(endeks=sen), height=520, use_container_width=True, returned_objects=[])
        st.caption("Renk ölçeği (log): koyu yeşil ≈ 25 · sarı ≈ 100 · koyu kırmızı ≥ 400. "
                   "30 m çözünürlükte 582.727 hücre.")
    with r:
        z = pd.read_csv(C.DATA / "mahalle_endeks.csv")
        z = z[z.senaryo == sen].drop(columns="senaryo").sort_values("endeks_medyan",
                                                                    ascending=False)
        st.markdown("**Mahalle bazında endeks**")
        st.dataframe(z.round(0), hide_index=True, width="stretch", height=470)

with t2:
    st.markdown("Aynı konumda arsa özellikleri değişirse değer nasıl değişir? Haritadan nokta "
                "seçin veya koordinat girin, sonra senaryoları ekleyin.")
    if "snok" not in st.session_state:
        st.session_state.snok = [40.2129, 28.8770]
    l, r = st.columns([2, 3])
    with l:
        o = st_folium(C.harita(isaret=st.session_state.snok), height=380, use_container_width=True,
                      key="sen_harita", returned_objects=["last_clicked"])
        if o and o.get("last_clicked"):
            p = [round(o["last_clicked"]["lat"], 6), round(o["last_clicked"]["lng"], 6)]
            if p != st.session_state.snok:
                st.session_state.snok = p; st.rerun()
        st.caption(f"Nokta: {st.session_state.snok[0]:.5f}, {st.session_state.snok[1]:.5f}")
    with r:
        vars_ = pd.DataFrame([
            {"senaryo": "A – mevcut tarla", "imar_durumu": "Tarla", "m2": 1000,
             "tapu_durumu": "Müstakil Tapulu", "kimden": "Emlak Ofisinden", "emsal": 0.0},
            {"senaryo": "B – hisseli tarla", "imar_durumu": "Tarla", "m2": 1000,
             "tapu_durumu": "Hisseli Tapu", "kimden": "Emlak Ofisinden", "emsal": 0.0},
            {"senaryo": "C – villa imarı gelirse", "imar_durumu": "Villa", "m2": 1000,
             "tapu_durumu": "Müstakil Tapulu", "kimden": "Emlak Ofisinden", "emsal": 0.3},
            {"senaryo": "D – konut imarı (0.60)", "imar_durumu": "Konut", "m2": 1000,
             "tapu_durumu": "Müstakil Tapulu", "kimden": "Emlak Ofisinden", "emsal": 0.6},
        ])
        ed = st.data_editor(vars_, num_rows="dynamic", width="stretch", column_config={
            "imar_durumu": st.column_config.SelectboxColumn(options=list(C.IMAR_GRUP)),
            "tapu_durumu": st.column_config.SelectboxColumn(options=C.TAPU),
            "kimden": st.column_config.SelectboxColumn(options=C.KIMDEN),
            "m2": st.column_config.NumberColumn(min_value=100, max_value=100000),
            "emsal": st.column_config.NumberColumn(min_value=0.0, max_value=3.0, step=0.05)})
    lat, lon = st.session_state.snok
    sonuc = []
    for s in ed.dropna(subset=["imar_durumu", "m2"]).itertuples():
        t = C.tahmin(lat, lon, s.m2, s.imar_durumu, s.tapu_durumu, s.kimden, s.emsal or None)
        if t:
            sonuc.append({"senaryo": s.senaryo, "TL/m²": t["birim"], "toplam_TL": t["toplam"],
                          "endeks": t["endeks"]})
    if not sonuc:
        st.error("Seçilen nokta ilçe sınırı dışında.")
    else:
        s = pd.DataFrame(sonuc)
        s["A'ya göre %"] = (s.toplam_TL / s.toplam_TL.iloc[0] - 1) * 100
        st.dataframe(s.round(1), hide_index=True, width="stretch")
        st.plotly_chart(px.bar(s, x="senaryo", y="toplam_TL", text_auto=".3s",
                               labels={"toplam_TL": "Tahmini toplam değer (TL)"}),
                        width="stretch")
C.sayfa_alt()
