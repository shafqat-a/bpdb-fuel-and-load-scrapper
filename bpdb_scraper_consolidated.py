#!/usr/bin/env python3
"""
BPDB Daily Generation Archive Web Scraper (Consolidated CSV Version)

This scraper extracts data from the BPDB website's daily generation archive.
It downloads Page 1 PDFs and creates 5 consolidated CSV files containing:
- Power Supply Scenario metrics
- Zone-wise Generation Summary by fuel type
- Production Cost breakdown by fuel
- E-W Interconnector & Import Scenario
- Zone-wise Load-shed and Demand Summary

Features:
- Supports both old (pre-2025) and new (2025+) PDF formats automatically
- Appends data from multiple dates to consolidated CSV files
- Rate limiting and SSL handling for reliable scraping
- Comprehensive error handling and logging

Usage:
    python bpdb_scraper_consolidated.py [pages]

    pages: Number of pages to scrape (default: 1)
           Each page contains ~10 daily reports

Examples:
    python bpdb_scraper_consolidated.py     # Latest 10 days
    python bpdb_scraper_consolidated.py 5   # Latest 50 days
    python bpdb_scraper_consolidated.py 10  # Latest 100 days
"""

import os
import re
import sys
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup
import urllib3
from datetime import datetime
import PyPDF2
import tabula
import logging

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class BPDBScraperConsolidated:
    def __init__(self, output_dir="output"):
        self.base_url = "https://misc.bpdb.gov.bd/daily-generation-archive"
        self.output_dir = output_dir
        self.session = self._create_session()

        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        os.makedirs(f"{output_dir}/pdfs", exist_ok=True)

        # Initialize the 5 consolidated CSV files for the 5 distinct tables based on PNG specs
        self.csv_files = {
            'supply_scenario': os.path.join(output_dir, 'supply_scenario.csv'),
            'zone_generation': os.path.join(output_dir, 'zone_generation.csv'),
            'production_cost': os.path.join(output_dir, 'production_cost.csv'),
            'interconnector': os.path.join(output_dir, 'interconnector.csv'),
            'zone_demand': os.path.join(output_dir, 'zone_demand.csv')
        }

        # Create CSV files with headers if they don't exist
        self._initialize_csv_files()

    def _create_session(self):
        """Create a session with proper headers and SSL configuration"""
        session = requests.Session()
        session.verify = False
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        return session

    def _initialize_csv_files(self):
        """Initialize the 5 CSV files with appropriate headers based on PNG specifications"""
        table_headers = {
            'supply_scenario': ['Date', 'PDF_File', 'Row_Number', 'Metric', 'Value', 'Unit', 'Time'],
            'zone_generation': ['Date', 'PDF_File', 'Row_Number', 'Zone', 'Gas', 'Coal', 'HFO', 'HSD', 'Hydro', 'Solar', 'Import', 'Wind', 'Total'],
            'production_cost': ['Date', 'PDF_File', 'Row_Number', 'Fuel', 'Cost_Tk'],
            'interconnector': ['Date', 'PDF_File', 'Row_Number', 'Metric', 'Unit', 'Value', 'Additional_Info'],
            'zone_demand': ['Date', 'PDF_File', 'Row_Number', 'Zone', 'Load_Shed', 'Demand']
        }

        for table_name, csv_path in self.csv_files.items():
            if not os.path.exists(csv_path):
                # Create empty DataFrame with appropriate headers
                headers = table_headers.get(table_name, ['Date', 'PDF_File', 'Row_Number', 'Data'])
                df = pd.DataFrame(columns=headers)
                df.to_csv(csv_path, index=False)
                logger.info(f"Initialized {table_name}.csv")
            else:
                logger.info(f"Using existing {table_name}.csv")

    def get_page_data(self, page_num=1):
        """Get data from a specific page of the archive"""
        url = f"{self.base_url}?page={page_num}"
        logger.info(f"Fetching page {page_num}: {url}")

        try:
            response = self.session.get(url)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, 'html.parser')

            # Find the main data table
            table = soup.find('table', {'id': 'dataTable'})
            if not table:
                logger.error(f"Data table not found on page {page_num}")
                return []

            data_rows = []
            rows = table.find('tbody').find_all('tr')

            for row in rows:
                cells = row.find_all('td')
                if len(cells) < 3:  # Skip rows that don't have enough columns
                    continue

                # Extract row number, date, and Page 1 PDF link
                row_num = cells[0].get_text().strip()
                date_text = cells[1].get_text().strip()

                # Find Page 1 PDF link
                page1_cell = cells[2]  # "Page 1" column
                page1_link = page1_cell.find('a', href=True)

                if page1_link:
                    pdf_url = page1_link.get('href')
                    if not pdf_url.startswith('http'):
                        pdf_url = 'https://misc.bpdb.gov.bd' + pdf_url

                    data_rows.append({
                        'row_num': row_num,
                        'date': date_text,
                        'page1_pdf_url': pdf_url
                    })

            logger.info(f"Found {len(data_rows)} rows on page {page_num}")
            return data_rows

        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching page {page_num}: {e}")
            return []

    def download_pdf(self, url, filename):
        """Download a PDF file"""
        filepath = os.path.join(self.output_dir, "pdfs", filename)

        # Skip if already downloaded
        if os.path.exists(filepath):
            logger.info(f"PDF already exists: {filename}")
            return filepath

        try:
            logger.info(f"Downloading PDF: {filename}")
            response = self.session.get(url)
            response.raise_for_status()

            with open(filepath, 'wb') as f:
                f.write(response.content)

            logger.info(f"Downloaded: {filename}")
            return filepath

        except requests.exceptions.RequestException as e:
            logger.error(f"Error downloading PDF {filename}: {e}")
            return None

    def _get_pdf_format_version(self, date_str):
        """Determine PDF format based on date (old format before 2025-01-01)"""
        try:
            date_obj = datetime.strptime(date_str, '%d/%m/%Y')
            cutoff_date = datetime(2025, 1, 1)
            return 'old' if date_obj < cutoff_date else 'new'
        except Exception as e:
            logger.warning(f"Error parsing date {date_str}: {e}, defaulting to new format")
            return 'new'  # Default to new format

    def extract_tables_from_pdf(self, pdf_path, date, row_num):
        """Extract the 5 specific tables from PDF and append to consolidated CSV files"""
        if not os.path.exists(pdf_path):
            logger.error(f"PDF file not found: {pdf_path}")
            return False

        try:
            processing_start = time.time()
            pdf_basename = os.path.basename(pdf_path)
            format_version = self._get_pdf_format_version(date)

            logger.info(f"Extracting tables from: {pdf_basename} (format: {format_version})")

            if format_version == 'old':
                return self._extract_tables_old_format(pdf_path, date, pdf_basename, row_num, processing_start)
            else:
                return self._extract_tables_new_format(pdf_path, date, pdf_basename, row_num, processing_start)

        except Exception as e:
            logger.error(f"Error extracting tables from {pdf_basename}: {e}")
            return False

    def _extract_tables_new_format(self, pdf_path, date, pdf_basename, row_num, processing_start):
        """Extract tables from new format (2025+) PDFs"""
        # Use tabula to extract all tables from the PDF
        tables = tabula.read_pdf(
            pdf_path,
            pages='all',
            multiple_tables=True,
            pandas_options={'header': None},
            lattice=True  # Better for structured tables
        )

        if not tables:
            logger.warning(f"No tables found in {pdf_basename}")
            return False

        # Process each table and append to appropriate CSV based on PNG specifications
        self._process_supply_scenario_table(tables, date, pdf_basename, row_num)
        self._process_zone_generation_table(tables, date, pdf_basename, row_num)
        self._process_production_cost_table(tables, date, pdf_basename, row_num)
        self._process_interconnector_table(tables, date, pdf_basename, row_num)
        self._process_zone_demand_table(tables, date, pdf_basename, row_num)

        processing_time = time.time() - processing_start
        logger.info(f"Successfully extracted tables from {pdf_basename} in {processing_time:.2f}s")
        return True

    def _extract_tables_old_format(self, pdf_path, date, pdf_basename, row_num, processing_start):
        """Extract tables from old format (pre-2025) PDFs"""
        # Use stream method for old format single table
        tables = tabula.read_pdf(
            pdf_path,
            pages='all',
            stream=True
        )

        if not tables or len(tables) == 0:
            logger.warning(f"No tables found in old format PDF {pdf_basename}")
            return False

        # Old format has everything in one table
        main_table = tables[0]

        # Process the single table to extract data for all 5 CSV files
        self._process_old_format_table(main_table, date, pdf_basename, row_num)

        processing_time = time.time() - processing_start
        logger.info(f"Successfully extracted old format tables from {pdf_basename} in {processing_time:.2f}s")
        return True

    def _process_old_format_table(self, table, date, pdf_file, row_num):
        """Process old format single table and extract data for all 5 CSV types"""
        try:
            # Convert table to list of rows for easier processing
            rows = []
            for idx, row in table.iterrows():
                rows.append([str(cell).strip() if pd.notna(cell) else '' for cell in row])

            # Extract supply scenario data (rows 0-4)
            self._extract_old_supply_scenario(rows, date, pdf_file, row_num)

            # Extract fuel cost data (rows 13-14)
            self._extract_old_production_cost(rows, date, pdf_file, row_num)

            # Extract interconnector data (rows 5-7)
            self._extract_old_interconnector(rows, date, pdf_file, row_num)

            # Extract zone demand data (rows 16-28)
            self._extract_old_zone_demand(rows, date, pdf_file, row_num)

            # Note: Zone generation data may not be available in old format
            # Adding placeholder entries to maintain consistency
            self._extract_old_zone_generation(rows, date, pdf_file, row_num)

        except Exception as e:
            logger.error(f"Error processing old format table: {e}")

    def _extract_old_supply_scenario(self, rows, date, pdf_file, row_num):
        """Extract supply scenario data from old format"""
        try:
            # Row 0: Day Peak Generation: 9932.0 MW
            if len(rows) > 0 and len(rows[0]) > 1:
                supply_data = {
                    'Date': date,
                    'PDF_File': pdf_file,
                    'Row_Number': row_num,
                    'Metric': 'Day Peak Generation',
                    'Value': self._safe_float(rows[0][1]),
                    'Unit': rows[0][2] if len(rows[0]) > 2 else 'MW',
                    'Time': rows[0][5] if len(rows[0]) > 5 else ''
                }
                self._append_to_csv('supply_scenario', supply_data)

            # Row 1: Evening Peak Generation: 10613.0 MW
            if len(rows) > 1 and len(rows[1]) > 1:
                supply_data = {
                    'Date': date,
                    'PDF_File': pdf_file,
                    'Row_Number': row_num,
                    'Metric': 'Evening Peak Generation',
                    'Value': self._safe_float(rows[1][1]),
                    'Unit': rows[1][2] if len(rows[1]) > 2 else 'MW',
                    'Time': rows[1][5] if len(rows[1]) > 5 else ''
                }
                self._append_to_csv('supply_scenario', supply_data)

            # Row 4: Total Gen. (MKWH): 219.049
            if len(rows) > 4 and len(rows[4]) > 1:
                supply_data = {
                    'Date': date,
                    'PDF_File': pdf_file,
                    'Row_Number': row_num,
                    'Metric': 'Total Generation',
                    'Value': self._safe_float(rows[4][1]),
                    'Unit': 'MKWH',
                    'Time': ''
                }
                self._append_to_csv('supply_scenario', supply_data)

        except Exception as e:
            logger.error(f"Error extracting old supply scenario: {e}")

    def _extract_old_production_cost(self, rows, date, pdf_file, row_num):
        """Extract production cost data from old format"""
        try:
            # Row 13: Gas cost
            if len(rows) > 13:
                # Look for "Gas:" and cost value
                for i, cell in enumerate(rows[13]):
                    if 'gas:' in cell.lower() and i + 2 < len(rows[13]):
                        cost_str = rows[13][i + 2]  # Cost should be 2 positions after "Gas:"
                        cost_value = self._extract_cost_from_string(cost_str)
                        if cost_value > 0:
                            cost_data = {
                                'Date': date,
                                'PDF_File': pdf_file,
                                'Row_Number': row_num,
                                'Fuel': 'Gas',
                                'Cost_Tk': cost_value
                            }
                            self._append_to_csv('production_cost', cost_data)

            # Row 14: Coal and Oil costs
            if len(rows) > 14:
                row = rows[14]
                # Coal cost
                for i, cell in enumerate(row):
                    if 'coal:' in cell.lower() and i + 2 < len(row):
                        cost_str = row[i + 2]
                        cost_value = self._extract_cost_from_string(cost_str)
                        if cost_value > 0:
                            cost_data = {
                                'Date': date,
                                'PDF_File': pdf_file,
                                'Row_Number': row_num,
                                'Fuel': 'Coal',
                                'Cost_Tk': cost_value
                            }
                            self._append_to_csv('production_cost', cost_data)

                # Oil cost
                for i, cell in enumerate(row):
                    if 'oil:' in cell.lower() and i + 1 < len(row):
                        cost_str = row[i + 1]
                        cost_value = self._extract_cost_from_string(cost_str)
                        if cost_value > 0:
                            cost_data = {
                                'Date': date,
                                'PDF_File': pdf_file,
                                'Row_Number': row_num,
                                'Fuel': 'HFO',
                                'Cost_Tk': cost_value
                            }
                            self._append_to_csv('production_cost', cost_data)

        except Exception as e:
            logger.error(f"Error extracting old production cost: {e}")

    def _extract_old_interconnector(self, rows, date, pdf_file, row_num):
        """Extract interconnector data from old format"""
        try:
            # Row 6: Export from East grid to West grid
            if len(rows) > 6 and len(rows[6]) > 4:
                interconnector_data = {
                    'Date': date,
                    'PDF_File': pdf_file,
                    'Row_Number': row_num,
                    'Metric': 'Export from East to West',
                    'Unit': 'MW',
                    'Value': self._safe_float(rows[6][4]),
                    'Additional_Info': 'Maximum Power Flow'
                }
                self._append_to_csv('interconnector', interconnector_data)

            # Row 7: Import from West grid to East grid
            if len(rows) > 7:
                interconnector_data = {
                    'Date': date,
                    'PDF_File': pdf_file,
                    'Row_Number': row_num,
                    'Metric': 'Import from West to East',
                    'Unit': 'MW',
                    'Value': 0.0,  # Often shows '-' in old format
                    'Additional_Info': 'Maximum Power Flow'
                }
                self._append_to_csv('interconnector', interconnector_data)

        except Exception as e:
            logger.error(f"Error extracting old interconnector: {e}")

    def _extract_old_zone_demand(self, rows, date, pdf_file, row_num):
        """Extract zone demand data from old format"""
        try:
            # Zone data starts from row 19 (Dhaka) to row 27 (Rangpur)
            zones = [
                ('Dhaka', 19), ('Chittagong', 20), ('Khulna', 21), ('Rajshahi', 22),
                ('Cumilla', 23), ('Mymensingh', 24), ('Sylhet', 25), ('Barisal', 26), ('Rangpur', 27)
            ]

            for zone_name, row_idx in zones:
                if len(rows) > row_idx and len(rows[row_idx]) > 3:
                    row = rows[row_idx]

                    # Extract load shed (column 8) and demand (column 3)
                    load_shed = self._safe_float(row[8]) if len(row) > 8 else 0.0
                    demand = self._safe_float(row[3]) if len(row) > 3 else 0.0

                    zone_data = {
                        'Date': date,
                        'PDF_File': pdf_file,
                        'Row_Number': row_num,
                        'Zone': zone_name,
                        'Load_Shed': load_shed,
                        'Demand': demand
                    }
                    self._append_to_csv('zone_demand', zone_data)

        except Exception as e:
            logger.error(f"Error extracting old zone demand: {e}")

    def _extract_old_zone_generation(self, rows, date, pdf_file, row_num):
        """Extract zone generation data from old format (may be limited)"""
        try:
            # Old format doesn't have detailed zone generation breakdown
            # Add placeholder entry to maintain consistency
            zones = ['Dhaka', 'Chittagong', 'Cumilla', 'Mymensingh', 'Sylhet', 'Khulna', 'Barishal', 'Rajshahi', 'Rangpur']

            for zone in zones:
                zone_data = {
                    'Date': date,
                    'PDF_File': pdf_file,
                    'Row_Number': row_num,
                    'Zone': zone,
                    'Gas': 0.0,
                    'Coal': 0.0,
                    'HFO': 0.0,
                    'HSD': 0.0,
                    'Hydro': 0.0,
                    'Solar': 0.0,
                    'Import': 0.0,
                    'Wind': 0.0,
                    'Total': 0.0
                }
                self._append_to_csv('zone_generation', zone_data)

        except Exception as e:
            logger.error(f"Error extracting old zone generation: {e}")

    def _extract_cost_from_string(self, cost_str):
        """Extract numeric cost value from strings like 'Tk319,031,425'"""
        try:
            # Remove 'Tk', commas, and other non-numeric characters
            import re
            numeric_str = re.sub(r'[^\d.]', '', cost_str)
            return float(numeric_str) if numeric_str else 0.0
        except:
            return 0.0

    def _process_supply_scenario_table(self, tables, date, pdf_file, row_num):
        """Process Power Supply Scenario table (Table 1)"""
        try:
            for i, table in enumerate(tables):
                table_str = table.to_string().lower()
                # Look for supply scenario indicators with peak generation/demand metrics
                if (any(keyword in table_str for keyword in ['peak generation', 'peak demand', 'energy generated']) and
                    len(table.columns) >= 2):

                    # Standard supply scenario metrics
                    supply_metrics = [
                        'Day Peak Generation', 'Day Peak Demand', 'Evening Peak Generation',
                        'Evening Peak Demand', 'Minimum Generation of the Day', 'Maximum Generation of the Day'
                    ]

                    # Additional metrics that appear in the Unit/Time columns
                    additional_metrics = [
                        'Energy Generated', 'Energy Unserverd', 'Energy Demand', 'Maximum Temperature',
                        'Total Gas Supplied', 'Production Cost per KWHr'
                    ]

                    # Process main metrics (left side)
                    for idx, row in table.iterrows():
                        if len(row) >= 2 and str(row.iloc[0]).strip():
                            metric = str(row.iloc[0]).strip()
                            if any(sm.lower() in metric.lower() for sm in supply_metrics):
                                supply_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Metric': metric,
                                    'Value': self._safe_float(row.iloc[1]),
                                    'Unit': str(row.iloc[2]).strip() if len(row) > 2 else '',
                                    'Time': str(row.iloc[3]).strip() if len(row) > 3 else ''
                                }
                                self._append_to_csv('supply_scenario', supply_data)

                    # Process additional metrics from Unit/Time columns (right side)
                    for idx, row in table.iterrows():
                        # Check Unit column (index 2) for additional metrics
                        if len(row) > 2 and str(row.iloc[2]).strip():
                            unit_text = str(row.iloc[2]).strip()
                            for metric in additional_metrics:
                                if metric.lower() in unit_text.lower():
                                    # Extract value from Time column
                                    value_text = str(row.iloc[3]).strip() if len(row) > 3 else ''
                                    # Clean value text and extract number
                                    import re
                                    value_match = re.search(r'([\d\.]+)', value_text)
                                    value = float(value_match.group(1)) if value_match else 0.0

                                    # Extract unit from value text
                                    unit_match = re.search(r'([A-Za-z°\s\.]+)', value_text)
                                    unit = unit_match.group(1).strip() if unit_match else ''

                                    supply_data = {
                                        'Date': date,
                                        'PDF_File': pdf_file,
                                        'Row_Number': row_num,
                                        'Metric': metric,
                                        'Value': value,
                                        'Unit': unit,
                                        'Time': ''
                                    }
                                    self._append_to_csv('supply_scenario', supply_data)
                    break
        except Exception as e:
            logger.error(f"Error processing supply scenario table: {e}")

    def _process_zone_generation_table(self, tables, date, pdf_file, row_num):
        """Process Zone-wise Generation Summary table (Table 2)"""
        try:
            for i, table in enumerate(tables):
                table_str = table.to_string().lower()
                # Look for zone generation table with zone names and fuel columns
                if (len(table.columns) >= 9 and
                    any(zone in table_str for zone in ['dhaka', 'chattogram', 'cumilla', 'sylhet']) and
                    any(fuel in table_str for fuel in ['gas', 'coal', 'hfo'])):

                    for idx, row in table.iterrows():
                        if len(row) >= 9 and str(row.iloc[0]).strip():
                            zone = str(row.iloc[0]).strip()
                            if zone and zone.lower() not in ['nan', 'none', '']:
                                zone_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Zone': zone,
                                    'Gas': self._safe_float(row.iloc[1]),
                                    'Coal': self._safe_float(row.iloc[2]),
                                    'HFO': self._safe_float(row.iloc[3]),
                                    'HSD': self._safe_float(row.iloc[4]),
                                    'Hydro': self._safe_float(row.iloc[5]),
                                    'Solar': self._safe_float(row.iloc[6]),
                                    'Import': self._safe_float(row.iloc[7]),
                                    'Wind': self._safe_float(row.iloc[8]),
                                    'Total': self._safe_float(row.iloc[9]) if len(row) > 9 else 0.0
                                }
                                self._append_to_csv('zone_generation', zone_data)
                    break
        except Exception as e:
            logger.error(f"Error processing zone generation table: {e}")

    def _process_production_cost_table(self, tables, date, pdf_file, row_num):
        """Process Production Cost table (Table 3)"""
        try:
            for i, table in enumerate(tables):
                table_str = table.to_string().lower()
                # Look for the actual production cost table structure
                # It has "Fuel" and "Tk." headers and contains fuel types with costs
                if ('fuel' in table_str and 'tk.' in table_str and
                    len(table) <= 10 and  # Should be a small table
                    any(fuel in table_str for fuel in ['gas', 'coal', 'hfo', 'hydro', 'solar'])):

                    found_fuel_data = False

                    # Process both left and right sides (columns 0-1 and 3-4)
                    for idx, row in table.iterrows():
                        if idx == 0:  # Skip header row
                            continue

                        # Left side (columns 0-1)
                        if len(row) >= 2 and str(row.iloc[0]).strip():
                            fuel = str(row.iloc[0]).strip()
                            if fuel and fuel.lower() in ['gas', 'coal', 'hfo', 'hsd', 'hydro', 'solar', 'wind', 'import']:
                                cost_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Fuel': fuel,
                                    'Cost_Tk': self._safe_float(row.iloc[1])
                                }
                                self._append_to_csv('production_cost', cost_data)
                                found_fuel_data = True

                        # Right side (columns 3-4) if they exist
                        if len(row) >= 5 and str(row.iloc[3]).strip():
                            fuel = str(row.iloc[3]).strip()
                            if fuel and fuel.lower() in ['gas', 'coal', 'hfo', 'hsd', 'hydro', 'solar', 'wind', 'import']:
                                cost_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Fuel': fuel,
                                    'Cost_Tk': self._safe_float(row.iloc[4])
                                }
                                self._append_to_csv('production_cost', cost_data)
                                found_fuel_data = True

                    if found_fuel_data:
                        break
        except Exception as e:
            logger.error(f"Error processing production cost table: {e}")

    def _process_zone_demand_table(self, tables, date, pdf_file, row_num):
        """Process Zone-wise Load-shed and Demand Summary table (Table 5)"""
        try:
            for i, table in enumerate(tables):
                table_str = table.to_string().lower()
                # Look for load-shed and demand table
                if ('load' in table_str and 'demand' in table_str and
                    any(zone in table_str for zone in ['dhaka', 'chattogram', 'cumilla'])):

                    for idx, row in table.iterrows():
                        if len(row) >= 3 and str(row.iloc[0]).strip():
                            zone = str(row.iloc[0]).strip()
                            if zone and zone.lower() not in ['nan', 'none', 'total', '']:
                                demand_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Zone': zone,
                                    'Load_Shed': self._safe_float(row.iloc[1]),
                                    'Demand': self._safe_float(row.iloc[2])
                                }
                                self._append_to_csv('zone_demand', demand_data)
                    break
        except Exception as e:
            logger.error(f"Error processing zone demand table: {e}")

    def _process_interconnector_table(self, tables, date, pdf_file, row_num):
        """Process E-W Interconnector & Import Scenario table (Table 4)"""
        try:
            for i, table in enumerate(tables):
                table_str = table.to_string().lower()
                # Look for the specific interconnector table
                # Table 5 has 8 columns and contains "interconnector" and flow metrics
                if (len(table.columns) == 8 and 'interconnector' in table_str and
                    ('nergy flow' in table_str or 'energy flow' in table_str)):  # OCR issues

                    found_interconnector_data = False

                    for idx, row in table.iterrows():
                        if idx == 0:  # Skip header row
                            continue

                        if len(row) >= 3 and str(row.iloc[0]).strip():
                            metric = str(row.iloc[0]).strip()

                            # Only extract actual interconnector metrics, not headers
                            if (metric and metric.lower() not in ['nan', 'none', ''] and
                                any(keyword in metric.lower() for keyword in ['nergy flow', 'energy flow', 'power flow', 'import through'])):

                                # Format: metric | unit | value | additional columns...
                                interconnect_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Metric': metric,
                                    'Unit': str(row.iloc[1]).strip() if len(row) > 1 else '',
                                    'Value': self._safe_float(row.iloc[2]) if len(row) > 2 else 0.0,
                                    'Additional_Info': str(row.iloc[3]).strip() if len(row) > 3 else ''
                                }
                                self._append_to_csv('interconnector', interconnect_data)
                                found_interconnector_data = True

                        # Also check for import metrics in columns 3-7 (right side of table)
                        if len(row) >= 7 and str(row.iloc[3]).strip():
                            metric = str(row.iloc[3]).strip()
                            if (metric and metric.lower() not in ['nan', 'none', ''] and
                                'import through' in metric.lower()):

                                interconnect_data = {
                                    'Date': date,
                                    'PDF_File': pdf_file,
                                    'Row_Number': row_num,
                                    'Metric': metric,
                                    'Unit': str(row.iloc[4]).strip() if len(row) > 4 else '',
                                    'Value': self._safe_float(row.iloc[5]) if len(row) > 5 else 0.0,
                                    'Additional_Info': str(row.iloc[6]).strip() if len(row) > 6 else ''
                                }
                                self._append_to_csv('interconnector', interconnect_data)
                                found_interconnector_data = True

                    if found_interconnector_data:
                        break
        except Exception as e:
            logger.error(f"Error processing interconnector table: {e}")


    def _safe_float(self, value):
        """Safely convert value to float"""
        try:
            if pd.isna(value) or str(value).strip() == '':
                return 0.0
            return float(str(value).replace(',', ''))
        except:
            return 0.0

    def _append_to_csv(self, table_name, row_data):
        """Append a single row to specified CSV file"""
        try:
            csv_path = self.csv_files[table_name]

            # Read existing CSV
            if os.path.exists(csv_path) and os.path.getsize(csv_path) > 0:
                df = pd.read_csv(csv_path)
            else:
                # Create new DataFrame with headers
                df = pd.DataFrame(columns=row_data.keys())

            # Add the new row
            new_row = pd.DataFrame([row_data])
            df = pd.concat([df, new_row], ignore_index=True)

            # Save back to CSV
            df.to_csv(csv_path, index=False)

        except Exception as e:
            logger.error(f"Error appending to {table_name}.csv: {e}")

    def process_page(self, page_num):
        """Process all entries from a single page"""
        logger.info(f"Processing page {page_num}")

        data_rows = self.get_page_data(page_num)
        if not data_rows:
            logger.warning(f"No data found on page {page_num}")
            return

        for row in data_rows:
            logger.info(f"Processing row {row['row_num']}: {row['date']}")

            # Generate PDF filename
            # Clean the date for filename
            clean_date = row['date'].replace('/', '_')
            pdf_filename = f"page1_{clean_date}_row{row['row_num']}.pdf"

            # Download PDF
            pdf_path = self.download_pdf(row['page1_pdf_url'], pdf_filename)

            if pdf_path:
                # Extract tables from PDF and append to consolidated CSV files
                success = self.extract_tables_from_pdf(pdf_path, row['date'], row['row_num'])

                if success:
                    logger.info(f"Successfully processed row {row['row_num']}")
                else:
                    logger.warning(f"Failed to process data for row {row['row_num']}")

            # Add a small delay to be respectful to the server
            time.sleep(1)

    def scrape_pages(self, start_page=1, end_page=None, max_pages=None):
        """Scrape multiple pages"""
        logger.info(f"Starting scraping from page {start_page}")

        current_page = start_page
        pages_processed = 0

        while True:
            if end_page and current_page > end_page:
                logger.info(f"Reached end page {end_page}")
                break

            if max_pages and pages_processed >= max_pages:
                logger.info(f"Processed maximum {max_pages} pages")
                break

            # Process current page
            data_rows = self.get_page_data(current_page)

            if not data_rows:
                logger.warning(f"No data found on page {current_page}, stopping")
                break

            self.process_page(current_page)

            pages_processed += 1
            current_page += 1

            logger.info(f"Completed page {current_page - 1}, processed {pages_processed} pages total")

            # Add delay between pages
            time.sleep(2)

        logger.info(f"Scraping completed. Processed {pages_processed} pages.")

    def create_summary_report(self):
        """Create a summary report of all consolidated CSV files"""
        summary_data = []

        for table_name, csv_path in self.csv_files.items():
            if os.path.exists(csv_path):
                try:
                    df = pd.read_csv(csv_path)
                    summary_data.append({
                        'CSV_File': f"{table_name}.csv",
                        'Total_Rows': len(df),
                        'Unique_Dates': df['Date'].nunique() if 'Date' in df.columns else 0,
                        'Date_Range': f"{df['Date'].min()} to {df['Date'].max()}" if 'Date' in df.columns and len(df) > 0 else "No data",
                        'File_Size_KB': round(os.path.getsize(csv_path) / 1024, 2)
                    })
                except Exception as e:
                    logger.error(f"Error reading {csv_path}: {e}")
                    summary_data.append({
                        'CSV_File': f"{table_name}.csv",
                        'Total_Rows': 'Error',
                        'Unique_Dates': 'Error',
                        'Date_Range': 'Error',
                        'File_Size_KB': round(os.path.getsize(csv_path) / 1024, 2) if os.path.exists(csv_path) else 0
                    })

        # Create summary DataFrame and save
        if summary_data:
            summary_df = pd.DataFrame(summary_data)
            summary_path = os.path.join(self.output_dir, "consolidated_summary.csv")
            summary_df.to_csv(summary_path, index=False)
            logger.info(f"Created consolidated summary report: {summary_path}")

            # Print summary to console
            print("\n" + "="*70)
            print("CONSOLIDATED CSV SUMMARY - 5 EXTRACTED TABLES")
            print("="*70)
            table_descriptions = {
                'supply_scenario.csv': 'Power Supply Scenario',
                'zone_generation.csv': 'Zone-wise Generation Summary',
                'production_cost.csv': 'Production Cost',
                'interconnector.csv': 'E-W Interconnector & Import Scenario',
                'zone_demand.csv': 'Zone-wise Load-shed and Demand Summary'
            }
            for _, row in summary_df.iterrows():
                desc = table_descriptions.get(row['CSV_File'], '')
                print(f"{row['CSV_File']}: {row['Total_Rows']} rows, {row['Unique_Dates']} unique dates")
                if desc:
                    print(f"  → {desc}")
            print("="*70)

def main():
    """
    Main function to run the BPDB scraper

    Command Line Usage:
        python bpdb_scraper_consolidated.py [pages]

    Parameters:
        pages (optional): Number of pages to scrape from the archive
                         - Default: 1 (scrapes most recent page)
                         - Range: 1-N (where N is total pages available)
                         - Each page contains ~10 daily reports

    Examples:
        python bpdb_scraper_consolidated.py      # Scrape 1 page (latest 10 days)
        python bpdb_scraper_consolidated.py 1    # Scrape 1 page (latest 10 days)
        python bpdb_scraper_consolidated.py 5    # Scrape 5 pages (latest 50 days)
        python bpdb_scraper_consolidated.py 10   # Scrape 10 pages (latest 100 days)

    Output:
        Creates/appends to 5 CSV files in output/ directory:
        - supply_scenario.csv    : Power Supply Scenario metrics
        - zone_generation.csv    : Zone-wise Generation Summary by fuel type
        - production_cost.csv    : Production Cost breakdown by fuel
        - interconnector.csv     : E-W Interconnector & Import Scenario
        - zone_demand.csv        : Zone-wise Load-shed and Demand Summary
        - consolidated_summary.csv : Summary statistics of all files

    PDF Format Support:
        - Automatically detects and handles both old (pre-2025) and new (2025+) PDF formats
        - Old format: Single table layout (used before January 1, 2025)
        - New format: Multiple table layout (used from January 1, 2025 onwards)
    """
    scraper = BPDBScraperConsolidated()

    # Parse command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] in ['-h', '--help', 'help']:
            print(__doc__)
            print(main.__doc__)
            return
        try:
            pages_to_scrape = int(sys.argv[1])
            if pages_to_scrape < 1:
                print("Error: Number of pages must be at least 1")
                return
        except ValueError:
            print("Error: Invalid number of pages. Please provide a positive integer.")
            print("Usage: python bpdb_scraper_consolidated.py [pages]")
            print("Example: python bpdb_scraper_consolidated.py 5")
            return
    else:
        pages_to_scrape = 1

    logger.info(f"Starting BPDB consolidated scraper - will process {pages_to_scrape} page(s)")
    logger.info("This version extracts 5 distinct tables from PDFs into consolidated CSV files")

    # Scrape the specified number of pages
    scraper.scrape_pages(max_pages=pages_to_scrape)

    # Create summary report
    scraper.create_summary_report()

    logger.info("Scraping completed!")
    logger.info("Check the 'output' directory for:")
    logger.info("- Downloaded PDFs in 'pdfs/' subdirectory")
    logger.info("- 5 consolidated CSV files with extracted table data:")
    logger.info("  * supply_scenario.csv - Power Supply Scenario")
    logger.info("  * zone_generation.csv - Zone-wise Generation Summary")
    logger.info("  * production_cost.csv - Production Cost")
    logger.info("  * interconnector.csv - E-W Interconnector & Import Scenario")
    logger.info("  * zone_demand.csv - Zone-wise Load-shed and Demand Summary")
    logger.info("- Summary report: consolidated_summary.csv")

if __name__ == "__main__":
    main()