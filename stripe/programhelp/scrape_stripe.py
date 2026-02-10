#!/usr/bin/env python3
"""
Scrape Stripe interview questions from programhelp.net
"""

import requests
from bs4 import BeautifulSoup
import re
import json
import time

# Stripe article URLs to scrape (excluding HackerRank)
STRIPE_URLS = [
    # OA Articles
    "https://programhelp.net/en/oa/stripe-2026-new-grad-oa-overview/",
    "https://programhelp.net/en/oa/stripe-26-new-grad-oa/",
    "https://programhelp.net/en/oa/stripe-oa-interview-experience/",
    "https://programhelp.net/en/oa/stripe-oa-interview-questions-experience/",
    "https://programhelp.net/en/oa/stripe-oa-questions-software-engineer/",
    "https://programhelp.net/en/oa/stripe/stripe-oa-real-exam-questions-sharing/",
    # VO Articles
    "https://programhelp.net/en/vo/stripe-2026-new-grad-vo-interview/",
    "https://programhelp.net/en/vo/stripe-interview-complete-guide-with-exclusive-questions/",
    "https://programhelp.net/en/vo/stripe-interview-guide-sde-process-and-preparation/",
    "https://programhelp.net/en/vo/stripe-interview-process-explained-2025-edition/",
    "https://programhelp.net/en/vo/stripe-interview-process-guide-2026-full-breakdown/",
    "https://programhelp.net/en/vo/stripe-sde-interview-experience-guide/",
    "https://programhelp.net/en/vo/stripe-software-engineer-vo-experience/",
    "https://programhelp.net/en/vo/stripe-vo-experience-from-accountant-to-stripe-offer/",
    "https://programhelp.net/en/vo/stripe-vo-interview-5rounds-experience-guide/",
    "https://programhelp.net/en/vo/stripe-vo-interview-experience-from-preparation-to-review-exclusive-questions/",
    "https://programhelp.net/en/vo/stripe-vo-interview-experience-sharing/",
    "https://programhelp.net/en/vo/stripe-vo-preparation-reflection-amp-real-world-questions/",
    "https://programhelp.net/en/vo/stripe-vo-real-coding-2/",
    "https://programhelp.net/en/vo/stripe-vo-round-1-review/",
]

def fetch_article(url):
    """Fetch and parse article content"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
    }
    try:
        resp = requests.get(url, headers=headers, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        # Extract title
        title_elem = soup.find('h1') or soup.find('title')
        title = title_elem.get_text(strip=True) if title_elem else "Unknown"
        
        # Extract main content - look for article or main content div
        content_elem = (
            soup.find('article') or 
            soup.find('div', class_='entry-content') or
            soup.find('div', class_='post-content') or
            soup.find('main')
        )
        
        if content_elem:
            # Get all text, preserving some structure
            paragraphs = []
            for elem in content_elem.find_all(['p', 'h2', 'h3', 'h4', 'li', 'pre', 'code']):
                text = elem.get_text(strip=True)
                if text:
                    if elem.name.startswith('h'):
                        paragraphs.append(f"\n### {text}\n")
                    elif elem.name == 'pre' or elem.name == 'code':
                        paragraphs.append(f"```\n{text}\n```")
                    else:
                        paragraphs.append(text)
            content = '\n'.join(paragraphs)
        else:
            content = soup.get_text()
        
        # Determine type (OA or VO)
        article_type = "OA" if "/oa/" in url else "VO"
        
        return {
            'url': url,
            'title': title,
            'type': article_type,
            'content': content[:15000]  # Limit content size
        }
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None

def main():
    articles = []
    for i, url in enumerate(STRIPE_URLS):
        print(f"Fetching {i+1}/{len(STRIPE_URLS)}: {url}")
        article = fetch_article(url)
        if article:
            articles.append(article)
            print(f"  -> {article['type']}: {article['title'][:60]}...")
        time.sleep(1)  # Be polite
    
    # Save to JSON
    with open('/tmp/stripe_articles.json', 'w') as f:
        json.dump(articles, f, indent=2, ensure_ascii=False)
    
    print(f"\nSaved {len(articles)} articles to /tmp/stripe_articles.json")
    
    # Print summary
    print("\n" + "="*60)
    print("ARTICLES SUMMARY")
    print("="*60)
    for art in articles:
        print(f"\n[{art['type']}] {art['title']}")
        print(f"URL: {art['url']}")
        # Extract potential question indicators
        content_lower = art['content'].lower()
        if 'question' in content_lower or 'problem' in content_lower:
            print("  -> Contains question/problem description")

if __name__ == "__main__":
    main()











