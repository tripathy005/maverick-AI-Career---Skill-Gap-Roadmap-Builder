from unicodedata import category

from django.core.exceptions import ValidationError


class PasswordCompositionValidator:
    def validate(self, password, user=None):
        categories = {category(character) for character in password}
        requirements = (
            ("Lu" in categories, "uppercase", "Your password must contain an uppercase letter."),
            ("Ll" in categories, "lowercase", "Your password must contain a lowercase letter."),
            ("Nd" in categories, "number", "Your password must contain a number."),
            (
                any(group.startswith(("P", "S")) for group in categories),
                "special_character",
                "Your password must contain a special character.",
            ),
        )
        errors = [
            ValidationError(message, code=f"password_no_{name}")
            for satisfied, name, message in requirements if not satisfied
        ]
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return "Your password must contain an uppercase letter, a lowercase letter, a number, and a special character."
