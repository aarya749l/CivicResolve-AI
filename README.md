# CivicResolve AI

### AI-Powered Civic Complaint Analysis and Resolution Platform

CivicResolve AI is an intelligent civic issue management platform designed to help citizens report public infrastructure and municipal problems while enabling authorities to analyze, prioritize, review, and track complaints more efficiently.

The platform uses AI-powered analysis and a multi-agent approach to support decision-making and improve civic complaint resolution.

## Key Features

- **Citizen Complaint Submission:** Submit civic complaints with descriptions, locations, and supporting images.
- **AI-Powered Analysis:** Analyze complaints and generate summaries, priority scores, categories, and recommended actions.
- **Multi-Agent Intelligence:** Use specialized AI agents to support complaint analysis and decision-making.
- **Complaint Tracking:** Track complaint status and review progress.
- **Admin Review and Approval:** Allow administrators to review AI-generated recommendations and approve, reject, or request clarification.
- **Department Work Orders:** Generate and track work orders for relevant departments.
- **Analytics Dashboard:** View complaint statistics, priority distribution, departmental performance, and resolution rates.

## Technology Stack

- Python
- Streamlit
- Google Gemini API
- SQLite
- Multi-agent AI architecture

## Project Structure

```text
CivicResolve-AI/
│
├── agents/
├── app.py
├── ai_service.py
├── database.py
├── requirements.txt
├── .gitignore
├── .gitattributes
└── .env.example
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/CivicResolve-AI.git
cd CivicResolve-AI
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

Windows:
```bash
.venv\Scripts\activate
```

Mac/Linux:
```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API credentials

Create a `.env` file in the project root and add your Google API key:

```env
GOOGLE_API_KEY=your_api_key_here
```

Never commit your actual API key or `.env` file to GitHub.

### 5. Run the application

```bash
streamlit run app.py
```

## Project Vision

CivicResolve AI aims to make civic complaint management more transparent, intelligent, and efficient through AI-assisted analysis, human oversight, and structured departmental workflows.

**Built for BUILD 2036 — TiE Global Summit 2026**

## Disclaimer

AI-generated recommendations are intended to assist decision-making. Administrative approval and real-world resolution remain subject to human review.
