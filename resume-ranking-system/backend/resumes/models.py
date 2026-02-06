# resumes/models.py

from django.db import models
from django.core.validators import FileExtensionValidator
import uuid

class Resume(models.Model):
    """Model to store resume information"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Basic Information
    full_name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True, null=True)
    
    # File Storage
    resume_file = models.FileField(
        upload_to='resumes/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx'])]
    )
    
    # Extracted Information
    raw_text = models.TextField(blank=True)
    
    # Skills - stored as JSON
    skills = models.JSONField(default=list, blank=True)
    
    # Experience
    total_experience_years = models.FloatField(default=0.0)
    experience_details = models.JSONField(default=list, blank=True)
    
    # Education
    education = models.JSONField(default=list, blank=True)
    highest_degree = models.CharField(max_length=100, blank=True)
    
    # Additional Info
    certifications = models.JSONField(default=list, blank=True)
    languages = models.JSONField(default=list, blank=True)
    
    # Metadata
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'resumes'
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.full_name} - {self.email}"


class Job(models.Model):
    """Model to store job postings and requirements"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Job Details
    title = models.CharField(max_length=200)
    description = models.TextField()
    company_name = models.CharField(max_length=200, blank=True)
    
    # Requirements
    required_skills = models.JSONField(default=list)
    preferred_skills = models.JSONField(default=list, blank=True)
    
    min_experience_years = models.FloatField(default=0.0)
    max_experience_years = models.FloatField(null=True, blank=True)
    
    required_education = models.CharField(max_length=100, blank=True)
    
    # Job Info
    location = models.CharField(max_length=200, blank=True)
    job_type = models.CharField(
        max_length=50,
        choices=[
            ('full-time', 'Full Time'),
            ('part-time', 'Part Time'),
            ('contract', 'Contract'),
            ('internship', 'Internship')
        ],
        default='full-time'
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'jobs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.company_name}"


class ResumeJobMatch(models.Model):
    """Model to store matching scores between resumes and jobs"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    resume = models.ForeignKey(Resume, on_delete=models.CASCADE, related_name='matches')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='matches')
    
    # Scoring
    overall_score = models.FloatField(default=0.0)
    skill_match_score = models.FloatField(default=0.0)
    experience_score = models.FloatField(default=0.0)
    education_score = models.FloatField(default=0.0)
    
    # Detailed Analysis
    matched_skills = models.JSONField(default=list)
    missing_skills = models.JSONField(default=list)
    
    # Ranking
    rank = models.IntegerField(null=True, blank=True)
    
    # Metadata
    calculated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'resume_job_matches'
        unique_together = ['resume', 'job']
        ordering = ['-overall_score']
    
    def __str__(self):
        return f"{self.resume.full_name} - {self.job.title} (Score: {self.overall_score})"