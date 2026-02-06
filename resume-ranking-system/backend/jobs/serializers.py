from rest_framework import serializers
from .models import JobTitle, JobPosting

class JobTitleSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobTitle
        fields = [
            'id', 'title', 'description', 
            'required_skills', 'optional_skills',
            'min_experience', 'created_at', 'updated_at'
        ]

class JobPostingSerializer(serializers.ModelSerializer):
    job_title_details = JobTitleSerializer(source='job_title', read_only=True)
    
    class Meta:
        model = JobPosting
        fields = [
            'id', 'job_title', 'job_title_details',
            'company', 'location', 'job_description',
            'salary_range', 'is_active', 'posted_at', 'deadline'
        ]
        read_only_fields = ['posted_at']

class JobAnalysisRequestSerializer(serializers.Serializer):
    job_title = serializers.CharField(max_length=255)
    required_skills = serializers.DictField(child=serializers.FloatField())
    min_experience = serializers.IntegerField(default=0)
    resume_ids = serializers.ListField(child=serializers.IntegerField(), required=False)