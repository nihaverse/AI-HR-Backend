from django.core.management.base import BaseCommand
from django.db import transaction

from jobs.models import Job, Skill

# Skills shown as chips in the dashboard's Target Skills section.
TARGET_OPTIONS = ["Django", "React", "DevOps", "Python", "Data Science", "UI/UX"]

JOBS = [
    {
        "title": "Backend Engineer (Django)",
        "company_name": "AlphaTech",
        "location": "Remote",
        "is_remote": True,
        "employment_type": "FULL_TIME",
        "experience_min_years": 2,
        "experience_max_years": 4,
        "salary_min": 800000,
        "salary_max": 1400000,
        "is_featured": True,
        "skills": ["Django", "Python", "PostgreSQL", "REST APIs"],
        "description": "We are looking for a Backend Engineer with 2+ years of experience in Django to join our growing team and build scalable web applications.",
    },
    {
        "title": "Python Backend Developer",
        "company_name": "Horizon Labs",
        "location": "Bengaluru, KA",
        "is_remote": False,
        "employment_type": "FULL_TIME",
        "experience_min_years": 1,
        "experience_max_years": 3,
        "salary_min": 600000,
        "salary_max": 1000000,
        "skills": ["Python", "Django", "FastAPI", "Docker"],
        "description": "Join our backend team to develop high-performance APIs and work on next-gen web applications using Django and FastAPI.",
    },
    {
        "title": "Software Engineer (Backend)",
        "company_name": "NextGen Solutions",
        "location": "Hyderabad, TG",
        "is_remote": False,
        "employment_type": "FULL_TIME",
        "experience_min_years": 2,
        "experience_max_years": 5,
        "salary_min": 1000000,
        "salary_max": 1600000,
        "skills": ["Django", "Python", "AWS", "Linux"],
        "description": "We are hiring a Backend Engineer to design and develop scalable services using Django and cloud technologies.",
    },
    {
        "title": "Full Stack Developer",
        "company_name": "PixelForge",
        "location": "Bengaluru, KA",
        "is_remote": False,
        "employment_type": "FULL_TIME",
        "experience_min_years": 1,
        "experience_max_years": 3,
        "salary_min": 700000,
        "salary_max": 1200000,
        "skills": ["React", "Python", "Django", "PostgreSQL"],
        "description": "Build end-to-end features across a React frontend and a Django backend for our product suite.",
    },
    {
        "title": "Python Developer",
        "company_name": "CloudWorks",
        "location": "Noida, UP",
        "is_remote": False,
        "employment_type": "FULL_TIME",
        "experience_min_years": 0,
        "experience_max_years": 2,
        "salary_min": 400000,
        "salary_max": 800000,
        "skills": ["Python", "REST APIs", "Linux", "Docker"],
        "description": "Work on Python services and automation for our cloud platform. Freshers with strong fundamentals are welcome.",
    },
    {
        "title": "Frontend Developer (React)",
        "company_name": "BrightUI",
        "location": "Pune, MH",
        "is_remote": False,
        "employment_type": "FULL_TIME",
        "experience_min_years": 1,
        "experience_max_years": 3,
        "salary_min": 600000,
        "salary_max": 1100000,
        "skills": ["React", "JavaScript", "UI/UX"],
        "description": "Create responsive, accessible interfaces in React and collaborate closely with designers.",
    },
    {
        "title": "DevOps Engineer",
        "company_name": "InfraNest",
        "location": "Remote",
        "is_remote": True,
        "employment_type": "FULL_TIME",
        "experience_min_years": 2,
        "experience_max_years": 5,
        "salary_min": 1000000,
        "salary_max": 1800000,
        "skills": ["DevOps", "Docker", "AWS", "Linux"],
        "description": "Own CI/CD pipelines, containerisation and cloud infrastructure for a fast-moving product team.",
    },
    {
        "title": "Data Science Intern",
        "company_name": "InsightIQ",
        "location": "Remote",
        "is_remote": True,
        "employment_type": "INTERNSHIP",
        "experience_min_years": 0,
        "experience_max_years": 1,
        "salary_min": None,
        "salary_max": None,
        "skills": ["Data Science", "Python", "SQL"],
        "description": "Assist the analytics team with data cleaning, exploratory analysis and simple predictive models.",
    },
]


class Command(BaseCommand):
    help = "Seed skills and demo jobs. Safe to run more than once."

    @transaction.atomic
    def handle(self, *args, **options):
        skills = {}
        all_names = set(TARGET_OPTIONS)
        for job in JOBS:
            all_names.update(job["skills"])

        for name in sorted(all_names):
            skill, _ = Skill.objects.get_or_create(name=name)
            if name in TARGET_OPTIONS and not skill.is_target_option:
                skill.is_target_option = True
                skill.save(update_fields=["is_target_option"])
            skills[name] = skill

        created = 0
        for data in JOBS:
            data = dict(data)
            skill_names = data.pop("skills")
            job, was_created = Job.objects.update_or_create(
                title=data.pop("title"),
                company_name=data.pop("company_name"),
                location=data["location"],
                defaults=data,
            )
            job.skills.set([skills[n] for n in skill_names])
            created += was_created

        self.stdout.write(self.style.SUCCESS(
            f"Skills: {Skill.objects.count()}, Jobs: {Job.objects.count()} "
            f"({created} newly created)."
        ))