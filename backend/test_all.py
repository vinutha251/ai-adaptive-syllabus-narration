# test_all.py
"""
COMPLETE SYSTEM TEST - Run this ONCE to test everything!
"""

import sys
from database.db import SessionLocal, init_db
from database.models import User, Textbook, QuizResult

print("="*70)
print("🚀 FINAL SYSTEM TEST - Running Everything Once")
print("="*70)

# 1. Test Database Connection
print("\n📊 1. TESTING DATABASE...")
try:
    init_db()
    db = SessionLocal()
    user = db.query(User).first()
    textbook = db.query(Textbook).first()
    print("   ✅ Database connected!")
    print(f"   ✅ User found: {user.username if user else 'None'}")
    print(f"   ✅ Textbook found: {textbook.filename if textbook else 'None'}")
except Exception as e:
    print(f"   ❌ Database error: {e}")
    sys.exit(1)

# 2. Test Gemini API Connection
print("\n🤖 2. TESTING GEMINI API...")
try:
    from services.note_generator import client
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents="Say 'API is working!'"
    )
    print(f"   ✅ Gemini API working! Response: {response.text[:50]}...")
except Exception as e:
    print(f"   ❌ Gemini API error: {e}")
    print("   ⚠️ API quota may be exhausted. Try again later or get new key.")

# 3. Test Note Generation
print("\n📝 3. TESTING NOTE GENERATION...")
try:
    from services.note_generator import generate_notes
    if textbook:
        result = generate_notes("Machine Learning", textbook.id, textbook.full_text, "easy")
        if result:
            print(f"   ✅ Note generation working! ({len(result)} characters)")
            print(f"   📝 Preview: {result[:100]}...")
        else:
            print("   ❌ Note generation returned None")
    else:
        print("   ⚠️ No textbook found - upload one first")
except Exception as e:
    print(f"   ❌ Note generation error: {e}")

# 4. Test Quiz Generation
print("\n🧪 4. TESTING QUIZ GENERATION...")
try:
    from services.quiz_generator import generate_quiz_from_topic
    if textbook:
        questions = generate_quiz_from_topic("Machine Learning", textbook.id, textbook.full_text, num_questions=3, difficulty="medium")
        if questions:
            print(f"   ✅ Quiz generation working! ({len(questions)} questions)")
            for i, q in enumerate(questions[:2]):
                print(f"   Q{i+1}: {q['text'][:60]}...")
        else:
            print("   ❌ Quiz generation returned None (may be quota issue)")
    else:
        print("   ⚠️ No textbook found - upload one first")
except Exception as e:
    print(f"   ❌ Quiz generation error: {e}")

# 5. Test Search
print("\n🔍 5. TESTING SEARCH...")
try:
    from services.semantic_search import semantic_search
    if textbook:
        matches = semantic_search("Machine Learning", textbook.id, textbook.full_text, top_k=3)
        if matches:
            print(f"   ✅ Search working! ({len(matches)} matches)")
        else:
            print("   ❌ Search returned no matches")
    else:
        print("   ⚠️ No textbook found - upload one first")
except Exception as e:
    print(f"   ❌ Search error: {e}")

# 6. Summary
print("\n" + "="*70)
print("📊 SUMMARY")
print("="*70)

results = {
    "Database": "✅" if user and textbook else "⚠️",
    "Gemini API": "✅" if "API is working" in str(locals().get('response', '')) else "❌",
    "Note Generation": "✅" if 'result' in locals() and result else "❌",
    "Quiz Generation": "✅" if 'questions' in locals() and questions else "❌",
    "Search": "✅" if 'matches' in locals() and matches else "❌"
}

for key, value in results.items():
    print(f"   {key}: {value}")

print("\n" + "="*70)
print("💡 Next Steps:")
print("   - If all ✅: Your system is ready! Run 'python app.py'")
print("   - If any ❌: Check the error above and fix")
print("   - If Gemini ❌: Wait 24 hours for quota reset or get new key")
print("="*70)

db.close()