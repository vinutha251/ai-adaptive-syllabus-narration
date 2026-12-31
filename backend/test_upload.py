# test_upload.py - Isolated test to find the exact error

import os
import sys
import re
import traceback
from database.db import SessionLocal, init_db
from database.models import User, Textbook, Topic

def test_upload():
    print("="*60)
    print("🔍 ISOLATED UPLOAD TEST")
    print("="*60)
    
    # Initialize database
    init_db()
    db = SessionLocal()
    
    try:
        # Get first user
        user = db.query(User).first()
        if not user:
            print("❌ No user found! Please create a user first.")
            return
        
        print(f"✅ Found user: {user.username} (ID: {user.id})")
        
        # Look for PDF in uploads folder
        uploads_dir = "uploads"
        pdf_files = []
        
        if os.path.exists(uploads_dir):
            pdf_files = [f for f in os.listdir(uploads_dir) if f.endswith('.pdf')]
            print(f"📁 Found {len(pdf_files)} PDF files in uploads folder:")
            for f in pdf_files:
                print(f"   - {f}")
        
        if not pdf_files:
            print("❌ No PDF files found in uploads folder!")
            print("   Please upload a PDF first using the web interface.")
            return
        
        # Use the first PDF found
        test_file = os.path.join(uploads_dir, pdf_files[0])
        print(f"\n✅ Using file: {test_file}")
        
        # Read PDF
        print("📄 Reading PDF...")
        import PyPDF2
        extracted_text = ""
        try:
            with open(test_file, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                total_pages = len(reader.pages)
                print(f"   Pages: {total_pages}")
                
                for page_num, page in enumerate(reader.pages):
                    try:
                        page_text = page.extract_text()
                        if page_text:
                            extracted_text += page_text + "\n"
                    except Exception as page_err:
                        print(f"   ⚠️ Page {page_num} error: {page_err}")
                        
        except Exception as e:
            print(f"❌ PDF read error: {e}")
            traceback.print_exc()
            return
        
        print(f"✅ Extracted {len(extracted_text)} characters")
        
        if not extracted_text.strip():
            print("❌ No text extracted!")
            return
        
        # Clean text function
        def clean_pdf_text(text):
            text = re.sub(r'-\n', '', text)
            text = re.sub(r'(\d)([A-Z])', r'\1 \2', text)
            text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
            text = re.sub(r'(?<![.?!:])\n(?!\n)', ' ', text)
            text = re.sub(r'\n{2,}', '\n\n', text)
            text = re.sub(r'[ \t]+', ' ', text)
            return text.strip()
        
        print("🧹 Cleaning text...")
        extracted_text = clean_pdf_text(extracted_text)
        print(f"✅ Cleaned text length: {len(extracted_text)}")
        
        # Extract topics
        print("🔍 Extracting topics...")
        def extract_topics_from_text(full_text):
            topics = []
            lines = full_text.split('\n')
            patterns = [r'^Chapter\s+\d+[:\s]', r'^CHAPTER\s+\d+[:\s]']
            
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
        
        topics_data = extract_topics_from_text(extracted_text)
        print(f"✅ Found {len(topics_data)} topics")
        for i, t in enumerate(topics_data[:5]):
            print(f"   {i+1}. {t['title'][:50]}...")
        
        # SAVE TO DATABASE
        print("\n💾 SAVING TO DATABASE...")
        print("="*60)
        
        try:
            print(f"   Creating Textbook with:")
            print(f"   - filename: {pdf_files[0]}")
            print(f"   - full_text length: {len(extracted_text)}")
            print(f"   - uploaded_by: {user.id}")
            
            textbook = Textbook(
                filename=pdf_files[0],
                full_text=extracted_text,
                uploaded_by=user.id
            )
            db.add(textbook)
            print("   ✅ Added textbook to session")
            
            db.flush()
            print(f"   ✅ Flushed - Textbook ID: {textbook.id}")
            
            # Add topics
            for idx, t in enumerate(topics_data):
                topic = Topic(
                    textbook_id=textbook.id,
                    title=t['title'],
                    content_preview=t['content_preview']
                )
                db.add(topic)
                print(f"   ✅ Added topic {idx+1}: {t['title'][:30]}...")
            
            db.commit()
            print("   ✅ COMMITTED TO DATABASE!")
            
            print("\n" + "="*60)
            print("✅ TEST PASSED - Upload works!")
            print("="*60)
            print(f"📚 Textbook ID: {textbook.id}")
            print(f"📊 Topics: {len(topics_data)}")
            print("="*60)
            
        except Exception as db_error:
            db.rollback()
            print("\n❌ DATABASE ERROR!")
            print("="*60)
            print(f"Error Type: {type(db_error).__name__}")
            print(f"Error Message: {str(db_error)}")
            print("\nFull Traceback:")
            traceback.print_exc()
            print("="*60)
            
    except Exception as e:
        print("\n❌ GENERAL ERROR!")
        print("="*60)
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Message: {str(e)}")
        print("\nFull Traceback:")
        traceback.print_exc()
        print("="*60)
    finally:
        db.close()
        print("\n🔒 Database session closed")

if __name__ == "__main__":
    test_upload()