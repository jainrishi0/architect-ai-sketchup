# Site and climate: panel actions

Backend for the "Site & climate" page. Ruby: `extension/architect_ai/site.rb`. Engine: `engine/architect_engine/site.py`.
Every action is `(args, &done)` and calls `done.call(ok, text, data)` once. `ok = false` carries a plain sentence in `text`
(no network, place not found, service down); it never hangs (engine requests have timeouts, the job has progress, `Jobs` gives up after 10 minutes).
The first lookup of a place can take 30 to 90 s (Overpass is slow); the same place again comes from the disk cache in a second or two
(`%LOCALAPPDATA%\ArchitectAI\site_cache`; set `refresh: true` to ignore it).

## Actions

| action | args | data |
|---|---|---|
| `site_lookup` | `plot` (optional: `[[lat, lon], ...]` 3+ corners drawn on the map), `front_edge` (index of the edge from corner i to i+1; omitted = the edge nearest a mapped road), `setbacks_m` `{front, rear, side}` (default 3 / 1.5 / 1.5); `query` (address, place name, pasted Google Maps / OSM link, or "lat, lon") **or** `lat` + `lon`; `floor` (0 = ground) **or** `height_m`; `facing_deg` (compass azimuth the main facade faces, 0 = N, 90 = E); `radius_m` (100..600, default 300); `roof_area_m2` (default 100, for rainwater); `default_levels` (storeys assumed for untagged buildings, default 2); `refresh` | the result object below; also stored on the model |
| `site_last` | none | the stored result, or `null` with ok true and text "No site lookup stored..." (use on page open) |
| `site_sun` | `lat`, `lon` (else the stored lookup); `date` `YYYY-MM-DD`; `time` `HH:MM` local; `utc_offset_h` | sun position object |
| `site_apply_sun` | `north_angle` (deg; omitted keeps the model setting); or `align_plot: true` (north turned so the widest exterior door of the house faces the front edge of the stored plot); `date`, `time` (local, optional: sets shadow time); `show_shadows` (default true) | `{lat, lon, tz_offset_h, north_angle, shadow_time_utc, sketchup_sun:{altitude_deg, azimuth_deg}, computed_sun (site_sun result, NOAA), difference_deg:{altitude, azimuth}, aligned_to_plot:{az, door, room, plot_front_deg, north_angle}|null}` |
| `site_search` | `query` (address text) | `{query, hits: up to 8 x {display_name, lat, lon, type, category}}` (Nominatim through the engine, cached) |
| `site_open_map` | `provider` `google` (default) or `osm`; `lat`, `lon` (else stored) | `{url, provider}` (opened with `UI.openURL`) |

Height rule: `height_m` wins, else `floor * 3 + 1.5` m (window mid-height). `site_apply_sun` and `site_open_map` need a stored lookup (or lat/lon for the map).
Time zone is the standard offset from Open-Meteo (no daylight saving; India has none).

## `site_lookup` result (`data`)

```
query, generated_utc
location: {lat, lon, name, display_name, country, country_code, state, city, suburb, postcode, source: nominatim|maps_url|latlon,
           timezone, utc_offset_h, elevation_m}
height:   {floor, height_m, facing_deg, radius_m, rule}
links:    {google_maps, openstreetmap}                       // open in the browser, no API key
surroundings:
  summary: {radius_m, buildings:{count, height_sources:{height_tag, levels_tag, assumed}, mean_height_m, max_height_m, built_coverage_pct,
            tallest:[{name,height_m,dist_m,az_deg,height_src}]}, roads:{count,by_class,nearest_major}, water:{count,nearest_m,nearest_name},
            green:{count,trees_tagged,green_area_m2,green_cover_pct_approx}, poi:{school|health|worship|shop|transit:{count,nearest_m,nearest_name,nearest_kind}},
            site_building:{height_m,levels,name}|null, note}
  features: [ {type:"Feature", properties:{class: building|road|water|green|poi|tree, id, name, kind, dist_m, az_deg, height_m?, levels?, height_src?, group?},
               geometry:{type: Polygon|LineString|Point, coordinates: lon/lat}, xy:[[east_m, north_m],...]} ]   // nearest first, capped per class
  feature_totals: {building:n,...}, features_truncated: {building:bool,...}, projection:{origin_lonlat, xy}
forecast: {current, current_units, daily, daily_units} | null           // Open-Meteo, 7 days
climate:
  period: "2016-2025"
  monthly: 12 x {month, tmin_mean_c, tmean_c, tmax_mean_c, tmax_abs_c, tmin_abs_c, precip_mm, rain_days, rh_pct, wind_ms, radiation_kwh_m2_day,
                 sunshine_h_day, cloud_pct, hdd18, cdd24}
  annual: {years, tmean_c, tmax_mean_c, tmin_mean_c, precip_mm, rain_days, hdd18, cdd24, radiation_kwh_m2_year, sunshine_h_year, rh_pct}
  koppen: {code, name, tann_c, pann_mm, pdry_mm}
  india_zone: {zone: hot-dry|warm-humid|temperate|cold|composite, months_by_class, note} | null (outside India)
  degree_days: {hdd_base_18, cdd_base_24, monthly_hdd, monthly_cdd}
wind_rose: {bins_ms:["0.5-2","2-4","4-6","6-8",">8"], sectors:16 x {name,deg,total_pct,bins_pct:[5]}, calm_pct, mean_speed_ms_10m,
            prevailing:{name,deg,pct}, prevailing_by_season:{"Dec-Feb"|"Mar-May"|"Jun-Sep"|"Oct-Nov":{name,deg,pct_of_season}}, convention, hours}
sun: {year, utc_offset_h, svg_note, today:{...site_sun result},
      paths: 14 x {date,label,kind: month|solstice|equinox,sunrise,sunset,solar_noon,day_length_h,noon_alt,
                   points:[{hour,alt,az,x,y,shadow_ratio}]}}            // x,y on a unit disc, north up: draw at cx + x*R, cy + y*R
obstruction: {observer_height_m, max_alt_deg, sky_view_pct,
              horizon:{step_deg:2, alt_deg:[180], svg:[[x,y]x180]},       // obstruction angle per azimuth, same unit disc as the sun paths
              blockers:[{id,name,height_m,height_src,dist_m,az_deg,alt_deg,az_from,az_to}],
              facades:[{facade: N|E|S|W|main, normal_deg, possible_h_day_mean, lit_h_day_mean, lost_h_day_mean, lost_pct, worst_month,
                        monthly:[12 x {month,possible_h,lit_h,lost_h}]}]}   // direct-sun hours on the 21st of each month
recommendations: [{topic: orientation|overhangs|main facade|ventilation|glazing|humidity|rainwater|solar|overshadowing|climate, text, data?}]
  overhangs.data: {N|E|S|W|main: {sun_on_facade_in_hot_month, profile_angle_deg, overhang_depth_m_per_m_window, vertical_fins_better}}
  ventilation.data: {prevailing_annual, monsoon, winter, wind_speed_at_height_ms, leeward, wind_to_main_facade_deg?}
  rainwater.data: {roof_area_m2, runoff_coeff, annual_litres, monthly_litres[12], storage_peak_10day_litres, formula}
sources: [{name, url, use, accessed, licence}]                          // show the licence lines (ODbL, CC BY 4.0)
plot: null | {latlon, xy (m round the pin), area_m2, area_ft2, perimeter_m, edges:[{i, length_m, facing_deg, facing, road_m, role: front|rear|side, setback_m}],
       front_edge, front_facing_deg, front_facing, front_rule, setbacks_m, buildable_xy|null, buildable_area_m2|null, centroid_m, note}
       // no facing_deg given: the plot front sets height.facing_deg (height.facing_source says so)
detail: climate_data.detail() - the same data the climate sheets draw: sun[12 x {month, sunrise, sunset, solar_noon, day_length_h, noon_alt_deg}],
        hourly {temp_c[12][24], rh_pct[12][24], source}, comfort[12 x {t_comf, lo, hi, hi_with_air, pct_hours_comfort, pct_hours_comfort_with_air}],
        wind_seasons {season: {sectors[16 x {name, deg, pct, bins_pct[5]}], calm_pct, mean_ms, prevailing, source: "hourly archive"|"modelled ..."}},
        season_labels, monsoon {months, text, share_pct}, mode cooling|heating|mixed, hot_month, radiation {months, annual_kwh_m2 {roof, N..NW}},
        facades [{facade, azimuth, annual_kwh_m2, level, sun_hours, overhang_m_per_m, shading, wwr, glazing, insulation, ventilation}], roof, notes
cached_parts: [hosts answered from the disk cache]
warnings: [text]                                                          // parts that failed; the page still shows the rest. When a service does not
                                                                          // answer, an older saved copy of the same request is used and named here
```

Any of `forecast`, `climate.*`, `wind_rose` can be `null` and `surroundings.summary` can be `null` when its service was down (see `warnings`).
Untagged OSM buildings get an assumed height (levels x 3 m, `height_src: "assumed"`): say so on the page.

## `site_sun` result

`{lat, lon, utc_offset_h, date, time, altitude_deg, azimuth_deg, compass, above_horizon, shadow_ratio, sunrise, sunset, solar_noon, day_length_h, polar}`

## Registration (done by the owner of those files)

- `main.rb` line 6 list: add `site` after `studio`.
- `actions.rb` ~line 964 action name list: add `site_lookup site_last site_sun site_apply_sun site_open_map`.
- `commander.rb`: optional one line per action next to `model_snapshot` (name => [description, writes_model, schema]); `site_apply_sun` writes the model.
- `server.py` `KINDS`: already added (engine regression finished); the two lines are
  - `"site.lookup": lambda params, job: __import__("architect_engine.site", fromlist=["job"]).job(params, job.report),`
  - `"site.sun": _direct(lambda d: __import__("architect_engine.site", fromlist=["sun_job"]).sun_job(d)),`
  - `"site.search": _direct(lambda d: __import__("architect_engine.site", fromlist=["search_job"]).search_job(d)),`
