import os
import asyncio
from dotenv import load_dotenv
from serpapi import GoogleSearch
from openai import OpenAI
from telegram import Bot

# Load environment variables
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

client = OpenAI(api_key=OPENAI_API_KEY)


# ── 1. Load your CV ───────────────────────────────────────────────
def load_cv():
    with open("cv.txt", "r") as f:
        return f.read()


# ── 2. Search for jobs ────────────────────────────────────────────
def search_jobs():
    queries = [
        "product analyst remote worldwide",
        "product manager remote global anywhere",
        "product owner remote international",
        "technical project manager remote contractor",
        "product analyst Yerevan Armenia",
        "product manager contractor remote",
    ]

    all_jobs = []

    for query in queries:
        params = {
            "engine": "google_jobs",
            "q": query,
            "hl": "en",
            "gl": "us",
            "location": "United States",
            "api_key": SERPAPI_KEY,
        }

        search = GoogleSearch(params)
        results = search.get_dict()
        jobs = results.get("jobs_results", [])
        all_jobs.extend(jobs)
        print(f"Found {len(jobs)} jobs for: {query}")

    # Deduplicate by job title + company
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        key = f"{job.get('title', '')}_{job.get('company_name', '')}"
        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)

    print(f"\nTotal unique jobs found: {len(unique_jobs)}")
    return unique_jobs


# ── 3. Score each job against your CV ────────────────────────────
def score_jobs_batch(jobs, cv_text):
    job_list = ""
    for i, job in enumerate(jobs):
        title = job.get("title", "N/A")
        company = job.get("company_name", "N/A")
        location = job.get("location", "N/A")
        description = job.get("description", "No description")[:500]
        job_list += f"\nJOB {i + 1}:\nTitle: {title}\nCompany: {company}\nLocation: {location}\nDescription: {description}\n"

    prompt = f"""
You are a career advisor. Compare each job listing to the candidate's CV and score each one.

CANDIDATE CV:
{cv_text[:3000]}

JOB LISTINGS:
{job_list}

For each job reply in this exact format (one block per job):
JOB [number]
SCORE: [0-100]
REASON: [one sentence]
APPLY: [YES or NO]

IMPORTANT LOCATION RULE:
The candidate lives in Yerevan, Armenia and can ONLY work remotely if the role is:
- Truly global/worldwide remote (no location restrictions), OR
- Based in Yerevan, Armenia

Mark APPLY: NO for any job that says "remote" but is restricted to a specific country 
(e.g. "US only", "must be based in EU", "right to work in UK required", or implies 
US/EU residency through timezone, tax, or legal requirements).

When the location says just "Remote" with no country restriction, assume it may be 
eligible but flag it in the REASON.

Only reply APPLY: YES for jobs scoring 70+ AND that appear location-eligible.

"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=2000,
    )

    return response.choices[0].message.content.strip()


# ── 4. Send results to Telegram ───────────────────────────────────
async def send_telegram(matches):
    bot = Bot(token=TELEGRAM_BOT_TOKEN)

    if not matches:
        await bot.send_message(
            chat_id=TELEGRAM_CHAT_ID,
            text=" Job Agent ran today but found no strong matches. Will check again tomorrow!"
        )
        return

    header = f" Job Agent Report\n Found {len(matches)} strong matches for you today:\n\n"
    await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=header)

    for job in matches:
        title = job.get("title", "N/A")
        company = job.get("company_name", "N/A")
        location = job.get("location", "N/A")
        # Try to get the real apply link from detected_extensions or apply_options
        apply_options = job.get("apply_options", [])
        if apply_options:
            link = apply_options[0].get("link", "No link available")
        else:
            link = job.get("share_link", "No link available")

        score_text = job.get("score_text", "")

        # Strip score_text to just the lines we want
        lines = score_text.split("\n")
        score_line = next((l for l in lines if l.startswith("SCORE:")), "")
        reason_line = next((l for l in lines if l.startswith("REASON:")), "")

        message = (
            f" {title}\n"
            f" {company}\n"
            f" {location}\n"
            f" {score_line}\n"
            f" {reason_line}\n"
            f" {link}"
        )

        await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=message)


# ── 5. Main agent loop ────────────────────────────────────────────
async def main():
    print("Job Agent starting...")

    cv_text = load_cv()
    print("CV loaded")

    jobs = search_jobs()
    print("\n Scoring jobs against your CV...")

    # Hard filter: remove jobs that are clearly US/EU only
    LOCATION_BLOCKLIST = [
        "usa only", "us only", "united states only", "must be in us",
        "must be in usa", "must reside in", "authorized to work in the us",
        "right to work in the us", "right to work in us",
        "right to work in uk", "right to work in eu",
        "us citizens only", "us residents only",
        "based in the us", "based in usa",
        "remote, usa", "remote, us", "remote - usa", "remote - us",
        "remote (usa)", "remote (us)", "remote, united states",
        "eu only", "europe only", "uk only",
        "must be located in", "must live in",
        "w2 only", "w-2 only",
    ]

    def is_location_blocked(job):
        text = (
                job.get("title", "") + " " +
                job.get("location", "") + " " +
                job.get("description", "")
        ).lower()
        return any(blocked in text for blocked in LOCATION_BLOCKLIST)

    before = len(jobs)
    jobs = [job for job in jobs if not is_location_blocked(job)]
    print(f"Location filter removed {before - len(jobs)} US/EU-only jobs. {len(jobs)} remaining.")

    matches = []
    if jobs:
        print("Scoring all jobs in one batch...")
        batch_result = score_jobs_batch(jobs, cv_text)
        print(batch_result)

        # Parse the batch result
        import re
        blocks = re.split(r'JOB \d+', batch_result)
        for i, block in enumerate(blocks[1:], 0):  # skip first empty split
            score_match = re.search(r'SCORE:\s*(\d+)', block)
            apply_match = re.search(r'APPLY:\s*(YES|NO)', block)
            reason_match = re.search(r'REASON:\s*(.+)', block)

            if apply_match and apply_match.group(1) == "YES":
                if i < len(jobs):
                    score = score_match.group(1) if score_match else "N/A"
                    reason = reason_match.group(1).strip() if reason_match else "N/A"
                    jobs[i]["score_text"] = f"SCORE: {score}\nREASON: {reason}"
                    matches.append(jobs[i])

    print(f"\n {len(matches)} strong matches found")
    print("📨 Sending to Telegram...")

    await send_telegram(matches)
    print("Done!")


if __name__ == "__main__":
    asyncio.run(main())
