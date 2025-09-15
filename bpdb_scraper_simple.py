#!/usr/bin/env python3
"""
BPDB Daily Generation Archive Web Scraper (Simplified Version)

This scraper extracts data from the BPDB website's daily generation archive.
It downloads Page 1 PDFs and saves them for manual table extraction.
For now, it creates placeholder CSV files with metadata.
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
import logging

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class BPDBScraper:
    def __init__(self, output_dir="output"):
        self.base_url = "https://misc.bpdb.gov.bd/daily-generation-archive"
        self.output_dir = output_dir
        self.session = self._create_session()

        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        os.makedirs(f"{output_dir}/pdfs", exist_ok=True)
        os.makedirs(f"{output_dir}/csv", exist_ok=True)

    def _create_session(self):
        """Create a session with proper headers and SSL configuration"""
        session = requests.Session()
        session.verify = False
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        return session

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

    def create_placeholder_tables(self, pdf_path, date, row_num):
        """Create placeholder CSV files with metadata (since we can't extract tables without Java)"""
        if not os.path.exists(pdf_path):
            logger.error(f"PDF file not found: {pdf_path}")
            return []

        try:
            # Try to read PDF text content (basic info)
            pdf_info = {}
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                pdf_info['total_pages'] = len(pdf_reader.pages)

                # Try to extract some text from first page
                if len(pdf_reader.pages) > 0:
                    first_page = pdf_reader.pages[0]
                    text_content = first_page.extract_text()
                    pdf_info['has_content'] = len(text_content.strip()) > 0
                    pdf_info['text_length'] = len(text_content)

            # Create 5 placeholder CSV files
            csv_files = []
            pdf_basename = os.path.splitext(os.path.basename(pdf_path))[0]

            for i in range(1, 6):  # Create table1.csv to table5.csv
                # Create placeholder data
                placeholder_data = {
                    'Date': [date],
                    'PDF_File': [os.path.basename(pdf_path)],
                    'Table_Number': [i],
                    'Row_Number': [row_num],
                    'PDF_Pages': [pdf_info.get('total_pages', 'Unknown')],
                    'Has_Content': [pdf_info.get('has_content', 'Unknown')],
                    'Text_Length': [pdf_info.get('text_length', 0)],
                    'Note': ['Table extraction requires Java runtime for tabula-py']
                }

                df = pd.DataFrame(placeholder_data)

                # Generate CSV filename
                csv_filename = f"{pdf_basename}_table{i}.csv"
                csv_path = os.path.join(self.output_dir, "csv", csv_filename)

                # Save to CSV
                df.to_csv(csv_path, index=False)
                csv_files.append(csv_path)

                logger.info(f"Created placeholder CSV: {csv_filename}")

            logger.info(f"Created 5 placeholder CSVs for {os.path.basename(pdf_path)}")
            return csv_files

        except Exception as e:
            logger.error(f"Error processing PDF {os.path.basename(pdf_path)}: {e}")
            return []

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
                # Create placeholder CSV files
                csv_files = self.create_placeholder_tables(pdf_path, row['date'], row['row_num'])

                if csv_files:
                    logger.info(f"Successfully processed row {row['row_num']}")
                else:
                    logger.warning(f"No CSV files created for row {row['row_num']}")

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
        """Create a summary report of all processed files"""
        summary_data = []

        # List all downloaded PDFs
        pdf_dir = os.path.join(self.output_dir, "pdfs")
        if os.path.exists(pdf_dir):
            pdf_files = [f for f in os.listdir(pdf_dir) if f.endswith('.pdf')]

            for pdf_file in pdf_files:
                # Parse filename to extract info
                # Format: page1_DD_MM_YYYY_rowN.pdf
                parts = pdf_file.replace('.pdf', '').split('_')
                if len(parts) >= 4:
                    date_part = '/'.join(parts[1:4])  # DD/MM/YYYY
                    row_part = parts[-1] if parts[-1].startswith('row') else 'unknown'

                    summary_data.append({
                        'PDF_File': pdf_file,
                        'Date': date_part,
                        'Row': row_part,
                        'File_Size_KB': round(os.path.getsize(os.path.join(pdf_dir, pdf_file)) / 1024, 2)
                    })

        # Create summary DataFrame and save
        if summary_data:
            summary_df = pd.DataFrame(summary_data)
            summary_path = os.path.join(self.output_dir, "scraping_summary.csv")
            summary_df.to_csv(summary_path, index=False)
            logger.info(f"Created summary report: {summary_path}")
            logger.info(f"Total PDFs downloaded: {len(summary_data)}")

def main():
    """Main function"""
    scraper = BPDBScraper()

    # Parse command line arguments
    if len(sys.argv) > 1:
        try:
            pages_to_scrape = int(sys.argv[1])
        except ValueError:
            pages_to_scrape = 1
    else:
        pages_to_scrape = 1

    logger.info(f"Starting BPDB scraper - will process {pages_to_scrape} page(s)")
    logger.info("Note: This version creates placeholder CSVs. For actual table extraction, install Java and use tabula-py")

    # Scrape the specified number of pages
    scraper.scrape_pages(max_pages=pages_to_scrape)

    # Create summary report
    scraper.create_summary_report()

    logger.info("Scraping completed!")
    logger.info(f"Check the 'output' directory for downloaded PDFs and placeholder CSV files")

if __name__ == "__main__":
    main()