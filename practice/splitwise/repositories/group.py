from ..models import Group


class GroupRepository:
    def __init__(self):
        self.groups = {}

    def add_group(self, group: Group):
        self.groups[group.id] = Group

    def get_group(self, group_id):
        return self.groups[group_id]

    def add_participant(self, group_id, user: User):
        group: Group = self.get_group(group_id)

        if user not in group.participants:
            group.participants.append(user)
    
