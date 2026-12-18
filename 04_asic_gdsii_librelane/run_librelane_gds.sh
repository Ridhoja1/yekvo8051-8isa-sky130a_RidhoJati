#!/usr/bin/env bash
set -euo pipefail

APP="/home/ridhojati/yekvo_runtime/extracted/squashfs-root/AppRun"
[ -x "$APP" ] || APP="/home/ridhojati/yekvo_runtime/librelane.AppImage"
PDK_ROOT="/home/ridhojati/yekvo_runtime/pdk"
WORK="/home/ridhojati/yekvo8_gds"
SRC_V="/mnt/d/Undip/Undip Materi Smt 7 + TA/VLSI/Workshop_Build your Own 8051 Processor/Result Ridho (8051)/02_rtl_and_sim/yekvo8.v"
SRC_CFG="/mnt/d/Undip/Undip Materi Smt 7 + TA/VLSI/Workshop_Build your Own 8051 Processor/Result Ridho (8051)/04_asic_gdsii_librelane/config.json"
DST="/mnt/d/Undip/Undip Materi Smt 7 + TA/VLSI/Workshop_Build your Own 8051 Processor/Result Ridho (8051)/04_asic_gdsii_librelane"

rm -rf "$WORK"
mkdir -p "$WORK" "$DST"
cp "$SRC_V" "$WORK/yekvo8.v"
cp "$SRC_CFG" "$WORK/config.json"

cd "$WORK"
export APPIMAGE_EXTRACT_AND_RUN=1
export PDK_ROOT="$PDK_ROOT"

"$APP" librelane --pdk-root "$PDK_ROOT" --pdk sky130A --run-tag ridho_8051_r1 "$WORK/config.json" > "$WORK/librelane_flow.log" 2>&1

RUN_DIR="$WORK/runs/ridho_8051_r1"
FINAL="$RUN_DIR/final"

# Copy final tapeout artifacts back to Windows destination
cp "$WORK/librelane_flow.log" "$DST/"
if [ -d "$FINAL" ]; then
    [ -f "$FINAL/gds/yekvo8.gds" ] && cp "$FINAL/gds/yekvo8.gds" "$DST/"
    [ -f "$FINAL/def/yekvo8.def" ] && cp "$FINAL/def/yekvo8.def" "$DST/"
    [ -f "$FINAL/lef/yekvo8.lef" ] && cp "$FINAL/lef/yekvo8.lef" "$DST/"
    [ -f "$FINAL/nl/yekvo8.nl.v" ] && cp "$FINAL/nl/yekvo8.nl.v" "$DST/"
    [ -f "$FINAL/pnl/yekvo8.pnl.v" ] && cp "$FINAL/pnl/yekvo8.pnl.v" "$DST/"
    [ -f "$FINAL/sdf/nom_tt_025C_1v80/yekvo8__nom_tt_025C_1v80.sdf" ] && cp "$FINAL/sdf/nom_tt_025C_1v80/yekvo8__nom_tt_025C_1v80.sdf" "$DST/"
    [ -f "$FINAL/metrics.json" ] && cp "$FINAL/metrics.json" "$DST/final_metrics.json"
fi
[ -f "$RUN_DIR/final/metrics.json" ] || find "$RUN_DIR" -maxdepth 2 -name "metrics.json" -exec cp {} "$DST/final_metrics.json" \;

# Render HD GDSII layout PNG via KLayout (using SKY130A layer properties)
LYT="$PDK_ROOT/sky130A/libs.tech/klayout/tech/sky130A.lyp"
if [ -f "$DST/yekvo8.gds" ]; then
    cat > "$WORK/render_gds.py" <<'PYEOF'
import sys
import pya

gds_path, lyp_path, png_path = sys.argv[1], sys.argv[2], sys.argv[3]
lv = pya.LayoutView()
lv.load_layout(gds_path, 0)
if lyp_path and pya.File.exists(lyp_path):
    lv.load_layer_props(lyp_path)
lv.max_hier()
lv.zoom_fit()
lv.set_config("background-color", "#0f172a")
lv.set_config("grid-visible", "false")
lv.save_image(png_path, 2400, 2400)
print("SAVED_GDS_PNG:", png_path)
PYEOF
    "$APP" klayout -zz -r "$WORK/render_gds.py" -rd dummy=1 "$WORK/runs/ridho_8051_r1/final/gds/yekvo8.gds" || true
    # Alternative: klayout python API directly inside librelane python
    "$APP" python3 -c "
import klayout.lay as lay, pathlib
lv = lay.LayoutView()
lv.load_layout('$RUN_DIR/final/gds/yekvo8.gds', 0)
lyp = '$LYT'
if pathlib.Path(lyp).is_file():
    lv.load_layer_props(lyp)
lv.max_hier()
lv.zoom_fit()
lv.set_config('background-color', '#0f172a')
lv.set_config('grid-visible', 'false')
lv.save_image('$WORK/yekvo8_gds_hd.png', 2400, 2400)
print('KLAYOUT_PNG_OK')
" > "$WORK/render_gds.log" 2>&1 || true
    [ -f "$WORK/yekvo8_gds_hd.png" ] && cp "$WORK/yekvo8_gds_hd.png" "$DST/"
    [ -f "$WORK/render_gds.log" ] && cp "$WORK/render_gds.log" "$DST/"
fi

echo "LIBRELANE_GDS_FLOW_DONE"
