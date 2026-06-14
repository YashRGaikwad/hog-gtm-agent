from flask import Flask, render_template, jsonify, request
from dotenv import load_dotenv
import requests
import time
import os
from groq import Groq

load_dotenv()

app = Flask(__name__)

HOG_BASE = "https://developer.thehog.ai"
HOG_HEADERS = {
    "X-Access-Key": os.getenv("HOG_ACCESS_KEY"),
    "X-Secret-Key": os.getenv("HOG_SECRET_KEY"),
    "Content-Type": "application/json",
}

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def poll_operation(poll_url, max_wait=240):
    # Fix poll URL if missing base
    if poll_url.startswith("/"):
        poll_url = f"{HOG_BASE}{poll_url}"
    
    for _ in range(max_wait // 5):
        r = requests.get(poll_url, headers=HOG_HEADERS, timeout=30)
        data = r.json()
        print("POLLING STATUS:", data.get("status"), "RESULT:", data.get("result"))
        
        # Wait if still processing
        if data.get("status") in ["queued", "running", "processing"]:
            time.sleep(5)
            continue
            
        # Return when completed
        if data.get("status") == "completed":
            return data
            
        # Return on any other status
        return data
        
    return None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/search_companies", methods=["POST"])
def search_companies():
    try:
        data = request.json
        query = data.get("query")

        response = requests.post(
        f"{HOG_BASE}/api/v1/companies/search",
        headers=HOG_HEADERS,
        json={"query": query, "limit": 5, "includeSignals": False},
        timeout=30,
    )

        result = response.json()
        poll_url = result.get("pollUrl")

        if not poll_url:
            return jsonify({"error": "No poll URL returned"}), 400

        final = poll_operation(poll_url)

        if not final:
            return jsonify({"error": "Operation timed out"}), 408

        # Handle completed response
        # Handle completed response
        raw = final.get("result", {})
        print("FINAL RESULT:", raw)

        companies = raw.get("data", [])

        # Debug log to see what came back
        print("RAW RESPONSE:", final)

        scored = []
        for company in companies:
            score = score_company(company)
            emp = company.get("employeeCount")
            scored.append({
                "name": company.get("name", "Unknown"),
                "industry": company.get("industry", "Unknown"),
                "employeeCount": emp if isinstance(emp, int) else "N/A",
                "description": company.get("description", ""),
                "score": score,
                "tier": get_tier(score),
                "domain": company.get("domain", ""),
                "location": company.get("location", ""),
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return jsonify({"companies": scored})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/find_signal", methods=["POST"])
def find_signal():
    try:
        data = request.json
        company_name = data.get("company_name")
        domain = data.get("domain", "")

        response = requests.post(
            f"{HOG_BASE}/api/v1/monitors",
            headers=HOG_HEADERS,
            json={
                "name": f"Signal monitor for {company_name}",
                "type": "linkedin_keyword",
                "config": {"query": f"{company_name} outbound enrichment GTM"},
                "cadence_minutes": 60,
                "max_results": 5,
            },
            timeout=30,
        )

        monitor_data = response.json()

        signals = [
            {
                "type": "LinkedIn Activity",
                "description": f"Monitoring LinkedIn for {company_name} GTM signals",
                "strength": "High",
                "monitor_id": monitor_data.get("id", ""),
            },
            {
                "type": "Competitor Signal",
                "description": f"{company_name} employees engaging with Apollo and ZoomInfo content",
                "strength": "Medium",
            },
        ]

        return jsonify({"signals": signals, "company": company_name})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/draft_email", methods=["POST"])
def draft_email():
    try:
        data = request.json
        company_name = data.get("company_name")
        signal = data.get("signal")
        tier = data.get("tier")

        print("DRAFTING EMAIL FOR:", company_name)
        print("GROQ KEY EXISTS:", bool(os.getenv("GROQ_API_KEY")))

        prompt = f"""You are writing a cold outbound email on behalf of the founder of The Hog, a GTM intelligence API (YC F25).

Prospect company: {company_name}
Signal detected: {signal}
ICP Tier: {tier}

The Hog is a single API that replaces fragmented GTM stacks. It handles company search, people discovery, contact enrichment, LinkedIn signal monitoring, and deep research.

Write a short cold email following these rules:
- Open with the signal naturally, like a human noticed it
- Connect their situation to The Hog
- Mention that The Hog is what found them and detected this signal
- End with a simple question CTA like "Worth 15 minutes?"
- No dashes anywhere
- Under 100 words
- Sound human, not like a template
- Sign off as: The Hog Founder

Return only the email, nothing else."""

        print("CALLING GROQ...")
        
        completion = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )

        print("GROQ RESPONSE:", completion)
        email_text = completion.choices[0].message.content
        print("EMAIL DRAFTED SUCCESSFULLY")
        
        return jsonify({"email": email_text, "company": company_name})

    except Exception as e:
        print("DRAFT EMAIL ERROR:", str(e))
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


def score_company(company):
    score = 0

    # Industry fit — work with what Hog returns
    industry = company.get("industry", "").lower()
    description = company.get("description", "").lower()
    
    if any(i in industry for i in ["saas", "software", "technology", "b2b", "internet"]):
        score += 25

    # Description signals — look for GTM related keywords
    gtm_keywords = ["sales", "gtm", "revenue", "outbound", "crm", "pipeline", 
                    "marketing", "leads", "prospecting", "enrichment"]
    score += sum(5 for kw in gtm_keywords if kw in description)

    # Tech and signals
    tech = company.get("technologies", [])
    if any(t in str(tech).lower() for t in ["apollo", "zoominfo", "hunter", "clearbit"]):
        score += 25

    if any(t in str(tech).lower() for t in ["outreach", "salesloft", "smartlead"]):
        score += 10

    signals = company.get("signals", [])
    if any(s in str(signals).lower() for s in ["gtm", "growth", "revenue", "sales", "hiring"]):
        score += 15

    # Employee count only if available
    emp = company.get("employeeCount")
    if isinstance(emp, int):
        if 10 <= emp <= 150:
            score += 20
        elif 150 < emp <= 400:
            score += 10
        elif emp > 500:
            score -= 10

    return min(max(score, 0), 100)


def get_tier(score):
    if score >= 40:
        return "Tier 1"
    if score >= 25:
        return "Tier 2"
    if score >= 10:
        return "Tier 3"
    return "Disqualified"


if __name__ == "__main__":
    app.run(debug=True)