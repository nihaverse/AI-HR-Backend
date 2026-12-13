from django.urls import path
from . import views
from .views import ApplicationCreateView
from .views import ApplicationCreateView, InterviewQuestionsView, InterviewSubmissionView

urlpatterns = [
    path(
        "",
        views.JobListView.as_view(),
        name="job-list",
    ),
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
    path("applications/", ApplicationCreateView.as_view(), name="application-create"
    ),
    path("my-applications/", views.MyApplicationsView.as_view(), name="my-applications"
    ),
    path(
    "interview-questions/",
    InterviewQuestionsView.as_view(),
    name="interview-questions",
),
    path(
    "interview-submit/",
    InterviewSubmissionView.as_view(),
    name="interview-submit",
),
]