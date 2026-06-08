from google import genai
import os
import json
import time
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def generate_email_copy(prospect: dict) -> dict:
    """
    Generates a personalized subject and body for the prospect.
    Queries Groq first and falls back to Gemini if Groq fails.
    """
    name = prospect.get("name", "Executive")
    title = prospect.get("title", "Decision Maker")
    company_name = prospect.get("company_name", "your company")
    snippet = prospect.get("snippet", "")
    
    prompt = (
        f"You are a Senior Outreach Specialist at Vocallabs. Write a highly personalized, short, and compelling cold outreach email to a prospect.\n\n"
        f"Prospect Details:\n"
        f"- Name: {name}\n"
        f"- Job Title: {title}\n"
        f"- Company: {company_name}\n"
        f"- Context (from LinkedIn/Search): {snippet}\n\n"
        f"Email Guidelines:\n"
        f"1. Make it brief (under 150 words) and conversational, not spammy.\n"
        f"2. Reference their role or the search context in a natural way.\n"
        f"3. Pitch Vocallabs' expertise in custom AI Agents, bespoke automation pipelines, and software development that saves teams hundreds of manual hours.\n"
        f"4. Include a clear, low-friction call-to-action (e.g., 'Are you open to a brief chat next week?').\n"
        f"5. Do NOT use placeholders. Generate the final actual text.\n"
        f"6. Output must be strictly a JSON object with two keys: 'subject' and 'body'. The body should be nicely formatted text (with line breaks where appropriate).\n"
        f"7. Return ONLY the raw JSON object string without any markdown code blocks (like ```json or ```)."
    )
    
    # 1. Try Groq first
    groq_api_key = os.getenv("GROQ_API_KEY")
    if groq_api_key:
        print(f"Attempting to generate email copy for {name} via Groq...")
        for attempt in range(3):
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
                        
                    data = json.loads(text)
                    if isinstance(data, dict) and "subject" in data and "body" in data:
                        print("Successfully generated email copy via Groq.")
                        return data
                    else:
                        raise ValueError("Groq response format is incorrect. Keys 'subject' and 'body' not found.")
                else:
                    raise ValueError(f"Groq API returned status code {response.status_code}: {response.text}")
            except Exception as e:
                print(f"⚠️ Groq copy generation attempt {attempt + 1} failed: {e}")
                if attempt < 2:
                    time.sleep(2 ** attempt)
                else:
                    print("Groq copy generation failed for all attempts. Falling back to Gemini...")
                    
    # 2. Try Gemini
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if gemini_api_key:
        print(f"Attempting to generate email copy for {name} via Gemini...")
        client = genai.Client(api_key=gemini_api_key)
        for attempt in range(3):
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
                    
                data = json.loads(text)
                if isinstance(data, dict) and "subject" in data and "body" in data:
                    print("Successfully generated email copy via Gemini.")
                    return data
                else:
                    raise ValueError("Gemini response format is incorrect. Keys 'subject' and 'body' not found.")
            except Exception as e:
                if attempt < 2:
                    error_str = str(e).lower()
                    if "429" in error_str or "resource_exhausted" in error_str or "quota" in error_str or "limit" in error_str:
                        time.sleep(20)  # Wait out the 429 rate limit window
                    else:
                        time.sleep(2 ** attempt)
                    continue
                else:
                    print(f"⚠️ Error generating email copy with Gemini: {e}")
    else:
        print("⚠️ GEMINI_API_KEY is not set.")
        
    # 3. Hardcoded fallback
    print("Using hardcoded fallback email copy.")
    return {
        "subject": f"Enhancing operations at {company_name}",
        "body": (
            f"Hi {name},\n\n"
            f"I came across your profile as {title} at {company_name}.\n\n"
            f"At Vocallabs, we design and build custom AI Agents and automated workflow pipelines "
            f"to eliminate manual overhead and scale operations.\n\n"
            f"Are you open to a quick 10-minute chat next week to explore how we can help your team?\n\n"
            f"Best regards,\n"
            f"The Vocallabs Team"
        )
    }

def send_email(to_email: str, subject: str, body: str) -> bool:
    """
    Sends an email using Brevo's Transactional Email REST API.
    Falls back to SMTP (Gmail/etc.) if BREVO_API_KEY is not configured.
    """
    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")
    sender_name = os.getenv("BREVO_SENDER_NAME", "Vocallabs Outreach")
    
    if api_key and sender_email:
        print("Calling Brevo Transactional Email API...")
        url = "https://api.brevo.com/v3/smtp/email"
        headers = {
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json"
        }
        
        # Convert line breaks to HTML for better formatting in email client
        html_body = body.replace("\n", "<br>")
        
        payload = {
            "sender": {
                "name": sender_name,
                "email": sender_email
            },
            "to": [
                {
                    "email": to_email
                }
            ],
            "subject": subject,
            "htmlContent": f"<html><body>{html_body}</body></html>"
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=12)
            if response.status_code in [200, 201, 202]:
                return True
            else:
                print(f"❌ Brevo API returned error ({response.status_code}): {response.text}")
                print("Falling back to local SMTP client...")
        except Exception as e:
            print(f"⚠️ Brevo API call failed: {e}. Falling back to local SMTP client...")

    # FALLBACK: Local SMTP (Gmail/Custom/Proton Bridge)
    smtp_user = os.getenv("SMTP_USER")
    # Support SMTP_PASSWORD first, fall back to SMTP_PORT if used for password
    smtp_password = os.getenv("SMTP_PASSWORD") or os.getenv("SMTP_PORT")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    
    if not smtp_user or not smtp_password:
        print("⚠️ SMTP credentials (SMTP_USER/SMTP_PASSWORD) are missing in the environment.")
        return False
        
    msg = MIMEMultipart()
    msg['From'] = f"Vocallabs Outreach <{smtp_user}>"
    msg['To'] = to_email
    msg['Subject'] = subject
    
    msg.attach(MIMEText(body, 'plain'))
    
    # Port resolution
    smtp_port = 587
    is_custom_port = False
    
    # Try parsing port from SMTP_PORT if it is a number
    smtp_port_env = os.getenv("SMTP_PORT")
    if smtp_port_env and smtp_port_env.isdigit():
        smtp_port = int(smtp_port_env)
        is_custom_port = True
        
    custom_port_env = os.getenv("SMTP_REAL_PORT")
    if custom_port_env and custom_port_env.isdigit():
        smtp_port = int(custom_port_env)
        is_custom_port = True
        
    try:
        # 1. Local/Bridge unencrypted ports (e.g. Proton Mail Bridge on 1025)
        if smtp_port in [1025, 25]:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                if smtp_password:
                    server.login(smtp_user, smtp_password)
                server.sendmail(smtp_user, to_email, msg.as_string())
            return True
            
        # 2. SSL/TLS port (typically 465)
        elif smtp_port == 465 or (not is_custom_port):
            try:
                with smtplib.SMTP_SSL(smtp_host, smtp_port if is_custom_port else 465, timeout=10) as server:
                    server.login(smtp_user, smtp_password)
                    server.sendmail(smtp_user, to_email, msg.as_string())
                return True
            except Exception as ssl_err:
                if is_custom_port:
                    raise ssl_err
                # If Gmail fallback, try port 587 next
                
        # 3. STARTTLS port (typically 587)
        if smtp_port == 587 or (not is_custom_port):
            with smtplib.SMTP(smtp_host, smtp_port if is_custom_port else 587, timeout=10) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.sendmail(smtp_user, to_email, msg.as_string())
            return True
            
        # 4. Fallback for any other custom SMTP port
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                try:
                    server.starttls()
                except Exception:
                    pass
                if smtp_password:
                    server.login(smtp_user, smtp_password)
                server.sendmail(smtp_user, to_email, msg.as_string())
            return True
            
    except Exception as err:
        print(f"❌ Failed fallback email to {to_email} via SMTP ({smtp_host}:{smtp_port}): {err}")
        return False

