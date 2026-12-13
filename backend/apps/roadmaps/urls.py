from django.urls import path

from .views import CheckpointDetailView, CreateRoadmapView, CurrentRoadmapView, SkillGapView

urlpatterns = [
    path("", CreateRoadmapView.as_view(), name="roadmap-create"),
    path("current/", CurrentRoadmapView.as_view(), name="roadmap-current"),
    path("current/skill-gap/", SkillGapView.as_view(), name="roadmap-skill-gap"),
    path("current/checkpoints/<int:checkpoint_id>/", CheckpointDetailView.as_view(), name="roadmap-checkpoint"),
]
