#!/usr/bin/env python3
"""
Script to fetch Rippling interview questions from Taro API and organize them.
Improved version with better question extraction.
"""

import requests
import json
import os
import re
from pathlib import Path
from typing import Set, List, Dict, Tuple
from collections import defaultdict
import hashlib


# API Configuration
API_URL = "https://www.jointaro.com/api/interview-insights-v2/company/rippling/experiences/"
HEADERS = {
    'accept': '*/*',
    'accept-language': 'en-US,en;q=0.9',
    'content-type': 'application/json',
    'origin': 'https://www.jointaro.com',
    'priority': 'u=1, i',
    'referer': 'https://www.jointaro.com/interviews/companies/rippling/?tab=experiences',
    'sec-ch-ua': '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"macOS"',
    'sec-fetch-dest': 'empty',
    'sec-fetch-mode': 'cors',
    'sec-fetch-site': 'same-origin',
    'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36'
}
COOKIES = {
    'g_state': '{"i_l":0,"i_ll":1763046515669,"i_b":"yQrLoB2KoQiaZHBbJ3hmigDDLAZ92dJAOHKBWS9O8aM"}',
    'taro-app-session': 'Fe26.2*1*07565e13298776cbc5984d382845832f18fceb9ac4f1ab4d1b6b5443abd28ec5*XLCOxZpK73uNRY8lPb2p1w*ZVYLmHhWAbELuKwlSKA6TQZmNvnRHUlHL8s1cl60Bnwjk2V0xXif_d0wKU0qymAFLKjIJEmiFLM1ijUHMst5owliKraVyaAjRWEXr3AGhzfgG7P-11JXmd-I47zyuhW5VlzLVXSNRXPTDXWEzUmt_oHBsp3-QZr-FCzYB5fdymCBC9EvaDXRuQz9u_cbHJuOTIKLbsb99qYRU5ZHjoJ8OCj7GPV9wHOeP2YGpp4JQ-JSOXk94M6BKNGkpB7XEAH2qwoCKrkUD2q7kRoFgKDqNf6frFUBg_jYYJB2FbVWLVaBiX-c_o58B6O4KZUkwLd6XAmymyBaNU19pWD9WBzt9fhyoTpi9yd6_QgkG2m19E_P_nOXnLRrg4fmifFyovmjoGF3_6C2CNTos-6M-_gX4OBQkh8qsSahdCIzZt6VNpzlo34LvT7wP5JIdoTgKrSBYrbF4je83ADMuev4WUt3jQ*1768982344737*865f327395509d61341ee695dc146c612b2c7d76010ffad804d3004b289e3c35*73usvFVYtO5t6hLvP2hfKX46Xbzzunp0N96jqhhS2cM~2',
    'ph_phc_daPywmiy7cR8eHvP4f6vlJ7e9dpcNXVYbNK0CaMXRoq_posthog': '%7B%22distinct_id%22%3A%22jc4ZBXPRu3WyorWoIQSA7T6zPvR2%22%2C%22%24sesid%22%3A%5B1768580184044%2C%22019bc796-4ccc-7164-9f03-88ef014aa1a2%22%2C1768580074700%5D%2C%22%24epp%22%3Atrue%2C%22%24initial_person_info%22%3A%7B%22r%22%3A%22https%3A%2F%2Fwww.perplexity.ai%2F%22%2C%22u%22%3A%22https%3A%2F%2Fwww.jointaro.com%2Finterviews%2Fcompanies%2Frubrik%2F%3Ftab%3Dexperiences%22%7D%7D'
}

TOTAL_PAGES = 4
QUESTIONS_DIR = Path(__file__).parent / "questions"


def fetch_page(page: int) -> dict:
    """Fetch a single page of interview experiences."""
    payload = {
        "page": page,
        "jobTitles": [
            "Senior Software Engineer",
            "Software Engineer",
            "Software Engineer II",
            "Software Engineer (Internship)"
        ]
    }
    
    response = requests.post(API_URL, headers=HEADERS, cookies=COOKIES, json=payload)
    response.raise_for_status()
    return response.json()


def fetch_all_pages() -> List[dict]:
    """Fetch all pages and return list of all experiences."""
    all_experiences = []
    
    for page in range(1, TOTAL_PAGES + 1):
        print(f"Fetching page {page}...")
        data = fetch_page(page)
        experiences = data.get('experiences', [])
        all_experiences.extend(experiences)
        print(f"  Found {len(experiences)} experiences on page {page}")
    
    print(f"\nTotal experiences fetched: {len(all_experiences)}")
    return all_experiences


def normalize_text(text: str) -> str:
    """Normalize text for comparison."""
    normalized = text.strip().lower()
    normalized = re.sub(r'\s+', ' ', normalized)
    return normalized


def get_text_hash(text: str) -> str:
    """Get a short hash of normalized text for deduplication."""
    return hashlib.md5(normalize_text(text).encode()).hexdigest()[:12]


def is_question_like(text: str) -> bool:
    """Check if text looks like an actual interview question/problem."""
    text_lower = text.lower().strip()
    
    # Skip if too short
    if len(text_lower) < 20:
        return False
    
    # Skip meta-comments about the interview
    skip_patterns = [
        r'^i (recently |)?(gave|had|took|completed)',
        r'^the interview(er|s)?',
        r'^my interview',
        r'^during (the |my )',
        r'^it was (a |an )?.*interview',
        r'^advice for',
        r'^this (way|is|was)',
        r'^make sure',
        r'^also ensure',
        r'^i (felt|think|believe|was|didn\'t)',
        r'^given my',
        r'^while i',
        r'^it\'s (very )?frustrating',
        r'^companies (are|don\'t|seem)',
        r'^the (first|second|third|fourth) (round|interview)',
        r'^round \d',
        r'^they (asked|focused|wanted)',
        r'^don\'t want to disclose',
        r'^i don\'t like',
        r'^look (at|up)',
        r'^learn to',
        r'^standard (behavioral|leetcode|technical)',
        r'^mostly',
        r'^all leetcode',
        r'^leetcode (medium|hard|easy)$',
        r'^very basic',
        r'^(easy|medium|hard)[/-]?(medium|hard|easy)?$',
        r'^with (a few |some )?follow',
        r'^and usual',
        r'^past work',
        r'^background and',
        r'^algorithm stuff',
        r'^\*\*advice',
    ]
    
    for pattern in skip_patterns:
        if re.match(pattern, text_lower):
            return False
    
    # Include if it looks like a problem description
    include_patterns = [
        r'implement',
        r'design (a|an|the)',
        r'build (a|an|the)',
        r'create (a|an|the)',
        r'write (a |)function',
        r'given (a|an|the|\d)',
        r'you are given',
        r'how (would you|do you|to)',
        r'what (is|are|would)',
        r'tell me about',
        r'describe',
        r'explain',
        r'find (the|a|all)',
        r'return (the|a|all)',
        r'calculate',
        r'solve',
        r'food delivery',
        r'delivery (driver|system|platform)',
        r'music (player|analytics)',
        r'spotify',
        r'key.?value',
        r'kv store',
        r'currency',
        r'chess',
        r'excel',
        r'spreadsheet',
        r'lru',
        r'rate limit',
        r'api',
        r'median',
        r'sorted (array|list)',
        r'graph',
        r'tree',
        r'matrix',
        r'string',
        r'array',
        r'bfs|dfs|dijkstra',
        r'dynamic programming',
        r'topological',
        r'two.?sum|three.?sum',
        r'snake',
        r'ladder',
        r'json',
        r'parse',
        r'employee',
        r'transaction',
        r'bank account',
        r'atm',
        r'web crawler',
        r'instagram',
        r'news.?google',
        r'stream of',
        r'game of life',
    ]
    
    for pattern in include_patterns:
        if re.search(pattern, text_lower):
            return True
    
    return False


def extract_problem_from_text(text: str) -> Tuple[str, str, List[str]]:
    """
    Extract a problem title, description, and sub-parts from a text block.
    Returns (title, description, sub_parts)
    """
    lines = text.strip().split('\n')
    
    # Try to identify the main problem
    title = ""
    description = text.strip()
    sub_parts = []
    
    # Look for function signatures or method names
    method_pattern = r'[`\-\*]\s*`?(\w+)\s*\([^)]*\)`?:?\s*(.*)$'
    
    for line in lines:
        match = re.match(method_pattern, line.strip())
        if match:
            sub_parts.append(line.strip())
    
    # If we found sub-parts, the first non-subpart line is likely the title
    if sub_parts:
        for line in lines:
            line = line.strip()
            if line and not re.match(method_pattern, line):
                # This could be the title/intro
                if len(line) > 30 and not line.startswith('-'):
                    title = line[:100] + ('...' if len(line) > 100 else '')
                    break
    
    # Generate a title from the content if not found
    if not title:
        # Take first meaningful sentence
        sentences = re.split(r'[.!?\n]', description)
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 20 and is_question_like(sentence):
                title = sentence[:100] + ('...' if len(sentence) > 100 else '')
                break
        
        if not title:
            title = description[:80] + ('...' if len(description) > 80 else '')
    
    return title, description, sub_parts


def categorize_problem(text: str) -> str:
    """Categorize the problem by topic."""
    text_lower = text.lower()
    
    categories = {
        'delivery_system': ['delivery', 'driver', 'food delivery', 'truck driver'],
        'music_analytics': ['music', 'spotify', 'song', 'playlist', 'listens'],
        'kv_store': ['key-value', 'kv store', 'kvstore', 'get/set', 'transaction'],
        'spreadsheet': ['excel', 'spreadsheet', 'cell', 'formula'],
        'currency': ['currency', 'conversion', 'exchange rate'],
        'chess': ['chess', 'piece', 'board', 'checkmate'],
        'graph': ['graph', 'bfs', 'dfs', 'dijkstra', 'shortest path', 'connected'],
        'tree': ['tree', 'binary tree', 'bst', 'ancestor'],
        'string': ['string', 'substring', 'palindrome'],
        'array': ['array', 'sorted array', 'median', 'two sum', 'three sum'],
        'system_design': ['design', 'scalable', 'distributed', 'crawler', 'instagram', 'news'],
        'rate_limiter': ['rate limit', 'api counter', 'throttle'],
        'behavioral': ['tell me', 'why do you', 'describe a time', 'walk us through'],
        'employee_data': ['employee', 'salary', 'performance', 'json'],
        'game': ['snake', 'ladder', 'game of life', 'canvas'],
        'dp': ['dynamic programming', 'dp'],
        'other': []
    }
    
    for category, keywords in categories.items():
        for keyword in keywords:
            if keyword in text_lower:
                return category
    
    return 'other'


def extract_questions_from_experiences(experiences: List[dict]) -> Dict[str, Dict]:
    """
    Extract and organize questions from all experiences.
    Returns dict of {hash: {title, description, category, variations}}
    """
    problems = {}
    
    for exp in experiences:
        questions_text = exp.get('questions', '')
        if not questions_text or not questions_text.strip():
            continue
        
        # Check if the whole text looks like a problem description
        if is_question_like(questions_text):
            title, description, sub_parts = extract_problem_from_text(questions_text)
            category = categorize_problem(description)
            text_hash = get_text_hash(description)
            
            if text_hash not in problems:
                problems[text_hash] = {
                    'title': title,
                    'description': description,
                    'category': category,
                    'sub_parts': sub_parts,
                    'variations': []
                }
            else:
                # Add as variation if significantly different
                existing_desc = problems[text_hash]['description']
                if len(description) > len(existing_desc):
                    problems[text_hash]['description'] = description
                    problems[text_hash]['title'] = title
    
    return problems


def get_existing_questions() -> Set[str]:
    """Load existing question hashes from the questions directory."""
    existing = set()
    
    if not QUESTIONS_DIR.exists():
        return existing
    
    for file_path in QUESTIONS_DIR.glob("*.md"):
        try:
            content = file_path.read_text()
            # Extract hash from content if present
            match = re.search(r'<!-- hash: (\w+) -->', content)
            if match:
                existing.add(match.group(1))
            else:
                # Generate hash from title
                title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
                if title_match:
                    existing.add(get_text_hash(title_match.group(1)))
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
    
    return existing


def create_question_file(problem: dict, index: int, category: str):
    """Create a markdown file for a problem."""
    QUESTIONS_DIR.mkdir(parents=True, exist_ok=True)
    
    title = problem['title']
    description = problem['description']
    sub_parts = problem.get('sub_parts', [])
    text_hash = get_text_hash(description)
    
    # Create a safe filename
    safe_title = re.sub(r'[^\w\s\-]', '', title[:40]).strip()
    safe_title = re.sub(r'\s+', '_', safe_title).lower()
    filename = f"{category}_{index:03d}_{safe_title}.md"
    
    file_path = QUESTIONS_DIR / filename
    
    content = f"# {title}\n\n"
    content += f"<!-- hash: {text_hash} -->\n\n"
    content += f"**Category:** {category}\n\n"
    content += "## Problem Description\n\n"
    content += description + "\n\n"
    
    if sub_parts:
        content += "## Methods/Functions\n\n"
        for part in sub_parts:
            content += f"- {part}\n"
        content += "\n"
    
    content += "## Solution Approach\n\n"
    content += "<!-- Add your approach here -->\n\n"
    content += "## Code\n\n"
    content += "```python\n# Add your solution here\n```\n\n"
    content += "## Notes\n\n"
    content += "<!-- Add additional notes, edge cases, complexity analysis -->\n"
    
    file_path.write_text(content)
    print(f"  Created: {filename}")
    return file_path


def main():
    print("=" * 60)
    print("Rippling Interview Questions Fetcher (v2)")
    print("=" * 60)
    
    # Fetch all experiences
    print("\n📥 Fetching interview experiences...")
    experiences = fetch_all_pages()
    
    # Extract and organize questions
    print("\n📋 Extracting and categorizing questions...")
    problems = extract_questions_from_experiences(experiences)
    print(f"Total problems identified: {len(problems)}")
    
    # Load existing questions
    print("\n🔍 Checking existing questions...")
    existing = get_existing_questions()
    print(f"Existing questions found: {len(existing)}")
    
    # Filter out existing questions
    new_problems = {h: p for h, p in problems.items() if h not in existing}
    print(f"New unique problems: {len(new_problems)}")
    
    # Group by category
    by_category = defaultdict(list)
    for hash_id, problem in new_problems.items():
        by_category[problem['category']].append(problem)
    
    # Create question files
    if new_problems:
        print("\n📝 Creating question files by category...")
        
        # Count existing files per category
        existing_counts = defaultdict(int)
        if QUESTIONS_DIR.exists():
            for f in QUESTIONS_DIR.glob("*.md"):
                cat = f.name.split('_')[0]
                existing_counts[cat] += 1
        
        for category, probs in sorted(by_category.items()):
            print(f"\n  📂 {category.upper()} ({len(probs)} problems)")
            idx = existing_counts[category]
            for problem in probs:
                idx += 1
                create_question_file(problem, idx, category)
        
        print(f"\n✅ Created {len(new_problems)} new question files in {QUESTIONS_DIR}")
    else:
        print("\n✅ No new questions to add!")
    
    # Print summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    print(f"Pages fetched: {TOTAL_PAGES}")
    print(f"Total experiences: {len(experiences)}")
    print(f"Problems identified: {len(problems)}")
    print(f"Existing questions: {len(existing)}")
    print(f"New questions added: {len(new_problems)}")
    print("\nBy category:")
    for cat in sorted(by_category.keys()):
        print(f"  - {cat}: {len(by_category[cat])}")


if __name__ == "__main__":
    main()
