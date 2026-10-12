from rest_framework import serializers
from .models import TargetSkill


class TargetSkillSerializer(serializers.ModelSerializer):
    matched_skill_name = serializers.CharField(
        source="matched_skill.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = TargetSkill
        fields = ["id", "name", "matched_skill_name", "created_at"]
        read_only_fields = ["id", "matched_skill_name", "created_at"]