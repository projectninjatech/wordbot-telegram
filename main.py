# -----------------------------
# IMPORTS
# -----------------------------

import os  # For reading environment variables
import requests  # For making HTTP requests to the dictionary API
import logging  # For logging messages for debugging
from telegram import Update  # Telegram API object for messages/updates
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv  # To load environment variables from .env file

# -----------------------------
# LOGGING CONFIGURATION
# -----------------------------

# Configure logging format and level
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",  # Timestamp, module, log level, message
    level=logging.INFO  # Show info, warnings, and errors
)
logger = logging.getLogger(__name__)  # Create logger for this script

# -----------------------------
# LOAD BOT TOKEN
# -----------------------------

load_dotenv()  # Load variables from .env file into environment
BOT_TOKEN = os.getenv("BOT_TOKEN")  # Get BOT_TOKEN from environment
logger.info(f"BOT_TOKEN loaded: {'Yes' if BOT_TOKEN else 'No'}")  # Log if token was loaded

# -----------------------------
# API ENDPOINT
# -----------------------------

# Base URL for Free Dictionary API (English)
API_URL = "https://freedictionaryapi.com/api/v1/entries/en/"

# -----------------------------
# COMMAND HANDLERS
# -----------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handles the /start command.
    Sends a welcome message to the user with usage instructions.
    """
    logger.info(f"/start command from user: {update.effective_user.username}")  # Log who sent /start
    await update.message.reply_text(
        "📚 Welcome to *WordBot*! \n\n"
        "Send me any English word and I'll define it for you. \n"
        "_Example_: `hello`",
        parse_mode="Markdown"  # Enables bold, italic, etc.
    )

# -----------------------------
# MAIN MEANING FETCHER FUNCTION
# -----------------------------

async def get_meaning(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handles normal text messages (words) from users.
    Fetches the meaning from the dictionary API and sends it back.
    """
    word = update.message.text.strip()  # Get the user's message (word) and remove spaces
    logger.info(f"Received word: {word}")  # Log the received word

    # Validate: must be one word only
    if not word or len(word.split()) > 1:
        await update.message.reply_text("❌ Please send a single English word.")
        return  # Exit if invalid

    # Tell user we are searching
    await update.message.reply_text("⏳ Searching dictionary...")

    try:
        # Make GET request to the dictionary API
        response = requests.get(API_URL + word, timeout=10)  # Timeout = 10 sec
        
        # If status is not OK, return error message
        if response.status_code != 200:
            logger.warning(f"API returned status code {response.status_code} for word: {word}")
            await update.message.reply_text("❌ Word not found or API error occurred.")
            return

        # Convert JSON response into Python object
        json_data = response.json()
        logger.info(f"API response type: {type(json_data)} for word '{word}'")

        # Ensure response is a dictionary and contains the word key
        if not json_data or not isinstance(json_data, dict) or 'word' not in json_data:
            logger.warning(f"Invalid response structure for word: {word}")
            await update.message.reply_text("❌ No definition found for this word.")
            return

        # Get the word name from the JSON, fallback to user's word
        word_name = json_data.get('word', word)
        entries = json_data.get('entries', [])  # List of entries for the word
        
        # If no entries, return error
        if not entries:
            logger.warning(f"No entries found for word: {word}")
            await update.message.reply_text("❌ No definitions available for this word.")
            return

        # Start building the reply message
        msg = f"**{word_name}**\n"

        # -----------------------------
        # PRONUNCIATIONS (Phonetics)
        # -----------------------------
        first_entry = entries[0]  # Get first dictionary entry
        pronunciations = first_entry.get("pronunciations", [])  # List of pronunciations
        
        if pronunciations:
            phonetic_texts = []  # To store unique IPA pronunciations
            seen = set()  # To track duplicates
            
            for p in pronunciations:
                text = p.get("text", "").strip()  # Get IPA text
                if text and text not in seen:  # Avoid duplicates
                    phonetic_texts.append(text)
                    seen.add(text)
                    if len(phonetic_texts) >= 3:  # Show at most 3 pronunciations
                        break
            
            if phonetic_texts:
                msg += f"🔤 {' • '.join(phonetic_texts)}\n"  # Add IPA line to message

        # -----------------------------
        # MEANINGS / DEFINITIONS
        # -----------------------------
        msg += "\n📖 Meanings:\n"
        
        definition_count = 0  # Track number of definitions added
        
        for entry in entries:  # Loop through each dictionary entry
            part_of_speech = entry.get("partOfSpeech", "")  # e.g. noun, verb, adjective
            senses = entry.get("senses", [])  # List of definitions
            
            for sense in senses:
                definition = sense.get("definition", "").strip()
                if definition:
                    # Add definition
                    msg += f"**{part_of_speech}**: {definition}\n"
                    
                    # Add example if available
                    examples = sense.get("examples", [])
                    if examples:
                        example = examples[0].strip()  # Take first example
                        if example:
                            msg += f"_Example_: {example}\n"
                    
                    msg += "\n"
                    definition_count += 1
                    
                    # Stop after 5 definitions to avoid long messages
                    if definition_count >= 5:
                        break
            
            if definition_count >= 5:
                msg += "_... and more definitions available_\n"
                break

        # If no valid definitions found
        if definition_count == 0:
            await update.message.reply_text("❌ No valid definitions found for this word.")
            return

        # -----------------------------
        # SOURCE ATTRIBUTION
        # -----------------------------
        source = json_data.get('source', {})
        if source.get('url'):
            msg += f"\n_Source: Wiktionary_"  # Could make clickable with Markdown

        # Send final message
        await update.message.reply_text(msg, parse_mode="Markdown", disable_web_page_preview=True)
        logger.info(f"Successfully sent definition for word: {word}")
        
    # -----------------------------
    # ERROR HANDLING
    # -----------------------------
    except requests.exceptions.RequestException as e:
        # Network errors
        logger.error(f"Network error for word '{word}': {e}")
        await update.message.reply_text("❌ Network error. Please try again later.")
    except ValueError as e:
        # JSON decoding errors
        logger.error(f"JSON parsing error for word '{word}': {e}")
        await update.message.reply_text("❌ Invalid response from dictionary service.")
    except Exception as e:
        # Any other unexpected errors
        logger.error(f"Unexpected error for word '{word}': {e}")
        await update.message.reply_text("❌ An unexpected error occurred. Please try again.")

# -----------------------------
# MAIN ENTRY POINT
# -----------------------------

def main():
    logger.info("Starting bot...")
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN is missing! Check your .env file.")  # Stop if token missing
        return

    # Create Telegram bot application
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # Register command handler for /start
    app.add_handler(CommandHandler("start", start))
    
    # Register message handler for any text that is not a command
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, get_meaning))

    logger.info("✅ Bot is running...")
    # Start polling for updates (drop_pending_updates=True avoids processing old messages)
    app.run_polling(drop_pending_updates=True)

# -----------------------------
# RUN BOT
# -----------------------------
if __name__ == "__main__":
    main()  # Call the main function to start the bot
