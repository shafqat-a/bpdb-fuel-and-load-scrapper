# BPDB Web Scraper

A Python web scraper for extracting data from the Bangladesh Power Development Board (BPDB) Daily Generation Archive website.

## Overview

This scraper extracts PDF files from the BPDB daily generation archive and processes them to extract tabular data. The website contains paginated tables with links to PDF files containing daily power generation reports.

## Features

- ✅ Downloads Page 1 PDFs from the daily generation archive
- ✅ Handles paginated data (651+ pages available)
- ✅ Creates structured CSV files with date metadata
- ✅ Respects server limits with built-in delays
- ✅ Comprehensive logging and error handling
- ✅ Summary reporting of all processed files

## Installation

1. Create and activate virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

**Recommended: Consolidated CSV Version**
```bash
# Scrape 1 page (10 PDFs) → Creates/appends to 5 CSV files
python bpdb_scraper_consolidated.py 1

# Scrape 5 pages (50 PDFs) → Appends to existing CSV files
python bpdb_scraper_consolidated.py 5
```

**Alternative Versions:**
```bash
# Individual CSV files (creates many files)
python bpdb_scraper_simple.py 1

# Full table extraction (requires Java)
python bpdb_scraper.py 1
```

### Output Structure

**Consolidated Version (Recommended):**
```
output/
├── pdfs/                          # Downloaded PDF files
│   ├── page1_14_09_2025_row1.pdf
│   └── ...
├── table1.csv                     # All table 1 data from all PDFs
├── table2.csv                     # All table 2 data from all PDFs
├── table3.csv                     # All table 3 data from all PDFs
├── table4.csv                     # All table 4 data from all PDFs
├── table5.csv                     # All table 5 data from all PDFs
└── consolidated_summary.csv       # Summary report
```

**Individual Files Version:**
```
output/
├── pdfs/                          # Downloaded PDF files
├── csv/                           # Individual CSV files (5 per PDF)
│   ├── page1_14_09_2025_row1_table1.csv
│   ├── page1_14_09_2025_row1_table2.csv
│   └── ...
└── scraping_summary.csv           # Summary of all processed files
```

## Current Limitations

### Table Extraction
The current version creates **placeholder CSV files** because actual table extraction requires:
- Java Runtime Environment (JRE)
- Additional configuration for tabula-py

### To Enable Full Table Extraction:
1. Install Java: https://www.java.com/download/
2. Use the full version: `python bpdb_scraper.py`

## Files Description

- `bpdb_scraper_consolidated.py` - **Recommended** - Creates only 5 CSV files, appends data
- `bpdb_scraper_simple.py` - Creates individual CSV files (5 per PDF)
- `bpdb_scraper.py` - Full scraper with table extraction (requires Java)
- `scraper_exploration.py` - Development script for website analysis
- `requirements.txt` - Python dependencies

## Website Structure

- **Base URL**: https://misc.bpdb.gov.bd/daily-generation-archive
- **Pagination**: `?page=N` (651+ pages available)
- **Table Format**: 10 rows per page
- **Columns**: #, Date, Page 1, Page 2, Page 3, Summary, Energy, Load
- **Focus**: Page 1 PDFs containing 5 tables each

## Data Schema

Each CSV file contains:
- `Date`: Original date from the website table
- `PDF_File`: Source PDF filename
- `Table_Number`: Table number (1-5)
- `Row_Number`: Original row number from website
- Additional metadata fields

## Development

### Running Website Analysis
```bash
python scraper_exploration.py
```

### Modifying Scraper Behavior
- Adjust delays in `time.sleep()` calls
- Modify `max_pages` parameter for batch processing
- Change output directory in `BPDBScraper(output_dir="custom")`

## Legal & Ethics

- Scraper includes respectful delays between requests
- SSL warnings disabled for government site compatibility
- Downloads only publicly available data
- Use responsibly and in compliance with website terms

## Troubleshooting

### SSL Certificate Issues
The scraper handles SSL certificate issues automatically for the BPDB government website.

### Empty Pages
If pages return no data, check:
- Network connectivity
- Website availability
- Page number validity (current max ~651)

### Memory Usage
For large-scale scraping, consider:
- Processing pages in smaller batches
- Clearing downloaded PDFs periodically
- Monitoring disk space usage

## Dependencies

- `requests` - HTTP client
- `beautifulsoup4` - HTML parsing
- `pandas` - Data processing
- `PyPDF2` - PDF metadata extraction
- `tabula-py` - PDF table extraction (optional, requires Java)
- `urllib3` - HTTP library utilities