"""İlan noktalarında arama ve filtreleme."""
import pandas as pd, streamlit as st
from streamlit_folium import st_folium
import core as C

C.sayfa_ust("🔎 Arama ve Filtreleme")
vp = pd.DataFrame(C.value_points().drop(columns="geometry"))

c = st.columns(4)
mah = c[0].multiselect("Mahalle", sorted(vp.mahalle.dropna().unique()))
imar = c[1].multiselect("İmar durumu", sorted(vp.imar_durumu.unique()))
tapu = c[2].multiselect("Tapu", sorted(vp.tapu_durumu.unique()))
ara = c[3].text_input("Serbest arama (nokta no / mahalle)")
c = st.columns(2)
u = c[0].slider("Birim fiyat (TL/m²)", int(vp.unit_tl_m2.min()), int(vp.unit_tl_m2.max()),
                (int(vp.unit_tl_m2.min()), int(vp.unit_tl_m2.max())), step=100)
a = c[1].slider("Alan (m²)", int(vp.m2.min()), int(vp.m2.max()),
                (int(vp.m2.min()), int(vp.m2.max())), step=50)

f = vp[vp.unit_tl_m2.between(*u) & vp.m2.between(*a)]
if mah: f = f[f.mahalle.isin(mah)]
if imar: f = f[f.imar_durumu.isin(imar)]
if tapu: f = f[f.tapu_durumu.isin(tapu)]
if ara:
    s = ara.lower()
    f = f[f.point_id.str.lower().str.contains(s) | f.mahalle.str.lower().str.contains(s)]

k = st.columns(4)
k[0].metric("Bulunan ilan", len(f))
if len(f):
    k[1].metric("Medyan TL/m²", C.tl(f.unit_tl_m2.median()))
    k[2].metric("Medyan alan", f"{f.m2.median():,.0f} m²")
    k[3].metric("Mahalle sayısı", f.mahalle.nunique())
st_folium(C.harita(noktalar=f), height=480, use_container_width=True, returned_objects=[])
st.dataframe(f.drop(columns=["koord_kaynak"]), hide_index=True, width="stretch")
st.download_button("Filtrelenmiş listeyi indir (CSV)", f.to_csv(index=False).encode("utf-8-sig"),
                   "filtrelenmis_ilanlar.csv", "text/csv")
C.sayfa_alt()
