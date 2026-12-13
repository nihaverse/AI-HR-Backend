import os
import tempfile
from pathlib import Path

from ai.resume_parser import parse_resume
from ai.models import ResumeProfile
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from rest_framework.views import APIView
from ai.interview_generator import generate_interview_questions

from django.db import models, transaction

from .models import Job, TargetSkill, Application, InterviewSubmission
from .serializers import JobSerializer, TargetSkillSerializer, ApplicationSerializer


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


class JobListView(generics.ListAPIView):
    serializer_class = JobSerializer
    permission_classes = [permissions.AllowAny]

    
    def get_queryset(self):
        queryset = Job.objects.filter(is_active=True).prefetch_related("skills")

        if not self.request.user.is_authenticated:
            return queryset.order_by("-posted_at")

        target_skills = TargetSkill.objects.filter(
            user=self.request.user
        ).values_list("matched_skill_id", flat=True)

        target_skill_ids = [
            skill_id for skill_id in target_skills if skill_id
        ]

        if target_skill_ids:
            queryset = queryset.annotate(
                matching_skills=models.Count(
                    "skills",
                    filter=models.Q(skills__id__in=target_skill_ids),
                    distinct=True,
                )
            ).order_by("-matching_skills", "-posted_at")

        return queryset


class ApplicationCreateView(generics.CreateAPIView):
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request, *args, **kwargs):
        job_id = request.data.get("job")

        if Application.objects.filter(
            user=request.user,
            job_id=job_id
        ).exists():
            return Response(
                {"detail": "You have already applied for this job."},
                status=status.HTTP_400_BAD_REQUEST
            )

        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        application = serializer.save(user=self.request.user)

        resume = application.resume
        if not resume:
            return

        suffix = Path(resume.name).suffix.lower()

        if suffix not in {".pdf", ".docx"}:
            return

        tmp_path = None

        try:
            with tempfile.NamedTemporaryFile(
                delete=False, suffix=suffix
            ) as tmp:
                for chunk in resume.chunks():
                    tmp.write(chunk)
                tmp_path = tmp.name

            parsed_data = parse_resume(tmp_path)

            print("PARSED SKILLS:", parsed_data.get("skills"))
            print("JOB SKILLS:", list(application.job.skills.values_list("name", flat=True)))

            ResumeProfile.objects.update_or_create(
                user=self.request.user,
                defaults={
                    "original_filename": Path(resume.name).name[:255],
                    "parsed_data": parsed_data,
                },
            )

            resume_skills = {
                skill.strip().lower()
                for skill in parsed_data.get("skills", [])
                if isinstance(skill, str) and skill.strip()
            }

            required_skills = list(application.job.skills.all()[:4])

            matched_skills = [
                skill.name
                for skill in required_skills
                if skill.name.strip().lower() in resume_skills
            ]
            print("MATCHED SKILLS:", matched_skills)
            print("MATCH COUNT:", len(matched_skills))

            if len(matched_skills) >= 2:
                application.status = Application.Status.SHORTLISTED
                print("SHORTLISTING APPLICATION:", application.id)
                application.save(update_fields=["status", "updated_at"])

        except Exception:
            # Keep the application even if AI parsing fails.
            pass

        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

class MyApplicationsView(generics.ListAPIView):
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Application.objects.filter(
            user=self.request.user
        ).select_related("job")



class InterviewQuestionsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        job_id = request.query_params.get("jobId")

        if not job_id:
            return Response(
                {"detail": "jobId is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            job = Job.objects.prefetch_related("skills").get(
                id=job_id,
                is_active=True,
            )
        except Job.DoesNotExist:
            return Response(
                {"detail": "Job not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        skills = list(job.skills.values_list("name", flat=True))

        try:
            questions = generate_interview_questions(job.title, skills)
            return Response({
                "jobId": job.id,
                "jobTitle": job.title,
                "questions": questions,
            })
        except Exception:
            return Response(
                {"detail": "Could not generate interview questions."},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class InterviewSubmissionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        job_id = request.data.get("jobId")
        answers = request.data.get("answers")

        if not job_id or not isinstance(answers, list) or not answers:
            return Response(
                {"detail": "jobId and answers are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        for item in answers:
            if (
                not isinstance(item, dict)
                or not str(item.get("question", "")).strip()
                or not str(item.get("answer", "")).strip()
            ):
                return Response(
                    {"detail": "Every question must have an answer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            with transaction.atomic():
                application = Application.objects.select_for_update().get(
                    user=request.user,
                    job_id=job_id,
                )

                if application.status not in [
                    Application.Status.SHORTLISTED,
                    Application.Status.INTERVIEW,
                    Application.Status.COMPLETED_INTERVIEW,
                ]:
                    return Response(
                        {"detail": "You are not eligible to submit this interview."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                submission, _ = InterviewSubmission.objects.update_or_create(
                    application=application,
                    defaults={"answers": answers},
                )

                application.status = Application.Status.COMPLETED_INTERVIEW
                application.save(update_fields=["status", "updated_at"])

            return Response(
                {
                    "detail": "Interview submitted successfully.",
                    "status": application.status,
                    "submissionId": submission.id,
                },
                status=status.HTTP_200_OK,
            )

        except Application.DoesNotExist:
            return Response(
                {"detail": "Application not found."},
                status=status.HTTP_404_NOT_FOUND,
            )  