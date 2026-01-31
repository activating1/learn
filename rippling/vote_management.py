"""
In-memory vote tracking with “flip” counts.

### Requirements
- Users can **upvote** or **downvote** an article.
- A **flip** is counted for a (user, article) pair whenever the vote direction changes:
  - UP → DOWN or DOWN → UP
- Repeating the same vote direction does **not** change the flip count.

### Reporting
Return the **top N (user, article) pairs** by flip count (typically top 3), along with
their flip counts. Ties can be broken arbitrarily or deterministically.

### Per (user, article) state
- current_vote: UP / DOWN / NONE (no prior vote)
- flip_count: int
"""

from pydantic import BaseModel

from enum import Enum
from typing import Dict, List, Tuple


class VoteType(Enum):
    NONE = 0
    UP = 1
    DOWN = -1


class VoteState(BaseModel):
    current_vote: VoteType = VoteType.NONE
    flip_count: int = 0


class User(BaseModel):
    id: int


class Article(BaseModel):
    id: int
    user: User
    content: str


class Vote(BaseModel):
    id: int
    user: User
    article: Article
    vote_type: VoteType


class VoteHistory(BaseModel):
    user: User


class VoteService:
    def __init__(self):
        self.votes = {}
        self.votes_index_by_user_and_article = {}
        self.vote_flip_by_user_and_article = {}

    def update_vote(self, user, article, vote_type):
        existing_vote: Vote = self.votes.get((user.id, article.id))
        existing_vote_type = VoteType.NONE if not existing_vote else existing_vote.vote

        if vote_type == existing_vote_type:
            return

        existing_vote.vote_type = vote_type


class VoteManagementService:
    def __init__(self):
        self.users = {}
        self.articles = {}

    def register_user(self, user: User):
        self.users[user.id] = user

    def register_article(self, article: Article):
        self.articles[article.id] = article

    def vote_for_article(self, user, article, vote_type):
        self.vote_service.update_vote(user, article, vote_type)



UserId = str
ArticleId = str
UserArticleKey = Tuple[UserId, ArticleId]
TopFlipRow = Tuple[UserId, ArticleId, int]


class VoteTracker:
    """
    Small in-memory vote tracker.

    API:
    - upvote(user_id, article_id)
    - downvote(user_id, article_id)
    - top_flips(n=3, include_zero=False) -> list[(user_id, article_id, flip_count)]
    """

    def __init__(self) -> None:
        self._state: Dict[UserArticleKey, VoteState] = {}

    def upvote(self, user_id: UserId, article_id: ArticleId) -> None:
        self._apply_vote(user_id, article_id, Vote.UP)

    def downvote(self, user_id: UserId, article_id: ArticleId) -> None:
        self._apply_vote(user_id, article_id, Vote.DOWN)

    def top_flips(self, n: int = 3, *, include_zero: bool = False) -> List[TopFlipRow]:
        """
        Return the top N (user, article, flip_count) rows.

        Deterministic ordering:
        - flip_count descending
        - user_id ascending
        - article_id ascending
        """
        if n <= 0:
            return []

        rows = [
            (user_id, article_id, st.flip_count)
            for (user_id, article_id), st in self._state.items()
            if include_zero or st.flip_count > 0
        ]
        rows.sort(key=lambda r: (-r[2], r[0], r[1]))
        return rows[:n]

    def _apply_vote(self, user_id: UserId, article_id: ArticleId, new_vote: Vote) -> None:
        key = (user_id, article_id)
        st = self._state.get(key)

        if st is None:
            self._state[key] = VoteState(current_vote=new_vote, flip_count=0)
            return

        if st.current_vote == Vote.NONE:
            st.current_vote = new_vote
            return

        if st.current_vote != new_vote:
            st.flip_count += 1
            st.current_vote = new_vote

