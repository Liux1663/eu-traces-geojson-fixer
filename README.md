# eu-traces-geojson-fixer

**Zero-dependency RFC-7946 GeoJSON validator & auto-repair CLI + Browser Tool for European Commission TRACES NT (EU Deforestation Regulation 2023/1115 / EUDR).**

- **Live Browser Tool (100% Client-Side, Zero Login):** [https://liux1663.github.io/eu-traces-geojson-fixer/](https://liux1663.github.io/eu-traces-geojson-fixer/)
- **Cloud-Piercing Sentinel-1 SAR + Batch Excel-to-TRACES 5-File Customs Pack:** [https://terraeo.com/eudr](https://terraeo.com/eudr)

## What It Fixes Automatically

Over 60% of first-time supplier farm GeoJSON uploads to the EU **TRACES NT** portal fail schema validation. `eu-traces-geojson-fixer` repairs and audits:

1. **Unclosed Exterior Polygon Rings** (`first_vertex != last_vertex`) -> Auto-closes loop to exact 6-decimal WGS-84 match.
2. **Duplicate Consecutive GPS Vertices** -> Strips handheld GPS jitter duplicates.
3. **EUDR Article 9 `4.0 Hectare` Rule** -> Flags illegal single-Point submissions on estates `>= 4.0 ha`.
4. **Coordinate Precision & CRS Bounds** -> Verifies `EPSG:4326` (`WGS-84`) bounds and checks `>= 6` decimal precision (`~0.11m`).
5. **Polygon Self-Intersections** -> Detects figure-8 boundary crossings before EU customs rejection.

## Quick CLI Usage (Zero Dependencies, Python 3.8+)

```bash
python traces_fixer.py supplier_plots.geojson -o traces_ready.geojson
```

## Need Live Dec 31, 2020 Satellite Deforestation Proof or Excel Batch Conversion?

Fixing GeoJSON topology is Step 1. Under **EUDR Articles 9 & 10**, EU operators must also retain 5-year evidence of **zero post-2020 deforestation** — even over tropical origins (Indonesia, Malaysia, Brazil, Vietnam, Côte d'Ivoire) with 70%+ cloud cover:

- **[TerraEO Live EUDR Radar Workbench](https://terraeo.com/eudr)** ([中文版工作台](https://terraeo.com/eudr?lang=zh)): Fuses cloud-penetrating **Copernicus Sentinel-1 C-Band SAR** with **10m ESA WorldCover 2020** baselines, converts raw supplier Excel/CSV/KML sheets into clean TRACES `FeatureCollection` files, segregates high-risk plots, and exports signed SHA-256 5-file customs ZIP packages (`$19` one-time per 25-plot shipment, zero subscription).
- **[24-Hour Engineer Concierge (`$199/shipment`)](https://terraeo.com/concierge)**: Email messy supplier spreadsheets or KML folders -> receive a verified TRACES NT-ready 5-file customs ZIP within 24 hours.
- **[White-Label Agency / Broker Sample Dossier](https://terraeo.com/sample-dossier?corridor=eu_customs&lang=en)** · **[QGIS 3.22+ Desktop Plugin](https://github.com/Liux1663/terraeo-qgis-plugin)** · **[Python SDK](https://github.com/Liux1663/terraeo-python-sdk)** · **[Claude/Cursor MCP Server](https://github.com/Liux1663/terraeo-mcp)**

## License

MIT
