"""Uygulamanın giriş noktası: sayfaları Türkçe başlıklarla tanımlar.
Dosya adları ASCII tutulur (zip/Windows'ta Türkçe karakterli dosya adları bozulabildiği için)."""
import streamlit as st

st.set_page_config(page_title="Nilüfer Arsa Değerleme", page_icon="🗺️", layout="wide")
sayfalar = [
    st.Page("sayfalar/harita.py", title="Haritadan Tahmin", icon="🗺️", default=True),
    st.Page("sayfalar/adil_fiyat.py", title="Adil Fiyat Kontrolü", icon="⚖️"),
    st.Page("sayfalar/arama.py", title="Arama ve Filtre", icon="🔎"),
    st.Page("sayfalar/senaryolar.py", title="Senaryolar ve Endeks", icon="🧪"),
    st.Page("sayfalar/veri_yukle.py", title="Veri Yükle ve Yeniden Eğit", icon="📤"),
    st.Page("sayfalar/indir.py", title="İndir", icon="⬇️"),
    st.Page("sayfalar/hakkinda.py", title="Hakkında ve Yöntem", icon="ℹ️"),
]
st.navigation(sayfalar).run()
