"""
Service layer - Business logic, NO LOCKS needed here.
Services delegate to repositories which handle thread-safety.
"""
from typing import List
from cosell.org.stackoverflow.models import Post, User
from cosell.org.stackoverflow.repositories import PostRepository


class PostNotFoundException(Exception):
    pass


class PostService:
    """Handles post-related business logic"""
    
    def __init__(self, post_repository: PostRepository):
        self.repository = post_repository

    def add_post(self, post: Post) -> Post:
        # Business logic/validation
        if not post.text or not post.text.strip():
            raise ValueError("Post text cannot be empty")
        
        return self.repository.add(post)

    def get_post_by_id(self, post_id: int) -> Post:
        post = self.repository.find_by_id(post_id)
        if not post:
            raise PostNotFoundException(f"Post with id {post_id} not found")
        return post

    def search_posts(self, search_string: str) -> List[Post]:
        """Search posts by text, tags, or author name"""
        if not search_string or not search_string.strip():
            return []
        
        results = self.repository.search(search_string)
        # Sort by recency
        results.sort(key=lambda x: x.created_at, reverse=True)
        return results

    def get_posts_by_users(self, users: List[User]) -> List[Post]:
        """Get all posts by given users"""
        if not users:
            return []
        
        return self.repository.find_by_users(users)
    
    def get_all_posts(self) -> List[Post]:
        return self.repository.find_all()

