# Devon Tournament Analyzer

A Python tool to process tournament submission data from CSVs, fetch additional
details from the Zygarden API, and generate comprehensive reports. This tool is
designed to assist [Devon Corporation](https://devon.gg) with Pokémon Go PvP
tournament data analysis.

## Features

- Parses CSV files containing tournament submission data.
- Fetches detailed tournament and participant information from the Zygarden API.
- Aggregates participant statistics by overall count and per-cup.
- Generates interactive HTML reports for easy viewing.
- Generates printable PDF reports.

## Setup

This project uses `uv` for dependency management.

1. **Clone the repository and navigate into it**

   ```bash
   git clone git@github.com:otteydw/devon-tournament-analyzer.git
   cd devon-tournament-analyzer
   ```

2. **Create a virtual environment**

   ```bash
   uv venv
   ```

3. **Sync dependencies into the virtual environment**

   ```bash
   uv sync
   ```

   *This `uv` command installs all dependencies listed in `pyproject.toml` into
   your virtual environment.*

## Usage

You can run the script using `uv run`, which automatically executes the command
within the project's virtual environment.

```bash
uv run python analyzer.py <path_to_your_csv_file> [OPTIONS]
```

### Arguments

- `<path_to_your_csv_file>`: (Required) Path to the CSV file containing
  tournament submission data.

### Options

- `--min-date YYYY-MM-DD`: (Optional) The minimum submission date for
  tournaments to be included in the analysis. Defaults to `2025-09-23`.
  - Example: `--min-date 2024-01-01`
- `--output-prefix PREFIX`: (Optional) A prefix for the generated HTML and PDF
  report filenames. Defaults to `tournament_stats`.
  - Example: `--output-prefix current_season_report`

### Example

```bash
uv run python analyzer.py my_tournament_data.csv \
                          --min-date 2025-10-01 \
                          --output-prefix october_analysis
```
