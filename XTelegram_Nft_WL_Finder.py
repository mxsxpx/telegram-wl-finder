import requests
import pandas as pd
import time
import os
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# ====================== CONFIG ======================
# Load sensitive keys from environment variables (recommended for hosting)
API_KEY = os.getenv("API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

DAYS_BACK = 3
KEYWORDS = ["wl", "whitelist", "allowlist", "free wl", "wl spot", "wl role"]

# Safety check - stop if tokens are missing
if not API_KEY or not TELEGRAM_TOKEN:
    raise ValueError("❌ Missing API_KEY or TELEGRAM_TOKEN environment variables!")

def search_tweets(query, limit=70):
    url = "https://api.twitterapi.io/twitter/tweet/advanced_search"
    params = {"query": query, "queryType": "Latest", "limit": limit}
    headers = {"X-API-Key": API_KEY}
    
    try:
        response = requests.get(url, params=params, headers=headers, timeout=30)
        if response.status_code == 200:
            return response.json().get("tweets", [])
        elif response.status_code == 429:
            return "rate_limit"
        return []
    except Exception as e:
        print(f"Error searching tweets: {e}")
        return []

async def search_wl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    project = ' '.join(context.args).strip() if context.args else None
    
    if not project:
        await update.message.reply_text("❌ Please provide a project name.\n\nExample: `/wl azuki` or `/wl CryptoPunks`")
        return

    await update.message.reply_text(f"🔍 Searching WL giveaways for **{project}** over the last {DAYS_BACK} days...")

    since_date = (datetime.now().date() - timedelta(days=DAYS_BACK)).strftime("%Y-%m-%d")

    queries = [
        f'({project} OR @{project}) (WL OR whitelist OR "wl spot" OR "free wl") since:{since_date}',
        f'({project} OR @{project}) (giveaway OR "giving away") (wl OR whitelist) since:{since_date}',
        f'("wl" OR "whitelist") ({project} OR @{project}) since:{since_date}'
    ]

    all_results = []
    
    for query in queries:
        tweets = search_tweets(query)
        
        if tweets == "rate_limit":
            await update.message.reply_text("⏳ Rate limit hit. Please try again in a minute.")
            return
            
        for tweet in tweets:
            text_lower = tweet.get("text", "").lower()
            if (project.lower() in text_lower or f"@{project.lower()}" in text_lower) and \
               any(kw in text_lower for kw in KEYWORDS):
                
                result = {
                    "date": tweet.get("createdAt", "")[:16],
                    "username": tweet.get("author", {}).get("userName", "N/A"),
                    "content": tweet.get("text", "")[:400] + "..." if len(tweet.get("text", "")) > 400 else tweet.get("text", ""),
                    "url": tweet.get("url"),
                    "likes": tweet.get("likeCount", 0)
                }
                all_results.append(result)

        time.sleep(5)  # Be gentle with the API

    # Remove duplicates and sort
    if all_results:
        df = pd.DataFrame(all_results)
        df = df.drop_duplicates(subset=['url'])
        df = df.sort_values(by="date", ascending=False)

        message = f"🎉 **Found {len(df)} WL Giveaway(s) for {project}**\n\n"
        
        for _, row in df.head(8).iterrows():   # Limit to 8 results
            message += f"🕒 {row['date']}\n"
            message += f"👤 @{row['username']}\n"
            message += f"❤️ {row['likes']} | {row['url']}\n"
            message += f"💬 {row['content']}\n\n"
        
        if len(df) > 8:
            message += f"... and {len(df)-8} more."

        await update.message.reply_text(message, disable_web_page_preview=True)
    else:
        await update.message.reply_text(f"❌ No WL giveaways found for **{project}** in the last {DAYS_BACK} days.")


# ====================== BOT SETUP ======================
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("wl", search_wl))
    app.add_handler(CommandHandler("start", lambda u, c: u.message.reply_text(
        "Send /wl <project_name> to search whitelist giveaways.\n\n"
        "Example: `/wl azuki`"
    )))

    print("🤖 Telegram Bot is running... ✅")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()