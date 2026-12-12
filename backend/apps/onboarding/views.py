from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from .models import OnboardingProfile
from .options import form_options
from .serializers import ProfileSerializer


@extend_schema(tags=["Student Onboarding"])
class OptionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"success": True, "options": form_options()})


def profile_response(profile, response_status=status.HTTP_200_OK):
    return Response(
        {
            "success": True,
            "completed": profile.completed if profile else False,
            "profile": ProfileSerializer(profile).data if profile else None,
        },
        status=response_status,
    )


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Student Onboarding"])
class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def get(self, request):
        profile = OnboardingProfile.objects.select_for_update(no_key=True).filter(user=request.user).first()
        return profile_response(profile)

    @transaction.atomic
    def post(self, request):
        serializer = ProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = serializer.save(user=request.user)
        return profile_response(profile, status.HTTP_201_CREATED)

    @transaction.atomic
    def patch(self, request):
        profile = OnboardingProfile.objects.select_for_update(no_key=True).filter(user=request.user).first()
        if profile is None:
            return Response(
                {"success": False, "message": "Onboarding profile does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return profile_response(serializer.save())
