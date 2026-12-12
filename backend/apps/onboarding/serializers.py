from collections.abc import Mapping
from unicodedata import category

from rest_framework import serializers

from .models import Certificate, Knowledge, OnboardingProfile, PreviousProject, Resume
from .options import DOMAIN_ROLES, PROFICIENCIES


class StrictObjectSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            errors = {
                field: ["Unexpected or read-only field."]
                for field in sorted(set(data) - {name for name, field in self.fields.items() if not field.read_only})
            }
            # A submitted nested object replaces the whole item, even on PATCH.
            if self.parent is not None:
                errors.update({
                    name: ["This field is required."]
                    for name, field in self.fields.items() if field.required and name not in data
                })
            if errors:
                raise serializers.ValidationError(errors)
        return super().to_internal_value(data)


class PlainTextField(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        if any(category(char) in {"Cc", "Cs"} and char not in "\r\n\t" for char in data):
            raise serializers.ValidationError("Control characters are not permitted.")
        return super().to_internal_value(data)


class EntryNameField(PlainTextField):
    def to_internal_value(self, data):
        return " ".join(super().to_internal_value(data).split())


class UniqueNamesField(serializers.ListField):
    def to_internal_value(self, data):
        names = super().to_internal_value(data)
        if len({name.casefold() for name in names}) != len(names):
            raise serializers.ValidationError("Duplicate names are not allowed.")
        return names


class StrictBooleanField(serializers.BooleanField):
    def to_internal_value(self, data):
        if not isinstance(data, bool):
            self.fail("invalid", input=data)
        return data


class KnowledgeSerializer(StrictObjectSerializer):
    name = EntryNameField(max_length=80)
    proficiency = serializers.ChoiceField(choices=PROFICIENCIES)


class ProjectSerializer(StrictObjectSerializer):
    title = EntryNameField(max_length=150)
    description = PlainTextField(max_length=2000)
    technologies_used = UniqueNamesField(child=EntryNameField(max_length=80), max_length=30, required=False)


class ProfileSerializer(StrictObjectSerializer, serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    has_resume = serializers.SerializerMethodField()
    certificate_files_count = serializers.SerializerMethodField()
    email = serializers.EmailField(source="user.email", read_only=True)
    specialization = PlainTextField(max_length=150)
    college = PlainTextField(max_length=200, required=False, allow_blank=True)
    programming_languages = KnowledgeSerializer(many=True, max_length=50, write_only=True)
    technical_skills = KnowledgeSerializer(many=True, max_length=50, write_only=True)
    tools_and_technologies = UniqueNamesField(child=EntryNameField(max_length=80), max_length=50)
    has_previous_projects = StrictBooleanField()
    projects = ProjectSerializer(many=True, max_length=20, required=False)
    certifications = UniqueNamesField(child=EntryNameField(max_length=200), max_length=50, required=False)

    class Meta:
        model = OnboardingProfile
        fields = (
            "full_name", "email", "current_status", "qualification", "specialization", "college", "work_experience",
            "career_domain", "target_job_role", "career_objective", "preparation_duration", "programming_languages",
            "technical_skills", "tools_and_technologies", "has_previous_projects", "projects", "certifications",
            "has_resume", "certificate_files_count", "completed", "created_at", "updated_at",
        )
        read_only_fields = ("completed", "created_at", "updated_at")

    def get_has_resume(self, profile):
        return Resume.objects.filter(user_id=profile.user_id).exists()

    def get_certificate_files_count(self, profile):
        return Certificate.objects.filter(user_id=profile.user_id).count()

    def get_full_name(self, profile):
        return profile.user.first_name or profile.user.get_full_name()

    def to_representation(self, instance):
        result = super().to_representation(instance)
        for category in Knowledge.Category.values:
            result[category] = []
        for entry in instance.knowledge.all():
            result[entry.category].append(KnowledgeSerializer(entry).data)
        return result

    def validate(self, attrs):
        profile = self.instance
        domain = attrs.get("career_domain", getattr(profile, "career_domain", None))
        role = attrs.get("target_job_role", getattr(profile, "target_job_role", None))
        errors = {}
        if role not in dict(DOMAIN_ROLES[domain]):
            errors["target_job_role"] = ["Choose a role that belongs to the career domain."]

        for category in Knowledge.Category.values:
            entries = attrs.get(category, [])
            names = [entry["name"].casefold() for entry in entries]
            if len(set(names)) != len(names):
                errors[category] = ["Duplicate names are not allowed."]
            elif set(names) & {"none", "no experience"}:
                errors[category] = ["Submit an empty list when you have no entries."]

        if set(name.casefold() for name in attrs.get("tools_and_technologies", [])) & {"none", "no experience"}:
            errors["tools_and_technologies"] = ["Submit an empty list when you have no entries."]

        has_projects = attrs.get("has_previous_projects", getattr(profile, "has_previous_projects", False))
        has_details = (
            bool(attrs["projects"]) if "projects" in attrs else profile is not None and profile.projects.exists()
        )
        if has_projects != has_details:
            errors["projects"] = [
                "Provide at least one project." if has_projects else "The project list must be empty."
            ]
        elif "projects" in attrs:
            projects = attrs["projects"]
            identities = {
                (
                    project["title"].casefold(),
                    " ".join(project["description"].split()).casefold(),
                    frozenset(name.casefold() for name in project.get("technologies_used", [])),
                )
                for project in projects
            }
            if len(identities) != len(projects):
                errors["projects"] = ["Duplicate projects are not allowed."]
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def create(self, validated_data):
        collections = self.take_related_collections(validated_data)
        user = validated_data.pop("user")
        profile, created = OnboardingProfile.objects.get_or_create(user=user, defaults=validated_data)
        if not created:
            raise serializers.ValidationError({"profile": ["An onboarding profile already exists. Use PATCH."]})
        return self.save_profile(profile, collections)

    def update(self, instance, validated_data):
        collections = self.take_related_collections(validated_data)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        return self.save_profile(instance, collections)

    def take_related_collections(self, data):
        return {
            field: data.pop(field)
            for field in (*Knowledge.Category.values, "projects") if field in data
        }

    def save_profile(self, profile, collections):
        for category in Knowledge.Category.values:
            if category in collections:
                profile.knowledge.filter(category=category).delete()
                Knowledge.objects.bulk_create([
                    Knowledge(profile=profile, category=category, normalized_name=entry["name"].casefold(), **entry)
                    for entry in collections[category]
                ])
        if "projects" in collections:
            profile.projects.all().delete()
            PreviousProject.objects.bulk_create([
                PreviousProject(profile=profile, **project) for project in collections["projects"]
            ])
        profile.completed = True
        profile.save()
        return profile
