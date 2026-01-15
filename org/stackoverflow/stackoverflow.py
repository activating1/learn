"""
Main StackOverflow orchestrator - Uses dependency injection.
NO LOCKS needed here - all thread-safety is handled in repositories.
"""
from typing import List, Dict, Any
from cosell.org.stackoverflow.models import Post, User, Comment, Upvote, Follow
from cosell.org.stackoverflow.repositories import (
    UserRepository,
    PostRepository,
    CommentRepository,
    UpvoteRepository,
    FollowRepository,
)
from cosell.org.stackoverflow.user_service import UserService
from cosell.org.stackoverflow.post_service import PostService
from cosell.org.stackoverflow.comment_service import CommentService
from cosell.org.stackoverflow.upvote_service import UpvoteService
from cosell.org.stackoverflow.follow_service import FollowService


class StackOverFlowService:
    """
    Main application orchestrator.
    Uses dependency injection - repositories are passed in.
    Services are instantiated here with injected repositories.
    """
    
    def __init__(
        self,
        user_repository: UserRepository,
        post_repository: PostRepository,
        comment_repository: CommentRepository,
        upvote_repository: UpvoteRepository,
        follow_repository: FollowRepository,
    ):
        # Inject repositories into services
        self.user_service = UserService(user_repository)
        self.post_service = PostService(post_repository)
        self.comment_service = CommentService(comment_repository)
        self.upvote_service = UpvoteService(upvote_repository)
        self.follow_service = FollowService(follow_repository)

    def add_post(self, post: Post) -> Post:
        """User creates a post"""
        result = self.post_service.add_post(post)
        print(f"{post.user.name} has posted: {post.text[:50]}...")
        return result

    def add_user(self, user: User) -> User:
        """User signs up"""
        result = self.user_service.add_user(user)
        print(f"{user.name} signed up successfully!")
        return result

    def add_comment(self, comment: Comment) -> Comment:
        """User comments on a post"""
        result = self.comment_service.add_comment(comment)
        print(f"{comment.user.name} commented on {comment.post.user.name}'s post.")
        return result

    def add_upvote(self, upvote: Upvote) -> Upvote:
        """User upvotes a post"""
        result = self.upvote_service.add_upvote(upvote)
        action = "upvoted" if upvote.upvote else "downvoted"
        print(f"{upvote.user.name} {action} {upvote.post.user.name}'s post")
        return result

    def add_follow(self, follow: Follow) -> Follow:
        """User follows another user"""
        result = self.follow_service.add_follow(follow)
        print(f"{follow.user1.name} started following {follow.user2.name}")
        return result

    def generate_feed(self, user: User, limit: int = 10) -> List[Post]:
        """
        Generate personalized feed for a user.
        Shows posts from users they follow, sorted by recency.
        """
        following_list = self.follow_service.get_following_list(user)
        
        if not following_list:
            return []
        
        filtered_posts = self.post_service.get_posts_by_users(following_list)
        
        # Sort by recency (most recent first)
        filtered_posts.sort(key=lambda x: x.created_at, reverse=True)
        
        # Apply limit (pagination)
        return filtered_posts[:limit]

    def search_posts(self, search_string: str, limit: int = 20) -> List[Post]:
        """Search posts by text, tags, or author name"""
        results = self.post_service.search_posts(search_string)
        return results[:limit]

    def get_post_detail(self, post_id: int) -> Dict[str, Any]:
        """
        Get complete view of a post including comments and upvote count.
        """
        post = self.post_service.get_post_by_id(post_id)
        comments = self.comment_service.get_comments_by_post(post)
        upvote_count = self.upvote_service.get_upvote_count(post)

        return {
            "post": post,
            "comments": comments,
            "upvote_count": upvote_count,
        }

