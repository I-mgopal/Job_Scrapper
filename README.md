# 🚀 LinkedIn Job Intelligence Scout
**Fast, AI-Powered Recruitment Intelligence Dashboard**

[![Groq](https://img.shields.io/badge/Powered%20By-Groq-orange)](https://groq.com)
[![Qdrant](https://img.shields.io/badge/Memory-Qdrant-blue)](https://qdrant.tech)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-red)](https://streamlit.io)

### 📊 **Live Preview**
_**Note:** For the live demo, we use a **Google Sheet** to sync data in real-time from our local agent._

---

## 🌟 **Key Features**
-   **⚡ 10x Faster Extraction**: Powered by **Groq's Llama-3.3 70B** for near-instant structured extraction.
-   **💾 Semantic Memory**: Uses **Qdrant Vector DB** to perform deduplication and skill-profile matching.
-   **📈 Management Dashboard**: A professional **Streamlit UI** to monitor searches and manage job pipelines.
-   **🔍 Multi-Platform**: Scrapes LinkedIn, Wellfound, and more simultaneously.

---

## 🛠️ **Tech Stack**
-   **LLM**: Groq (Llama-3.3-70b-versatile)
-   **Database**: Qdrant (Vector Store)
-   **UI**: Streamlit
-   **Scrapers**: Playwright & JobSpy
-   **Output**: Google Sheets & Excel

---

## 🚀 **Getting Started**

### 1. **Setup Env**
Install the ultra-fast `uv` package manager and dependencies:
```bash
uv venv --python 3.12 
.\.venv\Scripts\activate
uv pip install -r requirements.txt
playwright install chromium
```

### 2. **Docker Memory**
Start the local Qdrant instance:
```bash
docker run -d -p 6333:6333 qdrant/qdrant
```

### 3. **Run the Dashboard**
Launch the professional web-based scout:
```bash
streamlit run app.py
```

---

## 🔥 **How We Used the Tech Stack**

### **How we used Groq?**
We integrated **Groq's Llama-3.3** for its high-speed inference. It allows us to extract all 20 required job fields from a raw posting in under 0.5 seconds, significantly reducing the bottleneck for large-scale recruitment.

### **How we used Qdrant?**
Qdrant acts as our **Semantic Layer**. We convert every job's skill profile into a vector embedding. This allows us to perform "Similarity Deduplication" to ensure we never scrape the same job twice, and it lets recruiters search for similar talent profiles using natural language.

---

## 📍 **Submission Details**
-   **Track**: 2 — Agentic Recruitment Intelligence
-   **Author**: gopal
-   **Submission Date**: April 2026
