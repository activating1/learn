from ..repositories import *
from ..models import *


class UserService:
    def __init__(self, user_repository: UserRepository):
        self.user_repository = user_repository

    def register_user(self, user: User):
        self.user_repository.add_user(user)

