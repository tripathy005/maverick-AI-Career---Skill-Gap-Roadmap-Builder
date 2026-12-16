from uuid import uuid4

from django.db import models


class RegistrationChallenge(models.Model):
    email = models.EmailField(primary_key=True)
    challenge_id = models.UUIDField(default=uuid4, unique=True)
    full_name = models.CharField(max_length=150)
    password_hash = models.CharField(max_length=128)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    delivered = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    resend_at = models.DateTimeField()
    retain_until = models.DateTimeField(db_index=True)


class RegistrationRateBucket(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    timestamps = models.JSONField(default=list)
    expires_at = models.DateTimeField(db_index=True)
