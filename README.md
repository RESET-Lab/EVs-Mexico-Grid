# EVs-Mexico: EV Load Profile Analysis for Mexico's Electricity Grid

**Companion code for:**
> Maldonado, J., Jain, A., & Castellanos, S. (2024). Assessing the impact of electric vehicles in Mexico's electricity sector and supporting policies. *Energy Policy*, 191, 114152. https://doi.org/10.1016/j.enpol.2024.114152

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Overview

This repository quantifies the hourly impact of electric vehicle (EV) growth on Mexico's electricity grid across **18 cities** and **2020–2040**, under **4 growth projections** and **7 policy scenarios** from the paper. It models EV charging load profiles from origin-destination surveys and evaluates the effectiveness of energy efficiency, demand response, and smart charging (LMP optimization) policies.

Key finding from the paper: peak load can be reduced by more than **3 GW (~4.5% of total demand)** through combined energy efficiency, demand response, and EV smart charging.

---

## Repository Structure

```
EVs-Mexico/
├── inputs_full_lp_case/all_mexico_example/   # Full input data (18 cities)
│   ├── lmp/                                  # Local marginal price CSVs by city
│   ├── load_profiles_BAU/                    # Baseline load profiles (BAU)
│   ├── load_profiles_R1/                     # Moderate EE baseline
│   ├── load_profiles_R2/                     # Aggressive EE baseline
│   ├── ev_projections_{usa,row,cfe,inecc}.csv # 4 EV growth projections
│   ├── ev.csv                                # EV models (battery, range, sales)
│   ├── ev_habits.csv                         # Consumer charging habits
│   ├── charger_class.csv                     # Charger types and power levels
│   ├── charger_pdf.csv                       # Hourly charging probability distributions
│   └── city_timezones.csv                    # UTC offsets per city
├── inputs_config.yaml                        # Input paths and run configuration
├── scenario_config.yaml                      # Scenarios 1–11 (Table 2 + Table S4)
├── ev_load_profile_analysis.py               # Main pipeline (EVLPA class)
├── run_ev_analysis.py                        # CLI entry point
├── notebooks/                                # Preprocessing notebooks
├── tests/                                    # Unit + integration tests
└── generate_figures.py                       # Reproduces paper figures
```

---

## Quick Start

```bash
git clone https://github.com/RESET-Lab/EVs-Mexico.git
cd EVs-Mexico
```

See [INSTALL.md](INSTALL.md) for full setup instructions (conda or venv, Windows/Linux/Mac).

**TL;DR (Linux/Mac with pip):**
```bash
python3 -m venv venv && source venv/bin/activate
pip install -e .
python run_ev_analysis.py
```

### Validate without running

```bash
python run_ev_analysis.py --dry-run
```

---

## Scenarios

`scenario_config.yaml` defines all scenarios from the paper. Each scenario maps to a row in Table 2 (or Table S4 for supplementary scenarios):

| Scenario | Baseline | Policies | Paper reference |
|----------|----------|----------|-----------------|
| 1 | BAU | None (EVs only) | Table 2, S1 |
| 2 | R1 (moderate EE) | None | Table 2, S2 |
| 3 | BAU | Demand Response | Table 2, S3 |
| 4 | BAU | LMP smart charging (100%) | Table 2, S4 |
| 5 | R1 | DR + LMP (50%) | Table 2, S5 |
| 6 | R1 | DR on total + LMP (100%) | Table 2, S6 |
| 7 | BAU | Simultaneous peak charge (19:00) | Table 2, S7 |
| 8–10 | R2 (aggressive EE) | Mirrors S1/S5/S6 | Table S4 |

EV growth projections: `usa` (US trajectory), `row` (rest-of-world), `cfe` (CFE official), `inecc` (INECC national plan).

---

## Reproducing Paper Figures

```bash
python generate_figures.py
```

Figures are written to `figures/`. This reproduces Figures 3–12 from the paper.

---

## Preprocessing Notebooks

Raw data from CENACE (LMPs) and CFE (load profiles) requires preprocessing before use. Three notebooks are provided:

1. **`notebooks/Create_LPs.ipynb`** — processes `HighLoads.csv` into per-city load profile CSVs
2. **`notebooks/Read_LMP_Excel_File.ipynb`** — converts `PML_2016-2033.xlsx` into per-city LMP CSVs
3. **`notebooks/Daily_Representative_Load_Profiles.ipynb`** — creates daily representative profiles grouped by year and hour

The preprocessed outputs for the paper's 18 cities are already included in `inputs_full_lp_case/all_mexico_example/`.

---

## Input Format

To run on your own data, mirror the structure in `inputs_full_lp_case/all_mexico_example/`:

| File | Description |
|------|-------------|
| `lmp/{city}_lmp.csv` | Columns: `year`, `month`, `hour`, `lmp` |
| `load_profiles_{baseline}/{city}_lp.csv` | Columns: `datetime`, `load` |
| `ev_projections_{name}.csv` | Columns: `year`, then one column per city |
| `ev.csv` | EV models: `name`, `battery_size`, `battery_range`, `sales` |
| `ev_habits.csv` | `name`, `avg_commute`, `charger_classes` |
| `charger_class.csv` | `name`, `prop_charge`, `avg_kw` |
| `charger_pdf.csv` | 24-hour charging PDFs per charger type |
| `city_timezones.csv` | `city`, `timezone` (UTC offset, e.g. `UTC-6`) |

---

## Testing

```bash
pytest tests/ unit_tests.py -v
```

63 tests (unit + integration) run in under 5 seconds. Integration tests use synthetic mini fixtures (1 city, 1 projection, 1 scenario) isolated from the full inputs.

---

## Citation

If you use this code, please cite the paper:

```bibtex
@article{maldonado2024evs,
  title   = {Assessing the impact of electric vehicles in {Mexico}'s electricity sector and supporting policies},
  author  = {Maldonado, Josu{\'e} and Jain, Apollo and Castellanos, Sergio},
  journal = {Energy Policy},
  volume  = {191},
  pages   = {114152},
  year    = {2024},
  doi     = {10.1016/j.enpol.2024.114152},
  url     = {https://doi.org/10.1016/j.enpol.2024.114152}
}
```

GitHub also parses [`CITATION.cff`](CITATION.cff) for a formatted citation via the "Cite this repository" button.

---

## License

[MIT](LICENSE) © 2024 Josué Maldonado, Apollo Jain, Sergio Castellanos
