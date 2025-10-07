const express = require('express');
const cors = require('cors');
const multer = require('multer');
const axios = require('axios');
const mongoose = require('mongoose');
const crypto = require('crypto');
const FormData = require('form-data');
const fs = require('fs');
require('dotenv').config();

const app = express();

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// MongoDB Connection
mongoose.connect(process.env.MONGODB_URI)
  .then(() => console.log('✅ MongoDB Connected'))
  .catch(err => console.error('❌ MongoDB Connection Error:', err));

// MongoDB Schema
const atsResultSchema = new mongoose.Schema({
  hashId: { type: String, required: true, unique: true, index: true },
  userName: { type: String, required: true },
  industry: { type: String, required: true },
  role: { type: String },
  jobDescription: { type: String, required: true },
  atsResult: {
    score: { type: Number, required: true },
    feedback: [String],
    missing_keywords: [String],
    summary: String
  },
  createdAt: { type: Date, default: Date.now }
});

const ATSResult = mongoose.model('ATSResult', atsResultSchema);

// Multer configuration for file upload
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, 'uploads/');
  },
  filename: (req, file, cb) => {
    const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9);
    cb(null, uniqueSuffix + '-' + file.originalname);
  }
});

const upload = multer({
  storage: storage,
  limits: { fileSize: 5 * 1024 * 1024 }, // 5MB
  fileFilter: (req, file, cb) => {
    const allowedTypes = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'];
    if (allowedTypes.includes(file.mimetype)) {
      cb(null, true);
    } else {
      cb(new Error('Invalid file type. Only PDF and DOCX allowed'));
    }
  }
});

// Create uploads directory if it doesn't exist
if (!fs.existsSync('uploads')) {
  fs.mkdirSync('uploads');
}

// Generate unique hash ID
function generateHashId() {
  return crypto.randomBytes(16).toString('hex');
}

// Routes

// Health check
app.get('/api/health', (req, res) => {
  res.json({ 
    status: 'healthy', 
    service: 'ATS Node.js Backend',
    python_service: process.env.PYTHON_SERVICE_URL 
  });
});

// Main analyze endpoint
app.post('/api/analyze', upload.single('resume'), async (req, res) => {
  let uploadedFilePath = null;

  try {
    // Validate file upload
    if (!req.file) {
      return res.status(400).json({ error: 'No resume file provided' });
    }

    uploadedFilePath = req.file.path;

    // Extract form data
    const { name, jobDescription, industry, role } = req.body;

    // Validate required fields
    if (!name || !jobDescription || !industry) {
      return res.status(400).json({ 
        error: 'Missing required fields: name, jobDescription, industry' 
      });
    }

    console.log('Sending request to Python service...');

    // Prepare FormData for Python service
    const formData = new FormData();
    formData.append('resume', fs.createReadStream(uploadedFilePath));
    formData.append('name', name);
    formData.append('jobDescription', jobDescription);
    formData.append('industry', industry);
    formData.append('role', role || '');

    // Call Python microservice
    const pythonResponse = await axios.post(
      `${process.env.PYTHON_SERVICE_URL}/process_resume`,
      formData,
      {
        headers: {
          ...formData.getHeaders()
        },
        timeout: 30000 // 30 seconds
      }
    );

    console.log('Received response from Python service');

    if (!pythonResponse.data.success) {
      throw new Error(pythonResponse.data.error || 'Python service failed');
    }

    const analysisData = pythonResponse.data.data;

    // Generate unique hash ID
    const hashId = generateHashId();

    // Save to MongoDB
    const atsRecord = new ATSResult({
      hashId,
      userName: name,
      industry,
      role: role || '',
      jobDescription,
      atsResult: analysisData
    });

    await atsRecord.save();

    console.log(`✅ Saved to MongoDB with hashId: ${hashId}`);

    // Return response
    res.json({
      success: true,
      hashId,
      result: analysisData,
      message: 'Resume analyzed successfully'
    });

  } catch (error) {
    console.error('❌ Error:', error.message);
    
    if (error.code === 'ECONNREFUSED') {
      return res.status(503).json({ 
        error: 'Python service unavailable. Please ensure it is running.' 
      });
    }

    if (error.response) {
      return res.status(error.response.status).json({ 
        error: error.response.data.error || 'Python service error' 
      });
    }

    res.status(500).json({ 
      error: error.message || 'Internal server error' 
    });
    
// Clean up uploaded file   
  } finally {
    if (uploadedFilePath && fs.existsSync(uploadedFilePath)) {
      fs.unlinkSync(uploadedFilePath);
      console.log('Cleaned up temporary file');
    }
  }
});

// Get result by hash ID
app.get('/api/result/:hashId', async (req, res) => {
  try {
    const { hashId } = req.params;

    const result = await ATSResult.findOne({ hashId });

    if (!result) {
      return res.status(404).json({ error: 'Result not found' });
    }

    res.json({
      success: true,
      data: {
        userName: result.userName,
        industry: result.industry,
        role: result.role,
        jobDescription: result.jobDescription,
        atsResult: result.atsResult,
        createdAt: result.createdAt
      }
    });

  } catch (error) {
    console.error('❌ Error fetching result:', error);
    res.status(500).json({ error: 'Failed to fetch result' });
  }
});

// Get all results (optional - for admin/testing)
app.get('/api/results', async (req, res) => {
  try {
    const limit = parseInt(req.query.limit) || 10;
    const results = await ATSResult.find()
      .sort({ createdAt: -1 })
      .limit(limit)
      .select('-_id hashId userName industry role atsResult.score createdAt');

    res.json({
      success: true,
      count: results.length,
      data: results
    });

  } catch (error) {
    console.error('❌ Error fetching results:', error);
    res.status(500).json({ error: 'Failed to fetch results' });
  }
});

// Error handlers
app.use((err, req, res, next) => {
  if (err instanceof multer.MulterError) {
    if (err.code === 'LIMIT_FILE_SIZE') {
      return res.status(413).json({ error: 'File too large. Maximum size is 5MB' });
    }
    return res.status(400).json({ error: err.message });
  }
  
  if (err) {
    return res.status(400).json({ error: err.message });
  }
  
  next();
});

// Start server
const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
  console.log(`🚀 Server running on http://localhost:${PORT}`);
  console.log(`📊 API Endpoints:`);
  console.log(`   POST /api/analyze - Upload and analyze resume`);
  console.log(`   GET  /api/result/:hashId - Get saved result`);
  console.log(`   GET  /api/results - Get all results`);
  console.log(`   GET  /api/health - Health check`);
});