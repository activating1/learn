"""
1242. Web Crawler Multithreaded

Difficulty: Medium

Problem Statement:
-----------------
Given a url startUrl and an interface HtmlParser, implement a Multi-threaded web crawler 
to crawl all links that are under the same hostname as startUrl.

Return all urls obtained by your web crawler in any order.

Your crawler should:
- Start from the page: startUrl
- Call HtmlParser.getUrls(url) to get all urls from a webpage of given url.
- Do not crawl the same link twice.
- Explore only the links that are under the same hostname as startUrl.

As shown in the example url above, the hostname is example.org. For simplicity sake, 
you may assume all urls use http protocol without any port specified. For example, 
the urls http://leetcode.com/problems and http://leetcode.com/contest are under the 
same hostname, while urls http://example.org/test and http://example.com/abc are not 
under the same hostname.

The HtmlParser interface is defined as such:

interface HtmlParser {
  // Return a list of all urls from a webpage of given url.
  // This is a blocking call, that means it will do HTTP request and return when this request is finished.
  public List<String> getUrls(String url);
}

Note that getUrls(String url) simulates performing a HTTP request. You can treat it as 
a blocking function call which waits for a HTTP request to finish. It is guaranteed that 
getUrls(String url) will return the urls within 15ms. Single-threaded solutions will 
exceed the time limit so, can your multi-threaded web crawler do better?

Below are two examples explaining the functionality of the problem, read them carefully.

Constraints:
- 1 <= urls.length <= 1000
- 1 <= urls[i].length <= 300
- startUrl is one of the urls.
- Hostname label must be from 1 to 63 characters long, including the dots, may contain 
  only the ASCII letters from 'a' to 'z', digits from '0' to '9' and the hyphen-minus 
  character ('-').
- The hostname may not start or end with the hyphen-minus character ('-').
- See: https://en.wikipedia.org/wiki/Hostname#Restrictions_on_valid_hostnames
- You may assume there're no duplicates in url library.

Example 1:
----------
Input:
urls = [
  "http://news.yahoo.com",
  "http://news.yahoo.com/news",
  "http://news.yahoo.com/news/topics/",
  "http://news.google.com",
  "http://news.yahoo.com/us"
]
edges = [[2,0],[2,1],[3,2],[3,1],[0,4]]
startUrl = "http://news.yahoo.com/news/topics/"

Output: [
  "http://news.yahoo.com",
  "http://news.yahoo.com/news",
  "http://news.yahoo.com/news/topics/",
  "http://news.yahoo.com/us"
]

Explanation:
The graph looks like this:
news.yahoo.com           news.google.com
       |                        |
    news/                    news/
       |                        |
   topics/ ----------------> (external)
   /    \
  /      \
(root)   us

Starting from "http://news.yahoo.com/news/topics/", we can access:
- "http://news.yahoo.com/news/topics/" (itself)
- "http://news.yahoo.com" (parent directory)
- "http://news.yahoo.com/news" (parent directory)
- "http://news.yahoo.com/us" (same hostname)

We cannot access "http://news.google.com" because it's a different hostname.

Example 2:
----------
Input: 
urls = [
  "http://news.yahoo.com",
  "http://news.yahoo.com/news",
  "http://news.yahoo.com/news/topics/",
  "http://news.yahoo.com/us"
]
edges = [[0,2],[2,1],[3,2],[3,1],[3,0]]
startUrl = "http://news.yahoo.com"

Output: [
  "http://news.yahoo.com",
  "http://news.yahoo.com/news",
  "http://news.yahoo.com/news/topics/",
  "http://news.yahoo.com/us"
]

Explanation: All urls are under the same hostname, so we crawl all of them.
"""

from typing import List, Set
import threading
from queue import Queue
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed


# This is HtmlParser's API interface.
# You should not implement it, or speculate about its implementation
class HtmlParser:
    def __init__(self, urls: List[str], edges: List[List[int]]):
        """
        Constructor for testing purposes
        urls: list of all urls
        edges: adjacency list representing which urls link to which
        """
        self.urls = urls
        self.graph = {}
        for edge in edges:
            from_idx, to_idx = edge
            if from_idx not in self.graph:
                self.graph[from_idx] = []
            self.graph[from_idx].append(to_idx)
    
    def getUrls(self, url: str) -> List[str]:
        """
        Return a list of all urls from a webpage of given url.
        This simulates a blocking HTTP request.
        """
        if url not in self.urls:
            return []
        
        idx = self.urls.index(url)
        if idx not in self.graph:
            return []
        
        result = []
        for neighbor_idx in self.graph[idx]:
            result.append(self.urls[neighbor_idx])
        
        return result


# ============================================================================
# SOLUTION 1: ThreadPoolExecutor with Queue (Modern & Clean)
# ============================================================================
class Solution:
    """
    Elegant solution using ThreadPoolExecutor and Queue.
    
    Time Complexity: O(N) where N is the number of URLs under the hostname
    Space Complexity: O(N) for storing visited URLs
    
    Key Concepts:
    - ThreadPoolExecutor: Modern Python approach for managing thread pools
    - Queue: Thread-safe FIFO queue for BFS-like traversal
    - Set: Thread-safe operations with lock for tracking visited URLs
    """
    
    def crawl(self, startUrl: str, htmlParser: 'HtmlParser') -> List[str]:
        """
        Multi-threaded web crawler using ThreadPoolExecutor.
        
        Strategy:
        1. Extract hostname to filter URLs
        2. Use a thread-safe queue to store URLs to be crawled
        3. Use a set with lock to track visited URLs (avoid duplicates)
        4. Submit worker tasks to thread pool
        5. Workers fetch URLs, filter by hostname, and add new URLs to queue
        """
        hostname = self.get_hostname(startUrl)
        visited = {startUrl}  # Set of visited URLs
        queue = Queue()
        queue.put(startUrl)
        lock = threading.Lock()  # Lock for thread-safe set operations
        
        def worker():
            """Worker function that processes URLs from the queue."""
            while True:
                try:
                    # Non-blocking get with timeout to allow thread termination
                    url = queue.get(timeout=0.01)
                except:
                    break
                
                # Fetch all URLs from current page
                for next_url in htmlParser.getUrls(url):
                    # Only process URLs from the same hostname
                    if next_url.startswith(hostname):
                        with lock:
                            # Thread-safe check and add to visited set
                            if next_url not in visited:
                                visited.add(next_url)
                                queue.put(next_url)
                
                queue.task_done()
        
        # Create thread pool with optimal number of workers
        max_workers = min(32, (queue.qsize() or 1) * 4)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit worker tasks
            futures = [executor.submit(worker) for _ in range(max_workers)]
            
            # Wait for queue to be empty
            queue.join()
        
        return list(visited)
    
    def get_hostname(self, url: str) -> str:
        """Extract hostname from URL: 'http://news.yahoo.com/news' -> 'http://news.yahoo.com'"""
        start = url.find('//') + 2  # Skip "http://"
        end = url.find('/', start)
        return url if end == -1 else url[:end]


# ============================================================================
# SOLUTION 2: Recursive Threading with Futures (Elegant & Scalable)
# ============================================================================
class Solution2:
    """
    Alternative elegant solution using recursive task submission.
    
    This approach is more intuitive and demonstrates the power of futures.
    Each URL crawl submits new futures for discovered URLs.
    """
    
    def crawl(self, startUrl: str, htmlParser: 'HtmlParser') -> List[str]:
        """
        Multi-threaded crawler using futures and recursive task submission.
        
        Strategy:
        1. Use a thread-safe set to track visited URLs
        2. For each URL, submit a future to crawl it
        3. Each crawl task discovers new URLs and submits new futures
        4. Use as_completed() to process futures as they finish
        """
        hostname = self.get_hostname(startUrl)
        visited = {startUrl}
        lock = threading.Lock()
        
        def crawl_url(url: str) -> List[str]:
            """Crawl a single URL and return newly discovered URLs."""
            new_urls = []
            for next_url in htmlParser.getUrls(url):
                if next_url.startswith(hostname):
                    with lock:
                        if next_url not in visited:
                            visited.add(next_url)
                            new_urls.append(next_url)
            return new_urls
        
        # Use ThreadPoolExecutor for elegant future management
        with ThreadPoolExecutor(max_workers=16) as executor:
            # Submit initial URL
            futures = {executor.submit(crawl_url, startUrl)}
            
            # Process futures as they complete
            while futures:
                # Collect new futures for the next iteration
                next_futures = set()
                
                # Wait for all current futures to complete
                for future in as_completed(futures):
                    new_urls = future.result()
                    for url in new_urls:
                        next_futures.add(executor.submit(crawl_url, url))
                
                # Move to next batch of futures
                futures = next_futures
        
        return list(visited)
    
    def get_hostname(self, url: str) -> str:
        """Extract hostname from URL."""
        start = url.find('//') + 2
        end = url.find('/', start)
        return url if end == -1 else url[:end]


# ============================================================================
# SOLUTION 3: Traditional Threading with Semaphore (Educational)
# ============================================================================
class Solution3:
    """
    Traditional approach using manual thread management.
    Good for understanding low-level threading concepts.
    """
    
    def crawl(self, startUrl: str, htmlParser: 'HtmlParser') -> List[str]:
        """
        Multi-threaded crawler using traditional threading primitives.
        
        Uses:
        - threading.Lock: For protecting shared state
        - Semaphore: For controlling active thread count
        - Condition variable: For signaling completion
        """
        hostname = self.get_hostname(startUrl)
        visited = set()
        lock = threading.Lock()
        
        # Track number of active/pending tasks
        active_tasks = [0]
        condition = threading.Condition(lock)
        
        def worker(url: str):
            """Worker thread that processes a single URL."""
            try:
                # Fetch URLs from current page
                urls = htmlParser.getUrls(url)
                
                with condition:
                    for next_url in urls:
                        if next_url.startswith(hostname) and next_url not in visited:
                            visited.add(next_url)
                            active_tasks[0] += 1
                            # Spawn new thread for each new URL
                            thread = threading.Thread(target=worker, args=(next_url,))
                            thread.start()
            finally:
                # Decrement active tasks and notify if done
                with condition:
                    active_tasks[0] -= 1
                    if active_tasks[0] == 0:
                        condition.notify()
        
        # Start crawling
        with condition:
            visited.add(startUrl)
            active_tasks[0] = 1
            threading.Thread(target=worker, args=(startUrl,)).start()
            
            # Wait until all tasks complete
            condition.wait_for(lambda: active_tasks[0] == 0)
        
        return list(visited)
    
    def get_hostname(self, url: str) -> str:
        """Extract hostname from URL."""
        start = url.find('//') + 2
        end = url.find('/', start)
        return url if end == -1 else url[:end]


# ============================================================================
# Test Cases
# ============================================================================
def test_solution():
    """Test all three solution approaches."""
    print("=" * 80)
    print("WEB CRAWLER MULTITHREADED - TESTING ALL SOLUTIONS")
    print("=" * 80 + "\n")
    
    solutions = [
        ("Solution 1: ThreadPoolExecutor with Queue", Solution()),
        ("Solution 2: Recursive Futures", Solution2()),
        ("Solution 3: Traditional Threading", Solution3()),
    ]
    
    for solution_name, solution in solutions:
        print(f"\n{'='*80}")
        print(f"Testing: {solution_name}")
        print(f"{'='*80}\n")
        
        # Test Case 1: Multiple URLs with different hostnames
        print("Test Case 1: Filter external domains")
        print("-" * 40)
        urls1 = [
            "http://news.yahoo.com",
            "http://news.yahoo.com/news",
            "http://news.yahoo.com/news/topics/",
            "http://news.google.com",  # Different hostname - should be filtered
            "http://news.yahoo.com/us"
        ]
        edges1 = [[2, 0], [2, 1], [3, 2], [3, 1], [0, 4]]
        startUrl1 = "http://news.yahoo.com/news/topics/"
        
        htmlParser1 = HtmlParser(urls1, edges1)
        result1 = solution.crawl(startUrl1, htmlParser1)
        
        expected1 = [
            "http://news.yahoo.com",
            "http://news.yahoo.com/news",
            "http://news.yahoo.com/news/topics/",
            "http://news.yahoo.com/us"
        ]
        
        passed1 = set(result1) == set(expected1)
        print(f"Start: {startUrl1}")
        print(f"Result:   {sorted(result1)}")
        print(f"Expected: {sorted(expected1)}")
        print(f"✓ PASSED" if passed1 else f"✗ FAILED")
        print()
        
        # Test Case 2: All URLs under same hostname (fully connected)
        print("Test Case 2: All same hostname")
        print("-" * 40)
        urls2 = [
            "http://news.yahoo.com",
            "http://news.yahoo.com/news",
            "http://news.yahoo.com/news/topics/",
            "http://news.yahoo.com/us"
        ]
        # Fixed edges: 0->2, 2->1,3, so all are reachable from 0
        edges2 = [[0, 2], [2, 1], [2, 3]]
        startUrl2 = "http://news.yahoo.com"
        
        htmlParser2 = HtmlParser(urls2, edges2)
        result2 = solution.crawl(startUrl2, htmlParser2)
        
        expected2 = [
            "http://news.yahoo.com",
            "http://news.yahoo.com/news",
            "http://news.yahoo.com/news/topics/",
            "http://news.yahoo.com/us"
        ]
        
        passed2 = set(result2) == set(expected2)
        print(f"Start: {startUrl2}")
        print(f"Result:   {sorted(result2)}")
        print(f"Expected: {sorted(expected2)}")
        print(f"✓ PASSED" if passed2 else f"✗ FAILED")
        print()
        
        # Test Case 3: Single URL with no outgoing links
        print("Test Case 3: Single isolated URL")
        print("-" * 40)
        urls3 = ["http://example.com"]
        edges3 = []
        startUrl3 = "http://example.com"
        
        htmlParser3 = HtmlParser(urls3, edges3)
        result3 = solution.crawl(startUrl3, htmlParser3)
        
        expected3 = ["http://example.com"]
        
        passed3 = set(result3) == set(expected3)
        print(f"Start: {startUrl3}")
        print(f"Result:   {result3}")
        print(f"Expected: {expected3}")
        print(f"✓ PASSED" if passed3 else f"✗ FAILED")
        print()
        
        # Summary for this solution
        all_passed = passed1 and passed2 and passed3
        print(f"{'='*40}")
        print(f"{solution_name}: {'✓ ALL TESTS PASSED' if all_passed else '✗ SOME TESTS FAILED'}")
        print(f"{'='*40}")
    
    print(f"\n{'='*80}")
    print("ALL SOLUTIONS TESTED")
    print(f"{'='*80}\n")


# ============================================================================
# Comparison and Explanation
# ============================================================================
def print_comparison():
    """Print comparison of the three approaches."""
    print("\n" + "="*80)
    print("SOLUTION COMPARISON")
    print("="*80 + "\n")
    
    comparison = """
╔═══════════════════════════════════════════════════════════════════════════╗
║                          APPROACH COMPARISON                              ║
╚═══════════════════════════════════════════════════════════════════════════╝

┌─────────────────────────────────────────────────────────────────────────┐
│ Solution 1: ThreadPoolExecutor with Queue (RECOMMENDED)                │
├─────────────────────────────────────────────────────────────────────────┤
│ Pros:                                                                   │
│   ✓ Clean and modern Python approach                                   │
│   ✓ Easy to understand and maintain                                    │
│   ✓ Efficient worker pool management                                   │
│   ✓ BFS-like traversal with queue                                      │
│                                                                         │
│ Cons:                                                                   │
│   ✗ Slightly more complex setup with queue                             │
│                                                                         │
│ Best for: Production code, most interview scenarios                    │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│ Solution 2: Recursive Futures (ELEGANT)                                │
├─────────────────────────────────────────────────────────────────────────┤
│ Pros:                                                                   │
│   ✓ Most intuitive and elegant                                         │
│   ✓ Natural recursive structure                                        │
│   ✓ Leverages futures API beautifully                                  │
│   ✓ Easy to explain in interviews                                      │
│                                                                         │
│ Cons:                                                                   │
│   ✗ Can create many futures for large graphs                           │
│   ✗ Batch processing pattern less obvious                              │
│                                                                         │
│ Best for: Interviews when you want to show elegance                    │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│ Solution 3: Traditional Threading (EDUCATIONAL)                        │
├─────────────────────────────────────────────────────────────────────────┤
│ Pros:                                                                   │
│   ✓ Shows deep understanding of threading primitives                   │
│   ✓ Good for learning low-level concepts                               │
│   ✓ Demonstrates condition variables                                   │
│                                                                         │
│ Cons:                                                                   │
│   ✗ More complex and error-prone                                       │
│   ✗ Harder to maintain                                                 │
│   ✗ Manual thread management overhead                                  │
│                                                                         │
│ Best for: Deep dives into threading concepts                           │
└─────────────────────────────────────────────────────────────────────────┘

KEY CONCEPTS ACROSS ALL SOLUTIONS:
──────────────────────────────────
1. Thread Safety: Always use locks when accessing shared data structures
2. Hostname Filtering: Extract and compare hostnames to avoid external sites
3. Deduplication: Use a set to track visited URLs
4. Parallelism: Multiple threads crawl different URLs simultaneously
5. Synchronization: Coordinate when all work is complete

TIME COMPLEXITY:  O(N) where N = number of URLs under the same hostname
SPACE COMPLEXITY: O(N) for storing visited URLs
"""
    print(comparison)


if __name__ == "__main__":
    test_solution()
    print_comparison()

