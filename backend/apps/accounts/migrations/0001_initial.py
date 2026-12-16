import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="RegistrationChallenge",
            fields=[
                ("email", models.EmailField(max_length=254, primary_key=True, serialize=False)),
                ("challenge_id", models.UUIDField(default=uuid.uuid4, unique=True)),
                ("full_name", models.CharField(max_length=150)),
                ("password_hash", models.CharField(max_length=128)),
                ("code_hash", models.CharField(max_length=64)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("delivered", models.BooleanField(default=False)),
                ("expires_at", models.DateTimeField()),
                ("resend_at", models.DateTimeField()),
                ("retain_until", models.DateTimeField(db_index=True)),
            ],
        ),
        migrations.CreateModel(
            name="RegistrationRateBucket",
            fields=[
                ("key", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("timestamps", models.JSONField(default=list)),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
        ),
    ]
