"""
Test file for StackOverflow implementation.
Demonstrates:
1. Repository pattern with dependency injection
2. Thread-safety testing
3. Business logic validation
4. Clean test isolation (each test gets fresh instances)
"""

import unittest
import threading
import time
from datetime import datetime
from cosell.org.stackoverflow.models import User, Post, Comment, Upvote, Follow
from cosell.org.stackoverflow.repositories import (
    UserRepository,
    PostRepository,
    CommentRepository,
    UpvoteRepository,
    FollowRepository,
)
from cosell.org.stackoverflow.stackoverflow import StackOverFlowService
from cosell.org.stackoverflow.user_service import UserNotFoundException
from cosell.org.stackoverflow.post_service import PostNotFoundException


class TestStackOverflowBasic(unittest.TestCase):
    """Basic functionality tests"""
    
    def setUp(self):
        """Create fresh instances for each test - no singleton pollution!"""
        self.user_repo = UserRepository()
        self.post_repo = PostRepository()
        self.comment_repo = CommentRepository()
        self.upvote_repo = UpvoteRepository()
        self.follow_repo = FollowRepository()
        
        self.app = StackOverFlowService(
            user_repository=self.user_repo,
            post_repository=self.post_repo,
            comment_repository=self.comment_repo,
            upvote_repository=self.upvote_repo,
            follow_repository=self.follow_repo,
        )
        
        # Create test users
        self.user1 = User(id=1, name="Alice")
        self.user2 = User(id=2, name="Bob")
        
        self.app.add_user(self.user1)
        self.app.add_user(self.user2)
    
    def test_add_user(self):
        """Test user creation"""
        user3 = User(id=3, name="Charlie")
        result = self.app.add_user(user3)
        
        self.assertEqual(result.id, 3)
        self.assertEqual(result.name, "Charlie")
        
        # Verify user is retrievable
        retrieved = self.app.user_service.get_user_by_id(3)
        self.assertEqual(retrieved.name, "Charlie")
    
    def test_user_not_found(self):
        """Test exception when user doesn't exist"""
        with self.assertRaises(UserNotFoundException):
            self.app.user_service.get_user_by_id(999)
    
    def test_add_post(self):
        """Test post creation"""
        post = Post(
            id=1,
            user=self.user1,
            text="Hello World",
            tags=["greeting"],
            created_at=datetime.now()
        )
        result = self.app.add_post(post)
        
        self.assertEqual(result.text, "Hello World")
        self.assertEqual(result.user.name, "Alice")
    
    def test_empty_post_validation(self):
        """Test validation prevents empty posts"""
        post = Post(
            id=1,
            user=self.user1,
            text="   ",  # Empty/whitespace only
            tags=[],
            created_at=datetime.now()
        )
        
        with self.assertRaises(ValueError):
            self.app.add_post(post)
    
    def test_post_search_by_text(self):
        """Test searching posts by text content"""
        post1 = Post(id=1, user=self.user1, text="Python is awesome", tags=[], created_at=datetime.now())
        post2 = Post(id=2, user=self.user1, text="Java is cool", tags=[], created_at=datetime.now())
        post3 = Post(id=3, user=self.user2, text="Python rocks", tags=[], created_at=datetime.now())
        
        self.app.add_post(post1)
        self.app.add_post(post2)
        self.app.add_post(post3)
        
        results = self.app.search_posts("Python")
        self.assertEqual(len(results), 2)
        self.assertTrue(all("Python" in p.text for p in results))
    
    def test_post_search_by_tags(self):
        """Test searching posts by tags"""
        post1 = Post(id=1, user=self.user1, text="Post 1", tags=["python", "django"], created_at=datetime.now())
        post2 = Post(id=2, user=self.user1, text="Post 2", tags=["java", "spring"], created_at=datetime.now())
        
        self.app.add_post(post1)
        self.app.add_post(post2)
        
        results = self.app.search_posts("python")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].id, 1)
    
    def test_add_comment(self):
        """Test adding comments to posts"""
        post = Post(id=1, user=self.user1, text="Test post", tags=[], created_at=datetime.now())
        self.app.add_post(post)
        
        comment = Comment(
            post=post,
            user=self.user2,
            comment="Great post!",
            created_at=datetime.now()
        )
        result = self.app.add_comment(comment)
        
        self.assertEqual(result.comment, "Great post!")
        self.assertEqual(result.user.name, "Bob")
    
    def test_get_comments_by_post(self):
        """Test retrieving all comments for a post, sorted by time"""
        post = Post(id=1, user=self.user1, text="Test post", tags=[], created_at=datetime.now())
        self.app.add_post(post)
        
        comment1 = Comment(post=post, user=self.user2, comment="First", created_at=datetime(2024, 1, 1))
        comment2 = Comment(post=post, user=self.user2, comment="Second", created_at=datetime(2024, 1, 2))
        
        self.app.add_comment(comment1)
        self.app.add_comment(comment2)
        
        comments = self.app.comment_service.get_comments_by_post(post)
        self.assertEqual(len(comments), 2)
        self.assertEqual(comments[0].comment, "First")  # Sorted by time
        self.assertEqual(comments[1].comment, "Second")
    
    def test_add_upvote(self):
        """Test upvoting posts"""
        post = Post(id=1, user=self.user1, text="Test post", tags=[], created_at=datetime.now())
        self.app.add_post(post)
        
        upvote = Upvote(post=post, user=self.user2, upvote=True)
        self.app.add_upvote(upvote)
        
        count = self.app.upvote_service.get_upvote_count(post)
        self.assertEqual(count, 1)
    
    def test_duplicate_upvote_prevention(self):
        """Test that duplicate upvotes from same user are prevented"""
        post = Post(id=1, user=self.user1, text="Test post", tags=[], created_at=datetime.now())
        self.app.add_post(post)
        
        upvote1 = Upvote(post=post, user=self.user2, upvote=True)
        upvote2 = Upvote(post=post, user=self.user2, upvote=True)
        
        self.app.add_upvote(upvote1)
        self.app.add_upvote(upvote2)  # Should not add duplicate
        
        upvotes = self.app.upvote_service.get_upvotes_by_post(post)
        self.assertEqual(len(upvotes), 1)  # Only one upvote
    
    def test_add_follow(self):
        """Test following users"""
        follow = Follow(user1=self.user1, user2=self.user2)
        self.app.add_follow(follow)
        
        following = self.app.follow_service.get_following_list(self.user1)
        self.assertEqual(len(following), 1)
        self.assertEqual(following[0].name, "Bob")
    
    def test_cannot_follow_self(self):
        """Test validation prevents users from following themselves"""
        follow = Follow(user1=self.user1, user2=self.user1)
        
        with self.assertRaises(ValueError):
            self.app.add_follow(follow)
    
    def test_duplicate_follow_prevention(self):
        """Test that duplicate follows are prevented"""
        follow1 = Follow(user1=self.user1, user2=self.user2)
        follow2 = Follow(user1=self.user1, user2=self.user2)
        
        self.app.add_follow(follow1)
        self.app.add_follow(follow2)  # Should not add duplicate
        
        following = self.app.follow_service.get_following_list(self.user1)
        self.assertEqual(len(following), 1)  # Only one follow relationship
    
    def test_generate_feed(self):
        """Test personalized feed generation"""
        # User1 follows User2
        self.app.add_follow(Follow(user1=self.user1, user2=self.user2))
        
        # User2 creates posts
        post1 = Post(id=1, user=self.user2, text="Post 1", tags=[], created_at=datetime(2024, 1, 1))
        post2 = Post(id=2, user=self.user2, text="Post 2", tags=[], created_at=datetime(2024, 1, 2))
        
        self.app.add_post(post1)
        self.app.add_post(post2)
        
        # User1's feed should show User2's posts, sorted by recency
        feed = self.app.generate_feed(self.user1)
        self.assertEqual(len(feed), 2)
        self.assertEqual(feed[0].text, "Post 2")  # Most recent first
        self.assertEqual(feed[1].text, "Post 1")
    
    def test_feed_pagination(self):
        """Test feed limit/pagination"""
        self.app.add_follow(Follow(user1=self.user1, user2=self.user2))
        
        # Create many posts
        for i in range(20):
            post = Post(id=i, user=self.user2, text=f"Post {i}", tags=[], created_at=datetime.now())
            self.app.add_post(post)
        
        # Request limited feed
        feed = self.app.generate_feed(self.user1, limit=5)
        self.assertEqual(len(feed), 5)
    
    def test_get_post_detail(self):
        """Test getting complete post view with comments and upvotes"""
        post = Post(id=1, user=self.user1, text="Test post", tags=[], created_at=datetime.now())
        self.app.add_post(post)
        
        comment = Comment(post=post, user=self.user2, comment="Nice!", created_at=datetime.now())
        self.app.add_comment(comment)
        
        upvote = Upvote(post=post, user=self.user2, upvote=True)
        self.app.add_upvote(upvote)
        
        detail = self.app.get_post_detail(post.id)
        
        self.assertEqual(detail['post'].text, "Test post")
        self.assertEqual(len(detail['comments']), 1)
        self.assertEqual(detail['upvote_count'], 1)


class TestThreadSafety(unittest.TestCase):
    """Test thread-safety of repositories"""
    
    def test_concurrent_post_creation(self):
        """Test multiple threads creating posts concurrently"""
        post_repo = PostRepository()
        
        def create_posts(thread_id, num_posts):
            for i in range(num_posts):
                user = User(id=thread_id, name=f"User{thread_id}")
                post = Post(
                    id=thread_id * 1000 + i,
                    user=user,
                    text=f"Thread {thread_id} Post {i}",
                    tags=["test"],
                    created_at=datetime.now()
                )
                post_repo.add(post)
        
        # Create 10 threads, each creating 100 posts
        threads = []
        num_threads = 10
        posts_per_thread = 100
        
        for i in range(num_threads):
            t = threading.Thread(target=create_posts, args=(i, posts_per_thread))
            threads.append(t)
            t.start()
        
        # Wait for all threads to complete
        for t in threads:
            t.join()
        
        # Verify all posts were added
        all_posts = post_repo.find_all()
        expected_count = num_threads * posts_per_thread
        self.assertEqual(len(all_posts), expected_count,
                        f"Expected {expected_count} posts, got {len(all_posts)}")
        
        # Verify index integrity
        self.assertEqual(len(post_repo.posts_by_id), expected_count)
    
    def test_concurrent_upvotes(self):
        """Test multiple threads adding upvotes concurrently"""
        upvote_repo = UpvoteRepository()
        user = User(id=1, name="Author")
        post = Post(id=1, user=user, text="Test", tags=[], created_at=datetime.now())
        
        def add_upvotes(thread_id, num_upvotes):
            for i in range(num_upvotes):
                voter = User(id=thread_id * 1000 + i, name=f"Voter{thread_id}_{i}")
                upvote = Upvote(post=post, user=voter, upvote=True)
                upvote_repo.add(upvote)
        
        threads = []
        num_threads = 5
        upvotes_per_thread = 50
        
        for i in range(num_threads):
            t = threading.Thread(target=add_upvotes, args=(i, upvotes_per_thread))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # Verify all upvotes were added
        upvotes = upvote_repo.find_by_post(post)
        expected_count = num_threads * upvotes_per_thread
        self.assertEqual(len(upvotes), expected_count)
    
    def test_concurrent_reads_and_writes(self):
        """Test concurrent reads and writes"""
        post_repo = PostRepository()
        user = User(id=1, name="TestUser")
        
        # Pre-populate some posts
        for i in range(50):
            post = Post(id=i, user=user, text=f"Post {i}", tags=["test"], created_at=datetime.now())
            post_repo.add(post)
        
        results = []
        errors = []
        
        def write_posts():
            try:
                for i in range(50, 100):
                    post = Post(id=i, user=user, text=f"Post {i}", tags=["test"], created_at=datetime.now())
                    post_repo.add(post)
            except Exception as e:
                errors.append(e)
        
        def read_posts():
            try:
                for _ in range(100):
                    posts = post_repo.find_all()
                    results.append(len(posts))
                    time.sleep(0.001)  # Small delay
            except Exception as e:
                errors.append(e)
        
        # Start reader and writer threads
        threads = []
        threads.append(threading.Thread(target=write_posts))
        threads.append(threading.Thread(target=read_posts))
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        # Should not have any errors
        self.assertEqual(len(errors), 0, f"Errors occurred: {errors}")
        
        # All reads should have returned valid counts
        self.assertTrue(all(50 <= count <= 100 for count in results))
        
        # Final count should be 100
        final_posts = post_repo.find_all()
        self.assertEqual(len(final_posts), 100)


class TestTestIsolation(unittest.TestCase):
    """Verify that tests are properly isolated (no singleton pollution)"""
    
    def test_isolation_1(self):
        """First test - creates user with id 1"""
        user_repo = UserRepository()
        user = User(id=1, name="Test1")
        user_repo.add(user)
        
        users = user_repo.find_all()
        self.assertEqual(len(users), 1)
    
    def test_isolation_2(self):
        """Second test - also creates user with id 1, should not conflict"""
        user_repo = UserRepository()
        user = User(id=1, name="Test2")
        user_repo.add(user)
        
        users = user_repo.find_all()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0].name, "Test2")  # Not "Test1" from previous test


if __name__ == "__main__":
    unittest.main(verbosity=2)

