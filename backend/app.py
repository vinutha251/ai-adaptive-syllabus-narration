from flask import Flask, request, jsonify
from flask_cors import CORS
import hashlib
import uuid
import os
import re
import traceback
import sys
import logging
from datetime import datetime, timedelta
from database.models import RLQTable
from services.rl_agent import QLearningAgent, encode_state, compute_reward
from services.performance_predictor import predict_risk
from services.note_generator import generate_notes
import config
from database.db import SessionLocal, init_db
from database.models import (User, Textbook, Topic, QuizResult,SavedExplanation)
from services.semantic_search import semantic_search, find_best_chunk_for_topic, invalidate_index
from services.quiz_generator import generate_quiz_from_topic

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app_debug.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

CORS(app, supports_credentials=True)

init_db()

sessions_db = {}

def detect_intent(query):
    q = query.lower()
    if "types" in q or "kind" in q or "categories" in q:
        return "types"
    elif "example" in q:
        return "example"
    elif "what is" in q or "define" in q:
        return "definition"
    elif "advantage" in q or "benefit" in q:
        return "advantages"
    elif "explain" in q:
        return "explanation"
    else:
        return "general"

def format_answer(intent, content, query):
    if len(content) > 1500:
        content = content[:1500] + "..."
    content = re.sub(r'\s+', ' ', content).strip()

    if intent == "types":
        return "📚 **TYPES OF " + query.title() + "**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n" + content + "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n✅ Source: Your uploaded syllabus"
    elif intent == "definition":
        return "📖 **DEFINITION: " + query.title() + "**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n" + content + "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n✅ Source: Your uploaded syllabus"
    else:
        return "📘 **EXPLANATION: " + query.title() + "**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n" + content + "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n✅ Next: Take the quiz to test your understanding!"

def clean_pdf_text(text):
    text = re.sub(r'-\n', '', text)
    text = re.sub(r'(\d)([A-Z])', r'\1 \2', text)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    text = re.sub(r'(?<![.?!:])\n(?!\n)', ' ', text)
    text = re.sub(r'\n{2,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()

def extract_topics_from_text(full_text):
    topics = []
    lines = full_text.split('\n')

    patterns = [
        r'^Chapter\s+\d+[:\s]',
        r'^CHAPTER\s+\d+[:\s]',
        
    ]

    for i, line in enumerate(lines[:100]):
        line = line.strip()
        if len(line) < 5 or len(line) > 100:
            continue
        if re.match(r'^\d+$', line):
            continue

        for pattern in patterns:
            if re.match(pattern, line, re.IGNORECASE):
                clean_title = re.sub(r'^Chapter\s+\d+[:\s]*', '', line, flags=re.IGNORECASE)
                clean_title = re.sub(r'^\d+\.\s*', '', clean_title)
                clean_title = clean_title.strip()

                real_words = re.findall(r'[A-Za-z]{3,}', clean_title)
                if len(clean_title) > 5 and len(real_words) >= 2:
                    content = ""
                    for j in range(i+1, min(i+10, len(lines))):
                        if lines[j].strip():
                            content += lines[j].strip() + " "
                    content = content[:400] + "..." if len(content) > 400 else content
                    topics.append({'title': clean_title[:70], 'content_preview': content})
                break

    unique_topics = []
    seen = set()
    for t in topics:
        if t['title'] not in seen:
            seen.add(t['title'])
            unique_topics.append(t)

    if not unique_topics:
        paragraphs = [p.strip() for p in full_text.split('\n\n') if len(p.strip()) > 150]

        if len(paragraphs) < 3:
            sentences = re.split(r'(?<=[.!?])\s+', full_text)
            sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
            chunk_size = max(4, len(sentences) // 8) or 1
            paragraphs = [' '.join(sentences[i:i+chunk_size]) for i in range(0, len(sentences), chunk_size)]
            paragraphs = [p for p in paragraphs if len(p) > 100]

        for idx, para in enumerate(paragraphs[:10]):
            first_sentence = re.split(r'(?<=[.!?])\s', para)[0]
            title = first_sentence[:55].strip()
            if len(title) < 15:
                title = f"Section {idx+1}"
            unique_topics.append({'title': title, 'content_preview': para[:400]})

    return unique_topics[:10]

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hashed):
    return hash_password(password) == hashed

def generate_session_token():
    return str(uuid.uuid4())

def is_authenticated():
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    session = sessions_db.get(token)
    if not session or session['expires_at'] <= datetime.now():
        return None

    db = SessionLocal()
    try:
        return db.query(User).filter_by(username=session['username']).first()
    finally:
        db.close()

@app.route('/')
def home():
    return jsonify({'message': 'AI-Scribe API Running', 'status': 'active'})

@app.route('/api/auth/register', methods=['POST'])
def register():
    db = SessionLocal()
    try:
        data = request.json
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()

        if not username or not password:
            return jsonify({'error': 'Username and password required'}), 400
        if len(username) < 3:
            return jsonify({'error': 'Username must be at least 3 characters'}), 400
        if len(password) < 4:
            return jsonify({'error': 'Password must be at least 4 characters'}), 400
        if db.query(User).filter_by(username=username).first():
            return jsonify({'error': 'Username already exists'}), 400

        user = User(
            username=username,
            password_hash=hash_password(password),
            name=name or username,
            email=email or f'{username}@example.com',
        )
        db.add(user)
        db.commit()

        return jsonify({'success': True, 'message': 'Registration successful!', 'username': username})
    except Exception as e:
        db.rollback()
        logger.error(f"Register error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/auth/login', methods=['POST'])
def login():
    db = SessionLocal()
    try:
        data = request.json
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()

        user = db.query(User).filter_by(username=username).first()
        if not user or not verify_password(password, user.password_hash):
            return jsonify({'error': 'Invalid credentials'}), 401

        token = generate_session_token()
        sessions_db[token] = {'username': username, 'expires_at': datetime.now() + timedelta(days=config.SESSION_EXPIRY_DAYS)}

        return jsonify({'success': True, 'token': token, 'user': {'username': user.username, 'name': user.name}})
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    if token in sessions_db:
        del sessions_db[token]
    return jsonify({'success': True})

@app.route('/api/upload', methods=['POST'])
def upload_textbook():
    logger.info("="*60)
    logger.info("UPLOAD REQUEST STARTED")
    logger.info("="*60)
    
    user = is_authenticated()
    if not user:
        logger.warning("User not authenticated")
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        logger.info(f"User authenticated: {user.username} (ID: {user.id})")
        
        if 'file' not in request.files:
            logger.error("No file in request")
            return jsonify({'error': 'No file uploaded'}), 400

        file = request.files['file']
        if file.filename == '':
            logger.error("Empty filename")
            return jsonify({'error': 'No file selected'}), 400

        filename = file.filename
        logger.info(f"Processing file: {filename}")
        
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{user.username}_{filename}")
        file.save(filepath)
        logger.info(f"File saved to: {filepath}")

        extracted_text = ""
        if filename.endswith('.txt'):
            logger.info("Processing TXT file")
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                extracted_text = f.read()
        elif filename.endswith('.pdf'):
            logger.info("Processing PDF file")
            import PyPDF2
            pages_ok = 0
            pages_failed = 0
            try:
                with open(filepath, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    total_pages = len(reader.pages)
                    logger.info(f"PDF has {total_pages} pages")
                    for page_num, page in enumerate(reader.pages):
                        try:
                            page_text = page.extract_text()
                            if page_text:
                                extracted_text += page_text + "\n"
                                pages_ok += 1
                        except Exception as page_err:
                            pages_failed += 1
                            logger.warning(f"PDF page {page_num} failed: {page_err}")
                logger.info(f"PDF extraction: {pages_ok}/{total_pages} pages OK, {pages_failed} failed")
            except Exception as pdf_err:
                logger.error(f"PDF open error: {pdf_err}")
                if not extracted_text:
                    extracted_text = ""
        else:
            logger.info(f"Unsupported file type: {filename}")
            extracted_text = f"File {filename} uploaded"

        if not extracted_text.strip():
            logger.error("No text extracted from file")
            return jsonify({'error': 'Could not extract any readable text from this PDF. It may be a scanned/image-only PDF -- try a different file, or a .txt file instead.'}), 400

        logger.info(f"Extracted text length: {len(extracted_text)} characters")
        
        extracted_text = clean_pdf_text(extracted_text)
        logger.info(f"Cleaned text length: {len(extracted_text)} characters")
        
        topics_data = extract_topics_from_text(extracted_text)
        logger.info(f"Extracted {len(topics_data)} topics")

        # Log database operation
        logger.info("Creating Textbook record...")
        textbook = Textbook(
            filename=filename, 
            full_text=extracted_text, 
            uploaded_by=user.id
        )
        db.add(textbook)
        logger.info("Flushing to get textbook ID...")
        db.flush()
        logger.info(f"Textbook ID: {textbook.id}")

        # Add topics
        logger.info(f"Adding {len(topics_data)} topics...")
        for idx, t in enumerate(topics_data):
            topic = Topic(
                textbook_id=textbook.id, 
                title=t['title'], 
                content_preview=t['content_preview']
            )
            db.add(topic)
            logger.debug(f"Added topic {idx+1}: {t['title'][:50]}")

        logger.info("Committing to database...")
        db.commit()
        logger.info("Database commit successful!")

        response_data = {
            'success': True, 
            'textbook_id': textbook.id, 
            'topics': [t['title'] for t in topics_data], 
            'message': f'✅ Uploaded! Found {len(topics_data)} topics from {len(extracted_text)} characters of text.'
        }
        logger.info("Upload completed successfully!")
        return jsonify(response_data)
    
    except Exception as e:
        db.rollback()
        error_msg = str(e)
        error_type = type(e).__name__
        
        logger.error("="*60)
        logger.error("🚨 UPLOAD ERROR")
        logger.error("="*60)
        logger.error(f"Error Type: {error_type}")
        logger.error(f"Error Message: {error_msg}")
        logger.error("Full Traceback:")
        logger.error(traceback.format_exc())
        logger.error("="*60)
        
        # Also print to console for immediate visibility
        print("\n" + "="*60)
        print("🚨 UPLOAD ERROR - CHECK app_debug.log FOR DETAILS")
        print("="*60)
        print(f"Error Type: {error_type}")
        print(f"Error Message: {error_msg}")
        print("="*60 + "\n")
        
        return jsonify({
            'error': f'{error_type}: {error_msg}',
            'debug': 'Check server logs for details'
        }), 500
    finally:
        db.close()
        logger.info("Database session closed")

@app.route('/api/search', methods=['POST'])
def search_content():
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        data = request.json
        query = data.get('query', '').strip()
        textbook_id = data.get('textbook_id')
        difficulty = data.get('difficulty', 'medium')  # Get difficulty from frontend

        if not query:
            return jsonify({'success': False, 'error': 'Query is required'}), 400
        if not textbook_id:
            return jsonify({'success': False, 'error': 'Textbook ID is required'}), 400

        textbook = db.query(Textbook).filter_by(id=textbook_id).first()
        if not textbook:
            return jsonify({'success': False, 'error': 'Textbook not found'}), 404

        full_text = textbook.full_text
        if not full_text:
            return jsonify({'success': True, 'results': [{'answer': '❌ No syllabus content uploaded.'}], 'count': 0})

        # ============================================================
        # FIX: Use adaptive teaching instead of raw text
        # ============================================================
        
        # Get student's average score for adaptive teaching
        results = db.query(QuizResult).filter_by(user_id=user.id).all()
        avg_score = sum(r.score for r in results) / len(results) if results else None
        
        print(f"🔍 Search: '{query}' at {difficulty} level (Student avg: {avg_score})")
        
        # Generate adaptive teaching explanation using Gemini
        notes_body = generate_notes(query, textbook_id, full_text, difficulty, avg_score)
        
        if notes_body:
            # Format the teaching explanation
            difficulty_icons = {
                'easy': '🌱',
                'medium': '📘',
                'hard': '🔥'
            }
            difficulty_labels = {
                'easy': 'BEGINNER EXPLANATION',
                'medium': 'ENGINEERING EXPLANATION',
                'hard': 'ADVANCED EXPLANATION'
            }
            
            answer = f"{difficulty_icons.get(difficulty, '📘')} **{difficulty_labels.get(difficulty, 'EXPLANATION')}**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{notes_body}\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n✅ **Next:** Take the quiz to test your understanding!"
            
            return jsonify({
                'success': True,
                'query': query,
                'intent': 'explanation',
                'difficulty_used': difficulty,
                'student_performance': avg_score,
                'results': [{
                    'question': query,
                    'answer': answer,
                    'relevance': 1.0
                }],
                'count': 1
            })
        else:
            # Fallback: If generate_notes fails, use semantic search
            print("⚠️ generate_notes failed, using semantic search fallback")
            intent = detect_intent(query)
            matches = semantic_search(query, textbook_id, full_text, top_k=3)
            
            if matches:
                best_match = matches[0]
                answer = format_answer(intent, best_match["chunk"], query)
                return jsonify({
                    'success': True,
                    'query': query,
                    'intent': intent,
                    'results': [{
                        'question': query,
                        'answer': answer,
                        'relevance': best_match['score']
                    }],
                    'count': len(matches)
                })
            else:
                return jsonify({
                    'success': True,
                    'results': [{
                        'answer': f'❌ No relevant match found for "{query}". Try rephrasing your question.'
                    }],
                    'count': 0
                })

    except Exception as e:
        print(f"Search error: {str(e)}")
        traceback.print_exc()
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/simplify', methods=['POST'])
def simplify_answer():
    """Generate difficulty-adaptive explanations based on selected difficulty"""
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        data = request.json
        topic = data.get('topic', '').strip()
        difficulty = data.get('difficulty', 'medium')
        textbook_id = data.get('textbook_id')

        if not topic:
            return jsonify({'success': False, 'error': 'Topic is required'}), 400
        if not textbook_id:
            return jsonify({'success': False, 'error': 'Textbook ID is required'}), 400

        textbook = db.query(Textbook).filter_by(id=textbook_id).first()
        if not textbook:
            return jsonify({'success': False, 'error': 'Textbook not found'}), 404

        full_text = textbook.full_text
        if not full_text:
            return jsonify({'success': False, 'error': 'No textbook content found'}), 404

        # Generate notes with difficulty-based prompts
        notes_body = generate_notes(topic, textbook_id, full_text, difficulty)

        if notes_body:
            # Add difficulty-specific prefix and suffix
            if difficulty == 'easy':
                prefix = "🌱 **BEGINNER EXPLANATION**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                suffix = "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n✅ **What's next?** Take the beginner-friendly quiz to test your understanding!"
                
            elif difficulty == 'medium':
                prefix = "📘 **ENGINEERING EXPLANATION**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                suffix = "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n⚡ **Challenge yourself!** Take the standard quiz to test your knowledge."
                
            else:  # hard
                prefix = "🔥 **ADVANCED EXPLANATION**\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                suffix = "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n🏆 **Expert challenge!** Test your advanced knowledge with the expert quiz."

            explanation = prefix + notes_body + suffix

            return jsonify({
                'success': True,
                'topic': topic,
                'difficulty': difficulty,
                'answer': explanation,
                'source': 'textbook',
                'difficulty_levels': {
                    'easy': '🌟 Beginner level - Simple language, examples',
                    'medium': '📚 Engineering level - Technical but accessible',
                    'hard': '🎯 Advanced level - Full technical depth'
                },
                'current_level': difficulty
            })
        else:
            return jsonify({
                'success': False,
                'error': f'No content found for "{topic}". Try another topic or upload more textbooks.'
            })

    except Exception as e:
        logger.error(f"Simplify error: {str(e)}")
        logger.error(traceback.format_exc())
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/adaptive-explain', methods=['POST'])
def adaptive_explain():
    """Generate explanation where difficulty is automatically determined by RL"""
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        data = request.json
        topic = data.get('topic', '').strip()
        textbook_id = data.get('textbook_id')
        student_level = data.get('student_level', 'medium')

        if not topic or not textbook_id:
            return jsonify({'error': 'Topic and textbook_id required'}), 400

        qrow = db.query(RLQTable).filter_by(user_id=user.id).first()
        agent = QLearningAgent(qrow.qtable_json if qrow else None)
        
        results = db.query(QuizResult).filter_by(user_id=user.id).all()
        avg_score = sum(r.score for r in results) / len(results) if results else 70
        
        risk_label, risk_prob = predict_risk(viewed_explanation_before_quiz=True)
        
        state = encode_state(student_level, avg_score, risk_label)
        rl_difficulty = agent.choose_action(state)
        
        difficulty = student_level if student_level != 'medium' else rl_difficulty
        
        textbook = db.query(Textbook).filter_by(id=textbook_id).first()
        notes_body = generate_notes(topic, textbook_id, textbook.full_text, difficulty)
        
        if notes_body:
            return jsonify({
                'success': True,
                'topic': topic,
                'rl_chosen_difficulty': rl_difficulty,
                'used_difficulty': difficulty,
                'explanation': notes_body,
                'reasoning': f"RL selected '{difficulty}' based on your performance (avg: {avg_score:.0f}%, risk: {risk_label})",
                'performance_insights': {
                    'average_score': avg_score,
                    'risk_level': risk_label,
                    'quiz_count': len(results),
                    'suggested_difficulty': rl_difficulty
                }
            })
        else:
            return jsonify({'error': 'Could not generate explanation'}), 404

    except Exception as e:
        logger.error(f"Adaptive explain error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/compare-difficulties', methods=['POST'])
def compare_difficulties():
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        data = request.json
        topic = data.get('topic', '').strip()
        textbook_id = data.get('textbook_id')

        if not topic or not textbook_id:
            return jsonify({'error': 'Topic and textbook_id required'}), 400

        textbook = db.query(Textbook).filter_by(id=textbook_id).first()
        if not textbook:
            return jsonify({'error': 'Textbook not found'}), 404

        explanations = {}
        for difficulty in ['easy', 'medium', 'hard']:
            notes = generate_notes(topic, textbook_id, textbook.full_text, difficulty)
            explanations[difficulty] = notes if notes else "Could not generate at this level"

        return jsonify({
            'success': True,
            'topic': topic,
            'explanations': explanations,
            'comparison': {
                'easy': '🌟 Beginner - Simple terms, lots of examples',
                'medium': '📘 Engineering - Technical terms with context',
                'hard': '🔥 Advanced - Full depth, algorithms, research'
            }
        })

    except Exception as e:
        logger.error(f"Compare difficulties error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/generate-quiz', methods=['POST'])
def generate_quiz():
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        data = request.json
        topic = data.get('topic', 'General')
        textbook_id = data.get('textbook_id')
        difficulty = data.get('difficulty', 'medium')

        textbook = db.query(Textbook).filter_by(id=textbook_id).first() if textbook_id else None
        full_text = textbook.full_text if textbook else ''

        questions = generate_quiz_from_topic(topic, textbook_id, full_text, num_questions=5, difficulty=difficulty) if full_text else []

        if not questions:
            return jsonify({'success': False, 'error': 'Not enough content to generate a quiz for this topic. Try a different topic or upload more content.'}), 400

        return jsonify({'success': True, 'quiz_id': str(uuid.uuid4())[:8], 'topic': topic, 'difficulty': difficulty, 'questions': questions})
    except Exception as e:
        logger.error(f"Generate quiz error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/submit-quiz', methods=['POST'])
@app.route('/api/submit-quiz', methods=['POST'])
def submit_quiz():
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        data = request.json
        answers = data.get('answers', [])
        topic = data.get('topic', 'General')
        difficulty = data.get('difficulty', 'medium')

        # Calculate latest quiz score
        score = sum(1 for a in answers if a.get('selected') == a.get('correct'))
        latest_score = (score / len(answers)) * 100 if answers else 0

        # Get previous quiz result for improvement tracking
        previous_result = db.query(QuizResult).filter_by(
            user_id=user.id, 
            topic=topic
        ).order_by(QuizResult.timestamp.desc()).first()
        previous_score = previous_result.score if previous_result else None

        # Save this quiz result
        db.add(QuizResult(user_id=user.id, topic=topic, difficulty=difficulty, score=latest_score))
        db.commit()

        # Get Q-table for RL agent
        qrow = db.query(RLQTable).filter_by(user_id=user.id).first()
        agent = QLearningAgent(qrow.qtable_json if qrow else None)

        # Get risk label from performance predictor
        risk_label, risk_prob = predict_risk(viewed_explanation_before_quiz=True)

        # ============================================================
        # KEY CHANGE: Use LATEST score for RL decision
        # NOT the overall average
        # ============================================================
        
        # Encode state using LATEST score
        state = encode_state(difficulty, latest_score, risk_label)
        
        # Choose next action based on LATEST score
        next_difficulty = agent.choose_action(state, latest_score)
        
        # Compute reward using LATEST score and improvement
        reward = compute_reward(next_difficulty, latest_score, risk_label, previous_score)
        
        # Next state for Q-learning
        next_state = encode_state(next_difficulty, latest_score, risk_label)
        
        # Update Q-table
        agent.update(state, next_difficulty, reward, next_state)

        # Save updated Q-table
        if qrow:
            qrow.qtable_json = agent.to_json()
        else:
            qrow = RLQTable(user_id=user.id, qtable_json=agent.to_json())
            db.add(qrow)
        db.commit()

        # ============================================================
        # Generate structured RL decision output
        # ============================================================
        rl_decision = agent.decide_next_action(
            latest_score=latest_score,
            current_difficulty=difficulty,
            topic=topic,
            previous_score=previous_score
        )

        # Suggestions based on difficulty
        suggestions = {
            "easy": "📚 Building your foundation -- Easy mode next",
            "medium": "📘 Solid progress -- Medium mode next",
            "hard": "🔥 You're ready -- Hard mode next",
        }

        return jsonify({
            'success': True,
            'score': score,
            'total_questions': len(answers),
            'percentage': latest_score,
            'previous_score': previous_score,
            'improvement': latest_score - previous_score if previous_score is not None else None,
            'next_difficulty': next_difficulty,
            'suggestion': suggestions.get(next_difficulty, "Continue learning!"),
            'risk_label': risk_label,
            'reward': reward,
            # RL Decision details
            'rl_decision': rl_decision,
            # Performance insights
            'performance_insights': {
                'latest_score': latest_score,
                'previous_score': previous_score,
                'difficulty_used': difficulty,
                'topic': topic,
                'action': rl_decision.get('action', 'reinforce'),
                'reason': rl_decision.get('reason', 'No reason provided')
            }
        })
        
    except Exception as e:
        db.rollback()
        logger.error(f"Submit quiz error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/progress', methods=['GET'])
def get_progress():
    user = is_authenticated()
    if not user:
        return jsonify({'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        results = db.query(QuizResult).filter_by(user_id=user.id).order_by(QuizResult.timestamp).all()
        avg_score = sum(r.score for r in results) / len(results) if results else 0

        return jsonify({'success': True, 'average_score': avg_score, 'total_quizzes': len(results), 'trend': 'Improving 📈' if len(results) > 1 else 'Just started 🎯'})
    except Exception as e:
        logger.error(f"Progress error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@app.route('/api/saved-explanations', methods=['POST'])
def save_explanation():
    user = is_authenticated()
    if not user:
        return jsonify({'success': False, 'error': 'Please login first'}), 401

    data = request.get_json(silent=True) or {}
    topic = (data.get('topic') or '').strip()
    difficulty = (data.get('difficulty') or '').strip()
    explanation = (data.get('explanation') or '').strip()

    if not topic or not explanation:
        return jsonify({
            'success': False,
            'error': 'Topic and explanation are required'
        }), 400

    if difficulty not in ('easy', 'medium', 'hard'):
        return jsonify({
            'success': False,
            'error': 'Invalid difficulty'
        }), 400

    db = SessionLocal()
    try:
        saved = SavedExplanation(
            user_id=user.id,
            topic=topic,
            difficulty=difficulty,
            explanation=explanation
        )
        db.add(saved)
        db.commit()
        db.refresh(saved)

        return jsonify({
            'success': True,
            'id': saved.id,
            'message': 'Explanation saved successfully'
        }), 201
    except Exception:
        db.rollback()
        app.logger.exception("Saving explanation failed")
        return jsonify({
            'success': False,
            'error': 'Could not save explanation'
        }), 500
    finally:
        db.close()


@app.route('/api/saved-explanations', methods=['GET'])
def get_saved_explanations():
    user = is_authenticated()
    if not user:
        return jsonify({'success': False, 'error': 'Please login first'}), 401

    db = SessionLocal()
    try:
        saved_items = (
            db.query(SavedExplanation)
            .filter_by(user_id=user.id)
            .order_by(SavedExplanation.created_at.desc())
            .all()
        )

        return jsonify({
            'success': True,
            'explanations': [
                {
                    'id': item.id,
                    'topic': item.topic,
                    'difficulty': item.difficulty,
                    'explanation': item.explanation,
                    'created_at': (
                        item.created_at.isoformat()
                        if item.created_at else None
                    )
                }
                for item in saved_items
            ]
        })
    except Exception:
        app.logger.exception("Loading saved explanations failed")
        return jsonify({
            'success': False,
            'error': 'Could not load saved explanations'
        }), 500
    finally:
        db.close()

if __name__ == '__main__':
    print("=" * 60)
    print("🌟 AI-Scribe -- DEBUG VERSION")
    print("=" * 60)
    print("📍 Server: http://localhost:5000")
    print(f"🗄️  DB: {config.DATABASE_URL}")
    print("📁 Log file: app_debug.log")
    print("=" * 60)
    app.run(debug=True, port=5000, use_reloader=False)