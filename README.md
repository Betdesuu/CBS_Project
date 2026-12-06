# Nilüfer Arsa Değerleme Sistemi
**Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme – Bursa / Nilüfer**

BSM419 dönem projesi · Karabük Üniversitesi · Danışman: Dr. Öğr. Üyesi Sohaib K M Abujayyab

> 🚧 Proje geliştirme aşamasındadır.

## Amaç
Bursa'nın Nilüfer ilçesindeki satılık arsaların m² fiyatlarını; ilan bilgileri, uydu görüntülerinden türetilen göstergeler ve OpenStreetMap'ten hesaplanan mesafelerle tahmin eden, mekânsal doğrulamalı bir makine öğrenmesi modeli ve web tabanlı bir CBS karar destek uygulaması geliştirmek.

## Planlanan iş akışı
1. sahibinden.com'dan en az 300 "Satılık Arsa" ilanının **elle** toplanması ve konumlandırılması
2. Google Earth Engine ile uzaktan algılama katmanları (`scripts/gee_nilufer.js`)
3. OpenStreetMap verisinin indirilmesi ve mesafe özellikleri (`scripts/overpass_nilufer.txt`)
4. Veri temizleme, `value_points` ve `regression_dataset`
5. Moran's I ve LISA ile mekânsal otokorelasyon analizi
6. RF / XGBoost / LightGBM, mekânsal blok çapraz doğrulama ve SHAP
7. 30 m ızgarada fiyat tahmini ve fiyat endeksi
8. Streamlit web CBS uygulaması

## Gizlilik
İlan numaraları, ilan bağlantıları ve satıcı bilgileri depoya eklenmez.
