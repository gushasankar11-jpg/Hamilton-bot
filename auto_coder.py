import os, json, time, requests, ast, shutil, re, datetime, sys, glob

ADMIN_ID = 8857708587
GOALS_FILE = "data/goals.json"
BOT_TOKEN = None
API_KEYS = []

def log(msg):
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def extract_credentials():
    global BOT_TOKEN, API_KEYS
    log("🔍 Scanning files for Bot Token and API Keys...")
    
    all_files = glob.glob("bot_chunks/*.py") + glob.glob("*.py")
    
    for f in all_files:
        if not os.path.exists(f): continue
        try:
            content = open(f, "r", encoding="utf-8").read()
            
            # Telegram Token
            if not BOT_TOKEN:
                tokens = re.findall(r'(\d{8,10}:[A-Za-z0-9_-]{35})', content)
                if tokens: BOT_TOKEN = tokens[0]
                    
            # Keys
            if "GROQ_KEYS" in content or "GEMINI_KEYS" in content:
                lists = re.findall(r'(?:GROQ_KEYS|GEMINI_KEYS)\s*=\s*\[(.*?)\]', content, re.DOTALL)
                for lst in lists:
                    keys = [k.strip().strip('"').strip("'") for k in lst.split(",") if len(k.strip()) > 10]
                    API_KEYS.extend(keys)
                    
            groq_keys = re.findall(r'(gsk_[A-Za-z0-9]{40,})', content)
            API_KEYS.extend(groq_keys)
            
            # Catch both AIza and AQ.Ab8RN... formats
            gemini_keys = re.findall(r'(AIza[0-9A-Za-z_-]{35}|AQ\.Ab8RN[0-9A-Za-z_-]{30,})', content)
            API_KEYS.extend(gemini_keys)
                
        except: pass
            
    API_KEYS = list(set(API_KEYS))
    log(f"✅ Found {len(API_KEYS)} API keys in total.")
    for i, k in enumerate(API_KEYS):
        log(f"   Key {i+1}: {k[:10]}...")

def send_telegram(msg):
    if not BOT_TOKEN: return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": ADMIN_ID, "text": msg, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        log(f"Telegram Error: {e}")

def create_full_backup():
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = f"backup_agent_{timestamp}"
    try:
        shutil.copytree("bot_chunks", backup_dir)
        log(f"📦 Backup created: {backup_dir}")
        send_telegram(f"📦 <b>Full Backup Created!</b>")
        return backup_dir
    except Exception as e:
        log(f"❌ Backup Failed: {e}")
        return None

def get_ai_response(prompt, key_index):
    if not API_KEYS: return None
    key = API_KEYS[key_index % len(API_KEYS)]
    
    # 1. GROQ (Llama 3.3)
    if key.startswith("gsk_"):
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        payload = {
            "model": "openai/gpt-oss-120b", # Newest Groq flagship
            "messages": [{"role": "user", "content": prompt}], 
            "temperature": 0.1,
            "max_tokens": 4000
        }
        try:
            r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=60)
            if r.status_code == 429: return "RATE_LIMIT"
            if r.status_code == 200: return r.json()["choices"][0]["message"]["content"]
            log(f"❌ Groq Error {r.status_code}: {r.text[:200]}")
        except Exception as e:
            log(f"❌ Groq Exception: {e}")
            
    # 2. GEMINI (Gemini 2.0 Flash)
    elif key.startswith("AIza") or key.startswith("AQ.Ab8RN"):
        try:
            # Use the latest Gemini 2.0 Flash model
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent?key={key}"
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            r = requests.post(url, json=payload, timeout=60)
            if r.status_code == 429: return "RATE_LIMIT"
            if r.status_code == 200: return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            log(f"❌ Gemini Error {r.status_code}: {r.text[:200]}")
        except Exception as e:
            log(f"❌ Gemini Exception: {e}")
            
    return None

def process_task(goal):
    filepath = goal["file"]
    task = goal["task"]
    
    if not os.path.exists(filepath):
        log(f"❌ File {filepath} not found. Skipping task.")
        return True
        
    original_code = open(filepath, "r", encoding="utf-8").read()
    shutil.copy(filepath, filepath + ".bak_agent")
    
    prompt = f"""
    You are an expert Python developer fixing a Telegram bot.
    Here is the current code for `{filepath}`:
    ```python
    {original_code}
    ```
    
    YOUR TASK: {task}
    
    RULES:
    1. Achieve the task perfectly without breaking existing features.
    2. Output ONLY the complete, valid Python code. NO markdown formatting, NO explanation, NO ```python blocks. Just the raw code.
    """
    
    key_attempt = 0
    while True: 
        log(f"⏳ Attempting {goal['section']} with key {key_attempt % len(API_KEYS) + 1}...")
        
        response = get_ai_response(prompt, key_attempt)
        
        if response == "RATE_LIMIT":
            log("Rate limit hit. Sleeping 60s...")
            time.sleep(60)
            key_attempt += 1
            continue
            
        if not response:
            backoff = min(10 * (2 ** (key_attempt % 3)), 60) # 10s, 20s, 40s
            log(f"Empty response (likely 503). Backing off for {backoff}s...")
            time.sleep(backoff)
            key_attempt += 1
            continue
            
        clean_code = response.replace("```python", "").replace("```", "").strip()
        
        try:
            ast.parse(clean_code)
            open(filepath, "w", encoding="utf-8").write(clean_code)
            log(f"✅ PASSED: {goal['section']}")
            send_telegram(f"✅ <b>PASSED:</b> {goal['section']}")
            return True
        except SyntaxError as e:
            log(f"⚠️ SYNTAX ERROR: Line {e.lineno}: {e.msg}")
            send_telegram(f"⚠️ <b>SYNTAX ERROR:</b> {goal['section']}\nReverting and retrying...")
            shutil.copy(filepath + ".bak_agent", filepath)
            key_attempt += 1
            time.sleep(5)

def run_agent():
    extract_credentials()
    
    if not BOT_TOKEN or not API_KEYS:
        log("❌ Agent aborted: Missing Token or Keys.")
        return
        
    log("🤖 Agent Started successfully!")
    send_telegram(f"🤖 <b>Smart Agent Started!</b>\nLoaded {len(API_KEYS)} keys.")
    
    backup_dir = create_full_backup()
    if not backup_dir: return
    
    while True:
        try:
            goals = json.load(open(GOALS_FILE))
        except:
            time.sleep(5)
            continue
            
        all_done = True
        for goal in goals:
            if not goal.get("completed", False):
                all_done = False
                success = process_task(goal)
                goal["completed"] = True 
                json.dump(goals, open(GOALS_FILE, "w"), indent=2)
                time.sleep(5)
                
        if all_done:
            log("🎉 ALL GOALS PROCESSED!")
            send_telegram("🎉 <b>ALL GOALS PROCESSED!</b>")
            break
            
        time.sleep(10)

if __name__ == "__main__":
    run_agent()
