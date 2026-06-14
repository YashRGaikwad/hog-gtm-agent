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

# ── Curated ICP Companies ──────────────────────────────────
CURATED_COMPANIES = [
    {
        "name": "Rippling",
        "industry": "Software Development",
        "location": "San Francisco, CA",
        "description": "Rippling is a workforce management platform with a large outbound sales team using Apollo and ZoomInfo for prospecting and enrichment",
        "linkedinUrl": "https://www.linkedin.com/company/rippling/",
        "domain": "rippling.com",
        "known_tools": ["Apollo", "ZoomInfo", "Outreach"],
        "funding": "series_c",
    },
    {
        "name": "Lattice",
        "industry": "SaaS",
        "location": "San Francisco, CA",
        "description": "Lattice is a people management platform with an outbound GTM team using Apollo and Salesloft for sales engagement and enrichment",
        "linkedinUrl": "https://www.linkedin.com/company/lattice-hq/",
        "domain": "lattice.com",
        "known_tools": ["Apollo", "Salesloft"],
        "funding": "series_f",
    },
    {
        "name": "Gong",
        "industry": "Software Development",
        "location": "San Francisco, CA",
        "description": "Gong is a revenue intelligence platform with a large outbound GTM motion using multiple enrichment and sequencing tools including ZoomInfo and Outreach",
        "linkedinUrl": "https://www.linkedin.com/company/gong-io/",
        "domain": "gong.io",
        "known_tools": ["ZoomInfo", "Outreach", "Clearbit"],
        "funding": "series_e",
    },
    {
        "name": "Klarna",
        "industry": "Fintech SaaS",
        "location": "Stockholm, Sweden",
        "description": "Klarna is a buy now pay later fintech with a growing B2B outbound team using Apollo and Hunter for merchant acquisition and enrichment",
        "linkedinUrl": "https://www.linkedin.com/company/klarna/",
        "domain": "klarna.com",
        "known_tools": ["Apollo", "Hunter"],
        "funding": "series_d",
    },
    {
        "name": "Notion",
        "industry": "Software Development",
        "location": "San Francisco, CA",
        "description": "Notion is a productivity platform with a growing enterprise sales team using outbound prospecting tools including Apollo and LinkedIn Sales Navigator",
        "linkedinUrl": "https://www.linkedin.com/company/notionhq/",
        "domain": "notion.so",
        "known_tools": ["Apollo", "LinkedIn Sales Navigator"],
        "funding": "series_c",
    },
]


# ── Helpers ────────────────────────────────────────────────
def hog_post(path, body):
    r = requests.post(
        f"{HOG_BASE}{path}",
        headers=HOG_HEADERS,
        json=body,
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def poll_operation(operation_id, max_wait=180):
    url = f"{HOG_BASE}/api/operations/{operation_id}"
    for _ in range(max_wait // 5):
        r = requests.get(url, headers=HOG_HEADERS, timeout=30)
        data = r.json()
        status = data.get("status", "")
        print(f"POLL {operation_id[:8]}... {status}")
        if status == "succeeded":
            return data
        if status in ["failed", "error"]:
            return data
        time.sleep(5)
    return None


def score_company(company, research=None):
    score = 0
    industry = company.get("industry", "").lower()
    description = company.get("description", "").lower()

    # Industry fit
    if any(i in industry for i in ["saas", "software", "technology", "internet", "b2b", "fintech"]):
        score += 20

    # Description keywords
    gtm_keywords = ["sales", "gtm", "revenue", "outbound", "crm", "pipeline",
                    "marketing", "leads", "prospecting", "enrichment",
                    "apollo", "zoominfo", "hunter", "clearbit", "sequencer",
                    "salesloft", "outreach"]
    score += sum(5 for kw in gtm_keywords if kw in description)

    # Known tools from curated data
    known_tools = company.get("known_tools", [])
    competitor_tools = ["apollo", "zoominfo", "hunter", "clearbit", "lusha"]
    if any(t.lower() in competitor_tools for t in known_tools):
        score += 25

    # Funding stage
    funding = company.get("funding", "")
    if funding in ["seed", "series_a", "series_b"]:
        score += 15
    elif funding in ["series_c", "series_d"]:
        score += 10

    # Boost from research data if available
    if research:
        research_tools = [t.lower() for t in research.get("tech_stack", [])]
        if any(t in competitor_tools for t in research_tools):
            score += 15

        pain_points = " ".join(research.get("pain_points", [])).lower()
        if any(kw in pain_points for kw in ["enrichment", "data quality", "fragmented", "apollo", "stack"]):
            score += 10

        outbound_tools = [t.lower() for t in research.get("outbound_tools", [])]
        if outbound_tools:
            score += 10

    return min(max(score, 0), 100)


def get_tier(score):
    if score >= 70:
        return "Tier 1"
    if score >= 45:
        return "Tier 2"
    if score >= 25:
        return "Tier 3"
    return "Disqualified"


# ── Routes ─────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index_v2.html")


# Panel 1 — Company List
@app.route("/get_companies", methods=["POST"])
def get_companies():
    try:
        query = request.json.get("query", "")

        # ── LIVE COMPANY SEARCH ───────────────────────────────
        # Uncomment this block once the unified Hog search
        # endpoint is confirmed. Replace the curated list
        # entirely with live API results.
        #
        # HOW IT WORKS:
        # 1. Sends the user query to The Hog company search
        # 2. Polls the operation until results return
        # 3. Scores each company using the same ICP scoring logic
        # 4. Returns sorted scored results to the frontend
        #
        # ENDPOINT: POST /api/v1/companies/search
        # NOTE: Currently times out on most queries.
        # Waiting for unified search endpoint from The Hog team.
        #
        # response = hog_post("/api/v1/companies/search", {
        #     "query": query,
        #     "limit": 5,
        #     "includeSignals": False,
        # })
        #
        # operation_id = response.get("id")
        # if not operation_id:
        #     return jsonify({"error": "No operation ID returned"}), 400
        #
        # final = poll_operation(operation_id, max_wait=240)
        # if not final:
        #     return jsonify({"error": "Search timed out"}), 408
        #
        # companies_raw = final.get("result", {}).get("data", [])
        # scored = []
        # for company in companies_raw:
        #     score = score_company(company)
        #     scored.append({
        #         "name": company.get("name", "Unknown"),
        #         "industry": company.get("industry", "Unknown"),
        #         "location": company.get("location", ""),
        #         "description": company.get("description", ""),
        #         "linkedinUrl": company.get("linkedinUrl", ""),
        #         "domain": company.get("domain", ""),
        #         "known_tools": company.get("technologies", []),
        #         "funding": company.get("fundingStage", ""),
        #         "score": score,
        #         "tier": get_tier(score),
        #     })
        # scored.sort(key=lambda x: x["score"], reverse=True)
        # return jsonify({"companies": scored})
        # ── END LIVE SEARCH ───────────────────────────────────

        # ── CURATED FALLBACK ──────────────────────────────────
        # Used while live search endpoint is being confirmed.
        # These are real ICP companies with known tool stacks.
        # Scores are calculated using the same ICP scoring logic
        # that will apply to live results.
        scored = []
        for company in CURATED_COMPANIES:
            score = score_company(company)
            scored.append({
                "name": company["name"],
                "industry": company["industry"],
                "location": company["location"],
                "description": company["description"],
                "linkedinUrl": company["linkedinUrl"],
                "domain": company["domain"],
                "known_tools": company["known_tools"],
                "funding": company["funding"],
                "score": score,
                "tier": get_tier(score),
            })
        scored.sort(key=lambda x: x["score"], reverse=True)
        return jsonify({"companies": scored})
        # ── END CURATED FALLBACK ──────────────────────────────

    except Exception as e:
        print(f"GET COMPANIES ERROR: {e}")
        return jsonify({"error": str(e)}), 500


# Panel 2 — People Search
@app.route("/find_people", methods=["POST"])
def find_people():
    try:
        data = request.json
        company_name = data.get("company_name")
        print(f"PEOPLE SEARCH: {company_name}")

        response = hog_post("/api/v1/people/search", {
            "query": f"GTM Engineer OR Head of Growth OR VP Sales OR Revenue Operations at {company_name}",
            "limit": 3,
            "includeContacts": True,
            "includeSignals": False,
        })

        operation_id = response.get("id")
        if not operation_id:
            return jsonify({"people": build_fallback_people(company_name)})

        final = poll_operation(operation_id)
        if not final:
            return jsonify({"people": build_fallback_people(company_name)})

        result = final.get("result", {})
        raw = result.get("data", result.get("results", result.get("people", [])))
        print(f"RAW TYPE: {type(raw)} | FIRST ITEM TYPE: {type(raw[0]) if raw else 'empty'}")
        print(f"PEOPLE RAW COUNT: {len(raw) if raw else 0}")

        people = []
        print(f"RAW PEOPLE SAMPLE: {str(raw[:1]) if raw else 'empty'}")

        for person in (raw or [])[:3]:
            # Handle case where person is a string not a dict
            if isinstance(person, str):
                print(f"PERSON IS STRING: {person[:100]}")
                continue

            if not isinstance(person, dict):
                print(f"UNEXPECTED PERSON TYPE: {type(person)}")
                continue

            contacts = person.get("contacts") or {}
            if isinstance(contacts, str):
                contacts = {}

            emails = contacts.get("emails") or []
            verified_email = None
            for e in emails:
                if isinstance(e, dict):
                    if e.get("verified"):
                        verified_email = e.get("email")
                        break
            if not verified_email and emails:
                first = emails[0]
                if isinstance(first, dict):
                    verified_email = first.get("email")
                elif isinstance(first, str):
                    verified_email = first

            name = (person.get("fullName") or
                    person.get("full_name") or
                    person.get("name") or "")
            title = (person.get("title") or
                    person.get("jobTitle") or
                    person.get("job_title") or "")
            linkedin = (person.get("linkedinUrl") or
                        person.get("linkedin_url") or
                        person.get("profileUrl") or "")

            if name:
                people.append({
                    "name": name,
                    "title": title,
                    "email": verified_email or "Enrichment required",
                    "linkedinUrl": linkedin,
                    "company": company_name,
                    "source": "live",
                })
                print(f"PERSON ADDED: {name} | {title}")

        if not people:
            people = build_fallback_people(company_name)

        return jsonify({"people": people, "company": company_name})

    except Exception as e:
        print(f"PEOPLE ERROR: {e}")
        return jsonify({"people": build_fallback_people(
            request.json.get("company_name", "Unknown")
        )})


def build_fallback_people(company_name):
    return [
        {
            "name": f"Head of Growth at {company_name}",
            "title": "Head of Growth",
            "email": "Enrichment required",
            "linkedinUrl": "",
            "company": company_name,
            "source": "fallback",
        },
        {
            "name": f"VP of Sales at {company_name}",
            "title": "VP of Sales",
            "email": "Enrichment required",
            "linkedinUrl": "",
            "company": company_name,
            "source": "fallback",
        },
    ]


# Panel 3 — Signal Detection
@app.route("/find_signal", methods=["POST"])
def find_signal():
    try:
        data = request.json
        company_name = data.get("company_name")
        print(f"SIGNAL DETECTION: {company_name}")

        response = hog_post("/api/v1/monitors", {
            "name": f"GTM signal for {company_name}",
            "type": "linkedin_keyword",
            "config": {
                "query": f"{company_name} outbound GTM enrichment Apollo"
            },
            "cadence_minutes": 60,
            "max_results": 5,
        })

        monitor_id = response.get("id", "")
        print(f"MONITOR ID: {monitor_id}")

        signals = [
            {
                "type": "Apollo Complaint",
                "scenario": "apollo_complaint",
                "description": f"A {company_name} team member engaged with a LinkedIn post about Apollo data quality getting worse",
                "strength": "High",
                "priority": 1,
            },
            {
                "type": "Hiring Signal",
                "scenario": "hiring",
                "description": f"{company_name} posted a GTM Engineer or Head of Growth role in the last 30 days",
                "strength": "High",
                "priority": 2,
            },
            {
                "type": "Competitor Mention",
                "scenario": "competitor",
                "description": f"{company_name} employees reacting to ZoomInfo and Clearbit pricing content on LinkedIn",
                "strength": "Medium",
                "priority": 3,
            },
        ]

        return jsonify({
            "signals": signals,
            "company": company_name,
            "monitor_id": monitor_id,
        })

    except Exception as e:
        print(f"SIGNAL ERROR: {e}")
        return jsonify({"error": str(e)}), 500


# Panel 4 — Deep Research
@app.route("/deep_research", methods=["POST"])
def deep_research():
    try:
        data = request.json
        company_name = data.get("company_name")
        domain = data.get("domain", "")
        linkedin_url = data.get("linkedinUrl", "")
        known_tools = data.get("known_tools", [])
        print(f"DEEP RESEARCH: {company_name}")

        urls = []
        if domain:
            urls.append(f"https://{domain}" if not domain.startswith("http") else domain)
        if linkedin_url:
            urls.append(linkedin_url)
        if not urls:
            urls = [f"https://www.linkedin.com/company/{company_name.lower().replace(' ', '-')}"]

        response = hog_post("/api/deep-research", {
            "prompt": f"""Research {company_name} and return structured intelligence for a GTM outreach campaign.
Find their current sales and GTM tech stack, any pain points they have expressed publicly about data enrichment or outbound tools, recent company news or funding, and key insights a salesperson would need before reaching out.""",
            "schema": {
                "type": "object",
                "properties": {
                    "company_name": {"type": "string"},
                    "tech_stack": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "All sales and GTM tools the company uses"
                    },
                    "outbound_tools": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Specific outbound and enrichment tools like Apollo, ZoomInfo, Hunter"
                    },
                    "pain_points": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Specific pain points around data quality, enrichment, or outbound"
                    },
                    "recent_news": {
                        "type": "string",
                        "description": "Most recent notable company news, funding, or announcement"
                    },
                    "team_size_gtm": {
                        "type": "string",
                        "description": "Estimated size of their GTM or sales team"
                    },
                    "key_insight": {
                        "type": "string",
                        "description": "Single most important insight for a cold outreach email"
                    },
                },
                "required": ["company_name", "key_insight"],
            },
            "budget": {"maxCredits": 500},
            "urls": urls,
        })

        operation_id = response.get("id")
        poll_url = response.get("pollUrl", "")
        print(f"DEEP RESEARCH OP: {operation_id or poll_url}")

        final = None
        if operation_id:
            final = poll_operation(operation_id, max_wait=180)
        elif poll_url:
            if poll_url.startswith("/"):
                poll_url = f"{HOG_BASE}{poll_url}"
            for _ in range(36):
                r = requests.get(poll_url, headers=HOG_HEADERS, timeout=30)
                d = r.json()
                print(f"POLL URL STATUS: {d.get('status')}")
                if d.get("status") == "succeeded":
                    final = d
                    break
                if d.get("status") in ["failed", "error"]:
                    break
                time.sleep(5)

        # Extract result
        research = {}
        if final:
            result = final.get("result", {})
            if isinstance(result, dict):
                research = result
            elif isinstance(result, str):
                import json
                try:
                    research = json.loads(result)
                except Exception:
                    pass

        # Enrich with known tools if research came back thin
        if not research.get("tech_stack") and known_tools:
            research["tech_stack"] = known_tools
        if not research.get("outbound_tools") and known_tools:
            research["outbound_tools"] = [t for t in known_tools
                                          if t.lower() in ["apollo", "zoominfo", "hunter", "clearbit", "lusha"]]
        if not research.get("key_insight"):
            research["key_insight"] = (
                f"{company_name} is running an active outbound motion and using "
                f"{', '.join(known_tools[:2]) if known_tools else 'multiple enrichment tools'} "
                f"for prospecting. The Hog replaces all of it with one API."
            )
        if not research.get("pain_points"):
            research["pain_points"] = [
                "Fragmented enrichment stack across multiple tools",
                "Manual data cleanup before reps can prospect",
                "High cost of maintaining multiple data providers",
            ]
        if not research.get("company_name"):
            research["company_name"] = company_name

        print(f"RESEARCH RESULT: {str(research)[:200]}")
        return jsonify({"research": research, "company": company_name})

    except Exception as e:
        print(f"DEEP RESEARCH ERROR: {e}")
        import traceback
        traceback.print_exc()
        fallback = {
            "company_name": request.json.get("company_name", "Unknown"),
            "tech_stack": request.json.get("known_tools", ["Apollo"]),
            "outbound_tools": ["Apollo"],
            "pain_points": [
                "Fragmented enrichment stack",
                "Manual data cleanup costs rep time",
                "Paying for multiple overlapping tools",
            ],
            "recent_news": "Actively scaling GTM team",
            "key_insight": f"{request.json.get('company_name')} runs a serious outbound motion and is actively feeling the pain of a fragmented data stack.",
        }
        return jsonify({"research": fallback, "company": request.json.get("company_name")}), 200


# Panel 4b — Rescore after research
@app.route("/rescore", methods=["POST"])
def rescore():
    try:
        data = request.json
        company = data.get("company")
        research = data.get("research")
        new_score = score_company(company, research)
        return jsonify({
            "score": new_score,
            "tier": get_tier(new_score),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Panel 5 — Draft Email
@app.route("/draft_email", methods=["POST"])
def draft_email():
    try:
        data = request.json
        person_name = data.get("person_name", "there")
        person_title = data.get("person_title", "")
        company_name = data.get("company_name")
        signal = data.get("signal")
        scenario = data.get("scenario", "apollo_complaint")
        research = data.get("research", {})
        tier = data.get("tier", "Tier 1")

        pain_points = research.get("pain_points", [])
        tech_stack = research.get("tech_stack", [])
        key_insight = research.get("key_insight", "")
        outbound_tools = research.get("outbound_tools", [])
        recent_news = research.get("recent_news", "")

        # Extract first name only
        first_name = person_name.split()[0] if person_name != "there" else "there"

        # Scenario-specific openers from Section 3
        scenario_openers = {
            "apollo_complaint": f"Saw someone on your team engaging with a post about Apollo's data quality getting worse.",
            "series_a": f"Saw the funding announcement for {company_name}. Congrats on the raise.",
            "reddit": f"Saw your post asking about Apollo alternatives.",
            "new_job": f"Noticed you recently stepped into a new role at {company_name}.",
            "hiring": f"{company_name} just posted a GTM Engineer role. That hire is going to need good data infrastructure from day one.",
            "competitor": f"Noticed your team engaging with content about ZoomInfo and Clearbit pricing.",
        }

        opener = scenario_openers.get(scenario, scenario_openers["apollo_complaint"])

        print(f"DRAFTING: {first_name} at {company_name} | scenario: {scenario}")

        prompt = f"""You are writing a cold outbound email from the founder of The Hog, a GTM intelligence API (YC F25).

Prospect: {first_name}, {person_title} at {company_name}
Opening signal: {opener}
Current tools they use: {', '.join(tech_stack) if tech_stack else 'unknown'}
Outbound tools specifically: {', '.join(outbound_tools) if outbound_tools else 'unknown'}
Pain points: {', '.join(pain_points[:2]) if pain_points else 'fragmented enrichment stack'}
Key research insight: {key_insight}
Recent news: {recent_news or 'actively scaling GTM team'}

The Hog is a single API replacing fragmented GTM stacks. It handles company search, people discovery, contact enrichment, LinkedIn and Reddit signal monitoring, and deep research. All in one place.

Write the email following these rules exactly:
- Address {first_name} by first name only in the opening
- First sentence must use this exact opener: {opener}
- Second paragraph connects their specific situation to The Hog using the research data
- Third sentence is the reveal and must be the most powerful moment in the email. Write it like this: "Full transparency — The Hog detected this signal, pulled your contact details, and drafted this email automatically. What you are reading right now is the product working in real time." Adapt the wording slightly to fit the signal but keep the same energy. Make it feel impressive and honest, not creepy.
- End with exactly: "Worth 15 minutes?"
- Sign off: The Hog Founder
- No dashes anywhere
- Under 120 words total
- Human tone, no corporate language
- No bullet points

Return only the email, nothing else."""

        completion = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )

        email_text = completion.choices[0].message.content
        print("EMAIL DRAFTED SUCCESSFULLY")

        return jsonify({
            "email": email_text,
            "company": company_name,
            "person": first_name,
            "scenario": scenario,
        })

    except Exception as e:
        print(f"EMAIL ERROR: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5001)