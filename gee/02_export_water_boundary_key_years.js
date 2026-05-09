// 02_export_water_boundary_key_years.js
// Google Earth Engine Code Editor template: export water boundary rasters for key years.
//
// Key years: 1984, 1990, 2000, 2010, 2021
//
// Output: GeoTIFF water masks exported to Google Drive for each key year.
// These rasters can be used for visualisation and supplementary maps.
//
// IMPORTANT: If the JRC YearlyHistory collection does not cover a given
// year, skip that year or substitute the nearest available year.

// ============================================================
// 1. Load assets
// ============================================================

var qxpBoundary = ee.FeatureCollection('users/yourname/QXP_boundary');

// ============================================================
// 2. Key years
// ============================================================

var keyYears = [1984, 1990, 2000, 2010, 2021];
// If any key year is unavailable, adjust in the script or note in comments.

// ============================================================
// 3. Load JRC Yearly History
// ============================================================

var gsw = ee.ImageCollection('JRC/GSW1_4/YearlyHistory');

// ============================================================
// 4. Export function for a single year
// ============================================================

function exportWaterBoundary(year) {
  // Select the water class image for that year
  var waterImage = gsw
    .filterDate(ee.Date.fromYMD(year, 1, 1), ee.Date.fromYMD(year, 12, 31))
    .first();

  // Binary water mask: waterClass 2 or 3
  var waterMask = waterImage.select('waterClass').eq(2)
    .or(waterImage.select('waterClass').eq(3))
    .selfMask()
    .clip(qxpBoundary);

  // Export as GeoTIFF
  Export.image.toDrive({
    image: waterMask,
    description: 'QXP_water_boundary_' + year,
    folder: 'GEE_exports',
    fileNamePrefix: 'qxp_water_boundary_' + year,
    scale: 30,
    region: qxpBoundary.geometry().bounds(),
    maxPixels: 1e12
  });
}

// ============================================================
// 5. Loop over key years and export
// ============================================================

keyYears.forEach(function(year) {
  exportWaterBoundary(year);
});

// ============================================================
// 6. Preview
// ============================================================

Map.centerObject(qxpBoundary, 5);
Map.addLayer(qxpBoundary, {color: 'black'}, 'QXP Boundary');
print('Export tasks submitted for years:', keyYears);
