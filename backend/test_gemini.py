from google import genai

client = genai.Client(api_key="")

response = client.models.generate_content(
    model="gemini-flash-latest",
    contents="Say 'Hello! Gemini is working!'"
)

print(response.text)