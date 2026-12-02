# GenStress-SUMO - First steps

This starter contains the directory structure for Paper 1.

## Phase 1 check

1. Install SUMO 1.28.0 and define `SUMO_HOME`.
2. Create the Python environment from `environment/environment.yml`.
3. Activate the environment.
4. Run:

```powershell
python scripts/check_environment.py
pytest -q
```

Both commands must finish successfully before Phase 2.

## Important rule

Do not put experimental results directly into source folders. Raw outputs go into `data/raw`, derived tables into `data/interim` and `data/processed`, and final figures/tables into `results`.
