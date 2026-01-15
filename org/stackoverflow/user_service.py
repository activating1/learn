"""
Service layer - Business logic, NO LOCKS needed here.
Services are stateless and delegate to repositories which handle thread-safety.
"""
from cosell.org.stackoverflow.models import User
from cosell.org.stackoverflow.repositories import UserRepository


class UserNotFoundException(Exception):
    pass


class UserService:
    """Handles user-related business logic"""
    
    def __init__(self, user_repository: UserRepository):
        self.repository = user_repository
    
    def add_user(self, user: User) -> User:
        # Business logic/validation can go here
        if not user.name or not user.name.strip():
            raise ValueError("User name cannot be empty")
        
        return self.repository.add(user)
    
    def get_user_by_id(self, user_id: int) -> User:
        user = self.repository.find_by_id(user_id)
        if not user:
            raise UserNotFoundException(f"User with id {user_id} not found")
        return user
    
    def get_all_users(self):
        return self.repository.find_all()

