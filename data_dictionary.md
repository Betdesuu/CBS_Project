# Veri Sözlüğü (data_dictionary)

Proje: **Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi – Bursa / Nilüfer**
Koordinat sistemleri: noktalar EPSG:4326 (WGS84); tüm rasterlar ve mesafeler **EPSG:32635 (UTM 35N, metre)**, **30 m** ızgara.
Çalışma alanı: Nilüfer ilçe sınırı (OSM, 524 km²) + 1,2 km tampon; GEE indirme kutusu 28.64–29.03 D, 40.06–40.45 K.

## 1. Dosyalar

| Dosya | İçerik |
|---|---|
| `outputs/value_points.geojson / .gpkg / .csv`, `outputs/value_points_shp/` | Modele giren 285 temiz ilan noktası, **tüm ilan bilgileri ve 36 özellik** ile (ilan no / URL **içermez**). Shapefile alan adları 10 karakterle sınırlı olduğundan kısaltılmıştır: `value_points_shp/alan_adlari.json` |
| `outputs/regression_dataset.csv` | Hedef (`unit_tl_m2`, `log_unit`) + 36 özellik, 285 satır; `latitude`, `longitude`, projeksiyonlu `x_utm`, `y_utm`. Ödevdeki `ilan_no` yerine anonim `point_id` kullanılır; ilan no ↔ point_id eşleşmesi özel rapor ekindedir (Ek A) |
| `data/ilanlar_tum.csv` *(yayımlanmaz)* | 329 ilanın tamamı, `durum` ve `cikarma_sebebi` ile |
| `outputs/grid/*.tif` | 30 m tahmin (TL/m²) ve endeks (medyan = 100) yüzeyleri |
| `outputs/lisa_kumeleri.geojson`, `outputs/moran_sonuclari.json` | Mekânsal otokorelasyon sonuçları |
| `models/model_v1.joblib / .json` | Seçilen model ve meta verisi |

## 2. İlan verisi (kaynak: sahibinden.com "Satılık Arsa – Bursa/Nilüfer", elle toplama, 1–6 Aralık 2026)

| Alan | Tür | Açıklama |
|---|---|---|
| `point_id` | metin | Anonim nokta kimliği (P001…) |
| `ilan_tarihi` | tarih | İlanın toplandığı / yayın tarihi (GG.AA.YYYY) |
| `mahalle` | metin | İlandaki mahalle |
| `imar_durumu` | kategori | İlandaki imar durumu (Tarla, Bağ & Bahçe, Arazi, Konut, Villa, Ticari …) |
| `imar_grup` | kategori | tarim / konut / ticari / sanayi |
| `m2` | sayı (m²) | Satılan alan; hisseli ilanlarda **hissenin** alanı |
| `fiyat_tl` | sayı (TL) | İlandaki istenen fiyat |
| `unit_tl_m2` | sayı (TL/m²) | `fiyat_tl / m2` – **hedef değişken** (modelde log alınır: `log_unit`) |
| `tapu_durumu` | kategori | Müstakil / Hisseli / Kooperatif Hisseli |
| `latitude`, `longitude` | derece | İlan haritasındaki konum (EPSG:4326) |
| `koord_kaynak` | kategori | `ilan_haritasi` veya `yaklasik_komsu_parsel` (5 ilan, aynı adadaki komşu parselin konumu) |

### Temizlik kuralları (329 → 285)
Çıkarılanlar: üzerinde yapı olan ve fiyata dahil ilanlar (21), tutarsız/belirsiz m² veya fiyat (7), kamu kullanım alanı – eğitim/sağlık/spor (5), <100 m² hisse (5), portföy/çok parselli (2), mükerrer arazi (2), imar beklentili aşırı fiyat (1), ilçe dışında şüpheli koordinat (1). Ardından her imar grubunda log(TL/m²) için 3×IQR kontrolü yapılmış, ek aykırı çıkmamıştır.

## 3. Model özellikleri (36)

### 3.1 İlan özellikleri (8)
| Özellik | Açıklama |
|---|---|
| `log_m2` | ln(alan) |
| `hisseli` | 1 = hisseli veya kooperatif hisseli tapu |
| `kooperatif` | 1 = kooperatif hisseli tapu |
| `sahibinden` | 1 = sahibinden, 0 = emlak ofisi |
| `imar_konut`, `imar_ticari`, `imar_sanayi` | imar grubu kukla değişkenleri (referans: tarım) |
| `emsal_num` | İlandaki emsal/KAKS; boşsa tarımda 0.05, diğerlerinde grubun medyanı |

### 3.2 Uzaktan algılama – Google Earth Engine (15)
| Özellik | Kaynak (GEE kimliği) | Tarih | Doğal çözünürlük | Açıklama |
|---|---|---|---|---|
| `ndvi` | Sentinel-2 L2A `COPERNICUS/S2_SR_HARMONIZED` | 2026-06-02 – 2026-09-25, 48 görüntü medyanı, bulut <%20 + SCL maskesi | 10 m | (B8−B4)/(B8+B4) bitki örtüsü |
| `ndbi` | Sentinel-2 L2A | aynı | 20 m | (B11−B8)/(B11+B8) yapılaşma |
| `mndwi` | Sentinel-2 L2A | aynı | 20 m | (B3−B11)/(B3+B11) su/nem |
| `nightlight` | VIIRS DNB `NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG` | 2025-06 – 2026-05 ortalaması | ~463 m | Gece ışığı (nW/cm²/sr) |
| `elevation` | Copernicus DEM `COPERNICUS/DEM/GLO30` | 2011–2015 (yayın 2021) | 30 m | Yükseklik (m) |
| `slope` | GLO-30'dan türetildi | – | 30 m | Eğim (derece) |
| `built_2020` | GHSL `JRC/GHSL/P2023A/GHS_BUILT_S` | 2020 | 100 m | Hücredeki yapılı yüzey (m²) |
| `built_change` | GHSL | 2010 → 2020 | 100 m | Yapılı yüzey artışı (m²) |
| `lc_yapi`, `lc_tarim`, `lc_agac` | ESA WorldCover v200 `ESA/WorldCover/v200` | 2021 | 10 m | Hücre yapılı / ekili alan / ağaç sınıfında mı (0/1) |
| `ndvi_500m`, `built_500m`, `nightlight_500m`, `yapi_orani_500m` | yukarıdakilerden türetildi | – | 30 m | ~510 m × 510 m (17×17 hücre) hareketli pencere ortalaması |

Tüm GEE katmanları 30 m'de, EPSG:32635'te dışa aktarılmıştır (`scripts/gee_nilufer.js`). Doğal çözünürlüğü 30 m'den kaba katmanlar (VIIRS, GHSL) yeniden örneklenmiştir; bilgi içerikleri doğal çözünürlükleriyle sınırlıdır.

### 3.3 Mesafe özellikleri – OpenStreetMap (13)
Kaynak: OpenStreetMap, Overpass API ile **6 Aralık 2026**'da bir kez indirildi (`scripts/overpass_nilufer.txt`), © OpenStreetMap katkıcıları, ODbL. Mesafeler 30 m ızgarada öklid mesafe dönüşümüyle (metre) hesaplanmıştır.

| Özellik | OSM etiketi | Nesne sayısı |
|---|---|---|
| `dist_okul` | amenity=school, kindergarten | 193 |
| `dist_universite` | amenity=university, college | 7 |
| `dist_hastane` | amenity=hospital, clinic | 34 |
| `dist_market` | shop=supermarket, mall | 136 |
| `dist_avm` | shop=mall | 30 |
| `dist_durak` | highway=bus_stop | 268 |
| `dist_rayli` | railway=station (Bursaray vb.) | 25 |
| `dist_otoyol` | highway=motorway, trunk | 183 |
| `dist_anayol` | highway=motorway, trunk, primary, secondary | 1178 |
| `dist_sanayi` | landuse=industrial | 37 |
| `dist_su` | natural=water, waterway=river | 128 |
| `dist_park` | leisure=park | 372 |
| `dist_merkez` | Bursa kent merkezi (Heykel, 40.1833 K, 29.0617 D) – sabit nokta | 1 |

Not: OSM'de Nilüfer'deki otobüs durakları eksik olabilir; `dist_durak` bu nedenle yaklaşık bir göstergedir.

## 4. Diğer katmanlar
| Katman | Kaynak | Not |
|---|---|---|
| İlçe sınırı, mahalleler | OSM admin_level 6 / 8 | Haritalama ve ızgara maskesi |
| Altlık görüntü | Sentinel-2 RGB, 20 m, aynı tarih aralığı | Uygulamada dış harita sunucusu yerine kullanılır |

## 5. Tahmin yüzeyleri
| Dosya | Senaryo |
|---|---|
| `fiyat_tarim_30m.tif`, `endeks_tarim_30m.tif` | 1000 m², müstakil tapu, tarım, emsal 0.05 |
| `fiyat_konut_30m.tif`, `endeks_konut_30m.tif` | 500 m², müstakil tapu, konut imarlı, emsal 0.60 |
Endeks = hücre tahmini / ilçe içindeki tüm hücrelerin medyanı × 100.
