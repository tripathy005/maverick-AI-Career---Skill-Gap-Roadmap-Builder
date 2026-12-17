from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .serializers import RegistrationSerializer, ResetPasswordSerializer

VALID_PASSWORD = "Q7!kZ8m#"


class PasswordPolicyTests(SimpleTestCase):
    def test_accepts_eight_characters_and_longer_passwords(self):
        for length in (8, 9, 12, 15, 64, 128):
            with self.subTest(length=length):
                password = VALID_PASSWORD.ljust(length, "x")
                password_validation.validate_password(password)
                serializer = RegistrationSerializer(data=self.registration_data(password))
                self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_missing_requirements_and_prohibited_passwords(self):
        cases = [
            ("Q7!kZ8m", "password_too_short"),
            ("q7!kz8m#", "password_no_uppercase"),
            ("Q7!KZ8M#", "password_no_lowercase"),
            ("Qx!kZym#", "password_no_number"),
            ("Q7akZ8mB", "password_no_special_character"),
            ("Q7akZ8m ", "password_no_special_character"),
            ("Password1!", "password_too_common"),
            ("12345678", "password_entirely_numeric"),
        ]
        for password, expected in cases:
            with self.subTest(rule=expected):
                with self.assertRaises(ValidationError) as error:
                    password_validation.validate_password(password)
                self.assertIn(expected, {item.code for item in error.exception.error_list})

        user = get_user_model()(username=VALID_PASSWORD)
        with self.assertRaises(ValidationError) as error:
            password_validation.validate_password(VALID_PASSWORD, user=user)
        self.assertIn("password_too_similar", {item.code for item in error.exception.error_list})

    def test_unicode_code_points_and_character_categories(self):
        password = "\u00c9\u00f1\u0662q\U0001f9edxyz"
        password_validation.validate_password(password)
        with self.assertRaises(ValidationError) as error:
            password_validation.validate_password(password[:-1])
        self.assertEqual(error.exception.error_list[0].code, "password_too_short")

    def test_registration_and_reset_keep_the_confirmation_and_128_character_boundary(self):
        for serializer_class, fields in (
            (RegistrationSerializer, self.registration_data(VALID_PASSWORD)),
            (ResetPasswordSerializer, {"uid": "MQ", "token": "abc-" + "a" * 32}),
        ):
            with self.subTest(serializer=serializer_class.__name__):
                for length in (128, 129):
                    password = VALID_PASSWORD + "\U0001f9ed" * (length - len(VALID_PASSWORD))
                    serializer = serializer_class(data={
                        **fields, "password": password, "confirm_password": password,
                    })
                    self.assertEqual(serializer.is_valid(), length == 128)
                    if length == 129:
                        self.assertEqual(serializer.errors["password"][0].code, "max_length")
                serializer = serializer_class(data={
                    **fields, "password": VALID_PASSWORD, "confirm_password": VALID_PASSWORD + "x",
                })
                self.assertFalse(serializer.is_valid())
                self.assertIn("confirm_password", serializer.errors)

    @staticmethod
    def registration_data(password):
        return {
            "full_name": "Test Learner",
            "email": "learner@example.test",
            "password": password,
            "confirm_password": password,
        }
