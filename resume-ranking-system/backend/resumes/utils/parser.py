import os
import re
import pdfplumber
from docx import Document
import textract
from typing import Dict, List, Optional, Tuple
import magic
import tempfile


class ResumeParser:
    """Parse resume files (PDF, DOCX) and extract text and metadata"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.file_type = self._detect_file_type()
        self.raw_text = ""
        self.metadata = {}
    
    def _detect_file_type(self) -> str:
        """Detect file type using magic or file extension"""
        try:
            # Try magic for accurate detection
            mime = magic.Magic(mime=True)
            mime_type = mime.from_file(self.file_path)
            
            if 'pdf' in mime_type:
                return 'pdf'
            elif 'wordprocessingml' in mime_type or 'msword' in mime_type:
                return 'docx'
            elif 'text/plain' in mime_type:
                return 'txt'
        except:
            pass
        
        # Fallback to file extension
        ext = os.path.splitext(self.file_path)[1].lower()
        if ext == '.pdf':
            return 'pdf'
        elif ext in ['.docx', '.doc']:
            return 'docx'
        elif ext == '.txt':
            return 'txt'
        else:
            raise ValueError(f"Unsupported file type: {ext}")
    
    def extract_text_from_pdf(self) -> str:
        """Extract text from PDF file"""
        text = ""
        try:
            with pdfplumber.open(self.file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            # If pdfplumber fails or returns little text, try textract
            if len(text.strip()) < 100:
                text = textract.process(self.file_path).decode('utf-8', errors='ignore')
        
        except Exception as e:
            # Fallback to textract
            try:
                text = textract.process(self.file_path).decode('utf-8', errors='ignore')
            except Exception as texterr:
                raise Exception(f"Failed to parse PDF: {str(e)}, {str(texterr)}")
        
        return text.strip()
    
    def extract_text_from_docx(self) -> str:
        """Extract text from DOCX file"""
        text = ""
        try:
            doc = Document(self.file_path)
            
            # Extract text from paragraphs
            paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
            text = "\n".join(paragraphs)
            
            # Extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text += "\n" + " | ".join(row_text)
        
        except Exception as e:
            # Fallback to textract
            try:
                text = textract.process(self.file_path).decode('utf-8', errors='ignore')
            except Exception as texterr:
                raise Exception(f"Failed to parse DOCX: {str(e)}, {str(texterr)}")
        
        return text.strip()
    
    def extract_text_from_txt(self) -> str:
        """Extract text from TXT file"""
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                text = f.read()
        except UnicodeDecodeError:
            try:
                with open(self.file_path, 'r', encoding='latin-1') as f:
                    text = f.read()
            except Exception as e:
                raise Exception(f"Failed to read TXT file: {str(e)}")
        
        return text.strip()
    
    def extract_text(self) -> str:
        """Main method to extract text based on file type"""
        if self.file_type == 'pdf':
            self.raw_text = self.extract_text_from_pdf()
        elif self.file_type == 'docx':
            self.raw_text = self.extract_text_from_docx()
        elif self.file_type == 'txt':
            self.raw_text = self.extract_text_from_txt()
        else:
            raise ValueError(f"Unsupported file type: {self.file_type}")
        
        return self.raw_text
    
    def extract_contact_info(self) -> Dict[str, str]:
        """Extract contact information from resume text"""
        contact_info = {
            'name': '',
            'email': '',
            'phone': '',
            'linkedin': '',
            'github': '',
            'portfolio': ''
        }
        
        if not self.raw_text:
            self.extract_text()
        
        text = self.raw_text
        
        # Extract email
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        emails = re.findall(email_pattern, text)
        if emails:
            contact_info['email'] = emails[0]
        
        # Extract phone numbers
        phone_patterns = [
            r'\+\d{1,3}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,9}',  # International
            r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # US/Canada
            r'\d{3}[-.\s]?\d{3}[-.\s]?\d{4}',
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text)
            if phones:
                contact_info['phone'] = phones[0].strip()
                break
        
        # Extract name (simplified - usually at the top)
        lines = text.split('\n')
        for line in lines[:10]:  # Check first 10 lines
            line = line.strip()
            if line and len(line.split()) >= 2 and len(line.split()) <= 4:
                # Check if line looks like a name (no email, phone, or URLs)
                if not re.search(email_pattern, line) and not re.search(r'\d', line):
                    contact_info['name'] = line
                    break
        
        # Extract LinkedIn profile
        linkedin_patterns = [
            r'linkedin\.com/in/[a-zA-Z0-9-]+',
            r'linkedin\.com/company/[a-zA-Z0-9-]+',
        ]
        
        for pattern in linkedin_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                contact_info['linkedin'] = f"https://{matches[0]}"
                break
        
        # Extract GitHub profile
        github_pattern = r'github\.com/[a-zA-Z0-9-]+'
        github_matches = re.findall(github_pattern, text, re.IGNORECASE)
        if github_matches:
            contact_info['github'] = f"https://{github_matches[0]}"
        
        # Extract portfolio/website
        url_pattern = r'(?:https?://)?(?:www\.)?[a-zA-Z0-9-]+\.[a-zA-Z]{2,}(?:/\S*)?'
        urls = re.findall(url_pattern, text)
        for url in urls:
            if 'linkedin' not in url and 'github' not in url:
                if not url.startswith('http'):
                    url = 'https://' + url
                contact_info['portfolio'] = url
                break
        
        return contact_info
    
    def parse_sections(self) -> Dict[str, List[str]]:
        """Parse resume into sections"""
        if not self.raw_text:
            self.extract_text()
        
        sections = {
            'contact': [],
            'summary': [],
            'experience': [],
            'education': [],
            'skills': [],
            'projects': [],
            'certifications': [],
            'awards': [],
            'other': []
        }
        
        text = self.raw_text
        lines = text.split('\n')
        
        current_section = 'other'
        section_keywords = {
            'contact': ['contact', 'address', 'phone', 'email', 'linkedin'],
            'summary': ['summary', 'objective', 'profile', 'about'],
            'experience': ['experience', 'employment', 'work history', 'career'],
            'education': ['education', 'academic', 'university', 'college', 'degree'],
            'skills': ['skills', 'technical skills', 'competencies', 'expertise'],
            'projects': ['projects', 'portfolio', 'works'],
            'certifications': ['certifications', 'certificates', 'licenses'],
            'awards': ['awards', 'honors', 'achievements']
        }
        
        for line in lines:
            line_lower = line.strip().lower()
            
            # Check if this line starts a new section
            for section, keywords in section_keywords.items():
                if any(keyword in line_lower for keyword in keywords):
                    current_section = section
                    break
            
            # Add line to current section (if it's not empty)
            if line.strip():
                sections[current_section].append(line.strip())
        
        return sections
    
    def estimate_experience_years(self) -> float:
        """Estimate total years of experience from resume text"""
        if not self.raw_text:
            self.extract_text()
        
        text = self.raw_text.lower()
        
        # Common patterns for experience duration
        patterns = [
            r'(\d+)\+?\s*years?\s*(?:of)?\s*(?:professional|work|relevant|total)?\s*experience',
            r'experience.*?(\d+)\+?\s*years',
            r'(\d+)\s*(?:year|yr)s?.*?experience',
            r'(\d+)\s*-\s*(\d+)\s*years',
        ]
        
        max_years = 0
        
        for pattern in patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                if match.lastindex == 1:
                    years = float(match.group(1))
                elif match.lastindex == 2:
                    # Take the higher end of range
                    years = float(match.group(2))
                else:
                    continue
                
                max_years = max(max_years, years)
        
        return max_years
    
    def parse(self) -> Dict[str, any]:
        """Main parse method - extract all information from resume"""
        
        # Extract raw text
        raw_text = self.extract_text()
        
        # Extract contact info
        contact_info = self.extract_contact_info()
        
        # Parse sections
        sections = self.parse_sections()
        
        # Estimate experience
        experience_years = self.estimate_experience_years()
        
        return {
            'raw_text': raw_text,
            'name': contact_info['name'],
            'email': contact_info['email'],
            'phone': contact_info['phone'],
            'linkedin': contact_info['linkedin'],
            'github': contact_info['github'],
            'portfolio': contact_info['portfolio'],
            'sections': sections,
            'estimated_experience_years': experience_years,
            'file_type': self.file_type,
            'file_size': os.path.getsize(self.file_path) if os.path.exists(self.file_path) else 0
        }


class ResumeFileParser:
    """Utility class for handling resume files in memory or temporary storage"""
    
    @staticmethod
    def parse_uploaded_file(uploaded_file) -> Dict[str, any]:
        """Parse an uploaded file object (Django FileField)"""
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp_file:
            # Write uploaded file to temp file
            for chunk in uploaded_file.chunks():
                tmp_file.write(chunk)
            tmp_file_path = tmp_file.name
        
        try:
            # Parse the temporary file
            parser = ResumeParser(tmp_file_path)
            result = parser.parse()
            
            # Add original filename
            result['original_filename'] = uploaded_file.name
            
            return result
        
        finally:
            # Clean up temporary file
            try:
                os.unlink(tmp_file_path)
            except:
                pass
    
    @staticmethod
    def extract_text_only(uploaded_file) -> str:
        """Extract only text from uploaded file (quick method)"""
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp_file:
            for chunk in uploaded_file.chunks():
                tmp_file.write(chunk)
            tmp_file_path = tmp_file.name
        
        try:
            parser = ResumeParser(tmp_file_path)
            text = parser.extract_text()
            return text
        
        finally:
            try:
                os.unlink(tmp_file_path)
            except:
                pass


# For backward compatibility
ResumeFileParser = ResumeParser