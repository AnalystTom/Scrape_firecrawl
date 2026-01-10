#!/usr/bin/env python3
"""
Complete the tool list by adding unmatched tools with empty URLs.
"""

import csv
import re

def get_all_tools():
    """Get all tool names and URLs."""
    tools = {}
    with open('/home/user/Scrape_firecrawl/futurepedia_urls.txt', 'r') as f:
        for line in f:
            url = line.strip()
            match = re.match(r'^https://www\.futurepedia\.io/tool/([^?#]+)$', url)
            if match:
                tool_name = match.group(1)
                tools[tool_name] = url
    return tools

def main():
    # Get all tools
    all_tools = get_all_tools()
    print(f"Total tools: {len(all_tools)}")

    # Read existing CSV
    existing = {}
    with open('/home/user/Scrape_firecrawl/ai_tool_urls.csv', 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            existing[row['tool_name']] = row

    print(f"Tools in CSV: {len(existing)}")

    # Find missing tools
    missing = []
    for tool_name, futurepedia_url in all_tools.items():
        if tool_name not in existing:
            missing.append({
                "tool_name": tool_name,
                "futurepedia_url": futurepedia_url,
                "tool_url": ""
            })

    print(f"Missing tools: {len(missing)}")

    # Combine and sort
    all_results = list(existing.values()) + missing
    all_results.sort(key=lambda x: x['tool_name'].lower())

    # Save complete list
    with open('/home/user/Scrape_firecrawl/ai_tool_urls.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=["tool_name", "futurepedia_url", "tool_url"])
        writer.writeheader()
        writer.writerows(all_results)

    print(f"\nSaved {len(all_results)} tools to ai_tool_urls.csv")

    with_urls = sum(1 for r in all_results if r['tool_url'])
    print(f"Tools with external URLs: {with_urls}")
    print(f"Tools without external URLs: {len(all_results) - with_urls}")

    # Print missing tools
    print("\nTools without external URLs:")
    for r in all_results:
        if not r['tool_url']:
            print(f"  - {r['tool_name']}")

if __name__ == "__main__":
    main()
