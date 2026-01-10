#!/usr/bin/env python3
"""
Scrape remaining tools that don't have external URLs.
"""

import time
import json
import csv
import requests
from datetime import datetime

FIRECRAWL_API_KEY = "fc-c8e6ae6838664b26b87eee4357cc5704"
FIRECRAWL_BASE_URL = "https://api.firecrawl.dev/v1"

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

def get_tools_without_urls():
    """Get tools that don't have external URLs."""
    missing = []
    with open('/home/user/Scrape_firecrawl/ai_tool_urls.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row['tool_url']:
                missing.append(row)
    return missing

def scrape_url(url):
    """Scrape a single URL."""
    endpoint = f"{FIRECRAWL_BASE_URL}/scrape"
    headers = {
        "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {"url": url, "formats": ["links"]}

    response = requests.post(endpoint, headers=headers, json=payload)
    response.raise_for_status()
    return response.json()

def extract_external_url(links):
    """Extract external URL from links."""
    # Priority 1: Link with utm_source=futurepedia
    for link in links:
        if "utm_source=futurepedia" in link.lower() and "futurepedia.io" not in link:
            return link

    # Priority 2: First non-futurepedia link
    for link in links:
        if "futurepedia.io" not in link and not link.startswith("#") and not link.startswith("mailto:"):
            return link

    return ""

def main():
    log("=" * 60)
    log("Scraping remaining tools")
    log("=" * 60)

    missing_tools = get_tools_without_urls()
    log(f"Found {len(missing_tools)} tools without URLs")

    results = {}

    for i, tool in enumerate(missing_tools):
        tool_name = tool['tool_name']
        url = tool['futurepedia_url']

        try:
            log(f"[{i+1}/{len(missing_tools)}] Scraping {tool_name}...")
            response = scrape_url(url)

            if response.get("success"):
                links = response.get("data", {}).get("links", [])
                ext_url = extract_external_url(links)
                results[tool_name] = ext_url

                if ext_url:
                    log(f"  -> {ext_url[:60]}...")
                else:
                    log(f"  -> No external URL found")
            else:
                log(f"  -> Scrape failed")
                results[tool_name] = ""

        except requests.exceptions.HTTPError as e:
            if "402" in str(e):
                log("API credits exhausted!")
                break
            elif "429" in str(e):
                log("Rate limited, waiting 30s...")
                time.sleep(30)
                # Retry
                try:
                    response = scrape_url(url)
                    if response.get("success"):
                        links = response.get("data", {}).get("links", [])
                        results[tool_name] = extract_external_url(links)
                except:
                    results[tool_name] = ""
            else:
                log(f"Error: {e}")
                results[tool_name] = ""
        except Exception as e:
            log(f"Error: {e}")
            results[tool_name] = ""

        time.sleep(1.5)  # Rate limiting

    # Update the CSV
    log(f"\nUpdating CSV with {len(results)} new URLs...")

    all_tools = []
    with open('/home/user/Scrape_firecrawl/ai_tool_urls.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['tool_name'] in results and results[row['tool_name']]:
                row['tool_url'] = results[row['tool_name']]
            all_tools.append(row)

    with open('/home/user/Scrape_firecrawl/ai_tool_urls.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=["tool_name", "futurepedia_url", "tool_url"])
        writer.writeheader()
        writer.writerows(all_tools)

    # Count results
    with_urls = sum(1 for t in all_tools if t['tool_url'])
    log(f"\nTotal tools: {len(all_tools)}")
    log(f"Tools with URLs: {with_urls}")
    log(f"Tools without URLs: {len(all_tools) - with_urls}")

    # Show newly found URLs
    found = [(k, v) for k, v in results.items() if v]
    if found:
        log(f"\nNewly found URLs ({len(found)}):")
        for name, url in found:
            log(f"  {name}: {url[:50]}...")

    log("\nDone!")

if __name__ == "__main__":
    main()
