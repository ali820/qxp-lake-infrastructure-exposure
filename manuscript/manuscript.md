# Present-day transportation infrastructure exposure to long-term lake expansion across the Qinghai–Xizang Plateau

[Authors — to be added]

---

---

## Highlights

- Present-day exposure assessment of ~48,100 km QXP transport infrastructure to GLAD-derived 1999–2023 lake expansion
- JRC Global Surface Water retained as an independent 1999–2021 reference; strong spatial agreement with GLAD (r = 0.991–0.997)
- LIEI integrates area expansion, expansion rate, distance to transport, and buffer transport length; rankings stable under 624 weight perturbations (ρ = 0.88–1.00)
- 72 expanding lakes identified from 944 assessed; 28% have transport within 5 km; five highest-exposure lakes directly intersect or lie within 300 m of transport

---

## Abstract

Long-term lake expansion across the Qinghai–Xizang Plateau (QXP; also widely referred to as the Qinghai–Tibet Plateau in previous literature) creates a spatial planning question for present-day transportation infrastructure. However, quantitative assessments of this exposure remain limited. Here we evaluate the present-day exposure of current roads and railways to long-term (1999–2023) lake expansion across the QXP. Annual lake area is derived primarily from the GLAD global surface water dynamics waterC2 product, with the JRC Global Surface Water YearlyHistory product retained as an independent 1984–2021 reference for 1999–2021 overlap diagnostics. We identify threshold-defined expanding lakes, overlay them with the contemporary road and railway network, and compute proximity metrics including nearest distance and total transport length within 1, 3, 5, and 10 km buffer zones. A Lake–Infrastructure Exposure Index (LIEI) is constructed by log-transforming and min–max normalising four components: area expansion, expansion rate, inverse distance to transport, and transport length within the 5 km buffer. We identify 72 threshold-defined expanding lakes (ΔA > 1.0 km²; expansion rate > 10%) from 944 assessed lakes ≥ 1.0 km², with a combined expansion of 613 km². Of these, 65 have HydroLAKES geometry within the refined QXP boundary. Overlaying these lakes with ~48,100 km of present-day roads and railways, we find that 28% of expanding lakes have transport infrastructure within a 5 km buffer and the median nearest distance to transport is 23.6 km. The LIEI ranges from 0.12 to 0.78 (mean 0.38) across the 65 assessed lakes and is classified into quartile-based Low, Moderate, High, and Very high exposure categories. The highest-exposure lake (LIEI = 0.78) expanded by 101 km² and lies 0.3 km from the nearest transport segment. Five expanding lakes directly intersect the transport network. Sensitivity analysis with 624 full-factorial weight perturbations shows that LIEI rankings are stable (Spearman ρ = 0.88–1.00; top-30 overlap = 77–100%). GLAD/JRC product consistency over the 1999–2021 overlap shows strong spatial agreement (cross-sectional r = 0.991–0.997) and 97.4% expansion-class agreement, though individual-lake temporal correlation is limited (median r = 0.10) due to near-zero interannual variance in most lake area series. This study provides a reproducible framework for identifying where current transportation infrastructure is most exposed to recent multi-decadal lake expansion on the QXP.

**Keywords:** Qinghai–Xizang Plateau; GLAD waterC2; JRC Global Surface Water; lake expansion; transportation infrastructure; exposure assessment; Lake–Infrastructure Exposure Index

---

## 1. Introduction

The Qinghai–Xizang Plateau (QXP; also widely referred to as the Qinghai–Tibet Plateau) hosts thousands of lakes that have undergone substantial area changes over recent decades. Previous work has documented widespread lake expansion across high Asian plateaus since the 1990s and linked these changes to regional precipitation, glacier melt, and permafrost-related hydrological processes.

The contemporary QXP transportation network includes the Qinghai–Xizang Railway, National Highway 109, and other road and railway corridors across plateau basins and valleys. The co-occurrence of lake expansion and present-day infrastructure creates a spatial-exposure question: where are expanding lakes located relative to the current transportation network? Recent modelling suggests that continued Tibetan Plateau lake expansion could affect road segments and settlements in the absence of mitigation (Xu et al., 2024), while observations along the Qinghai–Tibet Engineering Corridor show that permafrost-related slope deformation can affect major road and railway infrastructure (Luo et al., 2021). These studies motivate spatial screening of lake–infrastructure proximity, although site-specific evidence is required to confirm local impact mechanisms.

This study assesses present-day exposure, not historical risk evolution. We do not reconstruct historical road or railway alignments. Instead, we overlay observed GLAD-derived lake expansion from 1999 to 2023 onto the contemporary transport network. The objectives are to: (1) identify lakes with substantial 1999–2023 expansion using GLAD waterC2; (2) assess GLAD/JRC consistency during the 1999–2021 overlap; (3) quantify proximity between expanding lakes and present-day roads and railways; (4) construct a Lake–Infrastructure Exposure Index (LIEI); and (5) identify spatial hotspots where lake expansion and transport infrastructure coincide.

---

## 2. Materials and Methods

### 2.1 Study Area and Lake Base Map

The study area is defined using a project QXP boundary polygon whose source attribute is `TP_Lake v3.1`, corresponding to the Tibetan Plateau lake dataset v3.1 (Zhang, 2022; Zhang et al., 2019). Lake polygon boundaries are obtained from HydroLAKES v1.0 (Messager et al., 2016). HydroLAKES polygons intersecting the QXP boundary are extracted and used as spatial analysis units.

### 2.2 Annual Lake Area From GLAD waterC2

Annual lake water area is derived primarily from the GLAD global surface water dynamics waterC2 product, which provides annual water-percent layers for 1999–2023 from Landsat Collection 2 imagery (Pickens et al., 2020). For each year, annual lake area is computed as the pixel-area-weighted sum of `water_percent / 100` within each HydroLAKES polygon. This produces an annual mean water-extent metric in km² and avoids imposing a binary threshold on the GLAD water-percent layer. Extraction is implemented in Google Earth Engine using public GLAD waterC2 GeoTIFF tiles and exported with fields `Hylak_id`, `year`, and `water_area_km2`.

JRC Global Surface Water YearlyHistory v1.4 (Pekel et al., 2016) is retained as an independent historical/reference dataset for 1984–2021. Because GLAD and JRC use different water variables and classification algorithms, they are not concatenated into one time series. Instead, JRC is used for consistency diagnostics during the 1999–2021 overlap.

### 2.3 Identification of Expanding Lakes

From the QXP HydroLAKES set, lakes with nominal HydroLAKES area ≥ 1.0 km² are eligible for analysis. The final assessed-lake count is determined after requiring valid GLAD area data in both 1999 and 2023. For each assessed lake, we compute start area, end area, absolute change (ΔA), relative expansion rate, and linear slope. A lake is classified as expanding if `delta_A_km2 > 1.0` and `expansion_rate_percent > 10`.

### 2.4 GLAD/JRC Consistency Diagnostics

During the 1999–2021 overlap, GLAD and JRC annual lake-area series are compared at the lake level. Diagnostics include the number of overlapping years, Pearson correlation, mean difference, RMSE, GLAD-based and JRC-based expansion flags, and expansion-class agreement. These diagnostics are used to assess whether the GLAD extension to 2023 is consistent with the historical JRC reference period.

### 2.5 Present-day Transportation Network

The present-day road layer combines OpenStreetMap trunk highways and Natural Earth 1:10m major-road features clipped to the QXP boundary. Railways are obtained from OpenStreetMap. The processed network currently comprises approximately 48,100 km of mapped roads and railways, with exact class/source summaries written by `scripts/01_prepare_vectors.py`. All vector data are repaired where necessary, reprojected to EPSG:6933 for area and distance calculations, clipped to the QXP boundary, and merged into a single transport layer.

### 2.6 Proximity Metrics and LIEI

For each expanding lake, we compute nearest Euclidean distance to the transport network and total transport length within 1, 3, 5, and 10 km buffers. The LIEI is computed as a weighted sum of four normalised components: log-transformed area expansion, log-transformed expansion rate, inverse distance to transport, and transport length within the 5 km buffer. Default weights are 0.35, 0.25, 0.25, and 0.15, respectively. LIEI scores are classified into Low, Moderate, High, and Very high categories using quartiles.

---

## 3. Results

### 3.1 GLAD/JRC Overlap Consistency

During the 1999–2021 overlap period, all 4,621 HydroLAKES polygons in the multi-year GLAD and JRC data extract have at least one year of overlap, enabling lake-level consistency diagnostics. (The refined QXP boundary used for the main analysis contains 3,803 of these polygons.) Cross-sectional agreement between the two products is excellent: the spatial Pearson correlation between GLAD and JRC lake areas ranges from r = 0.991 to r = 0.997 across individual years (1999–2021). However, lake-level temporal correlation is low (median r = 0.10, interquartile range −0.17 to 0.47) because 76% of assessed lakes show interannual area variability below 0.1 km² in both products—when a time series is nearly flat, Pearson r is dominated by random interannual measurement noise rather than by systematic product disagreement. The median RMSE between GLAD and JRC annual lake-area series is 0.10 km², confirming that absolute measurement differences are small. Expansion-class agreement is 97.4% across all 4,621 overlapping lakes. Among the overlap-period expanding set, GLAD identifies 77 expanding lakes versus 102 in JRC, with GLAD being more conservative. This difference reflects the GLAD annual-percent variable, which integrates ice-cover periods into the denominator and systematically produces lower annual water extent than the JRC binary yearly classification for seasonally frozen lakes on the plateau (Pickens et al., 2020; Pekel et al., 2016). The strong spatial agreement and low absolute RMSE support the use of GLAD as the primary lake-area product for 1999–2023, while the low lake-level temporal correlation is recognised as a near-zero-variance artefact rather than a product quality concern (Moriasi et al., 2007).

### 3.2 Lake Area Change From 1999 to 2023

From the QXP HydroLAKES set, 944 lakes with nominal area ≥ 1.0 km² had valid GLAD annual water area in both 1999 and 2023 and were assessed for area change. These 944 assessed lakes had a combined GLAD-derived water area of 33,261 km² in 1999 and 29,326 km² in 2023, representing a net decrease of 3,935 km² over the 25-year period.

Applying the expansion thresholds (ΔA > 1.0 km² and expansion rate > 10%), 72 lakes (7.6% of assessed lakes) were classified as expanding, with a combined absolute expansion of 613 km². The absolute area change among expanding lakes ranged from 1.0 to 101.0 km² (mean 8.5 km², median 2.9 km²). Relative expansion rates ranged from 10.2% to 700.9% (mean 61.1%, median 30.3%). The five lakes with the largest absolute expansion were Hylak_id 1344 (101 km², 23.1%), 1385 (44.6 km², 13.7%), 1353 (40.8 km², 18.9%), 1372 (39.2 km², 41.8%), and 1477 (39.1 km², 19.3%). Among the 872 non-expanding assessed lakes, 285 showed decreases greater than −1.0 km² and 587 showed changes between −1.0 and +1.0 km² or expansion rates ≤ 10%.

### 3.3 Proximity to Present-day Transport

The present-day transport network used for the proximity analysis comprises 48,115 km of mapped roads and railways across the QXP (45,101 km roads from OSM trunk highways and Natural Earth 1:10m features; 3,013 km railways from OSM). The reduction relative to the original project boundary (70,407 km) reflects the exclusion of western and marginal low-elevation areas in the refined QXP boundary.

Of the 72 GLAD-defined expanding lakes, 65 have HydroLAKES polygons intersecting the refined QXP boundary and are carried forward to the proximity analysis. The nearest Euclidean distance from the lake polygon to the transport network ranges from 0.0 to 156.4 km (mean 39.3 km, median 23.6 km). Seven expanding lakes have transport infrastructure within 1 km, 15 within 3 km, 18 (28%) within 5 km, and 25 within 10 km. Five expanding lakes directly intersect the transport network (distance = 0.0 km): Hylak_id 1452, 14771, 14795, 14843, and 14948. Two additional lakes lie within 300 m: Hylak_id 14861 (0.2 km) and 1344 (0.3 km). Among the 18 expanding lakes with transport within a 5 km buffer, the median transport length inside the buffer is 7.6 km.

### 3.4 Lake–Infrastructure Exposure Index

The LIEI combines log-transformed area expansion (weight 0.35), expansion rate (weight 0.25), inverse distance to transport (weight 0.25), and transport length within the 5 km buffer (weight 0.15). All components are min–max normalised before summation, producing a unitless index bounded between 0 and 1.

Across the 65 expanding lakes retained for the proximity analysis, the LIEI ranges from 0.12 to 0.78 (mean 0.38). Quartile-based classification of these 65 lakes yields 17 Low, 16 Moderate, 16 High, and 16 Very high exposure lakes. The highest-exposure lake is Hylak_id 1344, with LIEI = 0.78, driven by the largest area expansion (101 km²), a 0.3 km nearest distance to transport, and 66.3 km of transport within the 5 km buffer. The second-ranked lake is Hylak_id 14861 (LIEI = 0.71), characterised by a moderate area expansion (10.2 km²) but the second-highest expansion rate (348%), a small nearest distance (0.2 km), and 38.7 km of transport inside the 5 km buffer. Hylak_id 1452 ranks third (LIEI = 0.69), combining a large area expansion (38.7 km²), zero distance to transport, and 48.0 km of transport within 5 km.

The highest-exposure lakes identified by the LIEI are concentrated along three principal transport corridors: the Qinghai–Xizang Railway/National Highway 109 corridor in the central QXP, the Xinjiang–Xizang corridor (National Highway 219) in the western QXP, and the eastern QXP corridor connecting Xining to the southeastern plateau. The full list of the 30 highest-LIEI lakes with their component values and categories is provided in Table S1.

Sensitivity analysis using 624 full-factorial weight perturbations (each base weight multiplied by 0.5, 0.75, 1.0, 1.25, and 1.5, then renormalised) shows that LIEI rankings are stable. The Spearman rank correlation between the baseline and perturbed rankings ranges from ρ = 0.88 to 1.00, and the overlap of top-30 lakes between baseline and perturbed rankings ranges from 77% to 100%. Category changes affect fewer than 15% of lakes in the majority of perturbations.

---

## 4. Discussion

The GLAD/JRC inter-product comparison during the 1999–2021 overlap shows strong spatial agreement (cross-sectional r = 0.991–0.997) and high expansion-class agreement (97.4%), supporting the use of GLAD as the primary lake-area product for the 1999–2023 period. The low lake-level temporal correlation (median r = 0.10) is a near-zero-variance statistical artefact rather than evidence of product disagreement: when a lake's interannual area variability is below 0.1 km² in both products, the Pearson correlation is dominated by random measurement noise (Moriasi et al., 2007). The systematic tendency for GLAD to yield lower annual lake area than JRC — reflected in GLAD identifying fewer expanding lakes (77 vs. 102 in JRC during the overlap) — is consistent with the GLAD annual-percent algorithm, which integrates ice-cover periods into the annual denominator (Pickens et al., 2020). Because seasonal ice cover is common on QXP lakes, the GLAD metric is more conservative and may be more appropriate for infrastructure exposure assessment, where year-round water presence is the relevant hazard condition.

Of the 944 assessed lakes, the 72 expanding lakes account for a combined area gain of 613 km², while the full set of 944 lakes shows a net area loss of 3,935 km² over 25 years. This divergence underscores that lake expansion on the QXP is spatially heterogeneous: a small fraction of lakes are growing substantially while many others are shrinking. The expanding subset is therefore a spatially selective phenomenon, and its spatial overlap with transport corridors is the focus of this assessment.

The proximity analysis reveals that 28% of expanding lakes (18 of 65 with geometry in the refined QXP boundary) have transport infrastructure within a 5 km buffer. Five expanding lakes directly intersect the transport network, and the two closest non-intersecting lakes (Hylak_id 14861 and 1344) lie within 300 m of mapped transport lines and rank among the highest-LIEI lakes. These candidate sites warrant field verification of local topographic gradients, road embankment elevation relative to lake water level, and drainage infrastructure condition. Because the LIEI is a spatial screening index, high-scoring lakes should be interpreted as priority candidates for local-scale investigation rather than as confirmed hazard sites.

The LIEI framework is a spatial screening tool, not a hazard forecast. High LIEI values identify where current infrastructure is close to lakes that expanded during 1999–2023, but they do not demonstrate damage, failure probability, or causal impact. Site-specific interpretation requires local topography, embankment design, drainage structures, permafrost conditions, and field or engineering records.

Several limitations remain. The analysis overlays observed lake expansion onto the contemporary transport network and therefore does not represent historical risk evolution. GLAD and JRC differ in water definitions and algorithms; the GLAD annual-percent metric likely underestimates seasonal maximum water extent for ice-covered lakes. Euclidean buffers do not capture local hydrological connectivity, lake bathymetry, road elevation, or permafrost conditions. The LIEI weights are transparent and configurable but remain expert-assigned; however, the sensitivity analysis demonstrates that the rankings are robust to substantial weight perturbation. Future work could incorporate projected lake expansion under climate scenarios (Xu et al., 2024), seasonal water masks, and higher-resolution digital elevation models to assess overland flow connectivity between expanding lakes and nearby transport segments.

---

## 5. Conclusions

This study provides a reproducible present-day exposure assessment of QXP transportation infrastructure to GLAD-derived long-term lake expansion (1999–2023). From 944 assessed lakes (≥1.0 km²), 72 threshold-defined expanding lakes account for a combined expansion of 613 km²; of these, 65 have HydroLAKES geometry within the refined QXP boundary and are carried forward to the exposure index. Twenty-eight percent of assessed expanding lakes have transport infrastructure within a 5 km buffer, and the median nearest distance to transport is 23.6 km. The LIEI, spanning 0.12–0.78 across the 65 assessed lakes, integrates area expansion, expansion rate, proximity, and buffer transport length into a single screening metric. Sensitivity analysis with 624 weight perturbations confirms that the LIEI ranking is stable (Spearman ρ = 0.88–1.00; top-30 overlap = 77–100%). GLAD and JRC show strong spatial consistency during the 1999–2021 overlap (cross-sectional r = 0.991–0.997; 97.4% expansion-class agreement), supporting the use of GLAD for the 1999–2023 period. The highest-exposure lakes are concentrated along the Qinghai–Xizang Railway/Highway 109 corridor, the western Xinjiang–Xizang corridor, and the eastern QXP transport corridor. These candidate locations are identified for focused monitoring and site-scale assessment when the GLAD waterC2 product is next rerun with additional years. The framework is designed to be re-applied with updated lake area data to track evolving lake–infrastructure exposure patterns across the QXP.

---

## Figure Captions

**Figure 1.** Study area overview. The QXP boundary, all HydroLAKES polygons intersecting the QXP, and the present-day road and railway network.

**Figure 2.** Total GLAD-derived lake water area across assessed lakes from 1999 to 2023. Low-coverage years are masked before trend fitting.

**Figure 3.** Annual GLAD water-area trajectories for the top expanding lakes ranked by ΔA.

**Figure 4.** Start-period (1999) vs. end-period (2023) lake area for assessed lakes.

**Figure 5.** Absolute area expansion vs. relative expansion rate for GLAD-defined expanding lakes, coloured by LIEI category.

**Figure 6.** Classification of assessed lakes by area change type.

**Figure 7.** Histogram of absolute lake area expansion for GLAD-defined expanding lakes.

**Figure 8.** Histogram of nearest Euclidean distance from expanding lake polygons to the present-day transport network.

**Figure 9.** Proximity analysis of expanding lakes to the transport network, including cumulative distance and buffer transport length.

**Figure 10.** Number of expanding lakes in each LIEI exposure category.

**Figure 11.** Spatial distribution of GLAD-defined expanding lakes across the QXP, coloured by LIEI category.

**Figure 12.** Buffer-zone detail maps for the five highest-LIEI lakes.

**Table S1.** The 30 highest-LIEI lakes with component values and exposure categories.

**Figure S1.** Sensitivity of LIEI rankings to weight perturbation.

---

## Data Availability

HydroLAKES v1.0 data are publicly available from https://www.hydrosheds.org. GLAD global surface water dynamics waterC2 data are publicly available from the University of Maryland GLAD waterC2 archive. JRC Global Surface Water YearlyHistory v1.4 data are publicly available via Google Earth Engine (`JRC/GSW1_4/YearlyHistory`). OpenStreetMap data are available from https://www.openstreetmap.org. Natural Earth 1:10m road data are available from https://www.naturalearthdata.com. The QXP boundary polygon in the project input layer records `TP_Lake v3.1` as its source and is treated as a study-area mask derived from the Tibetan Plateau lake dataset v3.1 (Zhang, 2022). Pipeline outputs are available under `data/outputs/`.

---

## References

Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D., & Moore, R. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, 202, 18–27. https://doi.org/10.1016/j.rse.2017.06.031

Luo, L., Zhuang, Y., Zhang, M., Zhang, Z., Ma, W., Zhao, W., Zhao, L., Wang, L., Shi, Y., Zhang, Z., Duan, Q., Tian, D., & Zhou, Q. (2021). An integrated observation dataset of the hydrological and thermal deformation in permafrost slopes and engineering infrastructure in the Qinghai–Tibet Engineering Corridor. *Earth System Science Data*, 13, 4035–4052. https://doi.org/10.5194/essd-13-4035-2021

Messager, M.L., Lehner, B., Grill, G., Nedeva, I., & Schmitt, O. (2016). Estimating the volume and age of water stored in global lakes using a geo-statistical approach. *Nature Communications*, 7, 13603. https://doi.org/10.1038/ncomms13603

Moriasi, D.N., Arnold, J.G., Van Liew, M.W., Bingner, R.L., Harmel, R.D., & Veith, T.L. (2007). Model evaluation guidelines for systematic quantification of accuracy in watershed simulations. *Transactions of the ASABE*, 50(3), 885–900. https://doi.org/10.13031/2013.23153

Pekel, J.-F., Cottam, A., Gorelick, N., & Belward, A.S. (2016). High-resolution mapping of global surface water and its long-term changes. *Nature*, 540, 418–422. https://doi.org/10.1038/nature20584

Pickens, A.H., Hansen, M.C., Hancher, M., Stehman, S.V., Tyukavina, A., Potapov, P., Marroquin, B., & Sherani, Z. (2020). Mapping and sampling to characterize global inland water dynamics from 1999 to 2018 with full Landsat time-series. *Remote Sensing of Environment*, 243, 111792. https://doi.org/10.1016/j.rse.2020.111792

Xu, F., Zhang, G., Woolway, R. I., Yang, K., Wada, Y., Wang, J., & Cretaux, J.-F. (2024). Widespread societal and ecological impacts from projected Tibetan Plateau lake expansion. *Nature Geoscience*, 17, 516–523. https://doi.org/10.1038/s41561-024-01446-w

Zhang, G. (2022). The lakes larger than 1 km² in Tibetan Plateau (v3.1) (1970s–2022). National Tibetan Plateau/Third Pole Environment Data Center. https://data.tpdc.ac.cn/zh-hans/data/7fee8675-d4ab-4f97-8bbf-269e20b7ac16

Zhang, G., Luo, W., Chen, W., & Zheng, G. (2019). A robust but variable lake expansion on the Tibetan Plateau. *Science Bulletin*, 64(18), 1306–1309. https://doi.org/10.1016/j.scib.2019.07.018
