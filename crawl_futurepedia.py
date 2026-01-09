#!/usr/bin/env python3
"""
Crawl Futurepedia AI Tools page and extract all URLs using Firecrawl API.
"""

import os
import time
import json
import requests
from datetime import datetime

# Firecrawl API configuration
FIRECRAWL_API_KEY = "fc-26de8a3a79004dfd839dc78f31337145"
FIRECRAWL_BASE_URL = "https://api.firecrawl.dev/v1"
TARGET_URL = "https://www.futurepedia.io/ai-tools"

def start_crawl(url, limit=None):
    """Start an async crawl job."""
    endpoint = f"{FIRECRAWL_BASE_URL}/crawl"
    headers = {
        "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "url": url,
        "scrapeOptions": {
            "formats": ["links", "markdown"],
            "onlyMainContent": False
        }
    }

    if limit:
        payload["limit"] = limit

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Starting crawl for: {url}")
    response = requests.post(endpoint, headers=headers, json=payload)
    response.raise_for_status()

    result = response.json()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Crawl started. Job ID: {result.get('id')}")
    return result

def get_crawl_status(job_id):
    """Check the status of a crawl job."""
    endpoint = f"{FIRECRAWL_BASE_URL}/crawl/{job_id}"
    headers = {
        "Authorization": f"Bearer {FIRECRAWL_API_KEY}"
    }

    response = requests.get(endpoint, headers=headers)
    response.raise_for_status()
    return response.json()

def wait_for_crawl_completion(job_id, poll_interval=5):
    """Poll until crawl is complete and return all results."""
    all_data = []

    while True:
        status = get_crawl_status(job_id)
        current_status = status.get("status", "unknown")
        total = status.get("total", 0)
        completed = status.get("completed", 0)

        print(f"[{datetime.now().strftime('%H:%M:%S')}] Status: {current_status} | Pages: {completed}/{total}")

        # Collect data from this response
        if "data" in status and status["data"]:
            all_data.extend(status["data"])

        if current_status == "completed":
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Crawl completed!")
            # Handle pagination if there's a next URL
            next_url = status.get("next")
            while next_url:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching more results...")
                headers = {"Authorization": f"Bearer {FIRECRAWL_API_KEY}"}
                response = requests.get(next_url, headers=headers)
                response.raise_for_status()
                page_data = response.json()
                if "data" in page_data and page_data["data"]:
                    all_data.extend(page_data["data"])
                next_url = page_data.get("next")

            return {"status": "completed", "data": all_data, "total": total}

        elif current_status == "failed":
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Crawl failed!")
            return status

        time.sleep(poll_interval)

def extract_all_urls(crawl_data):
    """Extract all unique URLs from crawl results."""
    all_urls = set()

    for page in crawl_data:
        # Get the source URL
        if "metadata" in page and "sourceURL" in page["metadata"]:
            all_urls.add(page["metadata"]["sourceURL"])

        # Get links found on each page
        if "links" in page and page["links"]:
            for link in page["links"]:
                all_urls.add(link)

    return sorted(all_urls)

def save_urls(urls, filename):
    """Save URLs to a file."""
    with open(filename, "w") as f:
        for url in urls:
            f.write(url + "\n")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Saved {len(urls)} URLs to {filename}")

def save_raw_results(data, filename):
    """Save raw crawl results to JSON."""
    with open(filename, "w") as f:
        json.dump(data, f, indent=2)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Saved raw results to {filename}")

def main():
    print("=" * 60)
    print("Futurepedia AI Tools Crawler")
    print("=" * 60)

    # Start the crawl
    crawl_response = start_crawl(TARGET_URL)
    job_id = crawl_response.get("id")

    if not job_id:
        print("Error: Failed to get job ID from crawl response")
        print(json.dumps(crawl_response, indent=2))
        return

    # Wait for completion and get all results
    print("\nMonitoring crawl progress...")
    results = wait_for_crawl_completion(job_id, poll_interval=10)

    if results.get("status") != "completed":
        print("Crawl did not complete successfully")
        save_raw_results(results, "crawl_error.json")
        return

    crawl_data = results.get("data", [])
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Total pages crawled: {len(crawl_data)}")

    # Extract all URLs
    all_urls = extract_all_urls(crawl_data)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Total unique URLs extracted: {len(all_urls)}")

    # Filter for Futurepedia URLs
    futurepedia_urls = [url for url in all_urls if "futurepedia.io" in url]
    external_urls = [url for url in all_urls if "futurepedia.io" not in url]

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Futurepedia URLs: {len(futurepedia_urls)}")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] External URLs: {len(external_urls)}")

    # Save results
    save_urls(all_urls, "all_urls.txt")
    save_urls(futurepedia_urls, "futurepedia_urls.txt")
    save_urls(external_urls, "external_urls.txt")
    save_raw_results(results, "crawl_results.json")

    # Print some sample URLs
    print("\n" + "=" * 60)
    print("Sample Futurepedia URLs (first 20):")
    print("=" * 60)
    for url in futurepedia_urls[:20]:
        print(f"  {url}")

    if len(futurepedia_urls) > 20:
        print(f"  ... and {len(futurepedia_urls) - 20} more")

    print("\n" + "=" * 60)
    print("Crawl Complete!")
    print("=" * 60)

if __name__ == "__main__":
    main()
