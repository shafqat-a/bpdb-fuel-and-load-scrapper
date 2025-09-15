# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

BPDB Web Scraper - A Python application for scraping daily power generation data from the Bangladesh Power Development Board website.

## Development Commands

### Setup and Installation
```bash
# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Running the Scraper
```bash
# Recommended: Consolidated CSV version (extracts actual table data)
python bpdb_scraper_consolidated.py 1    # Extracts 5 distinct tables from 1 page of PDFs
python bpdb_scraper_consolidated.py 5    # Extracts tables from 5 pages, appends to same files

# Alternative versions
python bpdb_scraper_simple.py 1          # Creates placeholder CSV files (no actual table extraction)
python bpdb_scraper.py 1                 # Full table extraction (requires Java)
```

### Development and Testing
```bash
# Explore website structure
python scraper_exploration.py

# Generate new requirements
pip freeze > requirements.txt
```

## Architecture Overview

### Core Components

1. **BPDBScraper Class** (`bpdb_scraper_simple.py`)
   - Main scraper logic with session management
   - Handles pagination and PDF downloading
   - Creates placeholder CSV files with metadata

2. **BPDBScraperConsolidated Class** (`bpdb_scraper_consolidated.py`)
   - Extracts 5 distinct tables from each PDF using tabula-py
   - Creates consolidated CSV files for each table type across all PDFs
   - Recommended for production use - requires Java for tabula-py

3. **Full Table Extraction** (`bpdb_scraper.py`)
   - Uses tabula-py for actual PDF table extraction
   - Requires Java Runtime Environment
   - Extracts first 5 tables from each PDF

4. **Website Analysis** (`scraper_exploration.py`)
   - Development tool for understanding site structure
   - HTML parsing and link extraction
   - Pagination discovery

### Data Flow

1. **Web Scraping**: BeautifulSoup parses HTML tables from BPDB website
2. **PDF Download**: Session-managed requests download Page 1 PDFs with rate limiting
3. **Data Processing**:
   - Consolidated version: Extracts 5 distinct tables from each PDF and appends to consolidated CSV files
   - Simple version: Creates placeholder CSV files with PDF metadata only
   - Full version: Extracts actual table data using tabula-py (legacy approach)
4. **Summary Reporting**: Generates comprehensive reports of processed files

### Output Structure

**Consolidated Version (Recommended):**
```
output/
├── pdfs/                    # Downloaded PDF files
├── zone_generation.csv      # Zone-wise Generation Summary (by fuel type)
├── zone_demand.csv          # Zone-wise Load-shed and Demand Summary
├── interconnector.csv       # E-W Interconnector & Import Scenario
├── plant_status.csv         # Status of unavailable Power Plant
├── events.csv               # Event Summary (outages, restorations)
└── consolidated_summary.csv # Summary report
```

**Individual Files Version:**
```
output/
├── pdfs/           # Downloaded PDF files
├── csv/            # Generated CSV files (5 per PDF)
└── scraping_summary.csv
```

### Key Design Decisions

- **SSL Verification Disabled**: Required for government site compatibility
- **Rate Limiting**: 1-2 second delays between requests to respect server limits
- **Session Management**: Persistent HTTP sessions with proper headers
- **Error Handling**: Comprehensive logging and graceful failure recovery
- **Modular Design**: Separate concerns for web scraping vs PDF processing
- **Memory Efficient**: Streaming file operations and batch processing

### Dependencies

- `requests` + `beautifulsoup4`: Web scraping and HTML parsing
- `pandas`: Data processing and CSV generation
- `PyPDF2`: PDF metadata extraction
- `tabula-py`: PDF table extraction (optional, requires Java)
- `urllib3`: HTTP utilities and SSL handling
- `lxml`: High-performance XML/HTML parsing backend

### PDF Table Structure

Each PDF contains 5 distinct tables that are extracted:

1. **Zone-wise Generation Summary**
   - Columns: Zone, Gas, Coal, HFO, HSD, Hydro, Solar, Import, Wind, Total
   - Shows power generation by zone and fuel type (in MW)

2. **Zone-wise Load-shed and Demand Summary**
   - Columns: Zone, Load_Shed, Demand
   - Shows load shedding and demand by zone at evening peak hour

3. **E-W Interconnector & Import Scenario**
   - Columns: Metric, Value, Unit
   - Power flow and import data through interconnectors

4. **Status of unavailable Power Plant**
   - Columns: Plant_Name, Capacity, Status_Type
   - Lists planned and forced shutdowns of power plants

5. **Event Summary**
   - Columns: Outage_Time, Restoration_Time, Description
   - Chronological list of system events and maintenance activities

### Website Structure

- **Base URL**: `https://misc.bpdb.gov.bd/daily-generation-archive`
- **Pagination**: Uses `?page=N` parameter (651+ pages available)
- **Target**: Page 1 PDFs containing the 5 structured tables
- **Data Table ID**: `dataTable` (main table containing PDF links)