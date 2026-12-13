# 🛡️ VoiceShield AI
### AI-Powered Voice Deepfake Detection & Fraud Risk Analysis

**Detect suspicious synthetic voices. Assess risk. Strengthen voice security.**

VoiceShield AI is an AI-powered voice security project designed to identify potentially AI-generated or manipulated audio and support safer voice interactions.

[![Python](https://img.shields.io/badge/Python-3.13-blue?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-Deep%20Learning-ee4c2c?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-Frontend-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![MongoDB](https://img.shields.io/badge/MongoDB-Database-47A248?style=for-the-badge&logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![Hugging Face](https://img.shields.io/badge/Hugging%20Face-Transformers-yellow?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/)

[![Smart India Hackathon](https://img.shields.io/badge/SIH-2026-orange?style=for-the-badge)](https://www.sih.gov.in/)
[![Problem Statement](https://img.shields.io/badge/Problem%20Statement-SIH26104-blue?style=for-the-badge)](https://www.sih.gov.in/)

---

## 📌 Table of Contents

- [Overview](#-overview)
- [Problem Statement](#-problem-statement)
- [Project Objectives](#-project-objectives)
- [Key Modules](#-key-modules)
- [System Architecture](#-system-architecture)
- [Processing Workflow](#-processing-workflow)
- [AI Model](#-ai-model)
- [Technology Stack](#-technology-stack)
- [Repository Structure](#-repository-structure)
- [Getting Started](#-getting-started)
- [Running the Application](#-running-the-application)
- [Testing the AI Model](#-testing-the-ai-model)
- [Privacy & Security](#-privacy--security-principles)
- [Project Roadmap](#-project-roadmap)
- [Contributing](#-contributing)
- [About the Developer](#-about-the-developer)

---

## 📌 Overview

**VoiceShield AI** is an AI-driven voice security project developed for **Smart India Hackathon 2026 – Problem Statement SIH26104**.

With the increasing accessibility of Generative AI and voice-cloning technologies, attackers can create synthetic speech that imitates real individuals. Such technology can potentially be misused for:

- Voice impersonation and identity fraud.
- AI-generated voice scams.
- Social engineering attacks.
- Unauthorized voice cloning.
- Suspicious audio communications.

VoiceShield AI explores a layered approach to identifying suspicious audio through machine learning, audio preprocessing, deepfake classification, and contextual risk analysis.

The system is designed with a modular architecture that combines an AI engine, FastAPI backend, MongoDB database, real-time communication layer, and React-based frontend.

**Project Status:** Under Active Development.

The candidate deepfake classification model has been downloaded and loaded successfully. End-to-end audio inference, model evaluation, and complete application integration are still being developed and validated.

## 🎯 Problem Statement

AI-generated speech and voice-cloning technologies introduce new security challenges in digital communication.

Traditional fraud detection systems often depend on phone numbers, known spam patterns, or previously reported incidents. These methods may not identify suspicious communication when attackers use newly generated or impersonated voices.

VoiceShield AI aims to explore how artificial intelligence and contextual risk signals can help identify potentially manipulated audio and provide additional security insights.

## 💡 Project Objectives

- Detect potentially AI-generated and manipulated voice recordings.
- Develop an audio preprocessing pipeline for machine learning.
- Integrate pretrained deepfake audio classification models.
- Build a modular backend using FastAPI.
- Store application data using MongoDB.
- Develop a risk analysis engine for suspicious audio assessment.
- Explore consent-based speaker verification.
- Support real-time audio processing through WebSockets.
- Develop an interactive React-based dashboard.
- Implement privacy-conscious handling of audio and user information.

## ⚙️ Key Modules

| Module | Responsibility |
|---|---|
| AI Engine | Audio classification and deepfake model inference |
| Audio Preprocessing | Audio loading, validation, and preparation |
| Backend API | FastAPI endpoints, authentication, and application services |
| Risk Engine | Risk assessment using available analysis signals |
| Real-Time Module | WebSocket communication and real-time processing foundation |
| Frontend | React-based user interface and dashboard |
| Database | MongoDB-based application data management |
| Security | Authentication, environment configuration, and privacy |
| Documentation | Architecture, development notes, and project documentation |

These modules describe the intended system architecture; not every capability is fully implemented or validated yet.

## 🏗️ System Architecture

VoiceShield AI follows a modular architecture in which different components handle audio processing, AI inference, risk analysis, backend communication, and user interaction.

### Architecture Diagram

```mermaid
flowchart TD
    A[Audio Input] --> B[Audio Validation]
    B --> C[Audio Preprocessing]
    C --> D[AI Engine]
    D --> E[Deepfake Classification]
    E --> F[Analysis Result]

    F --> G[Risk Engine]
    H[Contextual Signals] --> G

    G --> I[Risk Assessment]
    I --> J[FastAPI Backend]

    J <--> K[(MongoDB)]
    J --> L[React Frontend]

    M[WebSocket Layer] <--> J
```

### Processing Workflow

1. **Audio Input** – The user provides an audio recording for analysis.
2. **Audio Validation** – The system checks whether the submitted audio can be processed.
3. **Preprocessing** – Audio data is prepared according to the model's expected input format.
4. **AI Analysis** – The deepfake classification model evaluates the recording.
5. **Risk Assessment** – Available AI and contextual signals can be combined.
6. **Backend Processing** – FastAPI manages application requests and analysis responses.
7. **Database Management** – MongoDB supports application data storage.
8. **Dashboard** – The React frontend presents available analysis results.

The complete end-to-end workflow is still being integrated and tested.

## 🤖 AI Model

VoiceShield AI currently explores a pretrained audio classification model available through Hugging Face.

### Candidate Model

| Property | Details |
|---|---|
| Model | `Vansh180/deepfake-audio-wav2vec2` |
| Model Platform | Hugging Face |
| Model Architecture | Wav2Vec2 |
| Task | Audio Classification |
| Classification Labels | Real / Fake |
| Deep Learning Framework | PyTorch |
| Model Integration | Hugging Face Transformers |
| Audio Processing | SoundFile and NumPy |
| Runtime | CPU inference configured in development |

**Model Repository:** [Vansh180/deepfake-audio-wav2vec2](https://huggingface.co/Vansh180/deepfake-audio-wav2vec2)

### AI Model Workflow

- Load the pretrained audio classification model.
- Read the supplied audio recording.
- Prepare the audio for model inference.
- Generate classification scores.
- Interpret the available classification output.
- Return the analysis result for further processing.

### Important Model Considerations

- Loading a model does not establish its detection accuracy.
- Model scores should not automatically be interpreted as calibrated probabilities.
- Model performance must be evaluated using labelled genuine and synthetic recordings.
- False-positive and false-negative rates must be measured.
- Speaker verification and scam-intent detection are separate capabilities and are not provided by the current real/fake classifier.

## 🧰 Technology Stack

| Category | Technologies |
|---|---|
| Programming Languages | Python, JavaScript |
| AI / Deep Learning | PyTorch, Hugging Face Transformers |
| Audio Processing | SoundFile, NumPy |
| Backend Framework | FastAPI |
| Backend Server | Uvicorn |
| Frontend | React.js, Vite |
| Database | MongoDB |
| Real-Time Communication | WebSockets |
| Authentication | JWT-based authentication foundation |
| API Documentation | Swagger UI, ReDoc |
| Development Environment | Visual Studio Code |
| Version Control | Git and GitHub |
| Model Platform | Hugging Face |

## 📂 Repository Structure

The repository follows a modular structure to separate AI development, backend services, frontend development, risk analysis, and security-related components.

```text
VoiceShield-AI/
│
├── .vscode/
│
├── VoiceShield-AI/
│
├── ai-engine/
│   ├── checkpoints/
│   ├── configs/
│   ├── datasets/
│   ├── features/
│   │
│   ├── inference/
│   │   ├── predict.py
│   │   └── test_deepfake_model.py
│   │
│   ├── models/
│   │   ├── deepfake_detector/
│   │   └── scam_detection/
│   │
│   ├── preprocessing/
│   ├── tests/
│   ├── training/
│   └── requirements.txt
│
├── backend/
│   └── app/
│       ├── core/
│       ├── database/
│       ├── realtime/
│       ├── routes/
│       └── services/
│
├── deployment/
│
├── docs/
│
├── frontend/
│   └── src/
│
├── realtime/
│
├── risk-engine/
│
├── scripts/
│
├── security/
│
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

This is a high-level representation of the repository. Additional files and components may be added as development progresses.

## 🚀 Getting Started

Follow these instructions to set up VoiceShield AI locally.

### Prerequisites

Install the following tools before starting:

- Python 3.13
- Node.js and npm
- MongoDB Community Server or MongoDB Atlas
- Git
- Visual Studio Code or another suitable IDE
- Internet connection for the initial AI model download

### FFmpeg on Windows

FFmpeg is required to decode M4A files and is also used as a fallback for
compressed formats the installed SoundFile library cannot read. Install it
from PowerShell:

```powershell
winget install --id Gyan.FFmpeg.Shared --exact
```

Open a new PowerShell window and verify it is available on `PATH`:

```powershell
ffmpeg -version
```

If WinGet is unavailable, install a Windows FFmpeg build from
[ffmpeg.org](https://ffmpeg.org/download.html) and add its `bin` directory to
`PATH`.

### 1. Clone the Repository

```bash
git clone https://github.com/vaibhav708378/VoiceShield-AI.git
```

### 2. Navigate to the Project

```bash
cd VoiceShield-AI
```

### 3. Configure Environment Variables

Create a `.env` file inside the `backend` directory.

```env
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=voiceshield_ai
SECRET_KEY=your-long-random-secret-key
VOICE_AUDIO_CHUNK_SECONDS=10
VOICE_AUDIO_CHUNK_OVERLAP_SECONDS=2
```

The chunk settings control inference window size and overlap. Chunks must be at
least one second; the overlap must leave at least a one-second step.

For production environments, use a strong, unique secret key and secure database credentials.

**Important:** Never upload `.env` files, passwords, API keys, or private credentials to GitHub.

### 4. Create a Python Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 5. Install AI Engine Dependencies

```bash
python -m pip install -r .\ai-engine\requirements.txt
```

Install a compatible PyTorch build for your operating system and hardware using the official installation guide:

[PyTorch Installation](https://pytorch.org/get-started/locally/)

Install backend dependencies from `backend/requirements.txt` if the file is available and populated.

### 6. Install Frontend Dependencies

Open a separate terminal:

```bash
cd frontend
npm install
```

## ▶️ Running the Application

Run the backend and frontend in separate terminals.

### Terminal 1 – Start FastAPI Backend

From the repository root:

```bash
cd backend
python -m uvicorn app.main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

API Documentation:

```text
http://127.0.0.1:8000/docs
```

Alternative API Documentation:

```text
http://127.0.0.1:8000/redoc
```

### Terminal 2 – Start React Frontend

```bash
cd frontend
npm run dev
```

Open the local URL displayed in your terminal, commonly:

```text
http://localhost:5173
```

**Note:** Frontend API requests and WebSocket functionality require the backend to be running and correctly configured.

## 🧪 Testing the AI Model

VoiceShield AI provides scripts for checking model loading and experimenting with audio classification.

### 1. Test Model Loading

From the repository root:

```bash
python .\ai-engine\inference\test_deepfake_model.py
```

### 2. Run Audio Prediction

Provide the path to an existing audio file:

```bash
python .\ai-engine\inference\predict.py "D:\path\to\your\recording.wav"
```

Use a valid recording between 0.25 and 60 seconds and no larger than 50 MiB.
Inference uses overlapping chunks by default (10 seconds, with a 2-second
overlap); configure `VOICE_AUDIO_CHUNK_SECONDS` and
`VOICE_AUDIO_CHUNK_OVERLAP_SECONDS` to adjust the windowing.

### 3. Evaluate Model Performance

Before relying on predictions, evaluate the model using a labelled dataset containing genuine and synthetic speech.

Recommended evaluation metrics:

- Accuracy
- Precision
- Recall
- F1-Score
- Confusion Matrix
- False Positive Rate
- False Negative Rate
- Inference Latency

## 🔐 Privacy & Security Principles

VoiceShield AI is being developed with privacy and responsible AI as important design considerations.

Key principles include:

- Obtain informed consent before recording or analyzing someone's voice.
- Avoid retaining raw audio unless necessary and explicitly authorized.
- Protect authentication tokens and database credentials.
- Define clear data retention and deletion policies.
- Restrict access to audio recordings and analysis results.
- Validate uploaded audio files and enforce appropriate limits.
- Store sensitive configuration in environment variables.
- Treat AI predictions as decision-support information rather than definitive proof.

## 🗺️ Project Roadmap

VoiceShield AI is an actively developing project. The following roadmap outlines the major development goals.

### Development Progress

- [x] Establish the project architecture and modular structure.
- [x] Create the initial AI engine structure.
- [x] Download and load the candidate Wav2Vec2 model.
- [x] Establish the FastAPI backend foundation.
- [x] Develop the authentication foundation.
- [x] Establish the MongoDB integration.
- [ ] Complete reliable end-to-end audio inference.
- [ ] Build a labelled audio evaluation dataset.
- [ ] Benchmark deepfake detection performance.
- [ ] Integrate validated AI inference into backend services.
- [ ] Complete frontend-to-backend analysis integration.
- [ ] Implement real-time audio processing.
- [ ] Develop consent-based speaker verification.
- [ ] Explore contextual scam-intent detection.
- [ ] Implement explainable risk scoring.
- [ ] Complete privacy, security, and performance testing.

### Future Enhancements

1. Improve deepfake audio classification.
2. Support additional audio formats.
3. Develop a real-time audio analysis pipeline.
4. Introduce consent-based speaker verification.
5. Explore voice impersonation and scam detection.
6. Develop an explainable risk assessment system.
7. Improve dashboard analytics and user experience.
8. Explore a native Android application using Kotlin.

## 📈 Learning & Development Approach

The development of VoiceShield AI involves exploring and integrating multiple technologies.

My approach includes:

1. **Research** – Understand voice cloning, deepfake audio, and AI-based detection.
2. **Design** – Develop a modular system architecture.
3. **Develop** – Build individual AI, backend, frontend, and security components.
4. **Integrate** – Connect model inference with application services.
5. **Evaluate** – Test audio classification using labelled datasets.
6. **Optimize** – Improve performance, reliability, and maintainability.
7. **Secure** – Apply privacy-conscious data handling and authentication practices.

## 🤝 Contributing

VoiceShield AI is an ongoing development project. Suggestions, improvements, and constructive feedback are welcome.

If you would like to contribute:

1. Fork the repository.
2. Create a new feature branch.
3. Make your changes.
4. Add appropriate tests.
5. Commit your changes with a meaningful message.
6. Submit a pull request.

Please avoid committing private audio recordings, credentials, API keys, or personal information.

## 👨‍💻 About the Developer

**Vaibhav Patil**

Computer Science Engineering Student | Aspiring Software Developer | AI & Data Science Enthusiast

I am passionate about Artificial Intelligence, Machine Learning, Data Science, and software development.

VoiceShield AI represents my exploration of combining deep learning, audio processing, backend engineering, and responsible AI to address emerging voice-based security challenges.

### Connect With Me

- GitHub: [github.com/vaibhav708378](https://github.com/vaibhav708378)
- LinkedIn: [linkedin.com/in/vaibhav708378](https://linkedin.com/in/vaibhav708378)
- Portfolio: [vaibhavpatil70.vercel.app](https://vaibhavpatil70.vercel.app)

---

## ⚠️ Disclaimer

VoiceShield AI is an experimental development project. Audio classification results may be incorrect and can vary depending on speakers, languages, recording devices, audio quality, codecs, and environmental conditions.

A model prediction is not definitive proof of identity, fraud, or malicious intent. Unvalidated results should never be used as the sole basis for financial, legal, employment, or other high-impact decisions.

---

### 🛡️ Detect. Analyze. Protect.

**Building safer voice interactions through Artificial Intelligence and responsible technology.**

⭐ If you find this project interesting, consider giving the repository a star!

**Explore. Innovate. Secure the Future of Voice Communication.**
