# jobs/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from resumes.models import Resume, Job, ResumeJobMatch
from resumes.serializers import (
    JobSerializer, JobListSerializer,
    ResumeJobMatchSerializer, RankedResumeSerializer
)
from resumes.utils.matcher import ResumeJobMatcher


class JobViewSet(viewsets.ModelViewSet):
    """ViewSet for Job CRUD operations"""
    
    queryset = Job.objects.filter(is_active=True)
    serializer_class = JobSerializer
    
    def get_serializer_class(self):
        if self.action == 'list':
            return JobListSerializer
        return JobSerializer
    
    @action(detail=True, methods=['post'])
    def rank_resumes(self, request, pk=None):
        """Rank all resumes against this job"""
        
        job = self.get_object()
        
        try:
            resumes = Resume.objects.filter(is_active=True)
            
            if not resumes.exists():
                return Response(
                    {'message': 'No resumes found in database'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            job_data = {
                'title': job.title,
                'required_skills': job.required_skills,
                'preferred_skills': job.preferred_skills,
                'min_experience_years': job.min_experience_years,
                'max_experience_years': job.max_experience_years,
                'required_education': job.required_education
            }
            
            resume_data_list = []
            for resume in resumes:
                resume_data_list.append({
                    'id': resume.id,
                    'full_name': resume.full_name,
                    'email': resume.email,
                    'skills': resume.skills,
                    'total_experience_years': resume.total_experience_years,
                    'highest_degree': resume.highest_degree
                })
            
            matcher = ResumeJobMatcher()
            ranked_results = []
            
            for resume_data in resume_data_list:
                match_score = matcher.calculate_match_score(resume_data, job_data)
                
                match, created = ResumeJobMatch.objects.update_or_create(
                    resume_id=resume_data['id'],
                    job=job,
                    defaults={
                        'overall_score': match_score['overall_score'],
                        'skill_match_score': match_score['skill_match_score'],
                        'experience_score': match_score['experience_score'],
                        'education_score': match_score['education_score'],
                        'matched_skills': match_score['matched_skills'],
                        'missing_skills': match_score['missing_skills']
                    }
                )
                
                ranked_results.append({
                    'resume_id': resume_data['id'],
                    'full_name': resume_data['full_name'],
                    'email': resume_data['email'],
                    **match_score
                })
            
            ranked_results.sort(key=lambda x: x['overall_score'], reverse=True)
            
            for idx, result in enumerate(ranked_results, 1):
                result['rank'] = idx
                ResumeJobMatch.objects.filter(
                    resume_id=result['resume_id'],
                    job=job
                ).update(rank=idx)
            
            serializer = RankedResumeSerializer(ranked_results, many=True)
            
            return Response({
                'job_title': job.title,
                'total_candidates': len(ranked_results),
                'ranked_resumes': serializer.data
            })
        
        except Exception as e:
            return Response(
                {'error': f'Failed to rank resumes: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['get'])
    def top_candidates(self, request, pk=None):
        """Get top N candidates for this job"""
        
        job = self.get_object()
        limit = int(request.query_params.get('limit', 10))
        
        matches = ResumeJobMatch.objects.filter(job=job).order_by('-overall_score')[:limit]
        serializer = ResumeJobMatchSerializer(matches, many=True)
        
        return Response({
            'job_title': job.title,
            'top_candidates': serializer.data
        })