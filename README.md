# 🤖 OmniChat AI — Multi-Provider Resilient AI Chat System

> **A high-availability, multi-LLM chat platform featuring automated failover, real-time Server-Sent Events (SSE) streaming, and full session persistence.**

![Next.js](https://img.shields.io/badge/Next.js-16.3-black?style=flat&logo=next.js)
![React](https://img.shields.io/badge/React-19.2-blue?style=flat&logo=react)
![Django](https://img.shields.io/badge/Django-5.2-darkgreen?style=flat&logo=django)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-blue?style=flat&logo=typescript)
![TailwindCSS](https://img.shields.io/badge/TailwindCSS-v4-38B2AC?style=flat&logo=tailwind-css)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14+-336791?style=flat&logo=postgresql)

---

## 📌 Short Description

**OmniChat AI** is a production-ready conversational AI platform engineered to eliminate single-provider dependency. Users can freely switch between **OpenAI**, **Anthropic Claude**, **Google Gemini**, and **OpenRouter (Llama 3)**. 

If any provider goes down, hits quota limits (429), or faces API deprecation, the built-in **Intelligent Failover Engine** automatically cascades the request to the next available model without interrupting the user experience.

---

## 🎯 Key Topics & Technical Concepts Covered

* **Multi-LLM Orchestration & Unified API Layer:** Harmonizing divergent provider APIs (OpenAI, Claude, Google Gemini, OpenRouter) behind a single unified backend interface.
* **Resilient Failover & High Availability (HA):** Automated sequential error recovery (handles `401 Unauthorized`, `404 Not Found`, `429 Rate Limit`, and `503 Unavailable`).
* **Real-time Server-Sent Events (SSE):** True token-by-token streaming over HTTP with minimal Time-to-First-Token (TTFT).
* **Multi-Turn Role Management:** Handling model-specific prompt alignment (e.g., Gemini's strict user/model alternating constraints and Anthropic system prompts).
* **Optimistic UI & Web Streams API:** Client-side chunk reading with `ReadableStream` and `TextDecoder` for instantaneous feedback.
* **Dual Database Resilience:** Production-ready PostgreSQL database with an automatic fallback to local SQLite3 when PostgreSQL is not configured.
* **Full Session CRUD Lifecycle:** Thread creation, dynamic auto-titling, conversation renaming, and cascading deletion.

---

## ✨ Key Features

| Feature | Description |
| :--- | :--- |
| ⚡ **Multi-Model Selector** | Toggle seamlessly between GPT-4o-mini, Claude 3.5 Haiku, Gemini 3.5/Flash, and Llama 3 Free. |
| 🛡️ **Zero-Downtime Fallback** | When a model fails, the system automatically falls back to an active provider and visually tags the message. |
| 🌊 **Ultra-Fast Token Streaming** | Real-time SSE streaming ensures instant responses without waiting for full generation. |
| 🏷️ **Telemetry Badges** | Visual badges identify which AI served the answer and display warning flags if a failover occurred. |
| 💾 **Persistent Chat History** | Conversations and message trees are saved in the database with timestamps and provider metadata. |
| 📴 **Offline Mock Simulator** | When working without API keys, a built-in simulation mode enables local UI development and testing. |

---

## 🛠️ Tech Stack

### Frontend
* **Framework:** Next.js 16 (App Router)
* **Library:** React 19 (Hooks, Optimistic updates)
* **Language:** TypeScript 5
* **Styling:** Tailwind CSS v4 (Dark-themed responsive UI)
* **Icons:** Lucide React

### Backend
* **Framework:** Python 3 + Django 5.2
* **API Engine:** Django REST Framework (DRF)
* **CORS Handling:** `django-cors-headers`
* **Databases:** PostgreSQL (Default) + SQLite3 (Dev Auto-Fallback)
* **Networking:** `requests`, `httpx`, `python-dotenv`
* **AI Clients:** `openai`, `anthropic`, `google-generativeai`

---

## 🚀 Quick Start & Installation

### 1. Clone the Repository
```bash
git clone https://github.com/your-username/multi-provider-ai-chat-system.git
cd "Multi Provider AI Chat System"
```

### 2. Backend Setup (Django)
```bash
# Enter backend folder
cd backend

# Create and activate virtual environment
python -m venv venv

# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Start backend server
python manage.py runserver 8000
```
*Backend runs on:* `http://localhost:8000`

### 3. Frontend Setup (Next.js)
```bash
# Open a new terminal in the frontend directory
cd frontend

# Install packages
npm install

# Start Next.js development server
npm run dev
```
*Frontend runs on:* `http://localhost:3000`

---

## ⚙️ Environment Configuration (`.env`)

Create a `.env` file in the `backend/` directory:

```env
# PostgreSQL Settings (Leave as is for SQLite fallback)
DB_NAME=multi_provider_chat
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432

# AI Provider API Keys
GEMINI_API_KEY=your_gemini_api_key      # Free from https://aistudio.google.com/
OPENAI_API_KEY=your_openai_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
OPENROUTER_API_KEY=your_openrouter_api_key

# Django Settings
SECRET_KEY=your-django-secret-key-12345
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
```

---

## 🏛️ System Architecture Workflow

```
[User Input] 
      │
      ▼
[Next.js Client (ReadableStream Reader)]
      │  (POST /api/chat/stream/)
      ▼
[Django REST Framework Controller]
      │
      ▼
[UnifiedChatManager & Fallback Engine]
      │
      ├─► 1. Try Primary Provider (e.g. Gemini) ──► [Success] ──► Stream Tokens
      │
      ├─► 2. Failed? Failover to OpenAI ──────────► [Success] ──► Stream Tokens + Badge
      │
      ├─► 3. Failed? Failover to Claude/OpenRouter ► [Success] ──► Stream Tokens + Badge
      │
      └─► 4. All Failed? Run Mock Simulation ────► Stream Simulated Chunks
      │
      ▼
[Database Commit (PostgreSQL / SQLite3)]
```

---

## 📄 License
This project is licensed under the MIT License - feel free to use and modify for learning and commercial projects.

