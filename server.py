import os
import sys
import json
import time
import threading
from flask import Flask, jsonify, request, render_template, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

# Import our stage modules
from stage1 import get_lookalikes
from stage2 import get_decision_makers
from stage3 import resolve_email
from stage4 import generate_email_copy, send_email

# Load environment variables
load_dotenv()

app = Flask(__name__, template_folder='templates', static_folder='static')
CORS(app)

# Global pipeline state
pipeline_state = {
    "status": "idle",          # idle, running, waiting_for_approval, sending, completed, failed
    "seed_domain": "",
    "current_stage": 0,
    "logs": [],
    "lookalikes": [],
    "prospects": [],
    "resolved_leads": [],
    "leads_to_review": [],
    "final_leads": [],
    "error_message": ""
}

state_lock = threading.Lock()

def add_log(message, log_type="info"):
    with state_lock:
        timestamp = time.strftime("%H:%M:%S")
        pipeline_state["logs"].append({
            "timestamp": timestamp,
            "message": message,
            "type": log_type
        })
        print(f"[{log_type.upper()}] {message}")

def check_env():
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
        
    return missing


def pipeline_thread_worker(seed_domain, auto_send=False):
    global pipeline_state
    
    try:
        # 1. Clean the seed domain
        seed_domain = seed_domain.replace("http://", "").replace("https://", "").replace("www.", "").split("/")[0].lower()
        
        with state_lock:
            pipeline_state["status"] = "running"
            pipeline_state["seed_domain"] = seed_domain
            pipeline_state["current_stage"] = 1
            pipeline_state["logs"] = []
            pipeline_state["lookalikes"] = []
            pipeline_state["prospects"] = []
            pipeline_state["resolved_leads"] = []
            pipeline_state["leads_to_review"] = []
            pipeline_state["final_leads"] = []
            pipeline_state["error_message"] = ""
            
        add_log(f"Starting pipeline run with seed domain: '{seed_domain}'", "info")
        
        # -------------------------------------------------------------
        # Stage 1: Find Lookalike Companies
        # -------------------------------------------------------------
        add_log("Stage 1: Finding 5 lookalike/competitor companies via Gemini...", "info")
        lookalikes = get_lookalikes(seed_domain)
        if not lookalikes:
            add_log("No lookalike domains found. Pipeline stopped.", "warning")
            with state_lock:
                pipeline_state["status"] = "completed"
            return
            
        with state_lock:
            pipeline_state["lookalikes"] = lookalikes
            pipeline_state["current_stage"] = 2
            
        add_log(f"Found {len(lookalikes)} lookalikes: {', '.join(lookalikes)}", "success")
        
        # -------------------------------------------------------------
        # Stage 2: Find Decision-Makers
        # -------------------------------------------------------------
        add_log("Stage 2: Searching for C-suite/VP decision-makers on LinkedIn via Serper.dev...", "info")
        prospects = []
        for idx, domain in enumerate(lookalikes):
            add_log(f"Searching decision-makers at '{domain}' ({idx+1}/{len(lookalikes)})...", "info")
            try:
                contacts = get_decision_makers(domain, limit=2)
                if contacts:
                    for contact in contacts:
                        contact['domain'] = domain
                        prospects.append(contact)
                        with state_lock:
                            pipeline_state["prospects"] = list(prospects)
                        add_log(f"Found contact: {contact['name']} - {contact['title']} ({contact['linkedin_url']})", "success")
                else:
                    add_log(f"No decision maker profile found for '{domain}'", "warning")
            except Exception as e:
                add_log(f"Error finding contacts for '{domain}': {e}", "error")
                
        if not prospects:
            add_log("No decision-makers discovered. Pipeline stopped.", "warning")
            with state_lock:
                pipeline_state["status"] = "completed"
            return
            
        with state_lock:
            pipeline_state["current_stage"] = 3
            
        # -------------------------------------------------------------
        # Stage 3: Resolve Work Email IDs
        # -------------------------------------------------------------
        add_log("Stage 3: Resolving verified work emails via MX/SMTP handshake...", "info")
        resolved_leads = []
        for idx, prospect in enumerate(prospects):
            name = prospect['name']
            domain = prospect['domain']
            linkedin_url = prospect.get('linkedin_url', '')
            add_log(f"Resolving email address for {name} at '{domain}' ({idx+1}/{len(prospects)})...", "info")
            try:
                email = resolve_email(linkedin_url, name, domain)
                prospect['email'] = email
                resolved_leads.append(prospect)
                with state_lock:
                    pipeline_state["resolved_leads"] = list(resolved_leads)
                add_log(f"Resolved Email: {email}", "success")
            except Exception as e:
                add_log(f"Failed to resolve email for {name} on {domain}: {e}", "error")
                
        if not resolved_leads:
            add_log("No email addresses could be resolved. Pipeline stopped.", "warning")
            with state_lock:
                pipeline_state["status"] = "completed"
            return
            
        with state_lock:
            pipeline_state["current_stage"] = 4
            
        # -------------------------------------------------------------
        # Stage 4: Generate Personalized Outreach
        # -------------------------------------------------------------
        add_log("Stage 4: Generating personalized outreach email copy via Gemini...", "info")
        leads_to_review = []
        for idx, lead in enumerate(resolved_leads):
            name = lead['name']
            company = lead.get('company_name', lead['domain'])
            add_log(f"Generating email copy for {name} at '{company}' ({idx+1}/{len(resolved_leads)})...", "info")
            try:
                # Add a tiny delay to help avoid hitting rate limits too fast
                if idx > 0:
                    time.sleep(1)
                copy = generate_email_copy(lead)
                lead['email_copy'] = copy
                leads_to_review.append(lead)
                with state_lock:
                    pipeline_state["leads_to_review"] = list(leads_to_review)
                add_log(f"Email copy generated for {name}.", "success")
            except Exception as e:
                add_log(f"Error generating copy for {name}: {e}", "error")
                
        # Check if auto_send is enabled
        if auto_send:
            add_log("Auto-Send enabled: skipping safety checkpoint and sending emails...", "info")
            approved_leads = []
            for lead in leads_to_review:
                lead_copy = lead.copy()
                lead_copy["action"] = "send"
                approved_leads.append(lead_copy)
            send_emails_thread_worker(approved_leads)
        else:
            with state_lock:
                pipeline_state["current_stage"] = 5
                pipeline_state["status"] = "waiting_for_approval"
            add_log("Stage 4 Complete. Safety Checkpoint: Awaiting user approval to send emails.", "warning")
        
    except Exception as e:
        add_log(f"Pipeline crashed with an unhandled exception: {e}", "error")
        with state_lock:
            pipeline_state["status"] = "failed"
            pipeline_state["error_message"] = str(e)

def send_emails_thread_worker(approved_leads):
    global pipeline_state
    
    with state_lock:
        pipeline_state["status"] = "sending"
        pipeline_state["final_leads"] = []
        
    add_log("Safety checkpoint approved. Beginning SMTP email dispatch...", "info")
    
    final_leads = []
    for idx, item in enumerate(approved_leads):
        lead = item.copy()
        email = lead.get('email')
        name = lead.get('name')
        subject = lead['email_copy']['subject']
        body = lead['email_copy']['body']
        action = lead.get('action', 'send')
        
        if action == 'send':
            add_log(f"Sending email to {name} ({email}) [{idx+1}/{len(approved_leads)}]...", "info")
            try:
                success = send_email(email, subject, body)
                if success:
                    lead['send_status'] = 'sent'
                    add_log(f"Email sent successfully to {email}.", "success")
                else:
                    lead['send_status'] = 'failed'
                    add_log(f"Failed to send email to {email}.", "error")
            except Exception as e:
                lead['send_status'] = 'failed'
                add_log(f"Error sending email to {email}: {e}", "error")
        else:
            lead['send_status'] = 'skipped'
            add_log(f"Skipping email for {name} ({email}).", "info")
            
        final_leads.append(lead)
        with state_lock:
            pipeline_state["final_leads"] = list(final_leads)
            
    # Persistence
    log_file = "outreach_run_log.json"
    run_log = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "seed_domain": pipeline_state["seed_domain"],
        "leads": final_leads
    }
    
    try:
        history = []
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                try:
                    history = json.load(f)
                    if not isinstance(history, list):
                        history = [history]
                except Exception:
                    pass
        history.append(run_log)
        
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2)
            
        add_log(f"Run data saved successfully to '{log_file}'.", "success")
    except Exception as e:
        add_log(f"Failed to write run history file: {e}", "error")
        
    with state_lock:
        pipeline_state["status"] = "completed"
        pipeline_state["current_stage"] = 6
        
    add_log("Outreach Pipeline Run Complete!", "success")

# API Endpoints
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/status', methods=['GET'])
def get_status():
    with state_lock:
        return jsonify(pipeline_state)

@app.route('/api/run', methods=['POST'])
def start_pipeline():
    global pipeline_state
    
    # Check if a pipeline is already running
    with state_lock:
        if pipeline_state["status"] in ["running", "sending"]:
            return jsonify({"error": "Pipeline is already active"}), 400
            
    data = request.json or {}
    seed_domain = data.get('seed_domain', '').strip()
    auto_send = data.get('auto_send', False)
    if not seed_domain:
        return jsonify({"error": "Seed domain is required"}), 400
        
    # Check environment variables
    missing_vars = check_env()
    if missing_vars:
        return jsonify({
            "error": f"Missing required environment variables: {', '.join(missing_vars)}. Check your .env file."
        }), 400
        
    # Start the worker thread
    t = threading.Thread(target=pipeline_thread_worker, args=(seed_domain, auto_send))
    t.daemon = True
    t.start()
    
    return jsonify({"message": "Pipeline started successfully", "seed_domain": seed_domain})

@app.route('/api/edit_lead', methods=['POST'])
def edit_lead():
    global pipeline_state
    
    data = request.json or {}
    domain = data.get('domain')
    email = data.get('email')
    subject = data.get('subject')
    body = data.get('body')
    
    if not domain or not email:
        return jsonify({"error": "domain and email are required parameters"}), 400
        
    with state_lock:
        edited = False
        # Find and edit in leads_to_review
        for lead in pipeline_state["leads_to_review"]:
            if lead['domain'] == domain and lead['email'] == email:
                lead['email_copy']['subject'] = subject
                lead['email_copy']['body'] = body
                edited = True
                break
        
        if edited:
            return jsonify({"message": "Lead copy updated successfully"})
        else:
            return jsonify({"error": "Lead not found in current run"}), 404

@app.route('/api/approve', methods=['POST'])
def approve_outreach():
    global pipeline_state
    
    with state_lock:
        if pipeline_state["status"] != "waiting_for_approval":
            return jsonify({"error": "Pipeline is not waiting for approval"}), 400
            
    data = request.json or {}
    approved_leads = data.get('leads', [])
    
    if not approved_leads:
        return jsonify({"error": "No leads approval payload provided"}), 400
        
    # Start email dispatching in background
    t = threading.Thread(target=send_emails_thread_worker, args=(approved_leads,))
    t.daemon = True
    t.start()
    
    return jsonify({"message": "Email sending initiated"})

@app.route('/api/history', methods=['GET'])
def get_history():
    log_file = "outreach_run_log.json"
    if os.path.exists(log_file):
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
                return jsonify(history if isinstance(history, list) else [history])
        except Exception as e:
            return jsonify({"error": f"Failed to read logs: {e}"}), 500
    return jsonify([])

@app.route('/api/reset', methods=['POST'])
def reset_pipeline():
    global pipeline_state
    with state_lock:
        if pipeline_state["status"] in ["running", "sending"]:
            return jsonify({"error": "Cannot reset while pipeline is active"}), 400
        pipeline_state["status"] = "idle"
        pipeline_state["seed_domain"] = ""
        pipeline_state["current_stage"] = 0
        pipeline_state["logs"] = []
        pipeline_state["lookalikes"] = []
        pipeline_state["prospects"] = []
        pipeline_state["resolved_leads"] = []
        pipeline_state["leads_to_review"] = []
        pipeline_state["final_leads"] = []
        pipeline_state["error_message"] = ""
    return jsonify({"message": "Pipeline reset successfully"})

if __name__ == '__main__':
    # Determine port (default 5000)
    port = int(os.environ.get("PORT", 5000))
    print(f"Starting server on http://localhost:{port}")
    app.run(host='0.0.0.0', port=port, debug=False)
