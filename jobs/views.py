
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError

from .models import TargetSkill
from .serializers import TargetSkillSerializer


class TargetSkillListCreateView(generics.ListCreateAPIView):
    serializer_class = TargetSkillSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TargetSkill.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        name = serializer.validated_data.get("name", "")
        if not name.strip():
            raise ValidationError({"name": "Skill name cannot be empty."})

        serializer.save(user=self.request.user)


class TargetSkillDeleteView(generics.DestroyAPIView):
    serializer_class = TargetSkillSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return TargetSkill.objects.filter(user=self.request.user)