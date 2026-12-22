# Interactive atlas of civilizations

Explore how states, nations and empires changed over time, and turn your view into a printable atlas.

<p align="center">
  <img src="output/web_example.png" alt="Interactive atlas showing a timeline of civilizations and controls for exploring history" width="800">
  <br>
  <em>Explore civilizations and customize the timeline in your browser.</em>
</p>

<p align="center">
  <img src="output/example.svg" alt="Example vertical atlas showing the relative territory of civilizations over time" width="450">
  <br>
  <em>An example SVG poster generated with the atlas.</em>
</p>

## Explore

- Compare historical lineages, modern countries, or individual [Cliopatria](https://github.com/Seshat-Global-History-Databank/cliopatria) polities.
- Zoom into a period, choose civilizations and regions, and compare absolute territory or shares of the selection.
- Adjust the time scale, grouping, colors and smoothing.
- Export the chart as a PNG or create a printable SVG poster with optional historical events, date gridlines and a regional legend.

SVG timelines start at the first selected civilization in the chosen range, using its original dates rather than the smoothed values.

## Get started

Clone the repository with Git LFS and open `output/explorer.html` in a browser. To download the data and rebuild the standalone explorer:

```sh
git lfs pull
python3 src/smoothing/explorer.py
```

### Update Cliopatria

The repository includes the Cliopatria GeoJSON and its allocation cache. If you replace the GeoJSON, regenerate the cache and rebuild:

```sh
python3 -m pip install 'shapely>=2.1,<3' 'pyproj>=3.6,<4'
python3 -m src.smoothing.cliopatria_overlap data/cliopatria.geojson data/cliopatria.allocations.json.gz
python3 src/smoothing/explorer.py
```

Alternatively, use `data/cliopatria_data.geojson` and `data/cliopatria_data.allocations.json.gz`.

## About the data

Territorial areas, dates and regional assignments are estimates. Shares are relative to the selected civilizations, and overlapping polities may still be counted more than once.

The atlas uses historical population estimates from Wikipedia, modern country data from the World Bank, and historical events from [World History Encyclopedia](https://www.worldhistory.org/) (CC BY-NC-SA, unless otherwise noted). Optional Cliopatria data: Reba et al. (2025), [doi:10.1038/s41597-025-04516-9](https://doi.org/10.1038/s41597-025-04516-9), CC BY 4.0.
