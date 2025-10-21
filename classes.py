class CloudMineUser:
    def __init__(self, username, email, hashed_password):
        self.username = username
        self.email = email
        self.hashed_password = hashed_password

    @property
    def payload(self):
        return dict(
            email=self.email,
            password=self.hashed_password
        )


class InviteStatus:
    USED = 'used'
    UNUSED = 'unused'
