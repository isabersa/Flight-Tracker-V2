# Airline operator data

## Source

- Source: [VRS Standing Data](https://github.com/vradarserver/standing-data)
- Licence: CC0 1.0.
- Source commit: `a914e9a64f4881777fecaaa0e14657683ac0f255`
- Total operator codes: 5,911 at initial generation.
- Manual overrides: 44.

## Files

| File | Purpose |
|---|---|
| `airlines.json` | Generated ICAO operator lookup database |
| `overrides.csv` | Preferred operator display names |
| `README.md` | Source documentation and maintenance instructions |

## Database format

Each three-letter ICAO operator code maps to an operator name and its source.

```json
{
  "ACA": ["Air Canada", "override"],
  "POE": ["Porter Airlines", "override"]
}
```

## Updating the database

1. Update the pinned `COMMIT` in `scripts/build_airlines.py` if required.
2. Update the source commit documented above.
3. Edit `overrides.csv` if preferred operator names need to change.
4. From the project root, run:

   ```powershell
   python scripts/build_airlines.py
   ```

5. Review the generated changes and run the automated tests before committing.

Do not edit `airlines.json` manually.

## Limitations

- ICAO callsign prefixes indicate probable aircraft operators, not necessarily marketed airlines.
- The database may contain historical, inactive, military and non-commercial operators.
- Airline identification is not guaranteed for every callsign.
- Airline logo availability is independent of operator identification.
- Airline logos are separate assets and are not covered by the standing-data licence.

## Runtime behaviour

The database is stored locally. Operator identification requires no additional external API requests.