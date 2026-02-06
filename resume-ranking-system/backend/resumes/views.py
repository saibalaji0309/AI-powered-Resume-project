# resumes/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import transaction
from django.shortcuts import get_object_or_404

from .models import Resume, Job, ResumeJobMatch
from .serializers import (
    ResumeSerializer, ResumeUploadSerializer, ResumeListSerializer,
    JobSerializer, JobCreateSerializer, ResumeJobMatchSerializer,
    RankedResumeSerializer, JobMatchRequestSerializer,
    ResumeMatchRequestSerializer, SearchResumesSerializer,
    SearchJobsSerializer, UpdateResumeSerializer, UpdateJobSerializer
)
from .utils.parser import ResumeParser
from .utils.nlp_processor import NLPProcessor
from .utils.matcher import ResumeJobMatcher


class ResumeViewSet(viewsets.ModelViewSet):
    """ViewSet for Resume CRUD operations"""
    
    queryset = Resume.objects.filter(is_active=True)
    serializer_class = ResumeSerializer
    parser_classes = [MultiPartParser, FormParser]
    
    def get_serializer_class(self):
        if self.action == 'list':
            return ResumeListSerializer
        elif self.action == 'create':
            return ResumeUploadSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return UpdateResumeSerializer
        return ResumeSerializer
    
    def create(self, request, *args, **kwargs):
        """Override create to handle file upload"""
        return self.upload(request)
    
    @action(detail=False, methods=['post'])
    def upload(self, request):
        """Upload and process a resume file"""
        
        serializer = ResumeUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        resume_file = serializer.validated_data['resume_file']
        
        try:
            with transaction.atomic():
                # Create resume instance
                resume = Resume.objects.create(
                    resume_file=resume_file,
                    full_name=serializer.validated_data.get('full_name', 'Processing...'),
                    email=serializer.validated_data.get('email', ''),
                    phone=serializer.validated_data.get('phone', '')
                )
                
                # Process the resume
                file_path = resume.resume_file.path
                
                parser = ResumeParser(file_path)
                parsed_data = parser.parse()
                
                nlp_processor = NLPProcessor()
                nlp_data = nlp_processor.process_resume(parsed_data['raw_text'])
                
                # Update resume with parsed data
                resume.raw_text = parsed_data['raw_text']
                resume.full_name = parsed_data.get('name', resume.full_name)
                resume.email = parsed_data.get('email', resume.email)
                resume.phone = parsed_data.get('phone', resume.phone)
                resume.skills = nlp_data.get('skills', [])
                resume.total_experience_years = nlp_data['experience']['total_years']
                resume.experience_details = nlp_data['experience']['entries']
                resume.education = nlp_data['education']['entries']
                resume.highest_degree = nlp_data['education']['highest']
                resume.certifications = nlp_data.get('certifications', [])
                
                resume.save()
                
                # Return the created resume
                output_serializer = ResumeSerializer(resume)
                
                return Response(
                    {
                        'message': 'Resume uploaded and processed successfully',
                        'data': output_serializer.data
                    },
                    status=status.HTTP_201_CREATED
                )
        
        except Exception as e:
            return Response(
                {'error': f'Failed to process resume: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['get'])
    def matches(self, request, pk=None):
        """Get all job matches for a specific resume"""
        resume = self.get_object()
        matches = ResumeJobMatch.objects.filter(
            resume=resume
        ).order_by('-overall_score')
        
        serializer = ResumeJobMatchSerializer(matches, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def search(self, request):
        """Search resumes based on criteria"""
        serializer = SearchResumesSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        queryset = Resume.objects.filter(is_active=True)
        
        # Filter by skills
        skills = serializer.validated_data.get('skills')
        if skills:
            # This is a simplified filter - you might need a more complex logic
            for skill in skills:
                queryset = queryset.filter(skills__contains=skill)
        
        # Filter by experience
        min_exp = serializer.validated_data.get('min_experience')
        if min_exp:
            queryset = queryset.filter(total_experience_years__gte=min_exp)
        
        max_exp = serializer.validated_data.get('max_experience')
        if max_exp:
            queryset = queryset.filter(total_experience_years__lte=max_exp)
        
        # Filter by education
        education = serializer.validated_data.get('education')
        if education:
            queryset = queryset.filter(highest_degree__icontains=education)
        
        limit = serializer.validated_data.get('limit', 20)
        queryset = queryset[:limit]
        
        serializer = ResumeListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def match_jobs(self, request, pk=None):
        """Match a resume with multiple jobs"""
        resume = self.get_object()
        serializer = ResumeMatchRequestSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        job_ids = serializer.validated_data.get('job_ids')
        if job_ids:
            jobs = Job.objects.filter(id__in=job_ids, is_active=True)
        else:
            jobs = Job.objects.filter(is_active=True)
        
        # Initialize matcher
        matcher = ResumeJobMatcher()
        
        results = []
        for job in jobs:
            # Calculate match score
            match_data = matcher.calculate_match(resume, job)
            
            # Create or update match record
            match_obj, created = ResumeJobMatch.objects.update_or_create(
                resume=resume,
                job=job,
                defaults={
                    'overall_score': match_data['overall_score'],
                    'skill_match_score': match_data['skill_match_score'],
                    'experience_score': match_data['experience_score'],
                    'education_score': match_data['education_score'],
                    'matched_skills': match_data['matched_skills'],
                    'missing_skills': match_data['missing_skills'],
                }
            )
            
            results.append(match_obj)
        
        # Rank the results
        results.sort(key=lambda x: x.overall_score, reverse=True)
        for i, match in enumerate(results):
            match.rank = i + 1
            match.save()
        
        # Filter by threshold
        min_threshold = serializer.validated_data.get('min_score_threshold', 0.0)
        results = [r for r in results if r.overall_score >= min_threshold]
        
        # Apply limit
        limit = serializer.validated_data.get('limit', 10)
        results = results[:limit]
        
        serializer = ResumeJobMatchSerializer(results, many=True)
        return Response(serializer.data)


class JobViewSet(viewsets.ModelViewSet):
    """ViewSet for Job CRUD operations"""
    
    queryset = Job.objects.filter(is_active=True)
    serializer_class = JobSerializer
    
    def get_serializer_class(self):
        if self.action == 'create':
            return JobCreateSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return UpdateJobSerializer
        return JobSerializer
    
    @action(detail=True, methods=['get'])
    def matches(self, request, pk=None):
        """Get all resume matches for a specific job"""
        job = self.get_object()
        matches = ResumeJobMatch.objects.filter(
            job=job
        ).order_by('-overall_score')
        
        serializer = ResumeJobMatchSerializer(matches, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def search(self, request):
        """Search jobs based on criteria"""
        serializer = SearchJobsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        queryset = Job.objects.filter(is_active=True)
        
        # Filter by title
        title = serializer.validated_data.get('title')
        if title:
            queryset = queryset.filter(title__icontains=title)
        
        # Filter by company
        company = serializer.validated_data.get('company')
        if company:
            queryset = queryset.filter(company_name__icontains=company)
        
        # Filter by location
        location = serializer.validated_data.get('location')
        if location:
            queryset = queryset.filter(location__icontains=location)
        
        # Filter by job type
        job_type = serializer.validated_data.get('job_type')
        if job_type:
            queryset = queryset.filter(job_type=job_type)
        
        # Filter by skills
        skills = serializer.validated_data.get('skills')
        if skills:
            for skill in skills:
                queryset = queryset.filter(required_skills__contains=skill)
        
        limit = serializer.validated_data.get('limit', 20)
        queryset = queryset[:limit]
        
        serializer = JobSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def match_resumes(self, request, pk=None):
        """Match a job with multiple resumes"""
        job = self.get_object()
        serializer = JobMatchRequestSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        resume_ids = serializer.validated_data.get('resume_ids')
        if resume_ids:
            resumes = Resume.objects.filter(id__in=resume_ids, is_active=True)
        else:
            resumes = Resume.objects.filter(is_active=True)
        
        # Initialize matcher
        matcher = ResumeJobMatcher()
        
        results = []
        for resume in resumes:
            # Calculate match score
            match_data = matcher.calculate_match(resume, job)
            
            # Create or update match record
            match_obj, created = ResumeJobMatch.objects.update_or_create(
                resume=resume,
                job=job,
                defaults={
                    'overall_score': match_data['overall_score'],
                    'skill_match_score': match_data['skill_match_score'],
                    'experience_score': match_data['experience_score'],
                    'education_score': match_data['education_score'],
                    'matched_skills': match_data['matched_skills'],
                    'missing_skills': match_data['missing_skills'],
                }
            )
            
            results.append(match_obj)
        
        # Rank the results
        results.sort(key=lambda x: x.overall_score, reverse=True)
        for i, match in enumerate(results):
            match.rank = i + 1
            match.save()
        
        # Filter by threshold
        min_threshold = serializer.validated_data.get('min_score_threshold', 0.0)
        results = [r for r in results if r.overall_score >= min_threshold]
        
        # Apply limit
        limit = serializer.validated_data.get('limit', 10)
        results = results[:limit]
        
        # Prepare ranked results
        ranked_results = []
        for match in results:
            ranked_results.append({
                'resume_id': match.resume.id,
                'full_name': match.resume.full_name,
                'email': match.resume.email,
                'overall_score': match.overall_score,
                'skill_match_score': match.skill_match_score,
                'experience_score': match.experience_score,
                'education_score': match.education_score,
                'matched_skills': match.matched_skills,
                'missing_skills': match.missing_skills,
                'rank': match.rank,
                'total_experience_years': match.resume.total_experience_years,
                'highest_degree': match.resume.highest_degree
            })
        
        serializer = RankedResumeSerializer(ranked_results, many=True)
        return Response(serializer.data)


class MatchViewSet(viewsets.GenericViewSet):
    """ViewSet for match operations"""
    
    @action(detail=False, methods=['get'])
    def top_matches(self, request):
        """Get top matches across all resumes and jobs"""
        limit = request.query_params.get('limit', 10)
        
        matches = ResumeJobMatch.objects.all().order_by('-overall_score')[:limit]
        serializer = ResumeJobMatchSerializer(matches, many=True)
        
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def recent_matches(self, request):
        """Get recent matches"""
        limit = request.query_params.get('limit', 10)
        
        matches = ResumeJobMatch.objects.all().order_by('-calculated_at')[:limit]
        serializer = ResumeJobMatchSerializer(matches, many=True)
        
        return Response(serializer.data)