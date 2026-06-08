import sys
import os
import json
import time
from dotenv import load_dotenv

# Import our stage modules
from stage1 import get_lookalikes
from stage2 import get_decision_makers
from stage3 import resolve_email
from stage4 import generate_email_copy, send_email

# Load environment variables
load_dotenv()

# Initialize colorama if installed
try:
    from colorama import init, Fore, Style
    init(autoreset=True)
    USE_COLORS = True
except ImportError:
    USE_COLORS = False
    # Fallback to no colors
    class DummyColor:
        def __getattr__(self, name):
            return ""
    Fore = DummyColor()
    Style = DummyColor()

def print_banner():
    if USE_COLORS:
        banner = f"""
{Fore.CYAN}{Style.BRIGHT}================================================================
  {Fore.MAGENTA}🎤 Vocallabs Outreach Pipeline{Fore.CYAN} - End-to-End Automated Outreach
================================================================{Style.RESET_ALL}
"""
    else:
        banner = """
================================================================
  Vocallabs Outreach Pipeline - End-to-End Automated Outreach
================================================================
"""
    print(banner)

def print_step(step_num, title):
    if USE_COLORS:
        print(f"\n{Fore.BLUE}{Style.BRIGHT}[Stage {step_num}] {Fore.WHITE}{Style.BRIGHT}{title}...")
        print(f"{Fore.BLUE}----------------------------------------------------------------{Style.RESET_ALL}")
    else:
        print(f"\n[Stage {step_num}] {title}...")
        print("----------------------------------------------------------------")

def print_success(msg):
    if USE_COLORS:
        print(f"{Fore.GREEN}{Style.BRIGHT}✓ {msg}{Style.RESET_ALL}")
    else:
        print(f"✓ {msg}")

def print_warning(msg):
    if USE_COLORS:
        print(f"{Fore.YELLOW}{Style.BRIGHT}⚠️ {msg}{Style.RESET_ALL}")
    else:
        print(f"⚠️ {msg}")

def print_error(msg):
    if USE_COLORS:
        print(f"{Fore.RED}{Style.BRIGHT}❌ {msg}{Style.RESET_ALL}")
    else:
        print(f"❌ {msg}")

def print_info(msg):
    if USE_COLORS:
        print(f"{Fore.CYAN}ℹ {msg}{Style.RESET_ALL}")
    else:
        print(f"ℹ {msg}")

def check_env():
    """
    Checks that all required API keys and SMTP/Brevo credentials are present in the environment.
    """
    required_vars = ["SERPER_API_KEY", "PROSPEO_API_KEY"]
    missing = [var for var in required_vars if not os.getenv(var)]
    
    # Check that we have at least one LLM key
    if not os.getenv("GROQ_API_KEY") and not os.getenv("GEMINI_API_KEY"):
        missing.append("GROQ_API_KEY or GEMINI_API_KEY")
        
    # Check that we have at least one way of sending emails
    has_brevo = bool(os.getenv("BREVO_API_KEY") and os.getenv("BREVO_SENDER_EMAIL"))
    has_smtp = bool(os.getenv("SMTP_USER") and os.getenv("SMTP_PORT"))
    
    if not has_brevo and not has_smtp:
        missing.append("BREVO_API_KEY (and BREVO_SENDER_EMAIL) OR SMTP_USER (and SMTP_PORT)")
        
    if missing:
        print_error(f"Missing required environment variables: {', '.join(missing)}")
        print_info("Please ensure your .env file contains these parameters.")
        return False
    return True


def send_lead_email(lead: dict) -> bool:
    print_info(f"Sending email to {lead['name']} ({lead['email']})...")
    try:
        success = send_email(lead['email'], lead['email_copy']['subject'], lead['email_copy']['body'])
        if success:
            print_success(f"Email sent successfully to {lead['email']}.")
            return True
        else:
            print_error(f"Failed to send email to {lead['email']}.")
            return False
    except Exception as e:
        print_error(f"Error sending email to {lead['email']}: {e}")
        return False

def review_and_send_emails(leads: list) -> list:
    """
    Shows a summary checkpoint and lets the user approve/edit/skip emails.
    """
    if not leads:
        print_warning("No valid prospects found to process in the outreach stage.")
        return []

    print_step(5, "Safety Checkpoint & Summary")
    
    # Display summary table of all prospects
    print(f"\n{Fore.YELLOW}{Style.BRIGHT}Summary of Leads Discovered:{Style.RESET_ALL}" if USE_COLORS else "\nSummary of Leads Discovered:")
    print(f"{'#':<3} | {'Company':<15} | {'Name':<20} | {'Title':<25} | {'Email':<25}")
    print("-" * 96)
    for idx, lead in enumerate(leads):
        comp = lead.get('company_name', lead['domain'])
        # Truncate values to fit the table format cleanly
        comp_disp = comp[:15]
        name_disp = lead['name'][:20]
        title_disp = lead['title'][:25]
        email_disp = lead['email'][:25]
        print(f"{idx+1:<3} | {comp_disp:<15} | {name_disp:<20} | {title_disp:<25} | {email_disp:<25}")
    print("-" * 96)

    if USE_COLORS:
        print(f"\n{Fore.GREEN}{Style.BRIGHT}Actions Available:{Style.RESET_ALL}")
    else:
        print("\nActions Available:")
    print("  [1] Send All Emails (Instant)")
    print("  [2] Review and Edit Individually")
    print("  [3] Skip All & Save Logs")
    
    while True:
        choice = input(f"\nChoose action (1/2/3): ").strip()
        if choice in ['1', '2', '3']:
            break
        print_warning("Invalid choice. Please select 1, 2, or 3.")
    
    sent_leads = []
    
    if choice == '1':
        print_info("Processing Bulk Send...")
        for lead in leads:
            success = send_lead_email(lead)
            lead['send_status'] = 'sent' if success else 'failed'
            sent_leads.append(lead)
            
    elif choice == '2':
        for idx, lead in enumerate(leads):
            if USE_COLORS:
                print(f"\n{Fore.MAGENTA}{Style.BRIGHT}======================================================================")
                print(f" Lead {idx+1}/{len(leads)}: {lead['name']} ({lead['title']}) at {lead['company_name']}")
                print(f" Email: {lead['email']}")
                print(f"----------------------------------------------------------------------{Style.RESET_ALL}")
            else:
                print(f"\n======================================================================")
                print(f" Lead {idx+1}/{len(leads)}: {lead['name']} ({lead['title']}) at {lead['company_name']}")
                print(f" Email: {lead['email']}")
                print(f"----------------------------------------------------------------------")
            print(f"{Fore.CYAN}Subject:{Style.RESET_ALL} {lead['email_copy']['subject']}" if USE_COLORS else f"Subject: {lead['email_copy']['subject']}")
            print(f"{Fore.CYAN}Body:{Style.RESET_ALL}\n{lead['email_copy']['body']}\n" if USE_COLORS else f"Body:\n{lead['email_copy']['body']}\n")
            if USE_COLORS:
                print(f"{Fore.MAGENTA}{Style.BRIGHT}======================================================================{Style.RESET_ALL}")
            else:
                print(f"======================================================================")
            
            while True:
                action = input("Actions: [S]end, [Sk]ip, [E]dit: ").strip().lower()
                if action in ['s', 'send']:
                    success = send_lead_email(lead)
                    lead['send_status'] = 'sent' if success else 'failed'
                    sent_leads.append(lead)
                    break
                elif action in ['sk', 'skip']:
                    print_info(f"Skipped email for {lead['name']}.")
                    lead['send_status'] = 'skipped'
                    sent_leads.append(lead)
                    break
                elif action in ['e', 'edit']:
                    new_subject = input(f"New Subject (Press Enter to keep '{lead['email_copy']['subject']}'): ").strip()
                    if new_subject:
                        lead['email_copy']['subject'] = new_subject
                    
                    print("Enter new email body (type 'END' on a new line to finish):")
                    body_lines = []
                    while True:
                        line = input()
                        if line.strip() == 'END':
                            break
                        body_lines.append(line)
                    if body_lines:
                        lead['email_copy']['body'] = '\n'.join(body_lines)
                    
                    print_success("Email copy updated.")
                    if USE_COLORS:
                        print(f"{Fore.CYAN}Subject:{Style.RESET_ALL} {lead['email_copy']['subject']}")
                        print(f"{Fore.CYAN}Body:{Style.RESET_ALL}\n{lead['email_copy']['body']}\n")
                    else:
                        print(f"Subject: {lead['email_copy']['subject']}")
                        print(f"Body:\n{lead['email_copy']['body']}\n")
                else:
                    print_warning("Invalid action. Please enter 'S', 'Sk', or 'E'.")
                    
    else:
        print_info("Skipping sending phase for all leads.")
        for lead in leads:
            lead['send_status'] = 'skipped'
            sent_leads.append(lead)
            
    return sent_leads

def main():
    print_banner()
    
    if not check_env():
        sys.exit(1)
        
    # Get seed domain
    if len(sys.argv) > 1:
        seed_domain = sys.argv[1].strip()
    else:
        seed_domain = input("Enter seed company domain (e.g. stripe.com): ").strip()
        
    if not seed_domain:
        print_error("Seed domain cannot be empty.")
        sys.exit(1)
        
    # Clean the input seed domain (e.g. strip http/https)
    seed_domain = seed_domain.replace("http://", "").replace("https://", "").replace("www.", "").split("/")[0].lower()
    
    print_info(f"Starting pipeline using seed domain: '{seed_domain}'")
    
    # -------------------------------------------------------------
    # Stage 1: Get Lookalike Companies
    # -------------------------------------------------------------
    print_step(1, "Find Lookalike Companies via Gemini")
    try:
        lookalikes = get_lookalikes(seed_domain)
        if not lookalikes:
            print_warning("No lookalike domains found.")
            sys.exit(0)
        print_success(f"Found {len(lookalikes)} lookalike companies:")
        for idx, domain in enumerate(lookalikes):
            print(f"  {idx+1}. {domain}")
    except Exception as e:
        print_error(f"Stage 1 failed: {e}")
        sys.exit(1)
        
    # -------------------------------------------------------------
    # Stage 2: Find Decision-Makers
    # -------------------------------------------------------------
    print_step(2, "Find Decision-Makers via Serper.dev LinkedIn search")
    prospects = []
    for domain in lookalikes:
        print_info(f"Searching for contact details at '{domain}'...")
        try:
            contacts = get_decision_makers(domain, limit=2)
            if contacts:
                for contact in contacts:
                    contact['domain'] = domain
                    prospects.append(contact)
                    print_success(f"Found contact: {contact['name']} - {contact['title']} ({contact['linkedin_url']})")
            else:
                print_warning(f"No decision makers found for domain '{domain}'")
        except Exception as e:
            print_error(f"Error fetching contacts for '{domain}': {e}")
            
    if not prospects:
        print_warning("No decision-makers were found. Exiting.")
        sys.exit(0)
        
    # -------------------------------------------------------------
    # Stage 3: Resolve Work Email IDs
    # -------------------------------------------------------------
    print_step(3, "Resolve and Verify Email Addresses via MX/SMTP handshake")
    valid_leads = []
    for prospect in prospects:
        name = prospect['name']
        domain = prospect['domain']
        linkedin_url = prospect.get('linkedin_url', '')
        print_info(f"Resolving email pattern for {name} ({domain})...")
        try:
            email = resolve_email(linkedin_url, name, domain)
            prospect['email'] = email
            valid_leads.append(prospect)
            print_success(f"Resolved Email: {email}")
        except Exception as e:
            print_error(f"Failed to resolve email for {name} on {domain}: {e}")
            
    if not valid_leads:
        print_warning("No email addresses were successfully resolved. Exiting.")
        sys.exit(0)
        
    # -------------------------------------------------------------
    # Stage 4: Send Personalized Outreach (Copy Gen)
    # -------------------------------------------------------------
    print_step(4, "Generate Personalized Outreach Emails via Gemini")
    leads_to_review = []
    for lead in valid_leads:
        print_info(f"Generating personalized email copy for {lead['name']} at {lead['company_name']}...")
        try:
            copy = generate_email_copy(lead)
            lead['email_copy'] = copy
            leads_to_review.append(lead)
            print_success(f"Copy generated for {lead['name']}: '{copy.get('subject')}'")
        except Exception as e:
            print_error(f"Failed to generate email copy for {lead['name']}: {e}")
            
    # -------------------------------------------------------------
    # Stage 5: Safety Checkpoint & Interactive Sending
    # -------------------------------------------------------------
    final_leads = review_and_send_emails(leads_to_review)
    
    # -------------------------------------------------------------
    # Persistence: Write Outreach Logs
    # -------------------------------------------------------------
    log_file = "outreach_run_log.json"
    run_log = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "seed_domain": seed_domain,
        "leads": final_leads
    }
    
    try:
        # Load existing run logs if file exists
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
            if isinstance(history, list):
                history.append(run_log)
            else:
                history = [history, run_log]
        else:
            history = [run_log]
            
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2)
            
        print(f"\n{Fore.GREEN}{Style.BRIGHT}==========================================" if USE_COLORS else "\n==========================================")
        print_success(f"Pipeline execution completed successfully!")
        print_info(f"All logs and run details written to '{log_file}'.")
        print(f"{Fore.GREEN}{Style.BRIGHT}==========================================" if USE_COLORS else "==========================================")
    except Exception as e:
        print_error(f"Failed to write run logs to {log_file}: {e}")

if __name__ == "__main__":
    main()
