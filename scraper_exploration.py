#!/usr/bin/env python3

import requests
from bs4 import BeautifulSoup
import ssl
import urllib3

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def explore_website():
    """Explore the BPDB website structure"""

    # Create session with SSL verification disabled
    session = requests.Session()
    session.verify = False

    # Set user agent to avoid blocking
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    session.headers.update(headers)

    try:
        # Get the main page
        url = "https://misc.bpdb.gov.bd/daily-generation-archive"
        print(f"Fetching: {url}")
        response = session.get(url)
        response.raise_for_status()

        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')

        print("Page title:", soup.find('title').get_text() if soup.find('title') else "No title")

        # Look for tables
        tables = soup.find_all('table')
        print(f"\nFound {len(tables)} table(s)")

        if tables:
            table = tables[0]  # Assuming first table is the main one
            print("\nTable structure analysis:")

            # Get headers
            headers = []
            header_row = table.find('tr')
            if header_row:
                for th in header_row.find_all(['th', 'td']):
                    headers.append(th.get_text().strip())
                print("Headers:", headers)

            # Get first few rows of data
            rows = table.find_all('tr')[1:6]  # Skip header, get first 5 data rows
            print(f"\nFirst {len(rows)} data rows:")

            for i, row in enumerate(rows):
                cells = row.find_all(['td', 'th'])
                row_data = []
                pdf_links = []

                for cell in cells:
                    text = cell.get_text().strip()
                    row_data.append(text)

                    # Look for PDF links
                    links = cell.find_all('a', href=True)
                    for link in links:
                        href = link.get('href')
                        if href and 'pdf' in href.lower():
                            if not href.startswith('http'):
                                href = 'https://misc.bpdb.gov.bd' + href
                            pdf_links.append(href)

                print(f"Row {i+1}: {row_data}")
                if pdf_links:
                    print(f"  PDF links: {pdf_links}")

        # Look for pagination
        print("\nPagination analysis:")
        pagination = soup.find_all(['nav', 'div'], class_=lambda x: x and 'pag' in x.lower())
        if not pagination:
            # Look for common pagination patterns
            pagination = soup.find_all('a', href=lambda x: x and 'page=' in x)

        if pagination:
            print("Found pagination elements:")
            for elem in pagination[:3]:  # Show first 3
                print(f"  {elem}")
        else:
            print("No clear pagination found, will look for 'next' or page links")

        # Look for any links with 'page' in them
        page_links = soup.find_all('a', href=lambda x: x and 'page=' in x)
        if page_links:
            print(f"Found {len(page_links)} page links:")
            for link in page_links[:5]:  # Show first 5
                print(f"  {link.get('href')}: {link.get_text().strip()}")

    except requests.exceptions.RequestException as e:
        print(f"Error fetching page: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")

if __name__ == "__main__":
    explore_website()