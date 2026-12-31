import os
import glob
from pypdf import PdfReader

# Setup standard string tokenizer
tokenize_func = lambda text: text.replace('.', ' . ').replace(',', ' , ').split()

print("\n" + "="*60)
print(f"--- LIVE DYNAMIC PDF TOKENIZATION DEMO ---")
print("="*60)

# 1. Target the uploads directory
upload_dir = "uploads"
pdf_files = glob.glob(os.path.join(upload_dir, "*.pdf"))

if not pdf_files:
    print(f"\n❌ [ERROR]: No PDF files found in '{upload_dir}/' folder.")
    print("Please upload a file via the app first.")
    print("="*60 + "\n")
    exit()

# 2. Sort files to grab the most recently uploaded PDF file
pdf_files.sort(key=os.path.getmtime, reverse=True)
latest_pdf = pdf_files[0]

print(f"\n[📖 OPENING LATEST UPLOAD]: {os.path.basename(latest_pdf)}")

try:
    # 3. Read the actual binary PDF file live
    reader = PdfReader(latest_pdf)
    first_page_text = reader.pages[0].extract_text()
    
    if not first_page_text or not first_page_text.strip():
        raise ValueError("The extracted text layer is empty (possible scanned image layout).")
    
    # Clean up whitespace and grab a sample slice (first 2-3 lines)
    lines = [line.strip() for line in first_page_text.split('\n') if line.strip()]
    extracted_text = " ".join(lines[:3])                                      # Combines the first two structural lines
    
    # Cap string length for a clean terminal layout demo
    if len(extracted_text) > 150:
        extracted_text = extracted_text[:147] + "..."

except Exception as e:
    print(f"\n⚠️ [EXTRACTION ERROR]: Could not parse text layer. Reason: {e}")
    print("="*60 + "\n")
    exit()

print(f"\n[📊 LIVE EXTRACTED TEXT]:\n    👉 \"{extracted_text}\"")

# 4. Tokenize the live extracted payload
tokens = tokenize_func(extracted_text)

print(f"\n[🔢 PERFORMANCE METRICS]:")
print(f"    • Total Tokens Generated: {len(tokens)}")
print(f"    • Tokenizer Engine: Standard Python Tokenizer")

print("\n[🚀 LIVE TERMINAL TOKEN STREAM]:")
for i, token in enumerate(tokens, 1):
    print(f"    Token {i:02d}: -> [{token}]")

print("="*60 + "\n")
