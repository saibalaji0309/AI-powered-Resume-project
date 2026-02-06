from rest_framework import serializers
from django.core.validators import FileExtensionValidator
from .models import Resume, Job, ResumeJobMatch
import uuid

class ResumeUploadSerializer(serializers.Serializer):
    """Serializer for resume file upload"""
    
    resume_file = serializers.FileField(
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx'])],
        help_text="Upload resume file (PDF or DOCX format)"
    )
    full_name = serializers.CharField(
        max_length=200, 
        required=False, 
        help_text="Candidate full name"
    )
    email = serializers.EmailField(required=False, help_text="Candidate email")
    phone = serializers.CharField(
        max_length=20, 
        required=False, 
        allow_blank=True,
        help_text="Candidate phone number"
    )
    
    def validate_resume_file(self, value):
        # Validate file size (max 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        if value.size > max_size:
            raise serializers.ValidationError("File size must be under 10MB")
        
        # Validate file name
        if not value.name.lower().endswith(('.pdf', '.docx')):
            raise serializers.ValidationError("Only PDF and DOCX files are allowed")
        
        return value


class ResumeListSerializer(serializers.ModelSerializer):
    """Serializer for listing resumes (lightweight version)"""
    
    match_count = serializers.SerializerMethodField()
    last_analyzed = serializers.SerializerMethodField()
    
    class Meta:
        model = Resume
        fields = [
            'id', 'full_name', 'email', 'phone',
            'total_experience_years', 'highest_degree',
            'uploaded_at', 'match_count', 'last_analyzed'
        ]
    
    def get_match_count(self, obj):
        return obj.matches.count()
    
    def get_last_analyzed(self, obj):
        last_match = obj.matches.order_by('-calculated_at').first()
        return last_match.calculated_at if last_match else None


class ResumeDetailSerializer(serializers.ModelSerializer):
    """Serializer for detailed resume view"""
    
    skills = serializers.JSONField()
    experience_details = serializers.JSONField()
    education = serializers.JSONField()
    certifications = serializers.JSONField()
    languages = serializers.JSONField()
    
    class Meta:
        model = Resume
        fields = [
            'id', 'full_name', 'email', 'phone',
            'total_experience_years', 'experience_details',
            'highest_degree', 'education',
            'skills', 'certifications', 'languages',
            'uploaded_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'uploaded_at', 'updated_at',
            'total_experience_years', 'experience_details',
            'highest_degree', 'education', 'skills',
            'certifications', 'languages'
        ]


class ResumeSerializer(serializers.ModelSerializer):
    """Main serializer for Resume model (combines list and detail)"""
    
    match_count = serializers.SerializerMethodField()
    skills = serializers.JSONField()
    experience_details = serializers.JSONField()
    
    class Meta:
        model = Resume
        fields = [
            'id', 'full_name', 'email', 'phone',
            'resume_file', 'raw_text',
            'skills', 'total_experience_years', 'experience_details',
            'education', 'highest_degree', 'certifications', 'languages',
            'uploaded_at', 'updated_at', 'is_active', 'match_count'
        ]
        read_only_fields = [
            'id', 'uploaded_at', 'updated_at', 'match_count',
            'raw_text', 'skills', 'total_experience_years', 
            'experience_details', 'education', 'highest_degree',
            'certifications', 'languages'
        ]
    
    def get_match_count(self, obj):
        return obj.matches.count()
    
    def to_representation(self, instance):
        # Use different serializers for different contexts
        if self.context.get('request') and self.context['request'].method == 'GET':
            if 'detail' in self.context.get('request').path or instance.id:
                # Return detailed view for single resume
                return ResumeDetailSerializer(instance, context=self.context).data
            else:
                # Return list view for multiple resumes
                return ResumeListSerializer(instance, context=self.context).data
        return super().to_representation(instance)


class JobListSerializer(serializers.ModelSerializer):
    """Serializer for listing jobs (lightweight version)"""
    
    match_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Job
        fields = [
            'id', 'title', 'company_name', 'location',
            'job_type', 'min_experience_years',
            'required_education', 'created_at', 'match_count'
        ]
    
    def get_match_count(self, obj):
        return obj.matches.count()


class JobDetailSerializer(serializers.ModelSerializer):
    """Serializer for detailed job view"""
    
    required_skills = serializers.JSONField()
    preferred_skills = serializers.JSONField()
    
    class Meta:
        model = Job
        fields = [
            'id', 'title', 'description', 'company_name',
            'required_skills', 'preferred_skills',
            'min_experience_years', 'max_experience_years',
            'required_education', 'location', 'job_type',
            'created_at', 'updated_at', 'is_active'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class JobSerializer(serializers.ModelSerializer):
    """Main serializer for Job model (combines list and detail)"""
    
    match_count = serializers.SerializerMethodField()
    required_skills = serializers.JSONField()
    preferred_skills = serializers.JSONField()
    
    class Meta:
        model = Job
        fields = [
            'id', 'title', 'description', 'company_name',
            'required_skills', 'preferred_skills',
            'min_experience_years', 'max_experience_years',
            'required_education', 'location', 'job_type',
            'created_at', 'updated_at', 'is_active', 'match_count'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'match_count']
    
    def get_match_count(self, obj):
        return obj.matches.count()
    
    def to_representation(self, instance):
        if self.context.get('request') and self.context['request'].method == 'GET':
            if 'detail' in self.context.get('request').path or instance.id:
                return JobDetailSerializer(instance, context=self.context).data
            else:
                return JobListSerializer(instance, context=self.context).data
        return super().to_representation(instance)


class JobCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating/updating jobs"""
    
    class Meta:
        model = Job
        fields = [
            'title', 'description', 'company_name',
            'required_skills', 'preferred_skills',
            'min_experience_years', 'max_experience_years',
            'required_education', 'location', 'job_type'
        ]
    
    def validate_required_skills(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Required skills must be a list")
        return value
    
    def validate_preferred_skills(self, value):
        if value and not isinstance(value, list):
            raise serializers.ValidationError("Preferred skills must be a list")
        return value
    
    def validate_min_experience_years(self, value):
        if value < 0:
            raise serializers.ValidationError("Experience cannot be negative")
        return value
    
    def validate_max_experience_years(self, value):
        if value is not None:
            if value < 0:
                raise serializers.ValidationError("Experience cannot be negative")
            min_exp = self.initial_data.get('min_experience_years', 0)
            if value < min_exp:
                raise serializers.ValidationError(
                    "Maximum experience cannot be less than minimum experience"
                )
        return value


class ResumeJobMatchSerializer(serializers.ModelSerializer):
    """Serializer for Resume-Job match results"""
    
    resume_details = ResumeListSerializer(source='resume', read_only=True)
    job_details = JobListSerializer(source='job', read_only=True)
    
    class Meta:
        model = ResumeJobMatch
        fields = [
            'id', 'resume', 'resume_details', 'job', 'job_details',
            'overall_score', 'skill_match_score', 'experience_score', 'education_score',
            'matched_skills', 'missing_skills', 'rank', 'calculated_at'
        ]
        read_only_fields = [
            'id', 'overall_score', 'skill_match_score', 'experience_score', 
            'education_score', 'matched_skills', 'missing_skills', 'rank', 'calculated_at'
        ]


class RankedResumeSerializer(serializers.Serializer):
    """Serializer for ranked resume results"""
    
    resume_id = serializers.UUIDField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    overall_score = serializers.FloatField()
    skill_match_score = serializers.FloatField()
    experience_score = serializers.FloatField()
    education_score = serializers.FloatField()
    matched_skills = serializers.ListField(child=serializers.CharField())
    missing_skills = serializers.ListField(child=serializers.CharField())
    rank = serializers.IntegerField()
    total_experience_years = serializers.FloatField()
    highest_degree = serializers.CharField()


class JobMatchRequestSerializer(serializers.Serializer):
    """Serializer for job matching request"""
    
    job_id = serializers.UUIDField(required=True)
    resume_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        help_text="Optional: List of specific resume IDs to analyze"
    )
    min_score_threshold = serializers.FloatField(
        default=0.0,
        min_value=0.0,
        max_value=100.0,
        help_text="Minimum score threshold for matches (0-100)"
    )
    limit = serializers.IntegerField(
        default=10,
        min_value=1,
        max_value=100,
        help_text="Maximum number of results to return"
    )


class ResumeMatchRequestSerializer(serializers.Serializer):
    """Serializer for resume matching request"""
    
    resume_id = serializers.UUIDField(required=True)
    job_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        help_text="Optional: List of specific job IDs to analyze"
    )
    min_score_threshold = serializers.FloatField(
        default=0.0,
        min_value=0.0,
        max_value=100.0,
        help_text="Minimum score threshold for matches (0-100)"
    )
    limit = serializers.IntegerField(
        default=10,
        min_value=1,
        max_value=100,
        help_text="Maximum number of results to return"
    )


class SkillAnalysisSerializer(serializers.Serializer):
    """Serializer for skill analysis results"""
    
    skill_name = serializers.CharField()
    category = serializers.CharField()
    frequency = serializers.IntegerField()
    importance_score = serializers.FloatField()


class BatchUploadSerializer(serializers.Serializer):
    """Serializer for batch resume upload"""
    
    resume_files = serializers.ListField(
        child=serializers.FileField(
            validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx'])]
        ),
        help_text="List of resume files to upload"
    )


class SearchResumesSerializer(serializers.Serializer):
    """Serializer for resume search"""
    
    skills = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="Skills to search for"
    )
    min_experience = serializers.FloatField(
        required=False,
        min_value=0.0,
        help_text="Minimum years of experience"
    )
    max_experience = serializers.FloatField(
        required=False,
        min_value=0.0,
        help_text="Maximum years of experience"
    )
    education = serializers.CharField(
        required=False,
        help_text="Education level to filter"
    )
    limit = serializers.IntegerField(
        default=20,
        min_value=1,
        max_value=100,
        help_text="Maximum number of results"
    )


class SearchJobsSerializer(serializers.Serializer):
    """Serializer for job search"""
    
    skills = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="Required skills to search for"
    )
    title = serializers.CharField(
        required=False,
        help_text="Job title keyword"
    )
    company = serializers.CharField(
        required=False,
        help_text="Company name"
    )
    location = serializers.CharField(
        required=False,
        help_text="Job location"
    )
    job_type = serializers.CharField(
        required=False,
        help_text="Job type (full-time, part-time, etc.)"
    )
    limit = serializers.IntegerField(
        default=20,
        min_value=1,
        max_value=100,
        help_text="Maximum number of results"
    )


class AnalysisReportSerializer(serializers.Serializer):
    """Serializer for analysis report"""
    
    total_resumes = serializers.IntegerField()
    total_jobs = serializers.IntegerField()
    total_matches = serializers.IntegerField()
    avg_match_score = serializers.FloatField()
    top_skills = serializers.ListField(child=serializers.CharField())
    skill_distribution = serializers.DictField()
    experience_distribution = serializers.DictField()
    education_distribution = serializers.DictField()


class UpdateResumeSerializer(serializers.ModelSerializer):
    """Serializer for updating resume information manually"""
    
    class Meta:
        model = Resume
        fields = [
            'full_name', 'email', 'phone',
            'skills', 'total_experience_years', 'experience_details',
            'education', 'highest_degree', 'certifications', 'languages'
        ]
    
    def validate_skills(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Skills must be a list")
        return value
    
    def validate_experience_details(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Experience details must be a list")
        return value


class UpdateJobSerializer(serializers.ModelSerializer):
    """Serializer for updating job information"""
    
    class Meta:
        model = Job
        fields = [
            'title', 'description', 'company_name',
            'required_skills', 'preferred_skills',
            'min_experience_years', 'max_experience_years',
            'required_education', 'location', 'job_type',
            'is_active'
        ]


# Export all serializers
__all__ = [
    'ResumeUploadSerializer',
    'ResumeListSerializer',
    'ResumeDetailSerializer',
    'ResumeSerializer',
    'JobListSerializer',
    'JobDetailSerializer',
    'JobSerializer',
    'JobCreateSerializer',
    'ResumeJobMatchSerializer',
    'RankedResumeSerializer',
    'JobMatchRequestSerializer',
    'ResumeMatchRequestSerializer',
    'SkillAnalysisSerializer',
    'BatchUploadSerializer',
    'SearchResumesSerializer',
    'SearchJobsSerializer',
    'AnalysisReportSerializer',
    'UpdateResumeSerializer',
    'UpdateJobSerializer',
]