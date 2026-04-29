# 📊 YouTube  Insight– YouTube Video + Comment Analyzer

Paste any YouTube video link → Get complete analysis dashboard + downloadable PDF report. 100% Free APIs.

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io)

### **Demo**
![Demo](https://i.imgur.com/example.gif)

## ✨ Features

**1. Video Metadata**  
Title, channel, subscribers, views, likes, upload date, duration, tags, HD thumbnail

**2. Comment Analysis Engine**  
- Sentiment: Positive/Negative/Neutral % with charts
- Top 20 keywords + WordCloud  
- Top 10 liked comments + audience questions extraction
- 5-bullet AI summary of what viewers are saying
- Toxicity score via Perspective API

**3. Extra Insights**  
- Engagement Rate = (likes+comments)/views
- SEO Score: Title/tags/description tips
- Auto transcript + 100-word AI summary

**4. 1-Click PDF Report**  
Cover + thumbnail, video stats, sentiment charts, word cloud, top comments, AI summary  
Filename: `{channel}-{title}-analysis.pdf`

## 🚀 Quick Deploy to Streamlit Cloud

1. **Fork this repo**
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**
3. Select repo + branch + `app.py`
4. **Advanced settings → Secrets** → Paste this:

```toml
YOUTUBE_API_KEY = "your_key_here"
GEMINI_API_KEY = "your_key_here" 
PERSPECTIVE_API_KEY = "your_key_here"
