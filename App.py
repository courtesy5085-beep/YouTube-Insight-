import streamlit as st
import re
import pandas as pd
import plotly.express as px
from googleapiclient.discovery import build
from youtube_transcript_api import YouTubeTranscriptApi
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from wordcloud import WordCloud
import google.generativeai as genai
from fpdf import FPDF
import requests
from PIL import Image
from io import BytesIO
import yt_dlp
from collections import Counter
from datetime import datetime
import time

st.set_page_config(page_title="YT Insight Pro", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

# --- CONFIG ---
st.markdown("""<style>.main {background-color: #0E1117;} </style>""", unsafe_allow_html=True)
YOUTUBE_API_KEY = st.secrets.get("YOUTUBE_API_KEY", "")
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
PERSPECTIVE_API_KEY = st.secrets.get("PERSPECTIVE_API_KEY", "")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-1.5-flash')

# --- RATE LIMIT ---
if 'requests' not in st.session_state:
    st.session_state.requests = []
now = time.time()
st.session_state.requests = [t for t in st.session_state.requests if now - t < 3600]
if len(st.session_state.requests) >= 5:
    st.error("Rate limit: 5 analyses/hour. Try again later.")
    st.stop()

# --- HELPERS ---
def extract_video_id(url):
    patterns = [r"(?:v=|\/)([0-9A-Za-z_-]{11}).*", r"youtu\.be\/([0-9A-Za-z_-]{11})"]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match: return match.group(1)
    return None

@st.cache_data(ttl=3600)
def get_video_data(video_id):
    youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    req = youtube.videos().list(part='snippet,statistics,contentDetails', id=video_id)
    res = req.execute()
    if not res['items']: return None
    item = res['items'][0]
    snip, stats = item['snippet'], item['statistics']
    chan_req = youtube.channels().list(part='statistics', id=snip['channelId'])
    chan_res = chan_req.execute()
    subs = chan_res['items'][0]['statistics'].get('subscriberCount', '0')
    return {
        'id': video_id, 'title': snip['title'], 'channel': snip['channelTitle'],
        'channel_id': snip['channelId'], 'subs': int(subs), 'date': snip['publishedAt'][:10],
        'views': int(stats.get('viewCount', 0)), 'likes': int(stats.get('likeCount', 0)),
        'comments': int(stats.get('commentCount', 0)), 'desc': snip['description'],
        'tags': snip.get('tags', []), 'thumb': snip['thumbnails']['high']['url'],
        'duration': item['contentDetails']['duration']
    }

@st.cache_data(ttl=3600)
def get_comments(video_id, max_comments=500):
    try:
        youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
        comments = []
        req = youtube.commentThreads().list(part='snippet', videoId=video_id, maxResults=100, textFormat='plainText')
        while req and len(comments) < max_comments:
            res = req.execute()
            for item in res['items']:
                c = item['snippet']['topLevelComment']['snippet']
                comments.append({'text': c['textDisplay'], 'likes': c['likeCount'], 'author': c['authorDisplayName']})
            req = youtube.commentThreads().list_next(req, res)
        return comments[:max_comments]
    except:
        return []

def analyze_sentiment(comments):
    analyzer = SentimentIntensityAnalyzer()
    results = {'Positive': 0, 'Negative': 0, 'Neutral': 0}
    for c in comments:
        score = analyzer.polarity_scores(c['text'])['compound']
        if score >= 0.05: results['Positive'] += 1
        elif score <= -0.05: results['Negative'] += 1
        else: results['Neutral'] += 1
    total = len(comments)
    return {k: round(v/total*100, 1) if total else 0 for k, v in results.items()}

def get_keywords(comments):
    text = " ".join([c['text'] for c in comments])
    words = re.findall(r'\b[a-z]{4,}\b', text.lower())
    stop = {'this','that','with','have','from','they','what','your','video'}
    words = [w for w in words if w not in stop]
    return Counter(words).most_common(20)

def gemini_summary(text):
    if not GEMINI_API_KEY: return "Add GEMINI_API_KEY in secrets for AI summary."
    try:
        prompt = f"Summarize in 5 bullets what viewers are saying. Be specific:\n\n{text[:15000]}"
        res = model.generate_content(prompt)
        return res.text
    except: return "AI summary failed. Check API key."

def create_pdf(data, sentiment, keywords, summary, top_comments):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font('Arial', 'B', 20)
    pdf.cell(0, 10, 'YT Insight Pro Report', ln=True, align='C')
    pdf.ln(5)
    # Thumbnail
    try:
        response = requests.get(data['thumb'])
        img = Image.open(BytesIO(response.content))
        img_path = 'thumb.jpg'
        img.save(img_path)
        pdf.image(img_path, x=60, w=90)
    except: pass
    pdf.ln(5)
    pdf.set_font('Arial', 'B', 14)
    pdf.cell(0, 10, data['title'][:80], ln=True)
    pdf.set_font('Arial', '', 11)
    pdf.cell(0, 8, f"Channel: {data['channel']} | {data['subs']:,} subscribers", ln=True)
    pdf.cell(0, 8, f"Views: {data['views']:,} | Likes: {data['likes']:,} | Comments: {data['comments']:,}", ln=True)
    pdf.ln(5)
    pdf.set_font('Arial', 'B', 12)
    pdf.cell(0, 8, 'Sentiment Analysis:', ln=True)
    pdf.set_font('Arial', '', 11)
    for k,v in sentiment.items(): pdf.cell(0, 6, f"{k}: {v}%", ln=True)
    pdf.ln(3)
    pdf.set_font('Arial', 'B', 12)
    pdf.cell(0, 8, 'AI Summary:', ln=True)
    pdf.set_font('Arial', '', 10)
    pdf.multi_cell(0, 5, summary)
    pdf.ln(3)
    pdf.set_font('Arial', 'B', 12)
    pdf.cell(0, 8, 'Top Comments:', ln=True)
    pdf.set_font('Arial', '', 9)
    for i,c in enumerate(top_comments[:5],1):
        pdf.multi_cell(0, 5, f"{i}. {c['text'][:200]}... ({c['likes']} likes)")
    return pdf.output(dest='S').encode('latin-1')

# --- UI ---
st.title("📊 YT Insight Pro")
st.caption("Paste any YouTube URL → Get full analysis + PDF report. 100% Free APIs.")
url = st.text_input("YouTube Video URL", placeholder="https://youtube.com/watch?v=...")

if st.button("Analyze", type="primary", use_container_width=True):
    if not YOUTUBE_API_KEY:
        st.error("Add YOUTUBE_API_KEY in.streamlit/secrets.toml")
        st.stop()
    vid = extract_video_id(url)
    if not vid:
        st.error("Invalid YouTube URL")
        st.stop()

    st.session_state.requests.append(time.time())

    with st.spinner("Fetching video data..."):
        data = get_video_data(vid)
        if not data:
            st.error("Video not found or private.")
            st.stop()

        comments = get_comments(vid)
        transcript = ""
        try:
            t = YouTubeTranscriptApi.get_transcript(vid)
            transcript = " ".join([x['text'] for x in t])
        except: pass

    tab1, tab2, tab3, tab4 = st.tabs(["Overview", "Comments", "SEO", "Download PDF"])

    with tab1:
        col1, col2 = st.columns([1,2])
        with col1: st.image(data['thumb'])
        with col2:
            st.subheader(data['title'])
            st.write(f"**{data['channel']}** • {data['subs']:,} subscribers")
            m1,m2,m3 = st.columns(3)
            m1.metric("Views", f"{data['views']:,}")
            m2.metric("Likes", f"{data['likes']:,}")
            m3.metric("Comments", f"{data['comments']:,}")
            er = (data['likes']+data['comments'])/data['views']*100 if data['views'] else 0
            st.metric("Engagement Rate", f"{er:.2f}%")

    with tab2:
        if comments:
            sentiment = analyze_sentiment(comments)
            fig = px.pie(values=list(sentiment.values()), names=list(sentiment.keys()), title="Sentiment")
            st.plotly_chart(fig, use_container_width=True)

            keywords = get_keywords(comments)
            if keywords:
                df_kw = pd.DataFrame(keywords, columns=['Keyword','Count'])
                st.bar_chart(df_kw.set_index('Keyword'))

            st.subheader("Top Liked Comments")
            top_comments = sorted(comments, key=lambda x: x['likes'], reverse=True)[:10]
            for c in top_comments: st.write(f"👍 {c['likes']} | {c['text'][:200]}...")

            questions = [c for c in comments if '?' in c['text']][:10]
            if questions:
                st.subheader("Audience Questions")
                for q in questions: st.write(f"❓ {q['text'][:150]}...")
        else:
            st.warning("Comments disabled or none found.")

    with tab3:
        st.subheader("SEO Score")
        score = 0
        if 50 <= len(data['title']) <= 60: score += 25
        if len(data['tags']) >= 5: score += 25
        if len(data['desc']) > 200: score += 25
        if data['title'].lower() in data['desc'].lower(): score += 25
        st.metric("SEO Score", f"{score}/100")
        st.write(f"**Tags:** {', '.join(data['tags'][:10])}")
        if transcript and GEMINI_API_KEY:
            st.subheader("Video Summary - 100 Words")
            summary = gemini_summary(transcript[:5000])
            st.write(summary)

    with tab4:
        st.subheader("Export Report")
        summary = gemini_summary(" ".join([c['text'] for c in comments[:100]])) if comments else "No comments"
        sentiment = analyze_sentiment(comments) if comments else {}
        keywords = get_keywords(comments) if comments else []
        pdf_bytes = create_pdf(data, sentiment, keywords, summary, top_comments if comments else [])
        st.download_button("📥 Download PDF Report", pdf_bytes,
                         f"{data['channel']}-{data['title'][:30]}-analysis.pdf", "application/pdf")

st.divider()
st.caption("Disclaimer: Only public data used. Respects YouTube ToS. Built with Streamlit | API calls left: " + str(5-len(st.session_state.requests)))
