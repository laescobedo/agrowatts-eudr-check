# EUDR Quick Check (free plugin)

Repository: https://github.com/laescobedo/agrowatts-eudr-check

A free Claude plugin with one skill, `eudr-quick-check`, from AgroWatts. Ask Claude whether the EU Deforestation Regulation (EUDR) applies to you, by when, and whether your plot needs a polygon.

- Role and deadline: producer or supplier, operator, micro or small primary operator, downstream operator, trader. 30 Dec 2026 or 30 Jun 2027, cutoff 31 Dec 2020.
- Four-hectare rule: point or polygon, with the cattle exception.
- Basic GeoJSON sanity check: WGS84 ranges, swapped latitude and longitude, closed rings, six decimals.
- All seven EUDR commodities (coffee, cocoa, soy, cattle, palm oil, rubber, wood), with Brazil in mind. English, Spanish and Portuguese.

Indicative only. Not legal advice and not an EUDR certification.

## Install

```
/plugin marketplace add laescobedo/agrowatts-eudr-check
/plugin install eudr-quick-check@agrowatts-eudr
```

Or, once listed, install it from the Claude directory. Run the script directly if you prefer: `python3 skills/eudr-quick-check/scripts/quick_check.py --help`. Tests: `python3 skills/eudr-quick-check/scripts/test_quick_check.py`.

## Need the full workflow?

The full **EUDR Readiness and DDS Prep** skill (paid, on Agensi.io at https://www.agensi.io/skills/eudr-readiness-and-dds-prep-geolocation-check-and-dossier) adds the 13-point readiness score, prioritised gap checklist, DDS preparation dossier, KML, KMZ and GPX conversion, TRACES NT geometry auto-fix and EN/ES/PT farmer checklists. More at https://agro-watts.com

## Licence

MIT. Copyright (c) 2026 Byte Technology Solutions LLC.
