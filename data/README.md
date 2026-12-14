# Data sources and citations

Download the following files through the original providers. The [download script](../scripts/fetch_data.py) uses the links below and records the expected SHA-256 checksums in its source. The inputs go in `data/raw/`.

| Input | Exact release and source | Local filename |
| --- | --- | --- |
| Paired 2010 population counts | [IPUMS NHGIS nationwide P table for census tracts, vintage 2023-04-03](https://assets.nhgis.org/differential-privacy/v20230403/nhgis_ppdd_20230403_p_tract.zip) | `nhgis_ppdd_20230403_p_tract.zip`, containing `nhgis_ppdd_20230403_p_tract.csv` |
| USDA tract food-access indicators | [2019 Large Retailer Access Map workbook](https://www.ers.usda.gov/media/5626/2019-large-retailer-access-map-lram-formerly-known-as-the-food-access-research-atlas-fara-data.xlsx?v=63438) | `usda-ers-2019-fara.xlsx` |
| MBTA parent-station locations | [MBTA April 2023 GTFS archive](https://cdn.mbtace.com/archive/20230401.zip) | `mbta-gtfs-20230401.zip` |
| MBTA historical boarding points | [MBTA March 2010 GTFS archive](https://cdn.mbtace.com/archive/20100312.zip) | `mbta-gtfs-20100312.zip` |
| 2010 Census tract polygons | [Census Bureau, 2010 TIGER/Line® tract boundaries for Suffolk County, Massachusetts](https://www2.census.gov/geo/tiger/TIGER2010/TRACT/2010/tl_2010_25025_tract10.zip) | `tl_2010_25025_tract10.zip` |

## Fields and matching

- **NHGIS:** Select Massachusetts with state FIPS `25`. Use `gisjoin` as the tract key, `H7V001_sf` for published 2010 population, and `H7V001_dp` for demonstration population. Percentage gaps use the published count as the denominator and require a positive count.
- **USDA:** Join `CensusTract` to the equivalent 2010 NHGIS tract ID and compare `Pop2010` to the published NHGIS count. The selected measure uses `LAPOP1_10`, `LA1and10`, `LILATracts_1And10`, `LowIncomeTracts`, and the urban or rural distance represented by `Urban`. Use the workbook's stored values because rounding can change which numerators pass the feasibility check.
- **Geography:** The main point-in-polygon match uses the April 2023 MBTA parent station points and 2010 tract polygons. The March 2010 boarding points provide a historical check for Fenway and then-Dudley, now Nubian.

## Source citations

- Van Riper, David, Tracy Kugler, and Jonathan Schroeder. 2023. *IPUMS NHGIS Privacy-Protected 2010 Census Demonstration Data, version 20230403* [Database]. Minneapolis, MN. [Product documentation](https://www.nhgis.org/privacy-protected-2010-census-demonstration-data) · [Data-use terms](https://www.nhgis.org/ipums-nhgis-terms-use)
- U.S. Department of Agriculture, Economic Research Service. 2021. *Food Access Research Atlas, 2019 Large Retailer Access Map (LRAM)* [Data set]. [Download and field lookup](https://www.ers.usda.gov/data-products/food-access-research-atlas/download-the-data) · [Indicator definitions](https://www.ers.usda.gov/data-products/food-access-research-atlas/documentation/large-retailer-access-map-reference-guide)
- Rhone, Alana, Ryan Williams, and Christopher Dicken. 2022. *Low-Income and Low-Foodstore-Access Census Tracts, 2015–19*. U.S. Department of Agriculture, Economic Research Service, EIB-236. [Report](https://www.ers.usda.gov/publications/104157)
- Massachusetts Bay Transportation Authority. 2010 and 2023. Archived General Transit Feed Specification data. [MBTA archive documentation](https://github.com/mbta/gtfs-documentation/blob/master/reference/gtfs-archive.md)
- U.S. Census Bureau. 2010. *TIGER/Line Shapefiles, Census Tracts, Suffolk County, Massachusetts*. [2010 TIGER/Line documentation](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.2010.html)
