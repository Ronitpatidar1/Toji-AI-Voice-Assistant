import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    raise SystemExit("Missing GROQ_API_KEY environment variable.")

client = Groq(api_key=api_key)
model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

response = client.chat.completions.create(
    model=model,
    messages=[{"role": "user", "content": "Say hello like a calm AI assistant."}],
    temperature=0.2,
    max_tokens=120,
)

content = getattr(response.choices[0].message, "content", None)
if isinstance(content, list):
    content = " ".join(
        part.get("text", str(part)) if isinstance(part, dict) else str(part)
        for part in content
    )

print(content or response)