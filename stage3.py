import dns.resolver
import smtplib
import socket
import re

def generate_email_patterns(name: str, domain: str) -> list:
    """
    Generates common business email patterns for a given name and domain.
    """
    domain = domain.lower().strip()
    # Clean the name: keep alphanumeric and spaces, lowercase
    clean_name = re.sub(r'[^a-zA-Z0-9\s-]', '', name).lower().strip()
    parts = clean_name.split()
    
    if not parts:
        return [f"contact@{domain}"]
        
    first = parts[0]
    last = parts[-1] if len(parts) > 1 else ""
    
    patterns = []
    if last:
        patterns.append(f"{first}.{last}@{domain}")
        patterns.append(f"{first}@{domain}")
        patterns.append(f"{first[0]}{last}@{domain}")
        patterns.append(f"{first}{last}@{domain}")
        patterns.append(f"{first}{last[0]}@{domain}")
    else:
        patterns.append(f"{first}@{domain}")
        patterns.append(f"contact@{domain}")
        
    # Deduplicate while preserving order
    seen = set()
    return [x for x in patterns if not (x in seen or seen.add(x))]

def check_smtp_email(email: str, sender_email: str = "test@gmail.com") -> bool:
    """
    Performs an SMTP handshake (MX lookup + Port 25 RCPT TO check)
    to check if an email inbox exists.
    """
    domain = email.split('@')[-1]
    
    try:
        # 1. Resolve MX records
        records = dns.resolver.resolve(domain, 'MX')
        mx_records = [r for r in records]
        # Sort by priority (preference)
        mx_records.sort(key=lambda x: x.preference)
        if not mx_records:
            return False
        
        mx_server = str(mx_records[0].exchange).rstrip('.')
    except Exception as e:
        # DNS lookup failed
        return False
        
    # 2. SMTP socket check
    try:
        # Connect to MX server on Port 25 (standard SMTP port)
        server = smtplib.SMTP(timeout=5)
        server.connect(mx_server, 25)
        server.helo()
        server.mail(sender_email)
        code, message = server.rcpt(email)
        server.quit()
        
        # 250 means recipient address is valid/accepted
        if code == 250:
            return True
        return False
    except (socket.timeout, socket.error, smtplib.SMTPException) as e:
        # Connection error, timeout, or port 25 block (extremely common on home ISPs/VPSs)
        raise ConnectionError(f"SMTP check failed due to network/port block or timeout: {e}")

import os
import requests

def resolve_email(linkedin_url: str = "", name: str = "", domain: str = "") -> str:
    """
    Tries to find a verified email using Prospeo API (enriching by LinkedIn URL).
    Falls back to SMTP MX ping validation if Prospeo fails or is not configured.
    """
    api_key = os.getenv("PROSPEO_API_KEY")
    if api_key:
        url = "https://api.prospeo.io/enrich-person"
        headers = {
            "Content-Type": "application/json",
            "X-KEY": api_key
        }
        
        payload = {}
        if linkedin_url:
            payload = {
                "only_verified_email": True,
                "data": {
                    "linkedin_url": linkedin_url
                }
            }
        elif name and domain:
            name_parts = name.strip().split()
            first_name = name_parts[0] if len(name_parts) > 0 else ""
            last_name = name_parts[-1] if len(name_parts) > 1 else ""
            payload = {
                "only_verified_email": True,
                "data": {
                    "first_name": first_name,
                    "last_name": last_name,
                    "company_website": domain
                }
            }

        if payload:
            try:
                print(f"Calling Prospeo API for email resolution...")
                response = requests.post(url, json=payload, headers=headers, timeout=15)
                response.raise_for_status()
                data = response.json()
                
                email = data.get("person", {}).get("email")
                if email:
                    if isinstance(email, dict):
                        email = email.get("email")
                    if isinstance(email, str) and email.strip():
                        return email.strip()
            except Exception as e:
                print(f"⚠️ Prospeo resolution failed/errored: {e}. Falling back to local resolver.")
    else:
        print("ℹ️ PROSPEO_API_KEY not found in environment. Using local MX resolver.")

    # FALLBACK: Local MX lookup and pattern generation
    if not name or not domain:
        return f"contact@{domain}" if domain else "contact@example.com"
        
    patterns = generate_email_patterns(name, domain)
    
    # Try verifying each pattern
    for email in patterns:
        try:
            if check_smtp_email(email):
                return email
        except ConnectionError:
            # If port 25 is blocked, fall back to the most likely pattern (first.last or first)
            print(f"⚠️ SMTP verification failed (Port 25 blocked or timeout). Falling back to standard pattern: {patterns[0]}")
            return patterns[0]
        except Exception:
            # Other errors (e.g., SMTP rejection), check next pattern
            continue
            
    # If all failed or rejected, return the first pattern as a fallback
    return patterns[0]

