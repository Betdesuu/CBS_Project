"""İlan noktalarında arama ve filtreleme: bütçe, alan, imar ve değer sınıfı."""
import pandas as pd, streamlit as st
from streamlit_folium import st_folium
import core as C

C.sayfa_ust("🔎 Arama ve Filtreleme")
st.markdown("Bütçenize, alana ve imar durumuna göre ilan arayın. **Değer sınıfı**, ilan fiyatının "
            "o ilanı görmemiş modelin tahminiyle karşılaştırmasıdır: **UCUZ** (tahminin %15'ten fazla "
            "altında), **MAKUL** (±%15), **PAHALI** (%15'ten fazla üstünde).")
vp = C.deger_siniflari()

c = st.columns(4)
butce = c[0].number_input("Bütçe – en çok toplam fiyat (TL, 0 = sınırsız)", 0, step=250_000)
a = c[1].slider("Alan (m²)", int(vp.m2.min()), int(vp.m2.max()),
                (int(vp.m2.min()), int(vp.m2.max())), step=50)
imar = c[2].multiselect("İmar durumu", sorted(vp.imar_durumu.unique()))
sinif = c[3].multiselect("Değer sınıfı", ["UCUZ", "MAKUL", "PAHALI"])
c = st.columns(4)
mah = c[0].multiselect("Mahalle", sorted(vp.mahalle.dropna().unique()))
tapu = c[1].multiselect("Tapu", sorted(vp.tapu_durumu.unique()))
u = c[2].slider("Birim fiyat (TL/m²)", int(vp.unit_tl_m2.min()), int(vp.unit_tl_m2.max()),
                (int(vp.unit_tl_m2.min()), int(vp.unit_tl_m2.max())), step=100)
ara = c[3].text_input("Serbest arama (nokta no / mahalle)")
renk = st.radio("Noktaları renklendir", ["Birim fiyat", "Değer sınıfı"], horizontal=True)

f = vp[vp.unit_tl_m2.between(*u) & vp.m2.between(*a)]
if butce: f = f[f.fiyat_tl <= butce]
if mah: f = f[f.mahalle.isin(mah)]
if imar: f = f[f.imar_durumu.isin(imar)]
if tapu: f = f[f.tapu_durumu.isin(tapu)]
if sinif: f = f[f.deger_sinifi.isin(sinif)]
if ara:
    s = ara.lower()
    f = f[f.point_id.str.lower().str.contains(s) | f.mahalle.str.lower().str.contains(s)]

k = st.columns(4)
k[0].metric("Bulunan ilan", len(f))
if len(f):
    k[1].metric("Medyan TL/m²", C.tl(f.unit_tl_m2.median()))
    k[2].metric("Medyan toplam fiyat", C.tl(f.fiyat_tl.median()))
    k[3].metric("UCUZ sınıfında", int((f.deger_sinifi == "UCUZ").sum()))

if renk == "Değer sınıfı":
    # renk ölçeği log(birim) kullandığı için sınıfı sayıya çevirip aynı yardımcıyla çiz
    g = f.assign(_r=f.deger_sinifi.map({"UCUZ": 1.0, "MAKUL": 10.0, "PAHALI": 100.0}))
    st_folium(C.harita(noktalar=g, nokta_renk="_r"), height=480, use_container_width=True,
              returned_objects=[])
    st.caption("Yeşil = UCUZ · sarı = MAKUL · kırmızı = PAHALI")
else:
    st_folium(C.harita(noktalar=f), height=480, use_container_width=True, returned_objects=[])

st.subheader("En uygun değerli seçenekler")
st.caption("Filtreye uyan ilanlar, tahmine göre en ucuzdan pahalıya sıralı.")
goster = ["point_id", "mahalle", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2",
          "tahmin_TL_m2_cv", "fark_%", "deger_sinifi", "tapu_durumu", "ilan_tarihi"]
t = f.sort_values("fark_%")[goster].round(1)
st.dataframe(t, hide_index=True, width="stretch")
st.download_button("Filtrelenmiş listeyi indir (CSV)", t.to_csv(index=False).encode("utf-8-sig"),
                   "filtrelenmis_ilanlar.csv", "text/csv")
C.sayfa_alt()
