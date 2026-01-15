from ..models import *


class UserRepository:
    def __init__(self):
        self.users = {}

    def register_user(self, user: User):
        self.users[user.id] = user

    def get_user(self, user_id):
        return self.users.get(user_id)
