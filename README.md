# 🧠 NEXUS AI – Intelligent Chatbot & Dashboard

## 🚀 Overview
**NEXUS AI** is an interactive web-based platform that combines artificial intelligence, smart insights, and an engaging chatbot into a single intuitive dashboard.  
It helps users manage tasks, receive motivational AI suggestions, and interact with an assistant that learns from user behavior — creating a productive and intelligent workspace.

---

## 💡 Key Features
- 🤖 **AI Chatbot:**  
  Interact with an intelligent chatbot powered by OpenAI API for real-time responses.

- 📊 **Dashboard Analytics:**  
  Displays AI-generated insights, reports, and activity summaries.

- 💬 **AI Pop-up Suggestions:**  
  Smart, time-based motivational and productivity tips appear on the dashboard.

- 🧩 **Modular Architecture:**  
  Clean separation between frontend (UI) and backend (Flask API).

- 💾 **Database Integration:**  
  Uses SQLite/MySQL for storing user data, chat history, and reports.

- 🎨 **Responsive Design:**  
  Built with modern CSS, animations, and mobile-friendly layout.

- 🧠 **AI Integration:**  
  Connects seamlessly to OpenAI’s GPT models for smart text generation.

---

## 🏗️ Tech Stack

| Component | Technology Used |
|------------|------------------|
| **Frontend** | HTML5, CSS3, JavaScript, Bootstrap |
| **Backend** | Python (Flask Framework) |
| **Database** | SQLite / MySQL |
| **AI Model** | OpenAI API (ChatGPT Integration) |
| **Version Control** | Git & GitHub |
| **IDE Recommended** | VS Code / PyCharm |

---

## ⚙️ Installation & Setup Guide

Follow these steps to set up **NEXUS AI** locally:

### 1️⃣ Clone the Repository
```bash
git clone https://github.com/KeerthiPatil12/NEXUS_AI_with_chatbot.git
cd NEXUS_AI_with_chatbot


# Create environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Mac/Linux)
source venv/bin/activate


pip install -r requirements.txt


openai.api_key = "your_api_key_here"


python app.py


