# 🌿 Awn (عون)
### AI-Powered Environmental Protection Platform

**Together for a cleaner, safer Al Dhafra.**

Awn (عون), meaning *help and support*, is an AI-powered environmental reporting and response platform designed to help protect Al Dhafra through community participation, artificial intelligence and coordinated response management.

---

## 🎬 Project Demo

**Watch Awn in action:** https://github.com/mujthaba1/Awn/blob/main/documentation/Awn%20Demo.mp4

**GitHub Repository:** https://github.com/mujthaba1/Awn/tree/main

---

## 🌍 The Problem

Environmental challenges such as illegal dumping, accumulated waste, fires and oil spills pose risks to the environment and communities in Al Dhafra.

Identifying incidents, collecting accurate information, assessing potential environmental impacts and coordinating responses can be challenging.

Awn aims to bridge this gap by bringing citizens, AI technology and environmental response teams together through one platform.

## 💡 Our Solution

Awn provides an integrated platform where citizens can report environmental incidents, AI can assist with image classification and incident assessment, and Response Officers can review reports and coordinate appropriate actions.

The platform combines computer vision, large language models, geolocation, community engagement and incident management.

## 🚀 Key Features

### 1. Community Incident Reporting
- Submit environmental incidents with photographs and descriptions.
- Capture GPS-based location information.
- Specify incident categories, affected areas and estimated quantities.
- Track submitted reports and personal contributions.

### 2. AwnEye – AI Image Analysis
- Uses computer vision powered by CLIP.
- Analyses submitted photographs.
- Identifies and classifies potential environmental incidents.
- Supports officers in reviewing submitted evidence.

### 3. AwnAI – Intelligent Incident Assessment
- Uses a large language model powered by Qwen3.
- Interprets incident descriptions and supporting information.
- Highlights potential environmental concerns.
- Recommends appropriate response actions.
- Supports human-led assessment and decision-making.

### 4. Response Officer Management
- Review and manage reported incidents.
- Examine AwnEye and AwnAI assessments.
- Record observations and actions taken.
- Manage assignments and update incident statuses.

### 5. Community Points and Leaderboard
- Reward eligible incident submissions.
- Recognise verified contributions.
- Display community participation and rankings.
- Promote environmental responsibility.

### 6. Habib – AI Chatbot
- AI-powered conversational assistant connected to Awn's incident database.
- Answers questions about incidents and platform information.
- Helps users explore environmental information using natural language.
- Supports English and Arabic conversations.

### 7. Administrative Dashboard
- Monitor environmental incidents and platform activity.
- Review incident statistics and trends.
- Monitor community contributions and leaderboard activity.
- Manage rewards and platform integrity.

## 🧠 Technology Stack

| Component | Technology |
|---|---|
| Frontend and application | Python, Streamlit |
| Database | SQLite |
| Computer vision | Hugging Face CLIP |
| Large language model | Qwen3 |
| Local AI inference | Ollama |
| Image processing | Python, Pillow |
| Reporting | PDF generation |
| Location services | GPS / Geolocation |

## 🏗️ Solution Architecture

**Community Members → Awn Reporting Platform → AI Assessment → Response Officer Review → Incident Response → Community Engagement**

AwnEye analyses submitted images, while AwnAI interprets incident information and provides recommendations. Habib provides a conversational interface to relevant platform data.

Human officers remain responsible for reviewing reports and making operational decisions.

## 🧪 Real-User Testing and Feedback

The MVP was tested by real users to validate its core workflows.

**Jamil – Response Officer Testing**
- Tested the Response Officer experience.
- Highlighted the usefulness of the AI assessment overview.
- Recommended improvements to the assessment text.

**Abdellah – Incident Reporting Testing**
- Tested the incident reporting workflow.
- Successfully explored submitting an environmental incident.
- Suggested QR codes at littering hotspots to make reporting easier and more accessible.

Their feedback helped validate the reporting and response workflows and identify opportunities for improvement.

## 🔄 Changes Since Milestone 3

The platform was further developed with additional capabilities, including:

- Enhanced AI-assisted image and incident assessments.
- Expanded Response Officer incident management.
- Points, rewards and community leaderboard.
- Administrative Rewards and Integrity management.
- Habib AI chatbot with database-connected responses.
- English and Arabic chatbot support.
- Improved user experience and reporting dashboards.

## ⚙️ Running the Project Locally

### Prerequisites
- Python installed.
- Git installed.
- Ollama installed.
- Required Python packages listed in `requirements.txt`.

### Installation

Clone the repository:

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd <YOUR_PROJECT_FOLDER>
```

Install dependencies:

```bash
py -m pip install -r requirements.txt
```

Start Ollama and download the required models:

```bash
ollama pull qwen3:4b
ollama pull qwen3:4b-instruct
```

Ensure the CLIP model is available in the project's configured model directory.

Run Awn:

```bash
py -m streamlit run app.py
```

Open the local URL provided by Streamlit.

*Note: Configure any required environment variables, model paths and local dependencies before running the application.*

## 🌱 Our Vision

Awn is about more than keeping Al Dhafra clean. It is about protecting the environment and communities from potential hazards.

By combining community participation, artificial intelligence and coordinated response management, Awn aims to support a safer, cleaner and more sustainable Al Dhafra.

**Awn (عون) – Every contribution counts. Every action matters.**

**Together for a cleaner, safer Al Dhafra.**