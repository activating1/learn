"""
Service layer - Business logic, NO LOCKS needed here.
Services delegate to repositories which handle thread-safety.
"""
from typing import List
from cosell.org.stackoverflow.models import Follow, User
from cosell.org.stackoverflow.repositories import FollowRepository


class FollowService:
    """Handles follow relationship business logic"""
    
    def __init__(self, follow_repository: FollowRepository):
        self.repository = follow_repository

    def add_follow(self, follow: Follow) -> Follow:
        """Add a follow relationship. Prevents duplicates."""
        # Business validation: user cannot follow themselves
        if follow.user1.id == follow.user2.id:
            raise ValueError("User cannot follow themselves")
        
        return self.repository.add(follow)

    def get_following_list(self, user: User) -> List[User]:
        """Get list of users that the given user follows"""
        return self.repository.get_following(user)
    
    def is_following(self, user1: User, user2: User) -> bool:
        """Check if user1 follows user2"""
        return self.repository.is_following(user1, user2)

