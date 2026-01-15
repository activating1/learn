"""
Service layer - Business logic, NO LOCKS needed here.
Services delegate to repositories which handle thread-safety.
"""
from typing import List
from cosell.org.stackoverflow.models import Comment, Post
from cosell.org.stackoverflow.repositories import CommentRepository


class CommentService:
    """Handles comment-related business logic"""
    
    def __init__(self, comment_repository: CommentRepository):
        self.repository = comment_repository

    def add_comment(self, comment: Comment) -> Comment:
        # Business logic/validation
        if not comment.comment or not comment.comment.strip():
            raise ValueError("Comment text cannot be empty")
        
        return self.repository.add(comment)

    def get_comments_by_post(self, post: Post) -> List[Comment]:
        """Get all comments for a post, sorted by creation time"""
        return self.repository.find_by_post(post)
    
    def get_all_comments(self) -> List[Comment]:
        return self.repository.find_all()
