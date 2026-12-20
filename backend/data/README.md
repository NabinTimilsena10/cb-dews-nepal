# Data files

| File | What it is | Source | Loaded with |
|---|---|---|---|
| `pokhara_wards_9_11.geojson` | Real boundaries of Pokhara Metropolitan City wards 9 and 11, the **pilot wards** | OpenStreetMap (open data) | `python manage.py load_wards data/pokhara_wards_9_11.geojson` |
| `demo_wards.geojson` | Demo Ward A and B: made-up rectangles, **TEST wards** (hidden from the public) | none: SIMULATED | `python manage.py load_wards` |
| `demo_evacuation_centres.geojson` | Two made-up centres inside the test wards | none: SIMULATED | `python manage.py load_evacuation_centres` |

There are **no real evacuation centres** in this folder. Add verified centres in the dashboard
(Evacuation centres page), with who verified them and when.

## Pokhara wards 9 and 11 (`pokhara_wards_9_11.geojson`)

- **Source:** OpenStreetMap, ward boundary relations
  [6272283 (Pokhara-09)](https://www.openstreetmap.org/relation/6272283) and
  [6290413 (Pokhara-11)](https://www.openstreetmap.org/relation/6290413),
  inside Pokhara Metropolitan City ([relation 6104486](https://www.openstreetmap.org/relation/6104486)).
- **Downloaded:** 20 December 2026, through the Overpass API (https://overpass-api.de).
  OpenStreetMap data as of 2026-12-20 07:39 UTC. Both relations were last edited on 2025-01-23
  (versions 11 and 13; the version of each is kept in the file as `osm_version`).
- **Licence:** Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/
- **Required attribution:** "© OpenStreetMap contributors" with a link to
  https://www.openstreetmap.org/copyright. The website and the app show it next to the wards.
- **Data source in our system:** `OPEN_DATA`: not `OFFICIAL` (it is not from the Survey Department
  or the municipality) and not `SIMULATED` (it is real data).

### Checks made before using it

1. **Current numbering (after the 2017 restructuring).** OpenStreetMap has 33 ward relations inside
   Pokhara Metropolitan City, numbered 1 to 33 (tag `ward`). That matches today's metropolitan city
   (Pokhara-Lekhnath merger, 33 wards). The old Pokhara Sub-Metropolitan City had 18 wards. The tags
   also agree with the new numbering: for example ward 22 is "former VDC Phumdibhumdi", ward 24
   "former VDC Kaskikot", ward 25 Hemja, ward 33 Bharat Pokhari.
2. **Names and tags.** Ward 9: `name=Pokhara-09`, `ward=9`, `name:ne=पोखरा महानगरपालिका वडा नं ९`.
   Ward 11: `name=Pokhara-11`, `ward=11`, `name:ne=पोखरा महानगरपालिका वडा नं ११`. Both have
   `boundary=administrative`, `admin_level=9`.
3. **Ramghat.** Ramghat is on the Seti River, on the border between the two wards. OpenStreetMap
   places Ramghat Park, Ramghat Mandir and the Ramghat police post in ward 9, and the Ramghat
   crematoria, Ram Ghat Open Space and the Ramghat settlement on the river bank in ward 11.
   Checked with PostGIS: each of those points lies inside the expected ward.
4. **Geometry.** Each ward is one closed, valid polygon (ward 9: 150 points, about 1.2 km²;
   ward 11: 327 points, about 6.9 km²). The two wards share a border of about 1.7 km and do not
   overlap. The Seti River runs through both.

**Limits:** OpenStreetMap boundaries are drawn by volunteers. They are not a legal survey boundary
and may be off by some metres. Before real use, compare them with the Survey Department's
boundaries or the municipality's ward map, and replace them if those differ.

### How the file was made (to repeat it)

1. Overpass query (returns the two relations with the coordinates of every member way):

   ```
   [out:json][timeout:150];
   rel(id:6272283,6290413);
   out meta geom;
   ```

2. Each relation has only `outer` ways. The ways were joined end to end into one closed ring per
   ward and saved as a MultiPolygon in longitude/latitude (EPSG:4326), with the properties
   `load_wards` needs: English and Nepali names (`Pokhara-9`, `पोखरा-९`), ward number,
   municipality, `is_pilot: true`, `is_test: false`, `data_source: OPEN_DATA`, `source_name`,
   `source_url`, `licence`. The `osm_*` properties record exactly which OpenStreetMap version was
   used; `load_wards` ignores them.

## Monitoring points for wards 9 and 11

`python manage.py create_monitoring_points` puts one point in each pilot ward on the Seti River
at Ramghat (points of the OpenStreetMap river line "Seti Gandaki River", way 407691772, that lie
inside the ward): ward 9 at 28.21319 N, 83.99335 E; ward 11 at 28.21589 N, 83.99520 E. Rainfall
for these points comes from the Open-Meteo weather model (MODELLED), as for every point.
