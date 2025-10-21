import json
import os

PROJECT_DIR = os.path.dirname(__file__)


class Database:
    def __init__(self):
        self.users_db_path = os.path.join(
            PROJECT_DIR, 'db', 'users.json')
        self.invite_db_path = os.path.join(
            PROJECT_DIR, 'db', 'invite.json')
        self.load_db()

    def load_db(self):
        if not os.path.isfile(self.users_db_path):
            users_db = dict(
                users=dict(),
                emails=list()
            )

            with open(self.users_db_path, "w") as users_file:
                json.dump(users_db, users_file)
        with open(self.users_db_path, 'r') as users_file:
            users_db = json.load(users_file)
            self.users = users_db.get("users")
            self.emails = users_db.get("emails")

        if not os.path.isfile(self.invite_db_path):
            with open(self.invite_db_path, "w") as invite_file:
                json.dump(dict(), invite_file)
        with open(self.invite_db_path, 'r') as invite_file:
            self.invites = json.load(invite_file)

    def save(self):
        with open(self.users_db_path, 'w') as users_file:
            json.dump(dict(
                users=self.users,
                emails=self.emails), users_file, indent=4)

        with open(self.invite_db_path, 'w') as invite_file:
            json.dump(self.invites, invite_file, indent=4)

    def add_invite(self, code):
        self.invites.update({
            code.email: code.payload
        })
        self.save()

    def add_user(self, user):
        self.users.update({
            user.username: user.payload
        })
        self.emails.append(user.email)
        self.save()

    def verify_new_user(self, username, email):
        if username in self.users:
            return "Username is already taken"
        if email in self.emails:
            return "Email exists in our record. Try another."
        else:
            return None
