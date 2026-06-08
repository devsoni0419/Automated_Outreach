# 🎤 Vocallabs Automated Outreach Pipeline

A fully automated end-to-end cold outreach system built for the Vocallabs Software Engineering assignment.

The pipeline accepts a single company domain as input and automatically:

1. Discovers similar companies
2. Finds decision-makers
3. Resolves work email addresses
4. Generates personalized outreach emails
5. Provides a safety checkpoint
6. Sends approved emails

The implementation uses alternative tools where permitted while preserving the same workflow required by the assignment.

---

# Pipeline Overview

```text
Seed Domain
    │
    ▼
Stage 1: Lookalike Company Discovery
    │
    ▼
Stage 2: Decision-Maker Discovery
    │
    ▼
Stage 3: Email Resolution
    │
    ▼
Stage 4: Personalized Email Generation
    │
    ▼
Stage 5: Human Review Checkpoint
    │
    ▼
Email Dispatch
```

---

# Stage 1 – Lookalike Company Discovery

File: `stage1.py`

Input:

* Seed company domain

Process:

* Uses Groq (Llama 3.3 70B) as the primary model
* Falls back to Gemini 2.5 Flash if Groq is unavailable
* Generates a list of competitor or similar company domains

Output:

* List of company domains

Example:

```text
Input:
stripe.com

Output:
adyen.com
checkout.com
paypal.com
squareup.com
worldpay.com
```

Features:

* Retry logic
* Automatic fallback between providers
* Domain normalization

---

# Stage 2 – Decision-Maker Discovery

File: `stage2.py`

Input:

* Company domain

Process:

* Uses Serper.dev Google Search API
* Performs LinkedIn-focused searches
* Extracts executive-level contacts

Target roles:

* Founder
* CEO
* VP
* Director
* Head Of
* Chief Officers

Output:

```json
{
  "name": "John Doe",
  "title": "VP Engineering",
  "linkedin_url": "...",
  "company_name": "Company"
}
```

Features:

* LinkedIn profile extraction
* Duplicate filtering
* Structured contact data

---

# Stage 3 – Email Resolution

File: `stage3.py`

Input:

* LinkedIn URL
* Contact name
* Company domain

Primary Method:

* Prospeo API email enrichment

Fallback Method:

* Business email pattern generation
* MX record lookup
* SMTP handshake validation

Generated patterns include:

```text
firstname.lastname@company.com
firstname@company.com
flastname@company.com
firstnamelastname@company.com
```

Output:

```text
john.doe@company.com
```

Features:

* Prospeo integration
* MX record validation
* SMTP verification attempts
* Multiple fallback strategies

---

# Stage 4 – Personalized Outreach Generation

File: `stage4.py`

Input:

* Name
* Title
* Company
* Search context

Process:

* Uses Groq first
* Falls back to Gemini if needed
* Generates personalized outreach copy

Output:

```json
{
  "subject": "...",
  "body": "..."
}
```

Features:

* Personalized messaging
* Context-aware copy
* JSON structured output
* LLM fallback support

---

# Stage 5 – Safety Checkpoint

Before sending emails, the pipeline displays:

* Company
* Contact
* Job title
* Resolved email
* Generated subject
* Generated email body

User options:

1. Send
2. Edit
3. Skip

This prevents accidental outreach and provides human approval before dispatch.

---

# Email Delivery

Supported Providers:

### Brevo (Primary)

Transactional Email API

### SMTP (Fallback)

Supports:

* Gmail App Passwords
* Custom SMTP Servers

Features:

* Automatic fallback
* Delivery status tracking
* Error handling

---

# Web Dashboard

File: `server.py`

The project includes a Flask dashboard for monitoring the pipeline.

Features:

* Launch campaigns
* Real-time logs
* Pipeline progress tracking
* Lead review interface
* Email approval workflow
* Campaign statistics
* Run history

Run:

```bash
python server.py
```

Open:

```text
http://localhost:5000
```

---

# Command Line Version

Run:

```bash
python main.py stripe.com
```

Or:

```bash
python main.py
```

Then enter a domain when prompted.

---

# Tech Stack

Backend:

* Python
* Flask

AI:

* Groq (Llama 3.3 70B)
* Gemini 2.5 Flash

Search:

* Serper.dev

Email Resolution:

* Prospeo
* MX Lookup
* SMTP Validation

Email Delivery:

* Brevo
* SMTP

Libraries:

* requests
* google-genai
* dnspython
* flask
* flask-cors
* python-dotenv
* colorama

---

# Installation

```bash
pip install -r requirements.txt
```

Required environment variables:

```env
SERPER_API_KEY=

PROSPEO_API_KEY=

GROQ_API_KEY=
GEMINI_API_KEY=

BREVO_API_KEY=
BREVO_SENDER_EMAIL=

SMTP_USER=
SMTP_PASSWORD=
SMTP_HOST=
SMTP_PORT=
```

At least one LLM provider and one email sending method must be configured.

---

# Reliability Features

* Modular stage-based architecture
* Retry mechanisms
* LLM fallback support
* Email resolution fallback support
* SMTP fallback delivery
* Error isolation between stages
* Human approval checkpoint
* Persistent run logging

---

# Assignment Compliance

Requirements Achieved:

✅ Single domain input

✅ Automated multi-stage workflow

✅ No manual handoff between stages

✅ Decision-maker discovery

✅ Email resolution

✅ Personalized outreach generation

✅ Email dispatch

✅ Safety checkpoint before sending

✅ End-to-end CLI execution

Bonus:

✅ Flask web dashboard

✅ Real-time monitoring

✅ Provider fallback mechanisms

✅ Persistent campaign logs

---

# Notes

The original assignment suggested Ocean.io, Prospeo, Eazyreach, and Brevo.

This implementation uses equivalent functionality through Groq, Gemini, Serper.dev, Prospeo, SMTP-based validation, and Brevo while preserving the same end-to-end outreach workflow.
