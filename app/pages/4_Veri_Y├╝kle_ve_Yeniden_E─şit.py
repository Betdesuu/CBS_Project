"""Yeni ilan yükleme, doğrulama, modeli yeniden eğitme ve sürüm yönetimi."""
import io, json
import pandas as pd, streamlit as st
import core as C

C.sayfa_ust("📤 Veri Yükle ve Modeli Yeniden Eğit")
st.markdown("Yeni ilanları CSV olarak yükleyin. Her satır kurallara göre **doğrulanır**; geçerli "
            "satırlar için özellikler yerel katmanlardan okunur ve model **yeni bir sürüm** olarak "
            "yeniden eğitilir. Eski sürümler silinmez, istenen sürüm tekrar aktif yapılabilir.")

sablon = pd.DataFrame([{"mahalle": "Görükle", "imar_durumu": "Tarla", "m2": 850,
                        "fiyat_tl": 4_250_000, "tapu_durumu": "Müstakil Tapulu",
                        "kimden": "Emlak Ofisinden", "emsal": "", "latitude": 40.2385,
                        "longitude": 28.8452}])
st.download_button("Şablon CSV'yi indir", sablon.to_csv(index=False).encode("utf-8-sig"),
                   "yukleme_sablonu.csv")
with st.expander("Kurallar"):
    st.markdown(f"""
- Zorunlu sütunlar: `{', '.join(C.ZORUNLU)}` (opsiyonel: `emsal`)
- İmar: {', '.join(C.IMAR_GRUP)} · Tapu: {', '.join(C.TAPU)} · Kimden: {', '.join(C.KIMDEN)}
- m² ≥ 100, birim fiyat 200–200.000 TL/m², koordinat Nilüfer sınırı içinde, dosya içinde mükerrer yok
- Ondalık ayırıcı nokta veya virgül olabilir; dosya UTF-8 olmalı""")

up = st.file_uploader("CSV yükle", type=["csv"])
if up:
    raw = up.getvalue().decode("utf-8-sig")
    sep = ";" if raw.splitlines()[0].count(";") > raw.splitlines()[0].count(",") else ","
    df = pd.read_csv(io.StringIO(raw), sep=sep)
    d, hata = C.dogrula(df)
    if hata:
        st.error(" · ".join(hata))
    else:
        g = d[d.durum == "gecerli"]
        a, b = st.columns(2)
        a.metric("Geçerli satır", len(g)); b.metric("Reddedilen satır", int((d.durum != "gecerli").sum()))
        st.dataframe(d, hide_index=True, width="stretch")
        if len(g):
            not_ = st.text_input("Sürüm notu", f"{len(g)} yeni ilan eklendi")
            if st.button(f"{len(g)} ilanla modeli yeniden eğit", type="primary"):
                with st.spinner("Eğitiliyor (mekânsal blok CV ile değerlendiriliyor)…"):
                    meta = C.yeniden_egit(C.egitim_satirlari(g), not_)
                st.success(f"Yeni sürüm **{meta['versiyon']}** oluşturuldu – "
                           f"R²(log, mekânsal CV) = {meta['cv_mekansal']['R2_log']:.3f}, "
                           f"n = {meta['n_egitim']}. Aşağıdan aktif yapabilirsiniz.")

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
