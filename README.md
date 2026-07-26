# AI Job Search Agent

An AI-powered job search agent that finds relevant Product Analyst, Product Manager, Product Owner, and Technical Project Manager roles, compares them with a candidate’s CV, filters out location-restricted jobs, and sends the strongest matches to Telegram.

## Features

* Searches Google Jobs using SerpApi
* Removes duplicate job listings
* Filters out clearly US-, UK-, and EU-restricted roles
* Uses OpenAI to compare jobs with a candidate’s CV
* Selects location-eligible matches scoring 70 or higher
* Sends job details and application links to Telegram

## Tech Stack

* Python
* OpenAI API
* SerpApi
* Telegram Bot API
* python-dotenv

## Project Structure

```text
job-agent/
├── main.py
├── README.md
├── requirements.txt
├── .gitignore
├── .env.example
└── cv.example.txt
```

Your real `.env` and `cv.txt` files should remain local and should not be uploaded to GitHub.

## Setup

Clone the repository:

```bash
git clone https://github.com/your-username/job-agent.git
cd job-agent
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file based on `.env.example`:

```env
OPENAI_API_KEY=your_openai_api_key
SERPAPI_KEY=your_serpapi_key
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
```

Create a `cv.txt` file and paste your CV content into it.

## Run the Agent

```bash
python main.py
```

The agent will search for jobs, evaluate them against the CV, and send suitable matches to the configured Telegram chat.

## Security

Never upload your real `.env` file, API keys, Telegram credentials, or private CV to GitHub.
