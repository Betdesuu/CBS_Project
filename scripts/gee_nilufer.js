// =====================================================================
// BSM419 – Nilüfer Arsa Değerleme: Google Earth Engine özellik çıkarımı
// code.earthengine.google.com  ->  New Script  ->  yapıştır  ->  Run
// Sonra sağdaki "Tasks" sekmesinde 3 görevin her birine RUN deyin.
// Dosyalar Google Drive'da "GEE_Nilufer" klasörüne gelir.
// =====================================================================

// Çalışma alanı: tüm ilan noktaları + ~2-3 km tampon
var aoi = ee.Geometry.Rectangle([28.64, 40.06, 29.03, 40.45]);
var CRS = 'EPSG:32635';   // UTM 35N (metre)
Map.centerObject(aoi, 10);

// ---------- 1) Sentinel-2 (2026 yaz, bulut maskeli medyan) ----------
var S2_START = '2026-06-01', S2_END = '2026-09-30';
var s2col = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(aoi).filterDate(S2_START, S2_END)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20));

function maskS2(img) {
  var scl = img.select('SCL');
  var ok = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)).and(scl.neq(11));
  return img.updateMask(ok).divide(10000);
}
var s2 = s2col.map(maskS2).median().clip(aoi);
print('Sentinel-2 görüntü sayısı:', s2col.size());
print('Tarih aralığı:', S2_START, '–', S2_END);

var ndvi  = s2.normalizedDifference(['B8',  'B4']).rename('ndvi');
var ndbi  = s2.normalizedDifference(['B11', 'B8']).rename('ndbi');
var mndwi = s2.normalizedDifference(['B3', 'B11']).rename('mndwi');

// ---------- 2) VIIRS gece ışığı (son 12 ay ortalama) ----------
var viirs = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG')
  .filterDate('2025-06-01', '2026-06-01').select('avg_rad').mean()
  .rename('nightlight').clip(aoi);

// ---------- 3) Yükseklik & eğim (Copernicus DEM GLO-30) ----------
var dem = ee.ImageCollection('COPERNICUS/DEM/GLO30').filterBounds(aoi)
  .select('DEM').mosaic().setDefaultProjection('EPSG:4326', null, 30)
  .rename('elevation');
var slope = ee.Terrain.slope(dem).rename('slope');

// ---------- 4) Arazi örtüsü (ESA WorldCover 2021, 10 m) ----------
var lc = ee.ImageCollection('ESA/WorldCover/v200').first()
  .rename('landcover').clip(aoi);

// ---------- 5) Yapılaşma ve değişimi (GHSL, 2010 -> 2020) ----------
var built2020 = ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2020').select('built_surface');
var built2010 = ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2010').select('built_surface');
var builtup   = built2020.rename('built_2020');
var builtchg  = built2020.subtract(built2010).rename('built_change');

// ---------- Tüm katmanlar tek dosyada (30 m) ----------
var stack = ee.Image.cat([ndvi, ndbi, mndwi, viirs, dem, slope,
                          lc, builtup, builtchg]).toFloat().clip(aoi);
print('Bantlar:', stack.bandNames());

Map.addLayer(s2, {bands: ['B4','B3','B2'], min: 0, max: 0.3}, 'Sentinel-2 RGB');
Map.addLayer(ndvi, {min: -0.2, max: 0.8, palette: ['brown','yellow','green']}, 'NDVI', false);
Map.addLayer(viirs, {min: 0, max: 40}, 'Gece ışığı', false);

Export.image.toDrive({
  image: stack, description: 'nilufer_features_30m', folder: 'GEE_Nilufer',
  region: aoi, scale: 30, crs: CRS, maxPixels: 1e10
});

// Arka plan haritası için RGB (uygulamada kullanılacak, 20 m)
Export.image.toDrive({
  image: s2.select(['B4','B3','B2']).multiply(10000).toUint16(),
  description: 'nilufer_s2_rgb_20m', folder: 'GEE_Nilufer',
  region: aoi, scale: 20, crs: CRS, maxPixels: 1e10
});

// Görüntü tarihlerinin listesi (rapor için kaynak/tarih belgesi)
var dates = s2col.map(function (i) {
  return ee.Feature(null, {
    id: i.get('system:index'),
    date: i.date().format('YYYY-MM-dd'),
    cloud: i.get('CLOUDY_PIXEL_PERCENTAGE')
  });
});
Export.table.toDrive({
  collection: dates, description: 'nilufer_s2_dates',
  folder: 'GEE_Nilufer', fileFormat: 'CSV'
});
