import re

from django.core.exceptions import ValidationError


class StrongPasswordValidator:
    """Require uppercase, lowercase, digit, and an allowed special character."""

    special_characters = "!@#$%^&*"

    def validate(self, password, user=None):
        if len(password) < 8:
            raise ValidationError(
                "Password must contain at least 8 characters."
            )

        if any(char.isspace() for char in password):
            raise ValidationError(
                "Password must not contain spaces."
            )

        if not re.search(r"[a-z]", password):
            raise ValidationError(
                "Password must contain at least one lowercase letter."
            )

        if not re.search(r"[A-Z]", password):
            raise ValidationError(
                "Password must contain at least one uppercase letter."
            )

        if not re.search(r"[0-9]", password):
            raise ValidationError(
                "Password must contain at least one number."
            )

        if not any(char in self.special_characters for char in password):
            raise ValidationError(
                "Password must contain at least one allowed special character."
            )

    def get_help_text(self):
        return (
            "Password must have at least 8 characters, one uppercase letter, "
            "one lowercase letter, one number, and one allowed special character. "
            "Spaces are not allowed."
        )
