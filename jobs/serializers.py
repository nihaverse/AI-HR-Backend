from .models import Job, TargetSkill, Application
from rest_framework import serializers
from .models import Job, TargetSkill, InterviewSubmission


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


class JobSerializer(serializers.ModelSerializer):
    skills = serializers.StringRelatedField(many=True, read_only=True)
    employment_type_display = serializers.CharField(
        source="get_employment_type_display",
        read_only=True,
    )

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "company_name",
            "description",
            "skills",
            "location",
            "is_remote",
            "employment_type",
            "employment_type_display",
            "experience_min_years",
            "experience_max_years",
            "salary_min",
            "salary_max",
            "posted_at",
            "application_deadline",
            "is_featured",
        ]


class ApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = [
            "id",
            "job",
            "status",
            "cover_note",
            "full_name",
            "email",
            "phone",
            "location",
            "github",
            "linkedin",
            "experience",
            "company",
            "notice",
            "current_ctc",
            "expected_ctc",
            "work_preference",
            "resume",
            "applied_at",
        ]
        read_only_fields = ["id", "status", "applied_at"]



class InterviewSubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewSubmission
        fields = ["id", "answers", "submitted_at"]
        read_only_fields = ["id", "submitted_at"]
