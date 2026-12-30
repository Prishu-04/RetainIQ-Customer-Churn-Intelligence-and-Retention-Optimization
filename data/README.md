# RetainIQ data

Daqing Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository. UCI publishes the dataset under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). The raw workbook is unchanged. RetainIQ combines the two sheets in memory and publishes aggregate profiling statistics.

Download [Online Retail II from UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii) and extract `online_retail_II.xlsx` into `data/raw/`. Keep the workbook unchanged. `src.config.WORKBOOK_PATH` resolves this location from the repository root.

Use `data/processed/` for reproducible intermediate files. Both directories ignore local data in Git. Project initialization and its tests work without the workbook.
