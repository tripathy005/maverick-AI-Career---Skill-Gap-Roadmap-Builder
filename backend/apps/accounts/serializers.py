import unicodedata

from django.contrib.auth import authenticate, get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework import serializers

User = get_user_model()


class SafeUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "full_name", "email", "is_active")

    def get_full_name(self, user):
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
        return value.strip().casefold()

    def validate(self, attrs):
        email = attrs["email"]
        if User.objects.filter(Q(username=email) | Q(email__iexact=email)).exists():
            raise serializers.ValidationError({"email": ["A user with this email already exists."]})
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": ["Passwords do not match."]})
        candidate = User(username=email, email=email, first_name=attrs["full_name"])
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from None
        return attrs

    def create(self, validated_data):
        email = validated_data["email"]
        try:
            with transaction.atomic():
                return User.objects.create_user(
                    username=email,
                    email=email,
                    first_name=validated_data["full_name"],
                    password=validated_data["password"],
                )
        except IntegrityError:
            raise serializers.ValidationError(
                {"email": ["A user with this email already exists."]}
            ) from None


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, trim_whitespace=True)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().casefold()

    def validate(self, attrs):
        request = self.context.get("request")
        existing_user = User.objects.filter(email__iexact=attrs["email"]).order_by("pk").first()
        user = authenticate(
            request=request,
            username=existing_user.username if existing_user else attrs["email"],
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError("Invalid email or password.")
        attrs["user"] = user
        return attrs
