# RetainIQ data

Download [Online Retail II from UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii) and extract `online_retail_II.xlsx` into `data/raw/`. Keep the workbook unchanged. `src.config.WORKBOOK_PATH` resolves this location from the repository root.

Use `data/processed/` for reproducible intermediate files. Both directories ignore local data in Git. Project initialization and its tests work without the workbook.
