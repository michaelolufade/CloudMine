import secrets
import string
from datetime import datetime, timedelta, timezone

import click

from classes import InviteStatus
from db import Database


class Tokenator:
    def __init__(self):
        # setup email client
        pass

    def generate_invite_code(self, length=8):
        alphabet = string.ascii_uppercase + string.digits
        return ''.join(secrets.choice(alphabet) for _ in range(length))

    def create_invite(self, email):
        db = Database()
        code = InviteCode(email,
                          self.generate_invite_code())
        db.add_invite(code)
        return code


class InviteCode:
    def __init__(self, email, code):
        self.email = email
        self.code = code
        self.expiration = datetime.now(tz=timezone.utc) + timedelta(hours=48)

        self.expiration = datetime.strftime(self.expiration, "%D %r %Z")

    def __repr__(self):
        return (f"InviteCode(Email={self.email}, Code={self.code}, "
                f"Expiration={self.expiration})")

    @property
    def payload(self):
        return dict(
            code=self.code,
            expiration=self.expiration,
            status=InviteStatus.UNUSED,
        )


@click.command
@click.option("-e", "--email", required=True,
              help="Email address of the invite recipient.")
def cli(email):
    tokenator = Tokenator()
    invite = tokenator.create_invite(email)
    print(f"Created invite token for {email}: {invite.code}")


if __name__ == "__main__":
    cli()
