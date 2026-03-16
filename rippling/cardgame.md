"""
Let's build a card game called Camel Cards, a simplified version of Poker.
In Camel Cards, there are two players, each with a hand, and your goal is to determine which player has the stronger hand.

Each hand consists of four cards.
Cards are ordered and labeled with one of:
9, 8, 7, 6, 5, 4, 3, 2, 1
(9 is the highest, 1 is the lowest)

Each hand is classified into exactly one hand type. From strongest to weakest, the hand types are:

- Four of a kind – all four cards the same (e.g., 9999)
- Two pair – two cards the same + two cards the same (e.g., 2332)
- Three of a kind – three cards the same + one different card (e.g., 9998)
- One pair – two cards the same + two distinct others (e.g., 5233)
- High card – all cards distinct (e.g., 2345)

In the future, we will introduce many more hand types, so design your solution to make it easy to add more hand types.

Ordering Rules:
Hands are primarily ordered by type (e.g., any two pair beats any three of a kind).
If two hands have the same type, compare card-by-card from most recently dealt to first dealt [right to left]. You should not sort the cards.
The first higher card wins.
If cards are equal, continue to the left.
If all are equal, it's a tie.

Task:
Implement the function:
* `evaluate (hand_1 [string], hand_2 [string])`
   - Returns "HAND_1" if hand_1 wins, "HAND_2" if hand_2 wins, or "TIE" if the result is a tie.

We want to see good OOP practices.

You may look up syntax using a search engine.
"""
"""
Q2:
Some players are on lossy connections, where the server might only send a few of their cards before the hand is evaluated.
We still want to evaluate whether the outcome can be decided deterministically using only the available cards (from 0 up to all 4).

Return HAND_1, HAND_2, or TIE when the outcome is certain, or UNKNOWN when it depends on missing cards.

Sample input: 1234, 88
Output: HAND_2 (wins regardless of missing cards)

Sample input: 1234, 38
Output: HAND_2 (wins regardless of missing cards)
"""


from abc import ABC, abstractmethod
from collections import defaultdict
import json


class Rule(ABC):
    @abstractmethod
    def priority(self):
        pass

    def _build_map(self, number: str):
        number_map = defaultdict(int)

        for ch in number:
            number_map[ch] += 1

        return number_map

    @abstractmethod
    def is_rule_satisfied(self, number: str):
        pass


class FourOfAKind(Rule):
    def priority(self):
        return 1

    def is_rule_satisfied(self, number: str):
        number_map = self._build_map(number)

        for item, key in number_map.items():
            if key == 4:
                return True

        return False


class TwoPair(Rule):
    def priority(self):
        return 2

    def is_rule_satisfied(self, number: str):
        number_map = self._build_map(number)
        pair_count = 0

        for item, key in number_map.items():
            if key == 2:
                pair_count += 1

        return pair_count == 2


class ThreeOfAKind(Rule):
    def priority(self):
        return 3

    def is_rule_satisfied(self, number: str):
        number_map = self._build_map(number)

        for item, key in number_map.items():
            if key == 3:
                return True

        return False


class OnePair(Rule):
    def priority(self):
        return 4

    def is_rule_satisfied(self, number: str):
        number_map = self._build_map(number)
        pair_count = 0

        for item, key in number_map.items():
            if key == 2:
                pair_count += 1

        return pair_count == 1


class HighCard(Rule):
    def priority(self):
        return 5

    def is_rule_satisfied(self, number: str):
        number_map = self._build_map(number)
        single_count_card = 0

        for item, key in number_map.items():
            if key == 1:
                single_count_card += 1

        return single_count_card == 4


class RuleEvaluator:
    def __init__(self):
        self.rules: list[Rule] = []

    @property
    def least_priority(self):
        return len(self.rules)

    def register_rules(self, rule):
        self.rules.append(rule)

    def _evaluate_cards(self, number):
        if not self.rules:
            return 0

        for rule in self.rules:
            rule_obj = rule()
            if rule_obj.is_rule_satisfied(number):
                return rule_obj.priority()

        return self.least_priority

    def evaluate(self, hand1, hand2):
        hand1_priority = self._evaluate_cards(hand1)
        hand2_priority = self._evaluate_cards(hand2)

        if hand1_priority < hand2_priority:
            return "HAND1"
        elif hand2_priority < hand1_priority:
            return "HAND2"
        else:

            hand1 = hand1[::-1]
            hand2 = hand2[::-1]
            if hand1 > hand2:
                return "HAND1"
            elif hand2 > hand1:
                return "HAND2"
            else:
                return "TIE"

# 1123 33
1233 33


333 11

3333 2211

3331  1111

33 33

3333 3311

3311 3333

# 33 33

rule_evaluator = RuleEvaluator()
rule_evaluator.register_rules(FourOfAKind)
rule_evaluator.register_rules(TwoPair)
rule_evaluator.register_rules(ThreeOfAKind)
rule_evaluator.register_rules(OnePair)
rule_evaluator.register_rules(HighCard)


def evaluate(hand_1: str, hand_2: str, /) -> str:
    winner = rule_evaluator.evaluate(hand_1, hand_2)
    return f"Evaluate {hand_1} vs {hand_2}: Result: {winner}",


def main() -> None:
    sample_input_json = """

[["9999", "1234"], ["1233", "1234"], ["6677", "9999"], ["8899", "1234"], ["1341", "1421"]]

"""

    test_cases: list[list[str]] = json.loads(s=sample_input_json)
    for test_case in test_cases:
        print(evaluate(test_case[0], test_case[1]))


if __name__ == "__main__":
    main()
