#!/usr/bin/env bash
#
# run_pipeline.sh
# Execute the full QXP lake-infrastructure exposure analysis pipeline.
# Stops on first error (set -e).
#
# Usage:
#   bash run_pipeline.sh
#

set -e

PYTHON="${PYTHON:-/opt/miniconda3/envs/gee/bin/python}"

echo "============================================"
echo " QXP Lake-Infrastructure Exposure Pipeline"
echo "============================================"
echo ""

# Step 00 — Check inputs
echo ">>> [00/07] Checking input files..."
$PYTHON scripts/00_check_inputs.py
echo ""

# Step 01 — Prepare vectors
echo ">>> [01/07] Preparing vector layers..."
$PYTHON scripts/01_prepare_vectors.py
echo ""

# Step 02 — Lake area change
echo ">>> [02/07] Computing lake area change..."
$PYTHON scripts/02_lake_area_change.py
echo ""

# Step 03 — GLAD/JRC consistency diagnostics
echo ">>> [03/07] Computing GLAD/JRC consistency diagnostics..."
$PYTHON scripts/07_water_product_consistency.py
echo ""

# Step 04 — Transport proximity
echo ">>> [04/07] Computing transport proximity..."
$PYTHON scripts/03_transport_distance.py
echo ""

# Step 05 — Exposure index
echo ">>> [05/07] Computing LIEI..."
$PYTHON scripts/04_exposure_index.py
echo ""

# Step 06 — Figures
echo ">>> [06/07] Generating figures..."
$PYTHON scripts/05_figures.py
echo ""

# Step 07 — Sensitivity analysis
echo ">>> [07/07] Running sensitivity analysis..."
$PYTHON scripts/06_sensitivity_analysis.py
echo ""

echo "============================================"
echo " Pipeline complete."
echo " Outputs in data/outputs/"
echo "============================================"
