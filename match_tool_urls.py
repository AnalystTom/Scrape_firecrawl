#!/usr/bin/env python3
"""
Match tool URLs from external links we already scraped.
For tools without matches, scrape them individually.
"""

import os
import time
import json
import csv
import re
import requests
from datetime import datetime
from urllib.parse import urlparse, parse_qs

FIRECRAWL_API_KEY = "fc-26de8a3a79004dfd839dc78f31337145"
FIRECRAWL_BASE_URL = "https://api.firecrawl.dev/v1"

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

def get_tool_names():
    """Get list of tool names from our crawl data."""
    tools = {}
    with open('/home/user/Scrape_firecrawl/futurepedia_urls.txt', 'r') as f:
        for line in f:
            url = line.strip()
            match = re.match(r'^https://www\.futurepedia\.io/tool/([^?#]+)$', url)
            if match:
                tool_name = match.group(1)
                tools[tool_name] = url
    return tools

def get_external_urls():
    """Get all external URLs."""
    urls = []
    with open('/home/user/Scrape_firecrawl/external_urls.txt', 'r') as f:
        for line in f:
            urls.append(line.strip())
    return urls

def normalize_name(name):
    """Normalize tool name for matching."""
    return re.sub(r'[^a-z0-9]', '', name.lower())

def match_tool_to_url(tool_name, external_urls):
    """Try to match a tool name to an external URL."""
    normalized_tool = normalize_name(tool_name)

    # Try different matching strategies
    for ext_url in external_urls:
        # Parse the URL
        parsed = urlparse(ext_url)
        domain = parsed.netloc.lower().replace("www.", "")

        # Strategy 1: Tool name in domain
        domain_normalized = normalize_name(domain.split('.')[0])
        if normalized_tool == domain_normalized:
            return ext_url

        # Strategy 2: Tool name appears in domain (partial match)
        if len(normalized_tool) >= 4 and normalized_tool in normalize_name(domain):
            return ext_url

        # Strategy 3: Domain starts with tool name
        if domain_normalized.startswith(normalized_tool[:min(5, len(normalized_tool))]):
            if len(normalized_tool) >= 3:
                return ext_url

    return None

def scrape_url(url):
    """Scrape a single URL using Firecrawl."""
    endpoint = f"{FIRECRAWL_BASE_URL}/scrape"
    headers = {
        "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {"url": url, "formats": ["links"]}

    response = requests.post(endpoint, headers=headers, json=payload)
    response.raise_for_status()
    return response.json()

def extract_from_scrape(links, tool_name):
    """Extract external URL from scraped links."""
    for link in links:
        if "futurepedia.io" not in link and not link.startswith("#"):
            if "utm_source=futurepedia" in link.lower():
                return link

    for link in links:
        if "futurepedia.io" not in link and not link.startswith("#") and not link.startswith("mailto:"):
            parsed = urlparse(link)
            if parsed.netloc:
                return link

    return ""

def main():
    log("=" * 60)
    log("Futurepedia Tool URL Matcher")
    log("=" * 60)

    # Get data
    tools = get_tool_names()
    external_urls = get_external_urls()

    log(f"Found {len(tools)} tools")
    log(f"Found {len(external_urls)} external URLs")

    results = []
    unmatched = []

    # First pass: Match from existing data
    log("\nPhase 1: Matching from existing crawl data...")
    for tool_name, futurepedia_url in tools.items():
        matched_url = match_tool_to_url(tool_name, external_urls)
        if matched_url:
            results.append({
                "tool_name": tool_name,
                "futurepedia_url": futurepedia_url,
                "tool_url": matched_url
            })
        else:
            unmatched.append((tool_name, futurepedia_url))

    log(f"Matched {len(results)} tools from existing data")
    log(f"Unmatched: {len(unmatched)} tools")

    # Second pass: Scrape unmatched tools
    if unmatched:
        log(f"\nPhase 2: Scraping {len(unmatched)} unmatched tools...")

        checkpoint_file = "/home/user/Scrape_firecrawl/scrape_checkpoint.json"
        scraped_results = []
        start_idx = 0

        # Load checkpoint
        if os.path.exists(checkpoint_file):
            with open(checkpoint_file, 'r') as f:
                checkpoint = json.load(f)
                scraped_results = checkpoint.get('scraped', [])
                start_idx = checkpoint.get('next_idx', 0)
                log(f"Resuming from checkpoint at {start_idx}")

        for i, (tool_name, url) in enumerate(unmatched[start_idx:], start=start_idx):
            try:
                log(f"[{i+1}/{len(unmatched)}] Scraping {tool_name}...")
                response = scrape_url(url)

                if response.get("success"):
                    links = response.get("data", {}).get("links", [])
                    ext_url = extract_from_scrape(links, tool_name)
                    scraped_results.append({
                        "tool_name": tool_name,
                        "futurepedia_url": url,
                        "tool_url": ext_url
                    })
                    if ext_url:
                        log(f"  -> {ext_url[:60]}")
                    else:
                        log(f"  -> No URL found")

            except requests.exceptions.HTTPError as e:
                if "402" in str(e):
                    log("API credits exhausted. Stopping.")
                    break
                elif "429" in str(e):
                    log("Rate limited. Waiting 30s...")
                    time.sleep(30)
                    i -= 1  # Retry
                else:
                    log(f"Error: {e}")
                    scraped_results.append({
                        "tool_name": tool_name,
                        "futurepedia_url": url,
                        "tool_url": ""
                    })

            except Exception as e:
                log(f"Error: {e}")
                scraped_results.append({
                    "tool_name": tool_name,
                    "futurepedia_url": url,
                    "tool_url": ""
                })

            # Checkpoint every 25
            if (i + 1) % 25 == 0:
                with open(checkpoint_file, 'w') as f:
                    json.dump({'scraped': scraped_results, 'next_idx': i + 1}, f)
                log(f"Checkpoint saved")

            time.sleep(1.5)  # Rate limit

        results.extend(scraped_results)

        if os.path.exists(checkpoint_file):
            os.remove(checkpoint_file)

    # Save results
    log(f"\n{'=' * 60}")
    log("Saving results...")

    # Sort by tool name
    results.sort(key=lambda x: x['tool_name'].lower())

    csv_path = "/home/user/Scrape_firecrawl/ai_tool_urls.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["tool_name", "futurepedia_url", "tool_url"])
        writer.writeheader()
        writer.writerows(results)

    log(f"Saved {len(results)} tools to {csv_path}")

    with_urls = sum(1 for r in results if r["tool_url"])
    log(f"Tools with external URLs: {with_urls}/{len(results)}")

    # Show sample
    log(f"\nSample results (first 15):")
    for r in results[:15]:
        short_url = r['tool_url'][:50] + "..." if len(r['tool_url']) > 50 else r['tool_url']
        log(f"  {r['tool_name']}: {short_url if short_url else 'N/A'}")

    log("\nDone!")

if __name__ == "__main__":
    main()
