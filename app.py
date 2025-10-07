from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from google import genai
from dotenv import load_dotenv
import pdfplumber
import docx2txt
import json
from werkzeug.utils import secure_filename
import tempfile

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)  # Enable CORS for Node.js backend

# Verify API key is loaded
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
client = genai.Client(api_key=GEMINI_API_KEY)
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in environment variables!")

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(file_path):
    """Extract text from PDF using pdfplumber"""
    try:
        with pdfplumber.open(file_path) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() or ""
        return text.strip()
    except Exception as e:
        raise Exception(f"PDF extraction failed: {str(e)}")

def extract_text_from_docx(file_path):
    """Extract text from DOCX using docx2txt"""
    try:
        text = docx2txt.process(file_path)
        return text.strip()
    except Exception as e:
        raise Exception(f"DOCX extraction failed: {str(e)}")

def extract_resume_text(file_path):
    """Route to appropriate extractor based on file extension"""
    ext = file_path.rsplit('.', 1)[1].lower()
    
    if ext == 'pdf':
        return extract_text_from_pdf(file_path)
    elif ext in ['docx', 'doc']:
        return extract_text_from_docx(file_path)
    else:
        raise Exception("Unsupported file format")

def analyze_with_gemini(resume_text, job_description, industry, role, name):
    """Send resume to Gemini API for ATS analysis"""
    
    prompt = f"""You are an expert ATS (Applicant Tracking System) evaluator and career consultant.

Analyze the following resume against the job description and provide a comprehensive ATS evaluation.

**Candidate Name:** {name}
**Industry:** {industry}
**Target Role:** {role if role else 'Not specified'}

**Job Description:**
{job_description}

**Resume Text:**
{resume_text}

Provide your analysis in **strict JSON format only** (no markdown, no extra text):

{{
  "score": <integer between 0-100>,
  "feedback": [
    "<actionable suggestion 1>",
    "<actionable suggestion 2>",
    "<actionable suggestion 3>"
  ],
  "missing_keywords": [
    "<keyword1>",
    "<keyword2>",
    "<keyword3>"
  ],
  "summary": "<2-3 sentence professional summary of the candidate's fit>"
}}

**Evaluation Criteria:**
- Keyword matching (skills, tools, technologies)
- Experience relevance
- Format and structure
- Industry-specific terminology
- Quantifiable achievements
- Role alignment

Return ONLY valid JSON, nothing else."""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents =prompt
        )
        result_text = response.text.strip()
        
        # Clean potential markdown code blocks
        result_text = result_text[8:-4]
        
        result_text = result_text.strip()
        
        # Parse JSON
        analysis = json.loads(result_text)
        
        # Validate structure
        required_keys = ['score', 'feedback', 'missing_keywords', 'summary']
        if not all(key in analysis for key in required_keys):
            raise ValueError("Missing required keys in response")
        
        # Ensure score is in range
        analysis['score'] = max(0, min(100, int(analysis['score'])))
        
        return analysis
        
    except json.JSONDecodeError as e:
        print(f"JSON Parse Error: {e}")
        print(f"Raw response: {result_text}")
        # Return fallback response
        return {
            "score": 50,
            "feedback": ["Unable to parse AI response. Please try again."],
            "missing_keywords": [],
            "summary": "Analysis could not be completed due to parsing error."
        }
    except Exception as e:
        print(f"Gemini API Error: {e}")
        raise Exception(f"AI analysis failed: {str(e)}")

@app.route('/', methods=['GET'])
def home():
    """Root endpoint - API documentation"""
    return jsonify({
        "service": "ATS Python Microservice",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health [GET]",
            "process_resume": "/process_resume [POST]"
        },
        "usage": {
            "method": "POST",
            "endpoint": "/process_resume",
            "content_type": "multipart/form-data",
            "required_fields": {
                "resume": "file (PDF/DOCX)",
                "name": "string",
                "jobDescription": "string",
                "industry": "string",
                "role": "string (optional)"
            }
        }
    }), 200

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "service": "ATS Python Microservice"}), 200

@app.route('/process_resume', methods=['POST'])
def process_resume():
    """Main endpoint to process resume and return ATS analysis"""
    
    try:
        # Check if file is present
        if 'resume' not in request.files:
            return jsonify({"error": "No resume file provided"}), 400
        
        file = request.files['resume']
        
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        if not allowed_file(file.filename):
            return jsonify({"error": "Invalid file type. Only PDF and DOCX allowed"}), 400
        
        # Get form data
        job_description = request.form.get('jobDescription', '').strip()
        industry = request.form.get('industry', '').strip()
        role = request.form.get('role', '').strip()
        name = request.form.get('name', '').strip()
        
        # Validate required fields
        if not job_description:
            return jsonify({"error": "Job description is required"}), 400
        
        if not industry:
            return jsonify({"error": "Industry is required"}), 400
        
        if not name:
            return jsonify({"error": "Name is required"}), 400
        
        # Save file temporarily
        filename = secure_filename(file.filename)
        temp_dir = tempfile.gettempdir()
        temp_path = os.path.join(temp_dir, filename)
        
        file.save(temp_path)
        
        try:
            # Extract text from resume
            resume_text = extract_resume_text(temp_path)
            
            if not resume_text or len(resume_text) < 50:
                return jsonify({"error": "Resume text extraction failed or resume is too short"}), 400
            
            # Analyze with Gemini
            analysis = analyze_with_gemini(
                resume_text=resume_text,
                job_description=job_description,
                industry=industry,
                role=role,
                name=name
            )
            
            return jsonify({
                "success": True,
                "data": analysis
            }), 200
            
        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
    
    except Exception as e:
        print(f"Error processing resume: {str(e)}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({"error": "File too large. Maximum size is 5MB"}), 413

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)