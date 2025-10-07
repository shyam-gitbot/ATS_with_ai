
---

## 🧠 **System / Project Context: “ATS Checker (MERN + Python Hybrid)”**

### 🎯 **Goal**

Build and deploy a **Resume ATS Checker web app** that analyzes resumes against job descriptions and provides an **ATS score + AI-driven feedback**.

The app uses:

* **React (Frontend UI)**
* **Node.js + Express (Backend API Gateway & Controller)**
* **Python (AI Brain — resume parsing, text extraction, and Gemini API interaction)**
* **MongoDB (Data storage for reports)**
* **Vercel (Deployment)**
* **GitHub (Version control)**

---

### 🧩 **High-Level Architecture**

#### 1️⃣ Frontend (React)

* Built with **React + Vite** (or CRA).
* User inputs:

  * Resume file (PDF/DOCX)
  * Name
  * Job Description
  * Industry Type
  * Role Type (optional)
* Sends all data to the backend API (`/api/analyze`).
* Displays returned ATS analysis:

  * Score (0–100)
  * Feedback (list)
  * Missing keywords (tags)
  * Summary (paragraph)
* Displays previous results fetched from backend by unique hashed ID.

---

#### 2️⃣ Backend (Node.js + Express)

* Acts as **main API gateway and controller layer**.
* Handles routes:

  ```text
  POST /api/analyze  # Upload + forward to Python
  GET /api/result/:hash  # Fetch saved report
  ```
* Uses **Multer** for file uploads.
* Validates inputs, stores files temporarily.
* Calls **Python microservice API** (`/process_resume`) with JSON payload:

  ```json
  {
    "resumePath": "...",
    "jobDescription": "...",
    "industry": "...",
    "role": "...",
    "name": "..."
  }
  ```
* Receives JSON response from Python:

  ```json
  {
    "score": 85,
    "feedback": ["Add Docker experience", "Highlight teamwork"],
    "missing_keywords": ["Redis", "Kubernetes"],
    "summary": "Strong backend candidate with Python skills."
  }
  ```
* Stores result in MongoDB with a **unique hashed ID** (instead of plain `_id`).
* Returns the hashed ID + analysis to frontend.

---

#### 3️⃣ Python Microservice (Flask or FastAPI)

* Endpoint:

  ```text
  POST /process_resume
  ```
* Tasks:

  1. Receive resume and metadata.
  2. Extract text from resume:

     * Use `pdfplumber` or `PyMuPDF` for PDF.
     * Use `docx2txt` for DOCX.
  3. Prepare and send a prompt to **Gemini API**:

     ```python
     prompt = f"""
     You are an ATS evaluator.
     Evaluate this resume for the given job description and return a structured JSON:
     {{
       "score": int (0–100),
       "feedback": [list of textual suggestions],
       "missing_keywords": [list of missing skills],
       "summary": "short paragraph"
     }}
     Job Description: {job_description}
     Industry: {industry}
     Resume Text: {resume_text}
     """
     ```
  4. Parse Gemini response → return JSON back to Node.

---

#### 4️⃣ Database (MongoDB)

Each record:

```json
{
  "_id": "ObjectId('...')",
  "hashId": "custom_hashed_uid",
  "userName": "John Doe",
  "industry": "Software",
  "role": "Backend Developer",
  "jobDescription": "...",
  "atsResult": {
    "score": 85,
    "feedback": ["Add Docker experience"],
    "missing_keywords": ["Redis", "Kubernetes"],
    "summary": "Good match for backend roles."
  },
  "createdAt": "2025-10-07T12:00:00Z"
}
```

---

#### 5️⃣ Deployment Setup

| Component                  | Platform                                 | Notes                                |
| -------------------------- | ---------------------------------------- | ------------------------------------ |
| **Frontend (React)**       | **Vercel**                               | Auto-deploy from GitHub              |
| **Backend (Node)**         | **Vercel / Render / Railway**            | Handles requests, forwards to Python |
| **Python (Flask/FastAPI)** | **Render / Railway / HuggingFace Space** | Must be publicly accessible          |
| **Database (MongoDB)**     | **MongoDB Atlas**                        | Free tier fine                       |
| **Version Control**        | **GitHub**                               | CI/CD via Vercel                     |

---

### 🔐 **Security & Best Practices**

* Use `.env` for all secrets (Gemini API key, Mongo URI, etc.)
* Never expose keys to frontend.
* Validate uploaded files (Multer: max size, file type).
* Auto-delete temp resumes post-processing.
* Use CORS properly (allow only frontend origin).
* Hash `_id` before sharing — using `crypto` in Node.
* Sanitize text before sending to AI API (avoid sensitive data).
* Avoid saving resume files in DB — store only text or delete after upload.
* Use HTTPS endpoints between Node ↔ Python.

---

### ⚙️ **Tech Stack Summary**

| Layer           | Tech                                      |
| --------------- | ----------------------------------------- |
| Frontend        | React + Vite + Tailwind (optional)        |
| Backend         | Node.js + Express                         |
| AI Engine       | Python + Flask + Gemini API               |
| Database        | MongoDB (Atlas)                           |
| Deployment      | Vercel (Frontend & Node), Render (Python) |
| Version Control | GitHub                                    |
| Authentication  | None (optional future addition)           |

---

### 💡 **Future Enhancements**

* Add login & user dashboard (JWT auth)
* Allow multiple resumes per user
* Resume improvement suggestions (AI rewriting)
* Save previous analysis history
* Display keyword match heatmap
* Export report as PDF

---

### 🪄 **Key Principle**

> Node handles API routing, Python handles intelligence.
> React provides the user interface, Mongo stores insights.
> Vercel + Render make it all publicly accessible.

---