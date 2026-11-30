from flask_login import UserMixin

class User(UserMixin):

    def __init__(self, row):
        self.id = row["id"]
        self.username = row["username"]
        self.full_name = row["full_name"]
        self.role = row["role"]
        self.active = row["is_active"]

    @property
    def is_active(self):
        return self.active