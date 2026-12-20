# Future work

Ideas and known limits that are outside the current prototype, kept here for the report.

## Offline maps
- **Offline vector map of the pilot area (self-hosted).** Today the Centres map uses
  OpenStreetMap's public tile server. Tiles the user has already viewed are cached on the
  phone, but areas never viewed show a plain background when offline. Bulk-downloading OSM
  tiles is not allowed by the
  [OSM tile usage policy](https://operations.osmfoundation.org/policies/tiles/), so a proper
  offline map needs our own vector tiles for the two pilot wards (e.g. an extract of
  OpenStreetMap data served from our server and bundled with the app). Centres, ward outlines
  and the list already work offline.

## Safety content
- **Local Pokhara emergency numbers.** Only the verified national numbers are included. Local
  numbers (ward offices, Pokhara EOC, hospitals) are to be added by an admin after they are
  checked at official sources.
- **Review of the safety guidelines.** The guidelines are prototype content. They are to be
  reviewed against official NDRRMA / Nepal Red Cross material, then marked as reviewed in the
  admin with their official source.
