import html
import os
import markdown as md_lib
import streamlit as st
from google import genai
from google.genai import types

# -----------------------------------------------------------------------------
# Page Config & Styling
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="MarketPulse AI | Competitive Research Agent",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
    .hero-card {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        color: #f8fafc;
        padding: 1.75rem 2rem;
        border-radius: 14px;
        border: 1px solid #334155;
        margin-bottom: 1.25rem;
    }
    .hero-badge {
        display: inline-block;
        background: #38bdf8;
        color: #0f172a;
        font-weight: 700;
        font-size: 0.75rem;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        margin-bottom: 0.6rem;
    }
    .hero-title {
        font-size: 1.9rem;
        font-weight: 700;
        margin: 0.2rem 0 0.5rem 0;
        color: #ffffff;
    }
    .hero-subtitle {
        font-size: 1rem;
        color: #cbd5e1;
        margin-bottom: 1rem;
        line-height: 1.5;
    }
    .step-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
        gap: 0.75rem;
        margin-top: 0.75rem;
    }
    .step-box {
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 10px;
        padding: 0.75rem 0.9rem;
        font-size: 0.88rem;
        color: #e2e8f0;
    }
    .step-box strong {
        color: #38bdf8;
        display: block;
        margin-bottom: 0.2rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Agent System Prompt
# -----------------------------------------------------------------------------
SYSTEM_PROMPT = """
You are MarketPulse AI, an expert Product & Competitive Market Research Analyst.
Given a product-based company name (and optional focus segment/region), produce a sharp,
fact-grounded, executive-ready market research report.

STRICT OUTPUT REQUIREMENTS:
1. Length budget: Keep the entire report strictly between 1,100 and 1,550 words so that
   when formatted/printed, it fits comfortably within 4 pages (<= 4 pages).
2. Use clean Markdown headings, bullet points, and comparison tables. Avoid fluff.
3. Structure the report into these exact sections:

# Market & Competitive Research Report: <Company Name>

## 1. Target Company Analysis
- **Company Snapshot & Positioning:** (2-3 concise sentences)
- **Core Product Line:** (List main product lines/offerings clearly)
- **Key Product Features & Differentiators:** (Bullet list of standout capabilities)
- **Current Challenges & Issues:** (Product gaps, pricing friction, reliability/UX, adoption, or market headwinds)

## 2. Competitor Landscape (3–5 Key Competitors)
Analyze 3 to 5 direct, relevant competitors. For each competitor include:
### <Competitor Name>
- **Core Products & Competitive Features:** What makes them strong.
- **Challenges & Weaknesses:** Where they struggle or fall short.

## 3. Comparative Performance Analysis
- **Side-by-Side Comparison Matrix:** A clean Markdown table comparing the target company vs. the 3–5 competitors across dimensions like Core Strengths, Pricing/Value, Innovation/UX, and Key Gaps.
- **Where Competitors Outperform <Company Name>:** Specific areas where rivals have an edge.
- **Where Competitors Underperform <Company Name>:** Specific areas where <Company Name> clearly leads.
- **Strategic Takeaway:** (3-4 crisp action-oriented sentences summarizing the competitive outlook)
"""

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def get_api_key() -> str:
    """Read host secret first so shared visitors don't need an API key."""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "")


def set_example_company(name: str):
    st.session_state["company_input"] = name


def build_printable_html(company: str, report_md: str) -> str:
    body_html = md_lib.markdown(report_md, extensions=["tables", "fenced_code"])
    safe_company = html.escape(company)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Market Research Report - {safe_company}</title>
<style>
  @page {{ size: A4; margin: 16mm; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: #0f172a;
    font-size: 10.5pt;
    line-height: 1.45;
    max-width: 820px;
    margin: 24px auto;
    padding: 0 16px;
  }}
  h1 {{ font-size: 18pt; border-bottom: 2px solid #0ea5e9; padding-bottom: 6px; }}
  h2 {{ font-size: 13pt; color: #0369a1; margin-top: 16px; }}
  h3 {{ font-size: 11pt; color: #1e293b; margin-top: 10px; margin-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 9.5pt; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background-color: #f1f5f9; font-weight: 600; }}
  ul {{ margin-top: 4px; margin-bottom: 8px; padding-left: 20px; }}
  .print-btn {{
    background: #0284c7; color: #fff; border: none; padding: 8px 14px;
    border-radius: 6px; cursor: pointer; font-size: 10pt; margin-bottom: 14px;
  }}
  @media print {{ .print-btn {{ display: none; }} }}
</style>
</head>
<body>
  <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
  {body_html}
</body>
</html>"""


def run_market_research(api_key: str, company: str, focus: str, num_competitors: int):
    client = genai.Client(api_key=api_key)
    focus_clause = f"Focus specifically on: {focus}." if focus.strip() else "Cover the company's primary/core product portfolio."
    user_prompt = (
        f"Conduct comprehensive, up-to-date market research on the product-based company: '{company}'. "
        f"{focus_clause} "
        f"Identify and analyze exactly {num_competitors} top direct competitors. "
        f"Highlight where those competitors perform better and worse than {company}. "
        f"Remember to keep the full report concise (1,100–1,550 words, <= 4 pages)."
    )

    response = client.models.generate_content(
        model="gemini-4-hydrogen",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.3,
            tools=[types.Tool(google_search=types.GoogleSearch())],
        ),
    )

    report_text = response.text or ""
    sources = []
    seen_urls = set()
    if response.candidates:
        gm = getattr(response.candidates[0], "grounding_metadata", None)
        if gm and getattr(gm, "grounding_chunks", None):
            for chunk in gm.grounding_chunks:
                web = getattr(chunk, "web", None)
                uri = getattr(web, "uri", None) if web else None
                if uri and uri not in seen_urls:
                    seen_urls.add(uri)
                    title = getattr(web, "title", None) or uri
                    sources.append((title, uri))

    return report_text, sources


# -----------------------------------------------------------------------------
# Sidebar (API Key fallback only if not configured in secrets)
# -----------------------------------------------------------------------------
host_api_key = get_api_key()
with st.sidebar:
    st.subheader("Agent Configuration")
    if host_api_key:
        st.success("Agent API key is configured by host.")
        active_api_key = host_api_key
    else:
        st.info("Enter a Gemini API key to run the agent locally.")
        active_api_key = st.text_input("Gemini API Key", type="password")

    num_competitors = st.slider("Number of Competitors", min_value=3, max_value=5, value=4)
    st.caption("Output is calibrated to stay concise (≤ 4 pages when printed).")

# -----------------------------------------------------------------------------
# 1. Agent Introduction Section
# -----------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-card">
        <span class="hero-badge">AI Market Research Agent</span>
        <div class="hero-title">MarketPulse AI — Competitive Intelligence Agent</div>
        <div class="hero-subtitle">
            Hello! I am an autonomous market research agent. Give me any product-based company,
            and I will research live web data to deliver an executive-ready report capped within 4 pages.
        </div>
        <div class="step-grid">
            <div class="step-box">
                <strong>1. Product & Challenges</strong>
                Maps the target company's product line, standout features, and current pain points.
            </div>
            <div class="step-box">
                <strong>2. Competitor Scan (3–5)</strong>
                Identifies top direct rivals along with their competitive edge and weaknesses.
            </div>
            <div class="step-box">
                <strong>3. Performance Benchmark</strong>
                Highlights where competitors outperform or lag behind your target company.
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# 2. Company Input Section
# -----------------------------------------------------------------------------
if "company_input" not in st.session_state:
    st.session_state["company_input"] = ""

st.markdown("### Try a quick example or enter any product-based company")
ex_cols = st.columns(4)
for col, sample in zip(ex_cols, ["Notion", "Zoho", "Tesla", "Figma"]):
    col.button(sample, width="stretch", on_click=set_example_company, args=(sample,))

with st.form("research_form", clear_on_submit=False):
    c1, c2 = st.columns([2, 1.5])
    with c1:
        company_name = st.text_input(
            "Product-Based Company Name *",
            key="company_input",
            placeholder="e.g., Apple, Freshworks, Shopify, Dyson, Atlassian...",
        )
    with c2:
        focus_area = st.text_input(
            "Focus Product / Market Region (Optional)",
            placeholder="e.g., Cloud CRM in India, EVs in Europe...",
        )
    submitted = st.form_submit_button("Run Market Research Agent", type="primary", width="stretch")

# -----------------------------------------------------------------------------
# 3. Execution & Results Showcase
# -----------------------------------------------------------------------------
if submitted:
    if not company_name.strip():
        st.warning("Please enter a product-based company name first.")
    elif not active_api_key:
        st.error("Missing Gemini API key. Add GEMINI_API_KEY to Streamlit Secrets or enter it in the sidebar.")
    else:
        with st.status(f"Researching **{company_name.strip()}**...", expanded=True) as status:
            st.write("🔍 Analyzing product lines, core features, and known challenges...")
            st.write(f"⚔️ Benchmarking top {num_competitors} competitors and comparing performance...")
            try:
                report_md, sources = run_market_research(
                    api_key=active_api_key,
                    company=company_name.strip(),
                    focus=focus_area,
                    num_competitors=num_competitors,
                )
                st.session_state["last_report"] = report_md
                st.session_state["last_sources"] = sources
                st.session_state["last_company"] = company_name.strip()
                status.update(label="Market research complete!", state="complete", expanded=False)
            except Exception as exc:
                status.update(label="Research failed", state="error", expanded=True)
                st.error(f"Error running agent: {exc}")

if "last_report" in st.session_state and st.session_state["last_report"]:
    report_md = st.session_state["last_report"]
    sources = st.session_state.get("last_sources", [])
    analyzed_company = st.session_state.get("last_company", "Report")

    word_count = len(report_md.split())
    est_pages = max(1, round(word_count / 380, 1))

    m1, m2, m3 = st.columns(3)
    m1.metric("Target Company", analyzed_company)
    m2.metric("Report Word Count", f"{word_count} words")
    m3.metric("Estimated Length", f"~{est_pages} pages (≤ 4 limit)")

    tab_report, tab_sources = st.tabs(["📄 Executive Report", "🔗 Verified Web Sources"])

    with tab_report:
        st.markdown(report_md)
        st.divider()
        d1, d2 = st.columns(2)
        slug = analyzed_company.lower().replace(" ", "_")
        d1.download_button(
            label="⬇️ Download Markdown (.md)",
            data=report_md,
            file_name=f"{slug}_market_research.md",
            mime="text/markdown",
            width="stretch",
        )
        d2.download_button(
            label="🖨️ Download Print-Ready PDF/HTML (.html)",
            data=build_printable_html(analyzed_company, report_md),
            file_name=f"{slug}_market_research.html",
            mime="text/html",
            width="stretch",
        )

    with tab_sources:
        if sources:
            st.caption("Sources retrieved via live Google Search grounding during this run:")
            for idx, (title, uri) in enumerate(sources, start=1):
                st.markdown(f"{idx}. [{title}]({uri})")
        else:
            st.info("No external source links were attached to this response.")