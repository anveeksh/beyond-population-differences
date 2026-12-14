# Beyond Population Differences

**Census classification stability in Massachusetts and two Boston food-access case studies**

Anveeksh Mahesh Rao · Northeastern University

This course project examines when differences between two versions of the same 2010 Census population count change how a census tract is classified. It compares published counts with the April 2023 privacy-protected demonstration counts across Massachusetts, then tests how a USDA food-access indicator responds when only the tract population total is substituted.

![Boston locator map highlighting the 2010 Census tracts containing Fenway and Nubian MBTA stations](figures/station-locator.png)

*Study locations in Suffolk County. Station points are from Massachusetts Bay Transportation Authority GTFS. Tract boundaries are from U.S. Census Bureau 2010 TIGER/Line®.*

## Findings

- The counts differed in **1,238 of 1,478 tracts (83.76%)**. The mean absolute difference was **1.98 residents**, and the maximum was **8**. Both versions totaled **6,547,629** residents statewide.
- **Five tracts crossed four of the 18 illustrative cutoffs**. A crossing occurs when exactly one count is at or above the cutoff.
- Fenway Station is in tract **102.04** and Nubian Station is in tract **806.01**. Both tracts kept the same USDA classification under either population total in the substitution test.
- The USDA statewide check reproduced the published flags in **797** tracts with usable reported numerators. Neither flag changed after substitution in those tracts. Of **646** tracts with missing numerators, **643** combined flags were logically stable and **3** remained unresolved.

The 18 population cutoffs are hypothetical. The USDA test holds the estimate of people living beyond the relevant distance, the low-income flag, and the distance rule fixed. A full USDA reconstruction would require historical retailer inputs and a new estimate of the population beyond the distance cutoff. Both Census releases used disclosure avoidance, and the paired comparison measures differences between public data products.

## Results and data sources

| File | Content |
| --- | --- |
| [Population summary](results/population_summary.json) | Count differences and statewide totals |
| [Population groups](results/population_groups.csv) | Mean count gaps and mean and median percentage gaps by published tract size |
| [All 18 cutoff results](results/threshold_results.csv) | Crossing counts, rates, and directions |
| [Station tract crosswalk](results/station_tracts.csv) | Fenway and Nubian station assignments and a historical-feed check |
| [USDA statewide summary](results/usda_summary.json) | Match counts, feasibility exclusions, and stability checks |
| [USDA station cases](results/usda_station_cases.csv) | Numerator availability, effective cutoffs, and outcomes of the substitution test |

[Data sources and citations](data/README.md) identifies the exact release for each input. The scripts download the original data into an ignored local directory and verify file checksums before analysis. The repository contains the code, derived results, and a station locator. Obtain NHGIS data from IPUMS under its [data-use terms](https://www.nhgis.org/ipums-nhgis-terms-use).

## Reproduce the results

Use Python 3.12 or later. The geographic check uses the packages in [requirements.txt](requirements.txt). The download and tabular analysis scripts use Python's standard library. Run the commands from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/fetch_data.py
```

Use the USDA **XLSX** workbook if downloading manually. The analysis uses the precision stored in that workbook. The [data guide](data/README.md) lists the filenames and direct downloads.

```bash
python scripts/analyze_census.py \
  --nhgis data/raw/nhgis_ppdd_20230403_p_tract.csv \
  --output-dir reproduced

python scripts/analyze_usda.py \
  --nhgis data/raw/nhgis_ppdd_20230403_p_tract.csv \
  --atlas data/raw/usda-ers-2019-fara.xlsx \
  --output-dir reproduced

python scripts/locate_stations.py \
  --gtfs data/raw/mbta-gtfs-20230401.zip \
  --historic-gtfs data/raw/mbta-gtfs-20100312.zip \
  --tiger data/raw/tl_2010_25025_tract10.zip \
  --output-dir reproduced
```

Compare the generated files in `reproduced/` with the checked-in tables in [results/](results/).

## Citation

Rao, Anveeksh Mahesh. *Beyond Population Differences: Census Classification Stability in Massachusetts and Two Boston Food-Access Case Studies*. Course project, Northeastern University, 2026. See [CITATION.cff](CITATION.cff) and the [dataset citations](data/README.md).

Professor Jayshree Sarathy encouraged the use of a documented decision rule. OpenAI ChatGPT assisted with manuscript revisions, documentation checks, and reproducibility materials. An earlier version used Anthropic Claude for explanatory diagrams.
