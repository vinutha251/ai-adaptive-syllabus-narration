# services/quiz_generator.py
import re
import json
from services.semantic_search import semantic_search
from google import genai

# ============================================================
# IMPORT API KEY FROM note_generator.py
# ============================================================
from services.note_generator import GEMINI_API_KEY
# ============================================================

client = genai.Client(api_key=GEMINI_API_KEY)


def generate_quiz_from_topic(topic, textbook_id, full_text, num_questions=5, difficulty="medium"):
    print(f"\n📝 Generating AI quiz for: {topic} (Difficulty: {difficulty})")
    
    matches = semantic_search(topic, textbook_id, full_text, top_k=5)
    if not matches:
        print("❌ No content found for quiz")
        return []
    
    context = " ".join(m["chunk"] for m in matches)
    context = context[:2000]

    if difficulty == "easy":
        difficulty_desc = "BEGINNER level - Simple, straightforward questions."
    elif difficulty == "medium":
        difficulty_desc = "INTERMEDIATE level - Application-based questions."
    else:
        difficulty_desc = "ADVANCED level - Complex questions."

    prompt = f"""
You are an engineering professor.

Using ONLY the reference below, generate {num_questions} multiple-choice questions.

REFERENCE:
{context}

DIFFICULTY: {difficulty_desc}

RULES:
- Each question must have exactly 4 options (A, B, C, D)
- Only ONE option must be correct
- Don't copy sentences directly from the reference
- Return ONLY valid JSON

Example format:
[
  {{
    "question": "What is the main purpose?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": 0,
    "explanation": "This is correct because..."
  }}
]

'answer' must be the INDEX (0, 1, 2, or 3) of the correct option.
"""

    try:
        print("🤖 Calling Gemini for quiz generation...")
        # ✅ FIXED: Use gemini-flash-latest (same as note_generator)
        response = client.models.generate_content(
            model="gemini-flash-latest",  # ← CHANGED from gemini-2.5-flash
            contents=prompt
        )
        
        result = response.text.strip()
        
        # Debug: Print raw response
        print("📝 Gemini Response:")
        print("-" * 40)
        print(result[:300] + ("..." if len(result) > 300 else ""))
        print("-" * 40)
        
        # Try to parse JSON
        json_match = re.search(r'\[\s*\{.*\}\s*\]', result, re.DOTALL)
        if json_match:
            questions = json.loads(json_match.group())
            print(f"✅ AI generated {len(questions)} questions")
            
            formatted_questions = []
            for i, q in enumerate(questions):
                formatted_questions.append({
                    "id": f"q{i+1}",
                    "text": q.get("question", "Question not available"),
                    "options": q.get("options", ["A", "B", "C", "D"]),
                    "correct": q.get("answer", 0),
                    "explanation": q.get("explanation", "No explanation provided")
                })
            return formatted_questions[:num_questions]
        else:
            print("❌ Could not parse JSON response")
            return _generate_fallback_quiz(topic, context, num_questions)
            
    except Exception as e:
        print(f"❌ AI quiz error: {e}")
        return _generate_fallback_quiz(topic, context, num_questions)


def _generate_fallback_quiz(topic, context, num_questions):
    print("⚠️ Using fallback quiz generator")
    
    sentences = re.split(r'(?<=[.!?])\s+', context)
    sentences = [s.strip() for s in sentences if 30 < len(s.strip()) < 150]
    
    if not sentences:
        return []
    
    import random
    questions = []
    selected = random.sample(sentences, min(num_questions, len(sentences)))
    
    for i, sentence in enumerate(selected):
        words = [w for w in sentence.split() if len(w) > 5]
        key_term = random.choice(words) if words else topic
        
        question_text = f"What is the meaning of '{key_term}' in the context of {topic}?"
        
        correct_answer = sentence[:150]
        wrong_answers = [
            f"This is a general concept related to {topic}.",
            f"It refers to a different aspect of {topic}.",
            f"This is not directly related to {topic}."
        ]
        
        options = [correct_answer] + wrong_answers
        random.shuffle(options)
        correct_index = options.index(correct_answer)
        
        questions.append({
            "id": f"q{i+1}",
            "text": question_text,
            "options": options,
            "correct": correct_index,
            "explanation": f"The correct answer is the definition/explanation of '{key_term}'."
        })
    
    return questions[:num_questions]