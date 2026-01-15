"""
Repository layer - Handles data storage with thread-safety.
Locks are placed HERE because repositories hold shared mutable state.
"""
import threading
from typing import List, Optional, Dict
from cosell.org.stackoverflow.models import User, Post, Comment, Upvote, Follow


class UserRepository:
    """Thread-safe user data storage"""
    
    def __init__(self):
        self.users: List[User] = []
        self.users_by_id: Dict[int, User] = {}
        self._lock = threading.Lock()  # Lock for thread-safety
    
    def add(self, user: User) -> User:
        with self._lock:
            self.users.append(user)
            self.users_by_id[user.id] = user
            return user
    
    def find_by_id(self, user_id: int) -> Optional[User]:
        with self._lock:
            return self.users_by_id.get(user_id)
    
    def find_all(self) -> List[User]:
        with self._lock:
            return self.users.copy()


class PostRepository:
    """Thread-safe post data storage with indexing for performance"""
    
    def __init__(self):
        self.posts: List[Post] = []
        self.posts_by_id: Dict[int, Post] = {}
        self.posts_by_tag: Dict[str, List[Post]] = {}  # Inverted index for tags
        self.posts_by_user: Dict[int, List[Post]] = {}  # Index by user_id
        self._lock = threading.Lock()
    
    def add(self, post: Post) -> Post:
        with self._lock:
            self.posts.append(post)
            self.posts_by_id[post.id] = post
            
            # Build inverted index for tags (O(1) lookup later)
            for tag in post.tags:
                if tag not in self.posts_by_tag:
                    self.posts_by_tag[tag] = []
                self.posts_by_tag[tag].append(post)
            
            # Index by user
            if post.user.id not in self.posts_by_user:
                self.posts_by_user[post.user.id] = []
            self.posts_by_user[post.user.id].append(post)
            
            return post
    
    def find_by_id(self, post_id: int) -> Optional[Post]:
        with self._lock:
            return self.posts_by_id.get(post_id)
    
    def find_by_tag(self, tag: str) -> List[Post]:
        with self._lock:
            return self.posts_by_tag.get(tag, []).copy()
    
    def find_by_users(self, users: List[User]) -> List[Post]:
        """Find all posts by given users"""
        with self._lock:
            user_ids = {user.id for user in users}
            result = []
            for user_id in user_ids:
                result.extend(self.posts_by_user.get(user_id, []))
            return result
    
    def find_all(self) -> List[Post]:
        with self._lock:
            return self.posts.copy()
    
    def search(self, search_string: str) -> List[Post]:
        """Search posts by text, tags, or author name"""
        with self._lock:
            results = []
            search_lower = search_string.lower()
            
            for post in self.posts:
                if (search_lower in post.text.lower() or
                    search_lower in [tag.lower() for tag in post.tags] or
                    search_lower in post.user.name.lower()):
                    results.append(post)
            
            return results


class CommentRepository:
    """Thread-safe comment data storage"""
    
    def __init__(self):
        self.comments: List[Comment] = []
        self.comments_by_post: Dict[int, List[Comment]] = {}  # Index by post_id
        self._lock = threading.Lock()
    
    def add(self, comment: Comment) -> Comment:
        with self._lock:
            self.comments.append(comment)
            
            # Index by post
            post_id = comment.post.id
            if post_id not in self.comments_by_post:
                self.comments_by_post[post_id] = []
            self.comments_by_post[post_id].append(comment)
            
            return comment
    
    def find_by_post(self, post: Post) -> List[Comment]:
        with self._lock:
            comments = self.comments_by_post.get(post.id, []).copy()
            # Sort by creation time
            comments.sort(key=lambda x: x.created_at)
            return comments
    
    def find_all(self) -> List[Comment]:
        with self._lock:
            return self.comments.copy()


class UpvoteRepository:
    """Thread-safe upvote data storage with duplicate prevention"""
    
    def __init__(self):
        self.upvotes: List[Upvote] = []
        self.upvotes_by_post: Dict[int, List[Upvote]] = {}  # Index by post_id
        self.upvote_keys: set = set()  # Track (user_id, post_id) to prevent duplicates
        self._lock = threading.Lock()
    
    def add(self, upvote: Upvote) -> Upvote:
        with self._lock:
            key = (upvote.user.id, upvote.post.id)
            
            # Prevent duplicate upvotes from same user on same post
            if key in self.upvote_keys:
                # Update existing upvote
                for existing in self.upvotes:
                    if existing.user.id == upvote.user.id and existing.post.id == upvote.post.id:
                        existing.upvote = upvote.upvote
                        return existing
            
            # Add new upvote
            self.upvotes.append(upvote)
            self.upvote_keys.add(key)
            
            # Index by post
            post_id = upvote.post.id
            if post_id not in self.upvotes_by_post:
                self.upvotes_by_post[post_id] = []
            self.upvotes_by_post[post_id].append(upvote)
            
            return upvote
    
    def find_by_post(self, post: Post) -> List[Upvote]:
        with self._lock:
            return self.upvotes_by_post.get(post.id, []).copy()
    
    def count_by_post(self, post: Post) -> int:
        """Count only positive upvotes"""
        with self._lock:
            upvotes = self.upvotes_by_post.get(post.id, [])
            return sum(1 for u in upvotes if u.upvote)


class FollowRepository:
    """Thread-safe follow relationship storage"""
    
    def __init__(self):
        self.follows: List[Follow] = []
        self.following_by_user: Dict[int, List[User]] = {}  # user_id -> list of users they follow
        self.follow_keys: set = set()  # Track (user1_id, user2_id) to prevent duplicates
        self._lock = threading.Lock()
    
    def add(self, follow: Follow) -> Follow:
        with self._lock:
            key = (follow.user1.id, follow.user2.id)
            
            # Prevent duplicate follows
            if key in self.follow_keys:
                return follow  # Already following
            
            self.follows.append(follow)
            self.follow_keys.add(key)
            
            # Index by user1 (follower)
            if follow.user1.id not in self.following_by_user:
                self.following_by_user[follow.user1.id] = []
            self.following_by_user[follow.user1.id].append(follow.user2)
            
            return follow
    
    def get_following(self, user: User) -> List[User]:
        """Get list of users that the given user follows"""
        with self._lock:
            return self.following_by_user.get(user.id, []).copy()
    
    def is_following(self, user1: User, user2: User) -> bool:
        """Check if user1 follows user2"""
        with self._lock:
            key = (user1.id, user2.id)
            return key in self.follow_keys

