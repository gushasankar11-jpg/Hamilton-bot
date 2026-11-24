import ast, shutil, re

# ═══════════════════════════════════════════════════
# 1. REMOVE OLD /status FROM c01zt_trial.py
# ═══════════════════════════════════════════════════
F_TRIAL = "bot_chunks/c01zt_trial.py"
if os.path.exists(F_TRIAL):
    ct = open(F_TRIAL).read()
    # Remove the old status handler
    old_status = re.search(r'@bot\.message_handler\(commands=\[\'status\'\]\).*?(?=def |\Z)', ct, re.DOTALL)
    if old_status:
        ct = ct[:old_status.start()] + ct[old_status.end():]
        ast.parse(ct)
        open(F_TRIAL, "w").write(ct)
        print("✅ Removed old /status from c01zt_trial.py")

# ═══════════════════════════════════════════════════
# 2. ADD MASTER /status & /category TO c21.py
# ═══════════════════════════════════════════════════
F_C21 = "bot_chunks/c21.py"
shutil.copy(F_C21, F_C21 + ".bak_masterstatus")
c21 = open(F_C21).read()

master_status_code = '''
# ═══════════════════════════════════════════════════
# MASTER STATUS DASHBOARD & CATEGORY SETTER
# ═══════════════════════════════════════════════════

@bot.message_handler(commands=['category'])
def cmd_category(message):
    uid = message.chat.id
    parts = message.text.strip().split()
    if len(parts) < 2:
        return bot.reply_to(message, "Usage: /category <general|obc|sc|st>")
    
    cat = parts[1].lower()
    if cat not in ["general", "obc", "sc", "st", "ews"]:
        return bot.reply_to(message, "❌ Invalid category. Choose from: general, obc, sc, st, ews")
        
    p = load_profile(uid)
    p["category"] = cat
    save_profile(uid, p)
    bot.reply_to(message, f"✅ Category set to *{cat.upper()}*. Rank predictions will be adjusted.")

@bot.message_handler(commands=['status'])
def cmd_master_status(message):
    uid = message.chat.id
    p = load_profile(uid)
    if not p:
        return bot.reply_to(message, "Profile not found. Please /start.")
        
    ready, reason = _profile_ready(uid)
    if not ready:
        return _send_setup_prompt(uid, reason)
        
    stats = _profile_stats(p)
    
    # --- 1. CALCULATE MARKS & RANK ---
    EXAM_MAX = {"JEE_MAIN": 300, "JEE_ADV": 360, "EAPCET": 160, "NEET": 720}
    target_exam = p.get("priority", "JEE_MAIN")
    max_marks = EXAM_MAX.get(target_exam, 300)
    
    exam_tests = [t for t in stats["tests"] if t["exam"] == target_exam]
    best_pct = 0
    if exam_tests:
        best_pct = max((t["total_score"] / t["total_max"] * 100) if t["total_max"] else 0 for t in exam_tests)
        
    current_marks = int(max_marks * (best_pct / 100))
    target_marks = int(p.get("target_marks", max_marks * 0.5))
    
    # Rank Tier
    if best_pct >= 85: tier = "Top 500"
    elif best_pct >= 75: tier = "Top 2,000"
    elif best_pct >= 65: tier = "Top 8,000"
    elif best_pct >= 55: tier = "Top 20,000"
    elif best_pct >= 45: tier = "Top 50,000"
    else: tier = "Needs Work"
    
    # --- 2. DIFFICULTY & HEALTH ---
    health = p.get("health", {})
    overall_h = health.get("overall", 0)
    
    if overall_h >= 75: diff = "🟢 Easy"
    elif overall_h >= 50: diff = "🟡 Moderate"
    elif overall_h >= 25: diff = "🟠 Hard"
    else: diff = "🔴 Tough"
    
    # --- 3. PERSONA (Busy/Slow/Consistent) ---
    persona = "🎯 Consistent"
    if p.get("college") == "yes": persona = "🏃 Busy (College)"
    elif best_pct < 40: persona = "🐢 Slow Learner (Needs Focus)"
    elif stats.get("total_attempted", 0) < 20: persona = "🌱 Beginner"
    
    # --- 4. BUILD THE DASHBOARD ---
    cat = p.get("category", "general").upper()
    tag = get_rank_tag(best_pct) if 'get_rank_tag' in globals() else "🥉 Beginner"
    
    lines = []
    lines.append(f"📊 *YOUR HAMILTON DASHBOARD*")
    lines.append(f"━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append(f"👤 *Name:* {p.get('name', '—')}  |  🆔 {p.get('hku_id', '—')}")
    lines.append(f"🏷 *Tag:* {tag}  |  🏛 *Category:* {cat}")
    lines.append(f"🎯 *Target:* {EXAM_NAMES.get(target_exam, target_exam)}")
    lines.append("")
    
    lines.append(f"📈 *PERFORMANCE (Estimation)*:")
    lines.append(f"• Current Marks: *{current_marks} / {max_marks}*")
    lines.append(f"• Predicted Rank: *{tier} ({cat})*")
    lines.append(f"• Target Marks: {target_marks} / {max_marks} (Gap: {target_marks - current_marks})")
    lines.append("")
    
    lines.append(f"🧠 *PREPARATION DIFFICULTY:*")
    lines.append(f"• Overall Level: *{diff}* ({overall_h}% Health)")
    
    for subj in ["Physics", "Chemistry", "Maths"]:
        h = health.get("subjects", {}).get(subj, {}).get("health")
        if h is not None:
            subj_diff = "🟢" if h >= 70 else ("🟡" if h >= 40 else "🔴")
            lines.append(f"  {subj_diff} {subj}: {h}%")
    lines.append("")
    
    lines.append(f"⏳ *SCHEDULE & PERSONA:*")
    lines.append(f"• Days Left: *{p.get('days_left', '—')}*")
    lines.append(f"• Persona: *{persona}*")
    
    # Quick Suggestion
    weakest_subj = "Physics"
    weakest_h = 100
    for subj in ["Physics", "Chemistry", "Maths"]:
        h = health.get("subjects", {}).get(subj, {}).get("health", 100)
        if h < weakest_h:
            weakest_h = h
            weakest_subj = subj
    lines.append(f"• 💡 *Suggestion:* Focus on {weakest_subj} today!")
    
    bot.send_message(uid, "\\n".join(lines), parse_mode="Markdown")

'''

if "@bot.message_handler(commands=['status'])" not in c21:
    c21 += master_status_code
    ast.parse(c21)
    open(F_C21, "w").write(c21)
    print("✅ c21.py: Master /status Dashboard and /category added.")
else:
    print("⚠️ /status already exists in c21.py.")

print("════ PATCH COMPLETE ════")
