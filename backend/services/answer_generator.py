
# services/note_generator.py
import re
import time
from google import genai
from services.semantic_search import semantic_search

# ============================================================
# PUT YOUR GEMINI API KEY HERE
# ============================================================
GEMINI_API_KEY = ""  # ← REPLACE WITH YOUR REAL KEY
# ============================================================

client = genai.Client(api_key=GEMINI_API_KEY)

DIFFICULTY_LIMITS = {"easy": 6, "medium": 10, "hard": 16}

# Cache for responses
_CACHE = {}
_last_request_time = 0


def clean_extracted_text(text):
    text = re.sub(r'-\n', '', text)
    text = re.sub(r'(?<![.?!:])\n(?!\n)', ' ', text)
    text = re.sub(r'\n{2,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\s([.,;:])', r'\1', text)
    return text.strip()


def _split_sentences(text):
    text = re.sub(r'\s+', ' ', text).strip()
    sentences = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sentences if 25 <= len(s.strip()) <= 300]


def _build_adaptive_prompt(topic, context, difficulty, latest_score=None):
    context = context[:1500]  # Reduced from 3000 to 1500 to save tokens
    
    score_context = ""
    if latest_score is not None:
        if latest_score < 40:
            score_context = """
The student scored below 40% on their last quiz. They need:
- Extra simple explanations
- More real-life examples
- Very basic language
- Encouraging tone
"""
        elif latest_score < 60:
            score_context = """
The student scored between 40-60% on their last quiz. They need:
- Clear explanations with examples
- Moderate technical language
- Focus on key concepts
"""
        elif latest_score < 80:
            score_context = """
The student scored between 60-80% on their last quiz. They need:
- Technical explanations with context
- Engineering examples
- Connections to other topics
"""
        else:
            score_context = """
The student scored above 80% on their last quiz. They need:
- Advanced technical depth
- Research applications
- Challenging concepts
"""
    
    if difficulty == "easy":
        return f"""
You are a friendly tutor explaining '{topic}' to a COMPLETE BEGINNER.

REFERENCE CONTENT (Use only for knowledge, DO NOT COPY):
{context}

{score_context}

RULES FOR OUTPUT:
- Use plain text only
- Do NOT use markdown symbols like #, ##, ###, **, *
- Do NOT use emojis
- Do NOT use decorative lines
- Use simple headings
- Write in clear, simple English

STRUCTURE YOUR RESPONSE:
Why should I learn this?
What is it?
Simple Explanation
Real-Life Example
Key Points
Summary
Common Mistakes
Recommended Next Topic

Write in your own words. NEVER copy from reference:
"""

    elif difficulty == "medium":
        return f"""
You are a professor explaining '{topic}' to ENGINEERING STUDENTS.

REFERENCE CONTENT (Use only for knowledge, DO NOT COPY):
{context}

{score_context}

RULES FOR OUTPUT:
- Use plain text only
- Do NOT use markdown symbols
- Do NOT use emojis
- Use simple headings
- Use moderate technical language

STRUCTURE YOUR RESPONSE:
Definition
How It Works
Important Concepts
Real-World Applications
Exam Points
Summary
Common Mistakes
Recommended Next Topic

Write in your own words. NEVER copy from reference:
"""

    else:
        return f"""
You are a research professor explaining '{topic}' to ADVANCED STUDENTS.

REFERENCE CONTENT (Use only for knowledge, DO NOT COPY):
{context}

{score_context}

RULES FOR OUTPUT:
- Use plain text only
- No markdown, no emojis
- Use simple headings
- Use full technical terminology

STRUCTURE YOUR RESPONSE:
Advanced Definition
Algorithm / Workflow
Mathematical Model
Advantages
Limitations
Research Applications
Viva Questions
Common Mistakes
Further Reading
Recommended Next Topic

Write in your own words. NEVER copy from reference:
"""


def generate_notes(topic, textbook_id, full_text, difficulty="medium", latest_score=None):
    """Generate difficulty-adaptive notes using Gemini."""
    global _last_request_time

    cache_key = f"{topic}_{difficulty}"
    if cache_key in _CACHE:
        print("📦 Returning cached response")
        return _CACHE[cache_key]

    print(f"\n📝 Teaching: {topic} (Difficulty: {difficulty})")
    if latest_score is not None:
        print(f"📊 Latest quiz score: {latest_score}%")

    cleaned = clean_extracted_text(full_text)
    matches = semantic_search(topic, textbook_id, cleaned, top_k=8)
    if not matches:
        return None

    combined = " ".join(m["chunk"] for m in matches)
    combined = clean_extracted_text(combined)
    sentences = _split_sentences(combined)

    seen, unique_sentences = set(), []
    for s in sentences:
        key = s.lower()[:60]
        if key not in seen:
            seen.add(key)
            unique_sentences.append(s)

    if not unique_sentences:
        return None

    context = " ".join(unique_sentences)
    prompt = _build_adaptive_prompt(topic, context, difficulty, latest_score)
    
    # Throttle: ensure at least 2 seconds between requests
    elapsed = time.time() - _last_request_time
    if elapsed < 2:
        time.sleep(2 - elapsed)
    _last_request_time = time.time()

    # Retry logic with model fallback
    models_to_try = [
    "gemini-2.5-flash",        # ✅ Recommended for free tier (1,500 req/day)
    "gemini-3.6-flash",        # ✅ Recommended by error message
    "gemini-2.0-flash-001",    # ✅ Older but still available for some
    "gemini-flash-latest"      # ⚠️ Last resort (may have lower quota)
]
    # Retry logic with model fallback
    models_to_try = ["gemini-2.5-flash", "gemini-3.6-flash", "gemini-2.0-flash-001", "gemini-flash-latest"]
    max_retries = 5      # ← ADD THIS
    base_delay = 1       # ← ADD THIS

    for model_name in models_to_try:
        for attempt in range(max_retries):
            try:
                print(f"🤖 Calling Gemini API (model={model_name})... (Attempt {attempt + 1})")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )
                explanation = response.text.strip()
                print(f"✅ Gemini response: {len(explanation)} characters")
                cleaned = _clean_output(explanation)
                _CACHE[cache_key] = cleaned
                return cleaned
            except Exception as e:
                error_msg = str(e)
                if attempt < max_retries - 1:
                    sleep_time = base_delay * (2 ** attempt)
                    print(f"⚠️ Gemini error ({error_msg[:50]}...), retrying in {sleep_time}s...")
                    time.sleep(sleep_time)
                else:
                    print(f"❌ Gemini error after {max_retries} attempts for {model_name}: {e}")
                    break  # Try next model

    # All models failed
    return f"""
{topic.upper()} - EXPLANATION

The AI tutor is currently unavailable. Please wait a few minutes and try again.

Topic: {topic}
Difficulty: {difficulty}
"""


def _clean_output(text):
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'[━\-—]{3,}', '', text)
    emoji_pattern = re.compile("["
        u"\U0001F600-\U0001F64F"
        u"\U0001F300-\U0001F5FF"
        u"\U0001F680-\U0001F6FF"
        u"\U0001F1E0-\U0001F1FF"
        u"\U00002702-\U000027B0"
        u"\U000024C2-\U0001F251"
        u"\U0001F900-\U0001F9FF"
        u"\U0001FA70-\U0001FAFF"
        "]+", flags=re.UNICODE)
    text = emoji_pattern.sub(r'', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def generate_difficulty_comparison(topic, textbook_id, full_text, latest_score=None):
    results = {}
    for difficulty in ['easy', 'medium', 'hard']:
        results[difficulty] = generate_notes(topic, textbook_id, full_text, difficulty, latest_score)
    return results


def generate_summary(topic, textbook_id, full_text, difficulty="medium", latest_score=None):
    notes = generate_notes(topic, textbook_id, full_text, difficulty, latest_score)
    if notes:
        lines = notes.split('\n')[:10]
        return '\n'.join(lines)
    return None