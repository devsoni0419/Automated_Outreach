import os
import requests
import re

def get_decision_makers(domain: str, limit: int = 2) -> list:
    """
    Given a company domain (e.g., 'stripe.com'), queries Serper.dev Google Search API
    using a LinkedIn dork to find C-suite/VP/Director level people, their name,
    title, and LinkedIn profile URL. Returns up to 'limit' contacts.
    """
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        raise ValueError("SERPER_API_KEY environment variable is not set.")
        
    # Extract clean company name from domain (e.g. 'stripe.com' -> 'Stripe', 'amazon.co.uk' -> 'Amazon')
    domain_parts = domain.split('.')
    if len(domain_parts) > 2:
        sld = domain_parts[-2].lower()
        if sld in {'co', 'com', 'org', 'net', 'gov', 'edu', 'ltd', 'me', 'ac', 'nom', 'biz', 'info'} or len(sld) <= 3:
            company_name = domain_parts[-3].capitalize()
        else:
            company_name = domain_parts[-2].capitalize()
    elif len(domain_parts) > 1:
        company_name = domain_parts[-2].capitalize()
    else:
        company_name = domain.capitalize()
        
    # Query to search for decision makers on LinkedIn
    query = f'site:linkedin.com/in "{company_name}" ("CEO" OR "VP" OR "Founder" OR "Chief" OR "Director" OR "Head of")'
    
    url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": api_key,
        "Content-Type": "application/json"
    }
    payload = {
        "q": query,
        "num": 10  # Fetch top 10 results to inspect
    }
    
    contacts = []
    seen_links = set()
    
    try:
        response = requests.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        
        organic_results = data.get("organic", [])
        if not organic_results:
            return []
            
        for result in organic_results:
            title = result.get("title", "")
            link = result.get("link", "")
            snippet = result.get("snippet", "")
            
            # Ensure it is a valid personal LinkedIn profile URL
            if "linkedin.com/in/" in link and "/dir/" not in link:
                if link in seen_links:
                    continue
                seen_links.add(link)
                
                name = ""
                role = "Decision Maker"
                
                # Split by typical separators
                parts = re.split(r'[-–|]', title)
                if len(parts) > 0:
                    name = parts[0].strip()
                if len(parts) > 1:
                    role = parts[1].strip()
                    
                # Clean up if name is generic
                if not name or name.lower() in ["linkedin", "login", "sign in", "profiles"] or len(name) > 40:
                    name = "Executive"
                    
                role = re.sub(r'(?i)\b(linkedin|profile)\b', '', role).strip(" ,|")
                if not role:
                    role = "Executive"
                    
                contacts.append({
                    "name": name,
                    "title": role,
                    "linkedin_url": link,
                    "company_name": company_name,
                    "snippet": snippet
                })
                
                if len(contacts) >= limit:
                    break
                    
    except Exception as e:
        print(f"Error querying Serper.dev for domain '{domain}': {e}")
        
    return contacts
