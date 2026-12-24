# Aircraft type data
 
- Source: https://github.com/vradarserver/standing-data (model-type/schema-01)
- Licence: CC0 1.0. Attribution is not required; credited here for traceability.
- Source commit: a914e9a64f4881777fecaaa0e14657683ac0f255
- Local changes: one name per ICAO code, VIP variants filtered, names in
  overrides.csv take priority.
 
## Update
1. Change COMMIT in scripts/build_aircraft_types.py (and above).
2. Run: python scripts/build_aircraft_types.py
3. Review the changes, then commit.
 
Do not edit aircraft_types.json by hand. Edit overrides.csv and rebuild.
A type code does not identify the exact airframe configuration.