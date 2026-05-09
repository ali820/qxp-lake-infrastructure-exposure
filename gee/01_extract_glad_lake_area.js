// Google Earth Engine script: extract annual lake water area from GLAD waterC2
// Primary project extraction, 1999-2023.
//
// Output CSV columns: Hylak_id, year, water_area_km2

// 1. User assets
var hydrolakes = ee.FeatureCollection('users/aliababa/HydroLAKES_QXP');  // update if needed

// 2. GLAD waterC2 settings
var startYear = 1999;
var endYear = 2023;
var gladBaseUrl = 'https://storage.googleapis.com/earthenginepartners-hansen/waterC2';

// 10 x 10 degree tile top-left coordinates covering the QXP boundary
// (approximately 69.5-104.1 E, 25.6-40.1 N).
var tileTopLeftLats = [50, 40, 30];
var tileTopLeftLons = [60, 70, 80, 90, 100];

function tileLabel(latTop, lonLeft) {
  var latLabel = Math.abs(latTop).toString() + (latTop < 0 ? 'S' : 'N');
  var lonAbs = Math.abs(lonLeft).toString();
  while (lonAbs.length < 3) {
    lonAbs = '0' + lonAbs;
  }
  var lonLabel = lonAbs + (lonLeft < 0 ? 'W' : 'E');
  return latLabel + '_' + lonLabel;
}

function gladTileUrl(year, latTop, lonLeft) {
  return gladBaseUrl + '/' + tileLabel(latTop, lonLeft) + '/' + year + '_percent.tif';
}

function annualWaterFraction(year) {
  var images = [];
  tileTopLeftLats.forEach(function(latTop) {
    tileTopLeftLons.forEach(function(lonLeft) {
      images.push(ee.Image.loadGeoTIFF(gladTileUrl(year, latTop, lonLeft)));
    });
  });
  var annualPercent = ee.ImageCollection(images).mosaic().rename('water_percent');
  var valid = annualPercent.neq(255);
  return annualPercent.updateMask(valid).clamp(0, 100).divide(100).rename('water_fraction');
}

function extractYear(year) {
  var waterFraction = annualWaterFraction(year);
  var pixelArea = ee.Image.pixelArea().multiply(waterFraction);
  var lakeAreas = pixelArea.reduceRegions({
    collection: hydrolakes,
    reducer: ee.Reducer.sum(),
    scale: 30
  });

  return lakeAreas.map(function(f) {
    return ee.Feature(null, {
      Hylak_id: f.get('Hylak_id'),
      year: year,
      water_area_km2: ee.Number(f.get('sum')).divide(1e6)
    });
  });
}

// 3. Build annual table
var yearlyCollections = [];
for (var year = startYear; year <= endYear; year++) {
  yearlyCollections.push(extractYear(year));
}
var allResults = ee.FeatureCollection(yearlyCollections).flatten();

// 4. Export
Export.table.toDrive({
  collection: allResults,
  description: 'QXP_lake_area_glad_1999_2023',
  folder: 'GEE_exports',
  fileNamePrefix: 'qxp_lake_area_glad_1999_2023',
  fileFormat: 'CSV',
  selectors: ['Hylak_id', 'year', 'water_area_km2']
});

print('Preview', allResults.limit(10));
