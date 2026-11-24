import telebot
import json
import os
import time
import config

TOKEN = config.TELEGRAM_TOKEN
ADMIN_ID = 8857708587
bot = telebot.TeleBot(TOKEN)

# The 14 Primary Chapters you specified
TARGET_14 = [
    "Complex Numbers", "Limits", "Differentiation", "Integration", 
    "Definite Integration", "Straight Lines", "Trigonometry", 
    "Inverse Trigonometry", "Binomial", "Permutations", 
    "Combinations", "Continuity", "Conic Sections", "Circles"
]

FILES = {
    "MATHS": "data/jee_main_maths.json",
    "PHYSICS": "data/jee_main_physics.json",
    "CHEMISTRY": "data/jee_main_chemistry.json"
}

def send_long_message(text):
    """Splits text into 4000-char chunks to avoid Telegram limits."""
    for i in range(0, len(text), 4000):
        chunk = text[i:i+4000]
        try:
            bot.send_message(ADMIN_ID, chunk, parse_mode="HTML")
            time.sleep(1.5) # Prevent rate limits
        except Exception as e:
            print(f"Error sending chunk: {e}")

print("🚀 Extracting and sending database to Admin...")
send_long_message("📚 <b>HAMILTON DATABASE INVENTORY</b>\n\nHere is the complete list of Chapters and Subtopics.")

for subject, filepath in FILES.items():
    if not os.path.exists(filepath):
        continue
        
    with open(filepath, "r") as f:
        data = json.load(f)
        
    primary_text = ""
    secondary_text = ""
    
    for chapter, subtopics in data.items():
        # Format the chapter and its subtopics
        chapter_block = f"\n📘 <b>{chapter}</b>\n"
        
        # Check if subtopics is a dict or list
        if isinstance(subtopics, dict):
            subs = list(subtopics.keys())
        elif isinstance(subtopics, list):
            subs = subtopics
        else:
            subs = []
            
        for sub in subs:
            chapter_block += f"   • {sub}\n"
            
        # Sort into Primary (14 chapters) or Secondary
        # We check if any of the TARGET_14 words are in the chapter name
        is_primary = any(target.lower() in chapter.lower() for target in TARGET_14)
        
        if is_primary:
            primary_text += chapter_block
        else:
            secondary_text += chapter_block

    # Send Subject Header
    send_long_message(f"\n\n{'='*30}\n🎓 <b>{subject}</b>\n{'='*30}")
    
    # Send Primary
    if primary_text:
        send_long_message(f"\n🔥 <b>{subject} — PRIMARY CHAPTERS (14)</b>\n{primary_text}")
        
    # Send Secondary
    if secondary_text:
        send_long_message(f"\n📂 <b>{subject} — SECONDARY CHAPTERS</b>\n{secondary_text}")

send_long_message("\n✅ <b>Inventory Complete.</b> (Note: You can use this list to verify your 1st/2nd year continuations manually).")
print("✅ Done! Check your Telegram Admin Panel.")
