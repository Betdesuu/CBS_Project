# Nilüfer Arsa Değerleme Sistemi
**Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme – Bursa / Nilüfer**

**Ders:** BSM419 (CME434) Coğrafi Bilgi Sistemleri, Karabük Üniversitesi  
**Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab**  
**Ekip:** Seyyide Nur Doğan (2210205020), Betül Tütüncü (2310205016)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25376518.svg)](https://doi.org/10.5281/zenodo.25376518)

**DOI:** [10.5281/zenodo.25376518](https://doi.org/10.5281/zenodo.25376518) · **Canlı uygulama:** https://cbsproject-nilufer-arsa.streamlit.app

> ⚠️ Bu bir ders projesidir. Tahminler ilan (istenen) fiyatlarına dayanır; resmî ekspertiz veya yatırım tavsiyesi değildir.

## Özet
| | |
|---|---|
| Veri | sahibinden.com "Satılık Arsa – Nilüfer", **elle** toplanan 329 ilan (1–6 Aralık 2026) → temizlik sonrası **285** |
| Özellikler | **36**: 8 ilan bilgisi, 15 uzaktan algılama (GEE), 13 OSM mesafesi – hepsi 30 m ızgarada |
| Mekânsal otokorelasyon | Global Moran's I = **0,48** (k=8, p = 0,001); LISA: 54 HH, 58 LL küme |
| Model | **XGBoost** (RF ve LightGBM ile karşılaştırıldı), hedef log(TL/m²) |
| Doğrulama | İç içe **mekânsal blok çapraz doğrulama** (3 km bloklar): R²(log) = **0,81**, MAPE ≈ %34 |
| Yorumlama | SHAP – en etkili: emsal/imar, parsel büyüklüğü, gece ışığı (500 m), AVM/park/üniversite/raylı sisteme uzaklık |
| Çıktılar | 30 m fiyat yüzeyi ve fiyat endeksi (ilçe medyanı = 100), web CBS uygulaması |

## Uygulama özellikleri
- Haritaya tıklayarak tahmin (%80 aralık, endeks, nokta bazında SHAP açıklaması)
- Adil fiyat kontrolü (±%15): tek ilan + tüm ilanlar (mekânsal CV tahminleriyle)
- Arama ve filtreleme: bütçe, alan, imar, tapu ve değer sınıfı (ucuz / makul / pahalı); en uygun değerli ilanlar
- Senaryolar: emsal / imar / tapu / alan değişimi ve **yeni metro istasyonu, park, AVM veya okul ekleme**; mahalle bazında endeks
- CSV veya GeoJSON yükleme → doğrulama → **yeniden eğitim ve sürümleme**; güncelleme öncesi/sonrası doğruluk ve güncellenmiş endeks haritası (v1, v2 …)
- Tüm veri, model ve haritaları indirme · sorumluluk reddi ve ekip adları her sayfada
- **Çalışırken hiçbir dış API çağrılmaz:** altlık harita kendi Sentinel-2 görüntümüz, Leaflet kütüphanesi `app/static` içinden sunulur, tüm katmanlar `app/data` içindedir.

## Klasör yapısı
```
app/                      Streamlit uygulaması (Ana_Sayfa.py = giriş ve menü, sayfalar/ = 7 sayfa)
  data/                   uygulamanın kullandığı yerel katmanlar (özellik rasterı, sınırlar, endeks, altlık)
  models/                 model_v1.joblib + registry.json (sürüm kaydı)
  static/                 Leaflet (çevrimdışı)
scripts/
  gee_nilufer.js          Google Earth Engine dışa aktarma betiği
  overpass_nilufer.txt    OSM Overpass sorgusu
  01_temizlik.py          birleştirme, temizlik kuralları, value_points
  02_ozellikler.py        30 m özellik rasterları, regression_dataset
  03_moran.py             Moran's I, LISA
  04_model.py             RF/XGB/LGBM, iç içe mekânsal CV, SHAP
  05_grid.py              30 m tahmin yüzeyi ve endeks
  06_app_katmanlari.py    uygulama katmanlarını hazırlar
outputs/                  value_points (GeoJSON/GPKG/SHP/CSV), regression_dataset.csv, grid/, figures/, metrikler
data_dictionary.md        tüm alanlar: kaynak, tarih, çözünürlük
```

## Çalıştırma
```bash
pip install -r requirements.txt
streamlit run app/Ana_Sayfa.py
```
Analizi yeniden üretmek için: `pip install -r requirements-analiz.txt`, ardından GEE betiğini çalıştırıp çıktıları `data/gee/`, Overpass GeoJSON'unu `data/osm/nilufer_osm.geojson` olarak koyun ve `scripts/02…06` betiklerini sırayla çalıştırın. `01_temizlik.py` ham ilan tablosunu gerektirir (aşağıya bakın).

## Veri kaynakları
- **İlanlar:** sahibinden.com, elle toplama, 1–6 Aralık 2026. Otomatik kazıma/bot kullanılmamıştır.
- **Sentinel-2 L2A** (Copernicus), **VIIRS DNB** (NOAA), **Copernicus DEM GLO-30**, **ESA WorldCover 2021**, **GHSL GHS-BUILT-S** (JRC) – Google Earth Engine üzerinden.
- **OpenStreetMap** © katkıcılar, ODbL – 6 Aralık 2026 tarihli Overpass çıktısı.
Ayrıntılar: [`data_dictionary.md`](data_dictionary.md).

## Gizlilik
İlan numaraları, ilan bağlantıları, satıcı adları ve telefonları **yayımlanmaz**. Yayımlanan noktalar anonim `point_id` (P001…) taşır. İlan no ↔ point_id eşleştirmesi yalnızca rapor ekinde (özel) verilir.

## Lisans
Kod: MIT. Türetilmiş veriler: CC BY 4.0 (OSM türevleri ODbL koşullarına tabidir).

## Atıf
Doğan, S. N., & Tütüncü, B. (2026). *Nilüfer Arsa Değerleme Sistemi: CBS ve makine öğrenmesi tabanlı arsa değerleme (Bursa, Nilüfer)* (v1.0) [Yazılım]. Zenodo. https://doi.org/10.5281/zenodo.25376518
