// 01_extract_jrc_lake_area.js
// Google Earth Engine script: extract annual lake water area from JRC GSW
// Reference-only workflow for GLAD/JRC overlap diagnostics.
// The primary project extraction is gee/01_extract_glad_lake_area.js.
// for each HydroLAKES polygon on the Qinghai–Xizang Plateau.
//
// Output: CSV with columns Hylak_id, year, water_area_km2
// Export: to Google Drive
//
// IMPORTANT: This is a Code Editor template. The canonical project
// extraction script is scripts/gee_extract_lake_area.py.

// ============================================================
// 1. Load assets
// ============================================================

// HydroLAKES polygons clipped to QXP (asset ID placeholder)
var hydrolakes = ee.FeatureCollection('users/yourname/HydroLAKES_QXP');

// QXP boundary (optional, for visualisation or masking)
var qxpBoundary = ee.FeatureCollection('users/yourname/QXP_boundary');

// ============================================================
// 2. Parameters
// ============================================================

// Adjust startYear/endYear based on JRC YearlyHistory availability.
// Project dataset: JRC GSW Yearly History v1.4.
// Check: https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_YearlyHistory
var startYear = 1984;
var endYear   = 2021;
var years = ee.List.sequence(startYear, endYear);

// ============================================================
// 3. Load JRC Yearly Water Classification History
// ============================================================

var gsw = ee.ImageCollection('JRC/GSW1_4/YearlyHistory');

// ============================================================
// 4. Function: extract water area for a single year
// ============================================================
// waterClass == 2 (permanent surface water) OR waterClass == 3 (seasonal water)
// => treated as "water" for this analysis.
// Pixel area is computed in square metres and summed per lake, then
// converted to km².

function extractWaterAreaForYear(year) {
  year = ee.Number(year);

  // Select the YearlyHistory image for this year
  var waterImage = gsw
    .filterDate(ee.Date.fromYMD(year, 1, 1), ee.Date.fromYMD(year, 12, 31))
    .first();

  // Mask: waterClass == 2 (permanent) or 3 (seasonal)
  var waterMask = waterImage.select('waterClass').eq(2)
    .or(waterImage.select('waterClass').eq(3));

  // Pixel area in m²
  var pixelArea = ee.Image.pixelArea().updateMask(waterMask);

  // Sum water pixel area within each HydroLAKES polygon
  var lakeAreas = pixelArea.reduceRegions({
    collection: hydrolakes,
    reducer: ee.Reducer.sum(),
    scale: 30,               // JRC native resolution
    crs: 'EPSG:4326'         // WGS84 for global lakes
  });

  // Add year and convert m² -> km²
  lakeAreas = lakeAreas.map(function(f) {
    var areaM2 = ee.Number(f.get('sum'));
    var areaKm2 = areaM2.divide(1e6);
    return ee.Feature(null, {
      Hylak_id: f.get('Hylak_id'),
      year: year,
      water_area_km2: areaKm2
    });
  });

  return lakeAreas;
}

// ============================================================
// 5. Map over years (server-side) and flatten
// ============================================================

var yearlyResults = years.map(function(y) {
  return extractWaterAreaForYear(y);
});

// yearlyResults is a list of FeatureCollections; flatten to one FC
var allResults = ee.FeatureCollection(yearlyResults).flatten();

// ============================================================
// 6. Export to Google Drive
// ============================================================

Export.table.toDrive({
  collection: allResults,
  description: 'QXP_lake_area_1984_2021',
  folder: 'GEE_exports',
  fileNamePrefix: 'qxp_lake_area_1984_2021',
  fileFormat: 'CSV',
  selectors: ['Hylak_id', 'year', 'water_area_km2']
});

// ============================================================
// 7. Optional: print preview
// ============================================================

print('First 10 rows of output:', allResults.limit(10));
print('Total features:', allResults.size());
Map.centerObject(qxpBoundary, 5);
Map.addLayer(qxpBoundary, {color: 'black'}, 'QXP Boundary');
Map.addLayer(hydrolakes.draw({color: 'blue', strokeWidth: 1}), {}, 'HydroLAKES');
