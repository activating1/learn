from ..models import *
from .equal_split import *
from .percent_split import *


class SplitStrategyFactory:
    @classmethod
    def get_strategy(cls, strategy: SplitStrategy):
        return {
            SplitStrategy.EQUAL_SPLIT: EqualSplitStrategy,
            SplitStrategy.PERCENT_SPLIT: PercentSplitStrategy
        }.get(strategy)
