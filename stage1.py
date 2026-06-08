from google import genai
import os
import json
import time
import requests

def get_lookalikes(seed_domain: str, retries: int = 3) -> list:
    """
    Finds 10 lookalike/competitor domains for a given seed domain.
    Queries Groq first and falls back to Gemini if Groq fails.
    """
    prompt = (
        f"Identify 10 companies that are direct competitors or highly similar to the company of the domain '{seed_domain}'. "
        "Format the output strictly as a JSON list containing only the domain names (e.g., [\"competitor1.com\", \"competitor2.com\"]). "
        "Do not include any markdown formatting (like ```json), notes, explanations, or comments. Return ONLY the raw JSON list string."
    )
    
    # Try Groq first
    groq_api_key = os.getenv("GROQ_API_KEY")
    if groq_api_key:
        print(f"Attempting to fetch lookalike domains for '{seed_domain}' via Groq...")
        for attempt in range(retries):
            try:
                url = "https://api.groq.com/openai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {groq_api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": "llama-3.3-70b-versatile",
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.0
                }
                
                response = requests.post(url, json=payload, headers=headers, timeout=15)
                if response.status_code == 200:
                    text = response.json()["choices"][0]["message"]["content"].strip()
                    
                    # Clean up potential markdown formatting wrapping the JSON
                    if text.startswith("```"):
                        lines = text.splitlines()
                        lines = [line for line in lines if not line.startswith("```")]
                        text = "\n".join(lines).strip()
                    
                    domains = json.loads(text)
                    if isinstance(domains, list):
                        cleaned_domains = [d.strip().lower() for d in domains if isinstance(d, str) and "." in d]
                        print("Successfully retrieved lookalike domains from Groq.")
                        return cleaned_domains
                    else:
                        raise ValueError("Groq response was not a JSON list.")
                else:
                    raise ValueError(f"Groq API returned status code {response.status_code}: {response.text}")
            except Exception as e:
                print(f"⚠️ Groq lookalike attempt {attempt + 1} failed: {e}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    print("Groq lookup failed for all attempts. Falling back to Gemini...")
                    
    # Fallback to Gemini
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise ValueError("Neither GROQ_API_KEY nor GEMINI_API_KEY environment variable is set.")
    
    client = genai.Client(api_key=gemini_api_key)
    print(f"Attempting to fetch lookalike domains for '{seed_domain}' via Gemini...")
    
    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            text = response.text.strip()
            
            # Clean up potential markdown formatting wrapping the JSON
            if text.startswith("```"):
                lines = text.splitlines()
                lines = [line for line in lines if not line.startswith("```")]
                text = "\n".join(lines).strip()
            
            domains = json.loads(text)
            if isinstance(domains, list):
                cleaned_domains = [d.strip().lower() for d in domains if isinstance(d, str) and "." in d]
                print("Successfully retrieved lookalike domains from Gemini.")
                return cleaned_domains
            else:
                raise ValueError("Response was not a JSON list.")
        except Exception as e:
            if attempt < retries - 1:
                error_str = str(e).lower()
                if "429" in error_str or "resource_exhausted" in error_str or "quota" in error_str or "limit" in error_str:
                    time.sleep(20)  # Wait out the 429 rate limit window
                else:
                    time.sleep(2 ** attempt)  # Exponential backoff
                continue
            else:
                print(f"Error calling Gemini API for seed domain '{seed_domain}': {e}")
                raise e
    return []
