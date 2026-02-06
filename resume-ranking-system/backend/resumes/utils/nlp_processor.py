import re
import spacy
import nltk
from nltk.corpus import stopwords
from typing import Dict, List, Tuple, Any
import json
from collections import Counter

# Download NLTK data
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords', quiet=True)


class NLPProcessor:
    """NLP processing for resume analysis and skill extraction"""
    
    def __init__(self):
        # Load spaCy model
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            print("Downloading spaCy model...")
            import subprocess
            import sys
            subprocess.run([sys.executable, "-m", "spacy", "download", "en_core_web_sm"])
            self.nlp = spacy.load("en_core_web_sm")
        
        # Initialize stopwords
        self.stop_words = set(stopwords.words('english'))
        
        # Skill database (comprehensive list)
        self.skill_database = {
            'programming_languages': [
                'python', 'java', 'javascript', 'c++', 'c#', 'ruby', 'php', 'go',
                'rust', 'swift', 'kotlin', 'typescript', 'scala', 'perl', 'r',
                'matlab', 'bash', 'shell', 'powershell', 'html', 'css', 'sql'
            ],
            'frameworks': [
                'django', 'flask', 'fastapi', 'react', 'angular', 'vue', 'node.js',
                'express', 'spring', 'spring boot', 'laravel', 'ruby on rails',
                'asp.net', '.net core', 'react native', 'flutter', 'tensorflow',
                'pytorch', 'keras', 'scikit-learn', 'pandas', 'numpy', 'spark',
                'hadoop', 'apache airflow', 'docker', 'kubernetes', 'jenkins',
                'ansible', 'terraform', 'aws', 'azure', 'gcp'
            ],
            'databases': [
                'mysql', 'postgresql', 'mongodb', 'redis', 'oracle', 'sqlite',
                'cassandra', 'elasticsearch', 'dynamodb', 'firebase', 'bigquery',
                'snowflake', 'redshift', 'neo4j'
            ],
            'cloud_devops': [
                'aws', 'amazon web services', 'azure', 'google cloud platform', 'gcp',
                'docker', 'kubernetes', 'k8s', 'terraform', 'ansible', 'jenkins',
                'gitlab ci', 'github actions', 'circleci', 'travis ci', 'helm',
                'prometheus', 'grafana', 'elk stack', 'splunk'
            ],
            'tools_platforms': [
                'git', 'github', 'gitlab', 'bitbucket', 'jira', 'confluence',
                'slack', 'teams', 'trello', 'asana', 'figma', 'sketch',
                'photoshop', 'illustrator', 'xd', 'tableau', 'power bi',
                'excel', 'word', 'powerpoint', 'outlook'
            ],
            'methodologies': [
                'agile', 'scrum', 'kanban', 'waterfall', 'devops', 'ci/cd',
                'test driven development', 'tdd', 'bdd', 'pair programming',
                'code review', 'version control', 'microservices', 'rest api',
                'graphql', 'soap', 'oauth', 'jwt'
            ],
            'soft_skills': [
                'leadership', 'communication', 'teamwork', 'problem solving',
                'critical thinking', 'adaptability', 'time management',
                'project management', 'collaboration', 'creativity',
                'attention to detail', 'analytical skills', 'presentation'
            ]
        }
    
    def extract_skills(self, text: str) -> List[Dict[str, Any]]:
        """Extract skills from resume text"""
        text_lower = text.lower()
        found_skills = []
        found_skill_names = set()
        
        # Extract skills from database
        for category, skills in self.skill_database.items():
            for skill in skills:
                if skill in found_skill_names:
                    continue
                
                # Check for skill with word boundaries
                pattern = r'\b' + re.escape(skill) + r'\b'
                if re.search(pattern, text_lower):
                    mentions = len(re.findall(pattern, text_lower))
                    confidence = min(0.9 + (mentions * 0.05), 1.0)
                    
                    found_skills.append({
                        'name': skill,
                        'category': category,
                        'confidence': round(confidence, 2),
                        'mentions': mentions,
                        'type': 'technical' if category != 'soft_skills' else 'soft'
                    })
                    found_skill_names.add(skill)
        
        # Use spaCy for additional extraction
        doc = self.nlp(text[:5000])  # Process first 5000 chars for speed
        
        # Extract noun phrases and named entities
        for chunk in doc.noun_chunks:
            chunk_text = chunk.text.lower().strip()
            if (len(chunk_text) > 2 and 
                chunk_text not in found_skill_names and
                chunk_text not in self.stop_words and
                len(chunk_text.split()) <= 3):
                
                # Check if it looks like a skill
                if self._looks_like_skill(chunk_text):
                    found_skills.append({
                        'name': chunk_text,
                        'category': 'other',
                        'confidence': 0.6,
                        'mentions': 1,
                        'type': 'unknown'
                    })
                    found_skill_names.add(chunk_text)
        
        # Sort by confidence and category
        found_skills.sort(key=lambda x: (x['confidence'], x['category']), reverse=True)
        
        return found_skills
    
    def _looks_like_skill(self, text: str) -> bool:
        """Heuristic to determine if text looks like a skill"""
        # Too long or contains numbers
        if len(text) > 30 or re.search(r'\d', text):
            return False
        
        # Contains common non-skill words
        non_skill_words = {
            'team', 'project', 'work', 'experience', 'year', 'years',
            'company', 'role', 'position', 'responsibility', 'duty',
            'achievement', 'success', 'result', 'improvement'
        }
        
        words = text.split()
        if any(word in non_skill_words for word in words):
            return False
        
        # Looks like a date or number
        if re.match(r'^\d+[/\-]\d+[/\-]\d+$', text) or re.match(r'^\d+\.?\d*$', text):
            return False
        
        return True
    
    def extract_experience(self, text: str) -> Dict[str, Any]:
        """Extract experience information"""
        experience_data = {
            'total_years': 0.0,
            'entries': [],
            'companies': [],
            'roles': []
        }
        
        # Estimate total years
        experience_data['total_years'] = self._estimate_experience_years(text)
        
        # Extract experience entries
        entries = self._extract_experience_entries(text)
        experience_data['entries'] = entries
        
        # Extract companies and roles
        companies = set()
        roles = set()
        
        for entry in entries:
            if 'company' in entry:
                companies.add(entry['company'])
            if 'title' in entry:
                roles.add(entry['title'])
        
        experience_data['companies'] = list(companies)
        experience_data['roles'] = list(roles)
        
        return experience_data
    
    def _estimate_experience_years(self, text: str) -> float:
        """Estimate total years of experience"""
        text_lower = text.lower()
        
        patterns = [
            r'(\d+)\+?\s*years?\s*(?:of)?\s*(?:professional|work|relevant|total)?\s*experience',
            r'experience.*?(\d+)\+?\s*years',
            r'(\d+)\s*(?:year|yr)s?.*?experience',
            r'(\d+)\s*-\s*(\d+)\s*years',
        ]
        
        max_years = 0.0
        
        for pattern in patterns:
            matches = re.finditer(pattern, text_lower)
            for match in matches:
                if match.lastindex == 1:
                    years = float(match.group(1))
                elif match.lastindex == 2:
                    years = float(match.group(2))
                else:
                    continue
                
                max_years = max(max_years, years)
        
        return max_years
    
    def _extract_experience_entries(self, text: str) -> List[Dict[str, str]]:
        """Extract individual experience entries"""
        entries = []
        
        # Common patterns for dates
        date_patterns = [
            r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}',
            r'\d{1,2}/\d{4}',
            r'\d{4}\s*[-–]\s*(?:Present|Current|\d{4})',
        ]
        
        lines = text.split('\n')
        current_entry = {}
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            
            # Check if line contains date (potential experience entry)
            has_date = any(re.search(pattern, line, re.IGNORECASE) for pattern in date_patterns)
            
            if has_date:
                # Save previous entry if exists
                if current_entry:
                    entries.append(current_entry)
                    current_entry = {}
                
                # Try to parse the line
                parts = re.split(r'\s{2,}|\t', line)  # Split by multiple spaces or tabs
                if len(parts) >= 2:
                    current_entry = {
                        'dates': parts[0],
                        'title_company': ' '.join(parts[1:])
                    }
        
        # Add last entry
        if current_entry:
            entries.append(current_entry)
        
        # Parse title and company from entries
        parsed_entries = []
        for entry in entries:
            if 'title_company' in entry:
                # Simple parsing - assume format "Title at Company" or "Title, Company"
                title_company = entry['title_company']
                title = title_company
                company = ""
                
                if ' at ' in title_company:
                    parts = title_company.split(' at ')
                    title = parts[0].strip()
                    company = ' at '.join(parts[1:]).strip()
                elif ',' in title_company:
                    parts = title_company.split(',')
                    title = parts[0].strip()
                    company = ','.join(parts[1:]).strip()
                
                parsed_entries.append({
                    'dates': entry.get('dates', ''),
                    'title': title,
                    'company': company
                })
        
        return parsed_entries
    
    def extract_education(self, text: str) -> Dict[str, Any]:
        """Extract education information"""
        education_data = {
            'entries': [],
            'highest': '',
            'degrees': [],
            'institutions': []
        }
        
        # Common education keywords
        education_keywords = [
            'university', 'college', 'institute', 'school',
            'bachelor', 'master', 'phd', 'doctorate',
            'degree', 'diploma', 'certificate', 'course'
        ]
        
        lines = text.split('\n')
        entries = []
        
        for i, line in enumerate(lines):
            line_lower = line.lower()
            
            # Check if line contains education keywords
            if any(keyword in line_lower for keyword in education_keywords):
                entry = {'text': line.strip()}
                
                # Try to extract degree and institution
                parts = re.split(r'\s{2,}|\t|,', line.strip())
                if len(parts) >= 2:
                    entry['degree'] = parts[0].strip()
                    entry['institution'] = ' '.join(parts[1:]).strip()
                
                entries.append(entry)
        
        education_data['entries'] = entries
        
        # Determine highest degree
        degree_hierarchy = {
            'phd': 5, 'doctorate': 5,
            'master': 4, 'ms': 4, 'mba': 4,
            'bachelor': 3, 'bs': 3, 'ba': 3,
            'associate': 2, 'diploma': 2,
            'high school': 1, 'school': 1
        }
        
        highest_level = 0
        highest_degree = ""
        
        for entry in entries:
            text_lower = entry.get('text', '').lower()
            
            for degree, level in degree_hierarchy.items():
                if degree in text_lower and level > highest_level:
                    highest_level = level
                    highest_degree = entry.get('text', '')
                    break
        
        education_data['highest'] = highest_degree
        
        # Extract lists of degrees and institutions
        degrees = []
        institutions = []
        
        for entry in entries:
            if 'degree' in entry:
                degrees.append(entry['degree'])
            if 'institution' in entry:
                institutions.append(entry['institution'])
        
        education_data['degrees'] = list(set(degrees))
        education_data['institutions'] = list(set(institutions))
        
        return education_data
    
    def extract_certifications(self, text: str) -> List[str]:
        """Extract certifications from text"""
        certifications = []
        
        # Common certification patterns
        patterns = [
            r'[A-Z]{2,}-?\d+',  # Like AWS-SAA, PMP-001
            r'[A-Z]{2,}\s+Certified',  # Like AWS Certified
            r'Certified\s+[A-Z][a-z]+',  # Like Certified Developer
        ]
        
        lines = text.split('\n')
        
        for line in lines:
            line_lower = line.lower()
            
            # Check for certification keywords
            cert_keywords = ['certified', 'certification', 'certificate', 'license']
            
            if any(keyword in line_lower for keyword in cert_keywords):
                # Check patterns
                for pattern in patterns:
                    matches = re.findall(pattern, line)
                    if matches:
                        certifications.extend(matches)
                
                # If no pattern match but has keyword, add the line
                if not certifications and line.strip():
                    certifications.append(line.strip())
        
        return list(set(certifications))  # Remove duplicates
    
    def extract_languages(self, text: str) -> List[str]:
        """Extract programming and natural languages"""
        languages = []
        
        # Programming languages (from skill database)
        prog_langs = self.skill_database['programming_languages']
        
        # Natural languages (common ones)
        natural_langs = [
            'english', 'spanish', 'french', 'german', 'chinese',
            'hindi', 'arabic', 'portuguese', 'russian', 'japanese',
            'italian', 'korean', 'dutch', 'turkish'
        ]
        
        text_lower = text.lower()
        
        # Extract programming languages
        for lang in prog_langs:
            pattern = r'\b' + re.escape(lang) + r'\b'
            if re.search(pattern, text_lower):
                languages.append(lang)
        
        # Extract natural languages
        for lang in natural_langs:
            pattern = r'\b' + re.escape(lang) + r'\b'
            if re.search(pattern, text_lower):
                languages.append(lang.capitalize())
        
        return languages
    
    def process_resume(self, resume_text: str) -> Dict[str, Any]:
        """Main method to process resume text and extract all information"""
        
        # Extract all components
        skills = self.extract_skills(resume_text)
        experience = self.extract_experience(resume_text)
        education = self.extract_education(resume_text)
        certifications = self.extract_certifications(resume_text)
        languages = self.extract_languages(resume_text)
        
        # Calculate skill statistics
        skill_categories = {}
        for skill in skills:
            category = skill['category']
            if category not in skill_categories:
                skill_categories[category] = 0
            skill_categories[category] += 1
        
        # Sort skills by confidence
        skills_sorted = sorted(skills, key=lambda x: x['confidence'], reverse=True)
        
        return {
            'skills': [skill['name'] for skill in skills_sorted],  # Just names for compatibility
            'skills_detailed': skills_sorted,  # Detailed skill info
            'total_skills': len(skills),
            'skill_categories': skill_categories,
            'experience': experience,
            'education': education,
            'certifications': certifications,
            'languages': languages,
            'summary': {
                'has_skills': len(skills) > 0,
                'has_experience': experience['total_years'] > 0,
                'has_education': len(education['entries']) > 0,
                'skill_count': len(skills),
                'experience_years': experience['total_years']
            }
        }


# For backward compatibility
NLPProcessor = NLPProcessor