# BPDB Scraper Command Line Usage

## Overview

The BPDB Daily Generation Archive Web Scraper extracts power generation data from the Bangladesh Power Development Board website and creates consolidated CSV files.

## Command Line Parameters

### Basic Usage
```bash
python bpdb_scraper_consolidated.py [pages]
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `pages` | integer | 1 | Number of pages to scrape from the archive |

- **Range**: 1 to N (where N is the total pages available on the website)
- **Each page contains**: Approximately 10 daily reports
- **Data coverage**: Each page goes back ~10 days in time

### Examples

```bash
# Scrape latest 10 days (default)
python bpdb_scraper_consolidated.py

# Scrape latest 10 days (explicit)
python bpdb_scraper_consolidated.py 1

# Scrape latest 50 days
python bpdb_scraper_consolidated.py 5

# Scrape latest 100 days
python bpdb_scraper_consolidated.py 10

# Show help documentation
python bpdb_scraper_consolidated.py --help
python bpdb_scraper_consolidated.py -h
python bpdb_scraper_consolidated.py help
```

### Error Handling

The script validates input parameters:

```bash
# Invalid input - shows error message
python bpdb_scraper_consolidated.py abc
# Output: Error: Invalid number of pages. Please provide a positive integer.

# Invalid range - shows error message
python bpdb_scraper_consolidated.py 0
# Output: Error: Number of pages must be at least 1
```

## Output Files

The scraper creates/appends to these CSV files in the `output/` directory:

| File | Description |
|------|-------------|
| `supply_scenario.csv` | Power Supply Scenario metrics (peak generation, demand, etc.) |
| `zone_generation.csv` | Zone-wise Generation Summary by fuel type (Gas, Coal, HFO, etc.) |
| `production_cost.csv` | Production Cost breakdown by fuel type |
| `interconnector.csv` | E-W Interconnector & Import Scenario data |
| `zone_demand.csv` | Zone-wise Load-shed and Demand Summary |
| `consolidated_summary.csv` | Summary statistics of all generated files |

## PDF Format Support

The scraper automatically detects and handles two different PDF formats:

- **Old Format** (before January 1, 2025): Single table layout
- **New Format** (January 1, 2025 onwards): Multiple table layout

No manual configuration required - format detection is automatic based on the date.

## Requirements

### System Requirements
- Python 3.7+
- Java Runtime Environment (for PDF table extraction)

### Python Dependencies
- requests
- beautifulsoup4
- pandas
- tabula-py
- PyPDF2

### Setup
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set Java path (macOS with Homebrew)
export PATH="/opt/homebrew/opt/openjdk/bin:$PATH"
```

## Usage Tips

1. **Start Small**: Begin with 1-2 pages to test the setup
2. **Monitor Progress**: The script provides detailed logging output
3. **Incremental Scraping**: Data is appended to existing CSV files
4. **Rate Limiting**: Built-in delays prevent overwhelming the server
5. **Resume Capability**: Can be stopped and restarted - existing data is preserved

## Troubleshooting

### Common Issues

**Java Not Found**:
```bash
export PATH="/opt/homebrew/opt/openjdk/bin:$PATH"
```

**SSL Certificate Issues**:
- The script automatically handles SSL verification issues with the government website

**Network Timeouts**:
- The script includes automatic retry logic and rate limiting

**PDF Download Failures**:
- Previously downloaded PDFs are skipped automatically
- Check the `output/pdfs/` directory for downloaded files