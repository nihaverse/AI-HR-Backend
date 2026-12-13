from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils.text import slugify


class Skill(models.Model):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    is_target_option = models.BooleanField(
        default=False,
        help_text="Show as a selectable chip in the dashboard's Target Skills.",
    )

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class JobSeekerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_seeker_profile",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Job seeker profile of {self.user}"


class TargetSkill(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="target_skills",
    )
    name = models.CharField(max_length=100)
    normalized_name = models.CharField(max_length=100, editable=False)
    matched_skill = models.ForeignKey(
        Skill,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="user_target_skills",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "normalized_name"],
                name="unique_target_skill_per_user",
            )
        ]

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.split())
        self.normalized_name = self.name.casefold()

        if self.name:
            self.matched_skill = Skill.objects.filter(
                name__iexact=self.name
            ).first()
        else:
            self.matched_skill = None

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.user})"


class Job(models.Model):
    class EmploymentType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full-time"
        PART_TIME = "PART_TIME", "Part-time"
        CONTRACT = "CONTRACT", "Contract"
        INTERNSHIP = "INTERNSHIP", "Internship"

    title = models.CharField(max_length=150)
    company_name = models.CharField(max_length=150)
    description = models.TextField()
    skills = models.ManyToManyField(Skill, related_name="jobs", blank=True)

    location = models.CharField(max_length=120, blank=True)
    is_remote = models.BooleanField(default=False)
    employment_type = models.CharField(
        max_length=20,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )

    experience_min_years = models.PositiveSmallIntegerField(default=0)
    experience_max_years = models.PositiveSmallIntegerField(null=True, blank=True)

    # Annual salary in INR; both optional.
    salary_min = models.PositiveIntegerField(null=True, blank=True)
    salary_max = models.PositiveIntegerField(null=True, blank=True)

    posted_at = models.DateTimeField(auto_now_add=True)
    application_deadline = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)

    class Meta:
        ordering = ["-posted_at"]
        indexes = [models.Index(fields=["is_active", "-posted_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["title", "company_name", "location"],
                name="unique_job_title_company_location",
            ),
            models.CheckConstraint(
                condition=Q(salary_min__isnull=True)
                | Q(salary_max__isnull=True)
                | Q(salary_max__gte=F("salary_min")),
                name="job_salary_range_valid",
            ),
            models.CheckConstraint(
                condition=Q(experience_max_years__isnull=True)
                | Q(experience_max_years__gte=F("experience_min_years")),
                name="job_experience_range_valid",
            ),
        ]

    def __str__(self):
        return f"{self.title} at {self.company_name}"


class SavedJob(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_jobs",
    )
    job = models.ForeignKey(
        Job, on_delete=models.CASCADE, related_name="saved_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "job"], name="unique_saved_job_per_user"
            )
        ]

    def __str__(self):
        return f"{self.user} saved {self.job}"


class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Applied"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        INTERVIEW = "INTERVIEW", "Interview"
        OFFERED = "OFFERED", "Offered"
        REJECTED = "REJECTED", "Rejected"
        COMPLETED_INTERVIEW = "COMPLETED_INTERVIEW", "Completed Interview"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="applications",
    )
    job = models.ForeignKey(
        Job, on_delete=models.CASCADE, related_name="applications"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.APPLIED
    )
    cover_note = models.TextField(blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    
    full_name = models.CharField(max_length=150, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    location = models.CharField(max_length=150, blank=True)
    github = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    experience = models.CharField(max_length=100, blank=True)
    company = models.CharField(max_length=150, blank=True)
    notice = models.CharField(max_length=100, blank=True)
    current_ctc = models.CharField(max_length=50, blank=True)
    expected_ctc = models.CharField(max_length=50, blank=True)
    work_preference = models.CharField(max_length=50, blank=True)
    resume = models.FileField(
    upload_to="resumes/",
    blank=True,
    null=True,
    )
    


    class Meta:
        ordering = ["-applied_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "job"], name="unique_application_per_user_job"
            )
        ]

    def __str__(self):
        return f"{self.user} -> {self.job} ({self.status})"



class InterviewSubmission(models.Model):
    application = models.OneToOneField(
        Application,
        on_delete=models.CASCADE,
        related_name="interview_submission",
    )
    answers = models.JSONField(default=list)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Interview submission: {self.application}"    