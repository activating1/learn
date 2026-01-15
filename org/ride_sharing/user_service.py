class UserService:
    def __init__(self, user_repository):
        self.user_repository = user_repository

    def add_user(self, user):
        self.user_repository.add_a_user(user)
