"""
Service layer - Business logic, NO LOCKS needed here.
Services delegate to repositories which handle thread-safety.
"""
from typing import List
from cosell.org.stackoverflow.models import Upvote, Post
from cosell.org.stackoverflow.repositories import UpvoteRepository


class UpvoteService:
    """Handles upvote-related business logic"""
    
    def __init__(self, upvote_repository: UpvoteRepository):
        self.repository = upvote_repository

    def add_upvote(self, upvote: Upvote) -> Upvote:
        """Add or update an upvote. Prevents duplicates."""
        return self.repository.add(upvote)

    def get_upvotes_by_post(self, post: Post) -> List[Upvote]:
        """Get all upvotes for a post"""
        return self.repository.find_by_post(post)
    
    def get_upvote_count(self, post: Post) -> int:
        """Get count of positive upvotes for a post"""
        return self.repository.count_by_post(post)

