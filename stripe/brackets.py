"""
3) Bracket Expansion (String Expansion with Validation)

📌 Stripe Backend Engineer Bangalore (June 2024).

Problem

Expand a string containing {...} with comma separated tokens.

Example:
"/2022/{jan,feb}/report"
Output:
"/2022/jan/report", "/2022/feb/report"

Rules:

If curly braces missing OR less than 2 tokens OR malformed → return input unchanged.

Function
def expand_brackets(s: str) -> List[str]:

Example 1

Input:

"/2022/{jan,feb,march}/report"


Output:

[
 "/2022/jan/report",
 "/2022/feb/report",
 "/2022/march/report"
]

Example 2

Input:

"over{crowd,eager,bold,fond}ness"


Output:

["overcrowdness", "overeagerness", "overboldness", "overfondness"]

Example 3

Input:

"sun{mars}rotation"


Output:

["sun{mars}rotation"]


✅ Follow-ups Stripe adds:

Support nested braces: "a{b,c{d,e}}f"

a{b,c[d,e]
Support multiple brace groups: "a{b,c}x{y,z}" (cartesian expansion)
"""


def get_str_list(temp_string_to_resolve):
    return temp_string_to_resolve


def resolve_brackets(input_str = "over{crowd,eager,bold,fond}ness"):
    stack = []
    for index, ch in enumerate(input_str):
        open_str_index = None

        if ch == '}':
            while stack:
                open_index, latest = stack.pop()
                if latest == '{':
                    open_str_index = open_index
                    break

            temp_string_to_resolve = input_str[open_str_index+1:index-1].split(",")
            stack.append((o))
        else:
            stack.append((index, ch))


















"""
import re
from typing import List


class BracketValidator:
    def validate(self, s: str) -> bool:
        stack = 0
        for ch in s:
            if ch == "{":
                stack += 1
            elif ch == "}":
                stack -= 1
                if stack < 0:
                    return False
        return stack == 0


class BracketExpander:
    PATTERN = re.compile(r"\{([^{}]+)\}")

    def __init__(self, validator: BracketValidator):
        self.validator = validator

    def expand(self, s: str) -> List[str]:
        if not self.validator.validate(s):
            return [s]

        if "{" not in s:
            return [s]

        results = [s]

        while True:
            changed = False
            new_results = []

            for expr in results:
                match = self.PATTERN.search(expr)
                if not match:
                    new_results.append(expr)
                    continue

                changed = True
                options = match.group(1).split(",")

                if len(options) < 2:
                    return [s]  # follow-up rule

                for opt in options:
                    new_results.append(expr[:match.start()] + opt + expr[match.end():])

            results = new_results
            if not changed:
                break

        return sorted(set(results))


"""