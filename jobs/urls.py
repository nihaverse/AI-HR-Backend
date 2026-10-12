from django.urls import path
from . import views

urlpatterns = [
    path(
        "target-skills/",
        views.TargetSkillListCreateView.as_view(),
        name="target-skill-list-create",
    ),
    path(
        "target-skills/<int:pk>/",
        views.TargetSkillDeleteView.as_view(),
        name="target-skill-delete",
    ),
]