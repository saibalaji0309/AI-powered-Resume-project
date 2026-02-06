import re
import json
from typing import Dict, List, Any, Tuple
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class ResumeJobMatcher:
    """Match resumes with job requirements"""
    
    def __init__(self):
        self.skill_weights = {
            'required': 1.0,
            'preferred': 0.7,
            'bonus': 0.3
        }
        
        self.experience_weights = {
            'exact_match': 1.0,
            'overqualified': 0.8,
            'underqualified': 0.5
        }
        
        self.education_levels = {
            'high school': 1,
            'associate': 2,
            'bachelor': 3,
            'master': 4,
            'phd': 5,
            'doctorate': 5
        }
    
    def normalize_skills(self, skills_list: List[str]) -> List[str]:
        """Normalize skill names for better matching"""
        normalized = []
        for skill in skills_list:
            # Convert to lowercase and strip whitespace
            skill = skill.lower().strip()
            
            # Remove special characters
            skill = re.sub(r'[^\w\s&+/]', '', skill)
            
            # Common skill variations mapping
            variations = {
                'javascript': ['js', 'javascript es6', 'ecmascript'],
                'python': ['python 3', 'python3', 'python 2.7'],
                'react': ['reactjs', 'react.js'],
                'node': ['nodejs', 'node.js'],
                'aws': ['amazon web services'],
                'azure': ['microsoft azure'],
                'gcp': ['google cloud platform'],
                'sql': ['structured query language'],
                'nosql': ['non-relational database'],
                'mongodb': ['mongo'],
                'postgresql': ['postgres'],
                'mysql': ['my sql'],
                'docker': ['docker container'],
                'kubernetes': ['k8s', 'kube'],
                'git': ['github', 'gitlab', 'bitbucket'],
            }
            
            # Check if skill matches any variation
            for base, alts in variations.items():
                if skill == base or skill in alts:
                    skill = base
                    break
            
            normalized.append(skill)
        
        return list(set(normalized))  # Remove duplicates
    
    def calculate_skill_match(self, resume_skills: List[str], job_required: List[str], 
                             job_preferred: List[str] = None) -> Dict[str, Any]:
        """Calculate skill matching score"""
        if job_preferred is None:
            job_preferred = []
        
        # Normalize all skills
        resume_norm = self.normalize_skills(resume_skills)
        required_norm = self.normalize_skills(job_required)
        preferred_norm = self.normalize_skills(job_preferred)
        
        # Calculate matches
        matched_required = [skill for skill in required_norm if skill in resume_norm]
        matched_preferred = [skill for skill in preferred_norm if skill in resume_norm]
        
        # Calculate scores
        required_score = 0
        if required_norm:
            required_score = (len(matched_required) / len(required_norm)) * 100
        
        preferred_score = 0
        if preferred_norm:
            preferred_score = (len(matched_preferred) / len(preferred_norm)) * 100
        
        # Bonus for extra skills
        extra_skills = [skill for skill in resume_norm if skill not in required_norm + preferred_norm]
        bonus_score = min(len(extra_skills) * 2, 10)  # Max 10% bonus
        
        # Overall skill score
        overall_skill_score = (
            required_score * self.skill_weights['required'] * 0.7 +
            preferred_score * self.skill_weights['preferred'] * 0.2 +
            bonus_score * self.skill_weights['bonus'] * 0.1
        )
        
        return {
            'skill_match_score': round(overall_skill_score, 2),
            'required_score': round(required_score, 2),
            'preferred_score': round(preferred_score, 2),
            'bonus_score': round(bonus_score, 2),
            'matched_skills': matched_required + matched_preferred,
            'missing_skills': [skill for skill in required_norm if skill not in resume_norm],
            'extra_skills': extra_skills
        }
    
    def calculate_experience_match(self, resume_years: float, job_min_years: float, 
                                  job_max_years: float = None) -> Dict[str, Any]:
        """Calculate experience matching score"""
        
        if job_max_years is None:
            job_max_years = float('inf')
        
        # Check experience range
        if resume_years < job_min_years:
            # Underqualified
            if job_min_years > 0:
                percentage = min(resume_years / job_min_years, 1.0)
                score = percentage * self.experience_weights['underqualified'] * 100
            else:
                score = 100  # No minimum requirement
            match_type = 'underqualified'
        
        elif resume_years > job_max_years:
            # Overqualified
            if job_max_years < float('inf'):
                # Penalize being too overqualified
                excess = resume_years - job_max_years
                penalty = min(excess / 5, 1.0)  # Max 100% penalty for 5+ years excess
                score = (1 - penalty) * self.experience_weights['overqualified'] * 100
            else:
                score = 100
            match_type = 'overqualified'
        
        else:
            # Exact match or within range
            if job_min_years == job_max_years:
                # Exact requirement
                score = self.experience_weights['exact_match'] * 100
            else:
                # Within range - calculate position in range
                range_size = job_max_years - job_min_years
                if range_size > 0:
                    position = (resume_years - job_min_years) / range_size
                    # Best score in middle of range
                    distance_from_middle = abs(position - 0.5)
                    score = (1 - distance_from_middle) * 100
                else:
                    score = 100
            match_type = 'good_match'
        
        return {
            'experience_score': round(score, 2),
            'match_type': match_type,
            'resume_years': resume_years,
            'job_min_years': job_min_years,
            'job_max_years': job_max_years if job_max_years < float('inf') else None
        }
    
    def calculate_education_match(self, resume_degree: str, job_required_education: str) -> Dict[str, Any]:
        """Calculate education matching score"""
        
        if not job_required_education:
            return {
                'education_score': 100.0,
                'match_type': 'no_requirement',
                'resume_degree': resume_degree,
                'required_degree': None
            }
        
        # Normalize degrees
        resume_lower = resume_degree.lower() if resume_degree else ''
        required_lower = job_required_education.lower()
        
        # Extract education level
        resume_level = 0
        required_level = 0
        
        # Check for degree levels
        for level, value in self.education_levels.items():
            if level in resume_lower:
                resume_level = value
            if level in required_lower:
                required_level = value
        
        # Calculate match
        if resume_level == 0 or required_level == 0:
            # Fuzzy matching for degrees not in our levels
            vectorizer = TfidfVectorizer()
            try:
                vectors = vectorizer.fit_transform([resume_lower, required_lower])
                similarity = cosine_similarity(vectors[0:1], vectors[1:2])[0][0]
                score = similarity * 100
            except:
                score = 50  # Default score if can't compare
        
        elif resume_level >= required_level:
            # Meets or exceeds requirement
            if resume_level == required_level:
                score = 100  # Exact match
            else:
                # Exceeds requirement - slight penalty for being overqualified
                difference = resume_level - required_level
                penalty = min(difference * 0.1, 0.3)  # Max 30% penalty
                score = (1 - penalty) * 100
        else:
            # Doesn't meet requirement
            gap = required_level - resume_level
            score = max(100 - (gap * 20), 0)  # 20% penalty per level gap
        
        return {
            'education_score': round(score, 2),
            'match_type': 'meets_requirement' if score >= 70 else 'below_requirement',
            'resume_degree': resume_degree,
            'required_degree': job_required_education,
            'resume_level': resume_level,
            'required_level': required_level
        }
    
    def text_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity using TF-IDF and cosine similarity"""
        if not text1 or not text2:
            return 0.0
        
        try:
            # Clean texts
            text1_clean = ' '.join(text1.lower().split())
            text2_clean = ' '.join(text2.lower().split())
            
            # Vectorize
            vectorizer = TfidfVectorizer(stop_words='english', max_features=1000)
            vectors = vectorizer.fit_transform([text1_clean, text2_clean])
            
            # Calculate cosine similarity
            similarity = cosine_similarity(vectors[0:1], vectors[1:2])[0][0]
            
            return round(float(similarity) * 100, 2)
        except Exception as e:
            print(f"Error calculating text similarity: {e}")
            return 0.0
    
    def calculate_overall_match(self, resume_data: Dict[str, Any], job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall match score between resume and job"""
        
        # Extract data
        resume_skills = resume_data.get('skills', [])
        resume_years = resume_data.get('total_experience_years', 0.0)
        resume_degree = resume_data.get('highest_degree', '')
        
        job_required_skills = job_data.get('required_skills', [])
        job_preferred_skills = job_data.get('preferred_skills', [])
        job_min_years = job_data.get('min_experience_years', 0.0)
        job_max_years = job_data.get('max_experience_years')
        job_required_education = job_data.get('required_education', '')
        
        # Calculate individual scores
        skill_match = self.calculate_skill_match(
            resume_skills, job_required_skills, job_preferred_skills
        )
        
        experience_match = self.calculate_experience_match(
            resume_years, job_min_years, job_max_years
        )
        
        education_match = self.calculate_education_match(
            resume_degree, job_required_education
        )
        
        # Calculate text similarity between resume and job description
        resume_text = resume_data.get('raw_text', '')
        job_description = job_data.get('description', '')
        text_similarity_score = self.text_similarity(resume_text, job_description)
        
        # Weighted overall score (can be adjusted)
        weights = {
            'skill': 0.40,      # 40% weight to skills
            'experience': 0.30, # 30% weight to experience
            'education': 0.20,  # 20% weight to education
            'text': 0.10        # 10% weight to text similarity
        }
        
        overall_score = (
            skill_match['skill_match_score'] * weights['skill'] +
            experience_match['experience_score'] * weights['experience'] +
            education_match['education_score'] * weights['education'] +
            text_similarity_score * weights['text']
        )
        
        # Determine match category
        if overall_score >= 80:
            match_category = 'Excellent Match'
        elif overall_score >= 60:
            match_category = 'Good Match'
        elif overall_score >= 40:
            match_category = 'Moderate Match'
        else:
            match_category = 'Poor Match'
        
        return {
            'overall_score': round(overall_score, 2),
            'skill_match_score': skill_match['skill_match_score'],
            'experience_score': experience_match['experience_score'],
            'education_score': education_match['education_score'],
            'text_similarity_score': text_similarity_score,
            'match_category': match_category,
            'skill_details': skill_match,
            'experience_details': experience_match,
            'education_details': education_match,
            'weights': weights
        }
    
    def calculate_match(self, resume, job) -> Dict[str, Any]:
        """Calculate match between Resume and Job model instances"""
        
        # Prepare resume data
        resume_data = {
            'skills': resume.skills if isinstance(resume.skills, list) else [],
            'total_experience_years': resume.total_experience_years or 0.0,
            'highest_degree': resume.highest_degree or '',
            'raw_text': resume.raw_text or ''
        }
        
        # Prepare job data
        job_data = {
            'required_skills': job.required_skills if isinstance(job.required_skills, list) else [],
            'preferred_skills': job.preferred_skills if isinstance(job.preferred_skills, list) else [],
            'min_experience_years': job.min_experience_years or 0.0,
            'max_experience_years': job.max_experience_years,
            'required_education': job.required_education or '',
            'description': job.description or ''
        }
        
        # Calculate match
        match_result = self.calculate_overall_match(resume_data, job_data)
        
        # Format for database storage
        return {
            'overall_score': match_result['overall_score'],
            'skill_match_score': match_result['skill_match_score'],
            'experience_score': match_result['experience_score'],
            'education_score': match_result['education_score'],
            'matched_skills': match_result['skill_details']['matched_skills'],
            'missing_skills': match_result['skill_details']['missing_skills']
        }
    
    def rank_resumes(self, resumes: List, job: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Rank multiple resumes for a job"""
        
        ranked_results = []
        
        for resume in resumes:
            if isinstance(resume, dict):
                resume_data = resume
            else:
                # Assume it's a Resume model instance
                resume_data = {
                    'id': resume.id,
                    'full_name': resume.full_name,
                    'skills': resume.skills if isinstance(resume.skills, list) else [],
                    'total_experience_years': resume.total_experience_years or 0.0,
                    'highest_degree': resume.highest_degree or '',
                    'raw_text': resume.raw_text or '',
                    'email': resume.email or '',
                    'phone': resume.phone or ''
                }
            
            # Calculate match
            match_result = self.calculate_overall_match(resume_data, job)
            
            # Add to results
            ranked_results.append({
                **resume_data,
                **match_result
            })
        
        # Sort by overall score
        ranked_results.sort(key=lambda x: x['overall_score'], reverse=True)
        
        # Add rank
        for i, result in enumerate(ranked_results):
            result['rank'] = i + 1
        
        return ranked_results
    
    def rank_jobs(self, jobs: List, resume: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Rank multiple jobs for a resume"""
        
        ranked_results = []
        
        for job in jobs:
            if isinstance(job, dict):
                job_data = job
            else:
                # Assume it's a Job model instance
                job_data = {
                    'id': job.id,
                    'title': job.title,
                    'company_name': job.company_name,
                    'required_skills': job.required_skills if isinstance(job.required_skills, list) else [],
                    'preferred_skills': job.preferred_skills if isinstance(job.preferred_skills, list) else [],
                    'min_experience_years': job.min_experience_years or 0.0,
                    'max_experience_years': job.max_experience_years,
                    'required_education': job.required_education or '',
                    'description': job.description or '',
                    'location': job.location or '',
                    'job_type': job.job_type or ''
                }
            
            # Calculate match
            match_result = self.calculate_overall_match(resume, job_data)
            
            # Add to results
            ranked_results.append({
                **job_data,
                **match_result
            })
        
        # Sort by overall score
        ranked_results.sort(key=lambda x: x['overall_score'], reverse=True)
        
        # Add rank
        for i, result in enumerate(ranked_results):
            result['rank'] = i + 1
        
        return ranked_results