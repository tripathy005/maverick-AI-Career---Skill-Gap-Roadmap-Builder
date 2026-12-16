import unicodedata

from django.contrib.auth import authenticate, get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings

User = get_user_model()


class SafeUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "full_name", "email", "is_active")

    def get_full_name(self, user) -> str:
        return user.first_name or user.get_full_name()


class RegistrationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, trim_whitespace=True)
    email = serializers.EmailField(max_length=254, trim_whitespace=True)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unknown = set(data.keys()) - {"full_name", "email", "password", "confirm_password"}
            if unknown:
                raise serializers.ValidationError(
                    {field: ["Unexpected field."] for field in sorted(unknown)}
                )
        return super().to_internal_value(data)

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        if any(unicodedata.category(char) in {"Cc", "Cs"} for char in value):
            raise serializers.ValidationError("Enter a name without control characters.")
        return value

    def validate_email(self, value):
        email = value.strip().casefold()
        if len(email) > 254:
            raise serializers.ValidationError("Enter a valid email address.")
        return email

    def validate(self, attrs):
        email = attrs["email"]
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": ["Passwords do not match."]})
        candidate = User(username=email, email=email, first_name=attrs["full_name"])
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from None
        return attrs


class RegistrationChallengeSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()


class RegistrationVerifySerializer(RegistrationChallengeSerializer):
    code = serializers.RegexField(r"\A[0-9]{6}\Z", min_length=6, max_length=6, trim_whitespace=False, write_only=True)


class RegistrationPendingSerializer(RegistrationChallengeSerializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    resend_after = serializers.IntegerField()


class RegistrationVerifiedSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    access = serializers.CharField()
    user = SafeUserSerializer()


class RegistrationErrorSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    error_code = serializers.CharField(required=False)
    errors = serializers.DictField(required=False)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, trim_whitespace=True)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().casefold()

    def validate(self, attrs):
        request = self.context.get("request")
        users = User.objects.select_for_update(no_key=True)
        existing_user = users.filter(email__iexact=attrs["email"]).order_by("pk").first()
        if existing_user is None:
            existing_user = users.filter(username=attrs["email"]).first()
        user = authenticate(
            request=request,
            username=existing_user.username if existing_user else attrs["email"],
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError("Invalid email or password.")
        attrs["user"] = user
        return attrs


class AccountTokenRefreshSerializer(TokenRefreshSerializer):
    @transaction.atomic
    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        User.objects.select_for_update(no_key=True).get(pk=refresh[jwt_settings.USER_ID_CLAIM])
        # Recheck the blacklist under the same account lock that recovery uses.
        return super().validate(attrs)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, trim_whitespace=True)

    def validate_email(self, value):
        return value.strip().casefold()


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.RegexField(r"\A[A-Za-z0-9_-]+\Z", max_length=32, trim_whitespace=False)
    token = serializers.RegexField(r"\A[0-9a-z]+-[0-9a-f]{32}\Z", max_length=64, trim_whitespace=False)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": ["Passwords do not match."]})
        return attrs
