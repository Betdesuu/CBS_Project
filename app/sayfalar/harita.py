"""Ana sayfa – haritaya tıkla, arsa bilgilerini gir, değer tahmini al."""
import numpy as np, pandas as pd, streamlit as st
from streamlit_folium import st_folium
import core as C

C.sayfa_ust("🗺️ Haritadan Arsa Değeri Tahmini")
st.markdown("Haritada bir noktaya **tıklayın**, sağdan arsa bilgilerini girin. Model o noktanın "
            "uydu, mesafe ve çevre özelliklerini yerel katmanlardan okuyup m² fiyatını tahmin eder.")

if "nokta" not in st.session_state:
    st.session_state.nokta = None

sol, sag = st.columns([3, 2])
with sol:
    goster = st.checkbox("İlan noktalarını göster", value=True)
    endeks = st.radio("Arka plan", ["Uydu görüntüsü", "Endeks: tarım", "Endeks: konut"],
                      horizontal=True)
    ek = {"Uydu görüntüsü": None, "Endeks: tarım": "tarim", "Endeks: konut": "konut"}[endeks]
    m = C.harita(endeks=ek, noktalar=C.value_points() if goster else None,
                 isaret=st.session_state.nokta)
    out = st_folium(m, height=560, use_container_width=True, key="ana_harita",
                    returned_objects=["last_clicked"])
    if out and out.get("last_clicked"):
        p = [round(out["last_clicked"]["lat"], 6), round(out["last_clicked"]["lng"], 6)]
        if p != st.session_state.nokta:
            st.session_state.nokta = p
            st.rerun()
    with st.expander("Koordinatı elle gir"):
        c1, c2 = st.columns(2)
        la = c1.number_input("Enlem", value=40.2200, format="%.6f")
        lo = c2.number_input("Boylam", value=28.8800, format="%.6f")
        if st.button("Bu koordinatı kullan"):
            st.session_state.nokta = [la, lo]; st.rerun()

with sag:
    st.subheader("Arsa bilgileri")
    if st.session_state.get("form_ilan"):  # seçilen ilanın bilgileri forma
        il = C.deger_siniflari().set_index("point_id").loc[st.session_state.pop("form_ilan")]
        st.session_state.f_imar = il.imar_durumu if il.imar_durumu in C.IMAR_GRUP else "Tarla"
        st.session_state.f_m2 = int(max(100, min(100_000, il.m2)))
        st.session_state.f_tapu = il.tapu_durumu if il.tapu_durumu in C.TAPU else C.TAPU[0]
        st.session_state.f_kimden = il.kimden if il.kimden in C.KIMDEN else C.KIMDEN[0]
        e_ = pd.to_numeric(il.emsal, errors="coerce")
        st.session_state.f_emsal = float(e_) if pd.notna(e_) and 0 < e_ <= 3 else 0.0
        st.session_state.f_istenen = int(il.fiyat_tl)
    imar = st.selectbox("İmar durumu", list(C.IMAR_GRUP), index=0, key="f_imar")
    m2 = st.number_input("Alan (m²)", min_value=100, max_value=100_000, value=1000, step=50,
                         key="f_m2")
    tapu = st.selectbox("Tapu durumu", C.TAPU, key="f_tapu")
    kimden = st.selectbox("Kimden", C.KIMDEN, key="f_kimden")
    emsal = st.number_input("Emsal / KAKS (bilinmiyorsa 0 bırakın)", 0.0, 3.0, 0.0, 0.05,
                            key="f_emsal")
    istenen = st.number_input("İlandaki / istenen toplam fiyat (TL, opsiyonel)", 0, step=50_000,
                              key="f_istenen")

    if st.session_state.nokta is None:
        st.info("👈 Tahmin için haritada bir noktaya tıklayın.")
    else:
        lat, lon = st.session_state.nokta
        st.caption(f"Seçilen nokta: {lat:.6f}, {lon:.6f}")
        vpd = C.deger_siniflari()
        dd = C.mesafe_m(vpd.latitude, vpd.longitude, lat, lon)
        if dd.min() <= 150:  # bir ilan noktasına tıklandıysa ayrıntılarını göster
            il = vpd.iloc[int(dd.argmin())]
            with st.container(border=True):
                st.markdown(f"**Seçilen ilan {il.point_id}** · {il.mahalle} · {il.imar_durumu} · "
                            f"{il.m2:,.0f} m² · {il.tapu_durumu}")
                st.caption(f"İlan fiyatı {C.tl(il.fiyat_tl)} ({C.tl(il.unit_tl_m2)}/m²) · "
                           f"o ilanı görmemiş modelin tahmini {C.tl(il.tahmin_TL_m2_cv)}/m² · "
                           f"değer sınıfı **{il.deger_sinifi}** ({il['fark_%']:+.0f}%) · "
                           f"tarih {il.ilan_tarihi}")
                if st.button("Bu ilanın bilgilerini forma aktar"):
                    st.session_state.form_ilan = il.point_id
                    st.rerun()
        r = C.tahmin(lat, lon, m2, imar, tapu, kimden, emsal or None)
        if r is None:
            st.error("Bu nokta Nilüfer ilçe sınırı dışında; model yalnızca ilçe içinde tahmin yapar.")
        else:
            a, b = st.columns(2)
            a.metric("Tahmini birim fiyat", C.tl(r["birim"]) + "/m²")
            b.metric("Tahmini toplam değer", C.tl(r["toplam"]))
            st.caption(f"%80 tahmin aralığı: {C.tl(r['alt'])} – {C.tl(r['ust'])} /m²  ·  "
                       f"Fiyat endeksi: **{r['endeks']:.0f}** (Nilüfer medyanı = 100)")
            if istenen > 0:
                karar, oran = C.adil_fiyat(istenen, r["toplam"])
                renk = {"MAKUL": "success", "PAHALI": "error"}.get(karar, "warning")
                getattr(st, renk)(f"**{karar}** – istenen fiyat tahminden %{oran*100:+.1f} farklı "
                                  f"(±%15 bandı makul kabul edilir).")
            with st.expander("Bu tahmini en çok ne etkiledi? (SHAP)"):
                import shap
                sv = shap.TreeExplainer(r["model"]).shap_values(r["X"])[0]
                t = pd.DataFrame({"özellik": r["X"].columns, "değer": r["X"].iloc[0].values,
                                  "etki_%": (np.exp(sv) - 1) * 100})
                t = t.reindex(t["etki_%"].abs().sort_values(ascending=False).index).head(10)
                st.dataframe(t.round(2), hide_index=True, width="stretch")
                st.caption("etki_%: o özelliğin tahmini ortalamaya göre yaklaşık yüzde kaç "
                           "artırdığı/azalttığı.")
C.sayfa_alt()
