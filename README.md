# Transit ridership map

An interactive map and ranked list of how heavily every Metro Vancouver bus, SkyTrain, SeaBus and West Coast Express
route and station is used, 2016 to 2025. It is the `/transit/` section of [Pattullometrics](https://pattullometrics.pages.dev/transit/),
whose deploy job copies `site/` from this repo.

`site/` is static and complete. To run it: `python -m http.server 8000 -d site`, then open http://localhost:8000

## Where each year comes from

All of it is from TransLink's yearly [Transit Service Performance Reviews](https://www.translink.ca/tspr). `source/` is sorted
by the report each file was published with.

| Year | Buses | SkyTrain, SeaBus, West Coast Express |
|---|---|---|
| 2011 | PDF route pages of the 2012, 2013 and 2015 reports | 2015 report: Canada Line, SeaBus, West Coast Express, one-day Expo and Millennium station counts |
| 2012 to 2015 | PDF route pages of the 2012 to 2016 reports | 2015 and 2016 reports: Canada Line, SeaBus, West Coast Express (not 2013) |
| 2016 | PDF route pages of the 2016 report | 2019 report |
| 2017 | yearly totals, and boardings per hour for the 25 highest and 25 lowest routes, from the 2017 report's PDF | 2019 report |
| 2018 | 2022 report; NightBus and a few others from the 2018 PDF | 2019 and 2022 reports |
| 2019, 2022 | 2022 report | 2022 and 2023 reports |
| 2020, 2021 | fall daily boardings only | fall daily boardings only (no SeaBus in 2020) |
| 2023 to 2025 | 2025 report | 2025 report |

- TransLink changed how it counts bus boardings in 2022 (counters on buses before, Compass Card data since).
- Canada Line totals for 2016 and 2017 were read from the 2018 rail dashboard; Expo/Millennium is the SkyTrain station total less that.
- TransLink publishes Expo and Millennium as one total. The split is an estimate from station boardings: one-line stations count
  toward their line, and the three shared stations are divided by the passengers each line carries beside them. For 2017 it gives
  73/13/13% (Expo only, Millennium only, shared); TransLink's 2017 review says 75/13/12%.
- An interchange is one station with a part per line (`p` in `routes.json`), and its total is the sum of the parts. West Coast Express has its
  own counts. SkyTrain is counted per station, so where lines meet it is divided: at Waterfront by the passengers leaving on each line
  (`Outbound` volumes; for 2020 and 2021 the mean of the 2019 and 2022 shares), elsewhere as in the Expo/Millennium split. SeaBus at
  Waterfront is its northbound half: the fall northbound share from 2017 on, half before that, TransLink's own terminal count in 2021.
  A part with no figure is left out of the total and the page says so. Each dot is placed at its line's platforms in the schedule.
- Station boardings and exits by hour are weekday averages: 2016 to 2019 and 2022 to 2025 (West Coast Express from 2018).
- The 95, 96, 239 and 43 became the R5, R1, R2 and R4. Their 2018 totals under the old and new numbers agree.
- Bus lines are drawn as they ran each fall (`source/route-lines/`): 2018 to 2024 from a weekly archive of TransLink's route patterns,
  [translink-derived-datasets](https://github.com/carsonyl/translink-derived-datasets); 2015 to 2017 and 2025 from
  TransLink's schedules of 16 October 2015, 22 October 2016, 21 October 2017 (kept by [OpenMobilityData](https://transitfeeds.com)) and 30 August 2025.
  No older schedule was found, so 2011 to 2014 use the 2015 lines. Gaps are filled from TransLink's own route layer, or the nearest year. `python -I build/fetch_route_lines.py <dir>` refetches.
- 2011 to 2015, and buses for 2016 (`source/older/`): read from the route and station pages of the 2012 to 2016 review PDFs, which the Internet Archive kept.
  `python -I build/read_old_reports.py <dir>` downloads and reads them (needs PyMuPDF). Where reports overlap the newest is used; 99% of repeated figures agree.
  2010 is read too but not shown, as only 86 routes were found. Expo and Millennium have no totals before 2016, only one-day station counts in 2011.
- Bus loops and exchanges (`source/exchanges/`, `build/fetch_exchanges.py`): TransLink's TSPR open data catalogue, falls of 2019 and 2022 to 2024.
  2025 is not out yet, so it is an estimate (`est`): each route's riders at a loop in fall 2024, times that route's change from fall 2024 to fall 2025.
  The build prints how the same method would have done. Typical weekday error is 3.4% for 2023 (10.0% if the last count is repeated) and 7.4% for 2024 (6.9%).
  Once `build/fetch_exchanges.py` brings in 2025 counts, they replace the estimate.
- Colours are from TransLink's brand guide, except Expo, which uses the dark blue in the schedule data. Local buses use a red scale, a hue
  no TransLink service uses: pale to deep red on the light map, dark to bright red on the dark one, never white. On the dark map Expo, West Coast
  Express and SeaBus are lightened so they can be seen without an outline.

## Layers and map views

- The five service buttons switch layers on and off in any mix. Lists, ranks, stations and the map follow them; switching the last one off brings all five back.
- Satellite tiles come from Esri World Imagery and load only when chosen.
- Population, Jobs and Zoning are separate layers that can be combined. `python build/fetch_land.py CACHE_DIR site` writes all three; its header explains the method.
  - Population follows the year: 2016 and 2021 census areas scaled to Statistics Canada's July estimate for each municipality. Years between censuses are estimates, not counts, and 2011 to 2015 use the 2016 pattern.
  - Jobs are the 2021 census by census tract of usual workplace. Other years keep that spread and move the regional total with Statistics Canada's yearly employment and the 2016 census total.
  - Zoning is the UBC Sociology and MountainMath harmonised map, 2020. Vancouver has its own maps from 2011, 2015, 2017 and 2018 (Internet Archive), and Vancouver, Burnaby, Surrey and Coquitlam use today's maps from 2024.
- Figures marked ~ are estimates (`est` in `routes.json`): 2017 weekday, Saturday and Sunday bus riders from each route's yearly total, and the Expo and Millennium lines for 2011 to 2015 from their combined yearly total (`source/older/rail_yearly_annual_report.csv`), split as in 2016.
- A bus loop's dot sits at the rider-weighted middle of its stops, not TransLink's centre point, which can be over 100 m off. In years without loop counts, a loop's buses are the routes that reached it that year.

## Rebuilding

```
curl -LO https://gtfs-static.translink.ca/gtfs/google_transit.zip     # unzip into gtfs/
python -I build/build_data.py source gtfs site                        # routes.json, network.json
python build/check.py                                                 # compare with the spreadsheets
node build/build_basemap.mjs <node_modules> site/basemap.json         # only if the streets need refreshing
```

The basemap script needs `@mapbox/vector-tile` and `pbf`. Python needs nothing beyond the standard library.

## Licences

Contains information licensed under the Open Government Licence – TransLink. Route data used in this product is provided by
permission of TransLink. TransLink assumes no responsibility for the accuracy or currency of the Data used in this product or
service. Streets and water © OpenStreetMap contributors (ODbL), via OpenMapTiles and OpenFreeMap. This is not a TransLink product.
