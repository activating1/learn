from ..models import *


class UserRepository:
    def __init__(self):
        self.users = {}

    def add_user(self, user: User):
        self.users[user.id] = User

    def get_user(self, user_id):
        return self.users[user_id]
