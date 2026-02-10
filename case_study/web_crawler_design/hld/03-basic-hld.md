# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive web crawler architecture. We start with a single-machine design to expose bottlenecks.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────┐
  │   Seed URLs     │
  │ (Manual list)   │
  └────────┬────────┘
           │
           ▼
  ┌──────────────────────────────────────────────────────┐
  │              Single Crawler Process                    │
  │                                                        │
  │  ┌──────────────┐                                     │
  │  │  URL Queue   │ ◄── In-memory Python list           │
  │  │  (list)      │                                     │
  │  └──────┬───────┘                                     │
  │         │                                             │
  │         ▼                                             │
  │  ┌──────────────┐                                     │
  │  │  Fetcher     │ ◄── Sequential HTTP GET             │
  │  │  (requests)  │     (one page at a time)            │
  │  └──────┬───────┘                                     │
  │         │                                             │
  │         ▼                                             │
  │  ┌──────────────┐                                     │
  │  │  Parser      │ ◄── BeautifulSoup HTML parsing      │
  │  │  (extract    │     Extract links                   │
  │  │   links)     │                                     │
  │  └──────┬───────┘                                     │
  │         │                                             │
  │         ▼                                             │
  │  ┌──────────────┐                                     │
  │  │  Dedup       │ ◄── Python set() of seen URLs       │
  │  │  (in-memory  │     (5B URLs = 400 GB RAM!)        │
  │  │   set)       │                                     │
  │  └──────┬───────┘                                     │
  │         │                                             │
  │         ▼                                             │
  │  ┌──────────────┐                                     │
  │  │  Store       │ ◄── Write HTML to local disk        │
  │  │  (local FS)  │                                     │
  │  └──────────────┘                                     │
  │                                                        │
  └────────────────────────────────────────────────────────┘
```

### Naive Crawler Code

```python
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

class NaiveCrawler:
    def __init__(self, seed_urls):
        self.queue = list(seed_urls)   # In-memory queue
        self.seen = set()               # In-memory dedup (won't scale!)
        self.storage_dir = "/data/pages"

    def crawl(self):
        while self.queue:
            url = self.queue.pop(0)     # FIFO, no priority
            if url in self.seen:
                continue
            self.seen.add(url)

            try:
                # Sequential fetch — one page at a time
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    self.save(url, response.text)
                    self.extract_links(url, response.text)
            except Exception:
                pass  # Silently skip errors

    def extract_links(self, base_url, html):
        soup = BeautifulSoup(html, 'html.parser')
        for link in soup.find_all('a', href=True):
            absolute_url = urljoin(base_url, link['href'])
            if absolute_url not in self.seen:
                self.queue.append(absolute_url)  # No priority

    def save(self, url, content):
        filename = hash(url)
        with open(f"{self.storage_dir}/{filename}.html", 'w') as f:
            f.write(content)
```

---

## 3. Problems with V1 Architecture

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Sequential      │  1 page/sec max      │  Blocking HTTP requests,      │
│  Fetching            │  = 86K pages/day     │  wait for response before     │
│                      │  (need 100M)         │  next fetch                   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: In-Memory URL   │  5B URLs × 80 bytes  │  Python set() of strings      │
│  Set                 │  = 400 GB RAM        │  won't fit in single machine  │
│                      │  (impossible)        │  memory                       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: No Politeness   │  Gets IP-banned      │  No delay between requests    │
│                      │  by websites         │  to same domain. No           │
│                      │                      │  robots.txt checking          │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: No Priority     │  Wastes time on      │  FIFO queue treats all URLs   │
│                      │  low-value pages     │  equally. Deep obscure pages  │
│                      │                      │  crawled before important ones│
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: Single Machine  │  No horizontal       │  Everything runs in one       │
│                      │  scaling             │  process on one machine       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: No Re-crawling  │  Content gets stale  │  Once fetched, never          │
│                      │                      │  re-visited. No freshness.    │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: Local Disk      │  500 TB won't fit    │  Single machine can hold      │
│  Storage             │  on one machine      │  maybe 10 TB of local disk    │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P8: DNS Bottleneck  │  Every fetch does    │  Redundant DNS resolution     │
│                      │  fresh DNS lookup    │  wastes 50-100ms per page     │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P9: No Content      │  Duplicate content   │  Mirror sites, syndicated     │
│  Dedup               │  wastes storage      │  content stored multiple      │
│                      │  and processing      │  times                        │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

---

## 4. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: URL Frontier & Priority Scheduling                            │
│  Solve: P2 (In-memory set), P4 (No priority)                               │
│  How: Disk-based priority queue + Bloom filter for dedup                    │
│                                                                              │
│  Deep Dive 2: Politeness & Rate Limiting                                    │
│  Solve: P3 (No politeness)                                                  │
│  How: Per-domain queues with configurable delays                            │
│                                                                              │
│  Deep Dive 3: Distributed Architecture                                      │
│  Solve: P1 (Sequential), P5 (Single machine)                               │
│  How: Consistent hashing to assign domains to workers                       │
│                                                                              │
│  Deep Dive 4: Content Deduplication                                         │
│  Solve: P9 (No content dedup)                                               │
│  How: SimHash fingerprinting                                                │
│                                                                              │
│  Deep Dive 5: Re-crawl & Freshness Strategy                                │
│  Solve: P6 (No re-crawling)                                                │
│  How: Adaptive re-crawl based on change detection                           │
│                                                                              │
│  Deep Dive 6: DNS Caching & Storage                                         │
│  Solve: P7 (Local storage), P8 (DNS bottleneck)                            │
│  How: Local DNS cache + S3 for content storage                              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
