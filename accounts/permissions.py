
from rest_framework.permissions import BasePermission


class IsJobSeeker(BasePermission):
    message = "Only Job Seekers can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "role", None) == "JOB_SEEKER"
        )
