import threading, time, json, urllib.parse, os, traceback

EXAM_MAX = {"JEE_MAIN": 300, "JEE_ADV": 360, "EAPCET": 160, "NEET": 720}

def get_user_stats(p):
    """Safely calculates best percentage from tests or practice."""
    test_history = p.get("test_history", [])
    subtopic_stats = p.get("subtopic_stats", {})
    
    total_correct = 0
    total_attempted = 0
    for subj, chapters in subtopic_stats.items():
        for ch, data in chapters.items():
            total_correct += data.get("correct", 0)
            total_attempted += data.get("attempted", 0)
            
    best_pct = 0
    if total_attempted > 0:
        best_pct = (total_correct / total_attempted) * 100
    elif test_history:
        valid_scores = [(t.get("total_score", 0) / t.get("total_max", 1) * 100) for t in test_history if t.get("total_max", 0) > 0]
        if valid_scores: best_pct = max(valid_scores)
    else:
        best_pct = 10.0 # Baseline
    return best_pct

def get_tier(pct, cat):
    if cat == "General":
        if pct >= 85: return "Top 500"
        if pct >= 75: return "Top 2,000"
        if pct >= 65: return "Top 8,000"
        if pct >= 55: return "Top 20,000"
        if pct >= 45: return "Top 50,000"
        return "Needs work"
    elif cat == "OBC":
        if pct >= 85: return "Top 200"
        if pct >= 75: return "Top 1,000"
        if pct >= 65: return "Top 4,000"
        if pct >= 55: return "Top 10,000"
        if pct >= 45: return "Top 25,000"
        return "Needs work"
    else:
        if pct >= 85: return "Top 100"
        if pct >= 75: return "Top 500"
        if pct >= 65: return "Top 2,000"
        if pct >= 55: return "Top 5,000"
        if pct >= 45: return "Top 12,000"
        return "Needs work"

# ═══════════════════════════════════════════════════
# /status COMMAND
# ═══════════════════════════════════════════════════
@bot.message_handler(commands=['status'])
def cmd_status_dashboard(message):
    uid = message.chat.id
    p = load_profile(uid)
    if not p: return bot.reply_to(message, "Profile not found. /start")
    
    exams = p.get("exams", [])
    if not exams: return bot.reply_to(message, "❌ Select exams with /mode first.")
    
    best_pct = get_user_stats(p)
    
    lines = [f"📊 <b>STATUS DASHBOARD</b>", f"━━━━━━━━━━━━━━━━━━━━━━━━━━", f"👤 <b>{p.get('name', '—')}</b>"]
    lines.append(f"🎯 <b>Accuracy:</b> {best_pct:.1f}%")
    
    for exam in exams:
        max_marks = EXAM_MAX.get(exam, 300)
        easy = int(max_marks * min(0.95, (best_pct + 15) / 100))
        med = int(max_marks * (best_pct / 100))
        hard = int(max_marks * max(0.05, (best_pct - 15) / 100))
        
        lines.append(f"\n📘 <b>{EXAM_NAMES.get(exam, exam)}</b> (Max {max_marks})")
        lines.append(f"📈 Current: {med}/{max_marks}")
        lines.append(f"🟢 Easy Paper: {easy}")
        lines.append(f"🟡 Medium Paper: {med}")
        lines.append(f"🔴 Hard Paper: {hard}")
        lines.append(f"🏆 Rank (Med): Gen {get_tier(best_pct, 'General')} | OBC {get_tier(best_pct, 'OBC')}")
        
    bot.send_message(uid, "\n".join(lines), parse_mode="HTML")

# ═══════════════════════════════════════════════════
# /graph COMMAND (Present vs Future)
# ═══════════════════════════════════════════════════
@bot.message_handler(commands=['graph'])
def cmd_graph_dashboard(message):
    uid = message.chat.id
    p = load_profile(uid)
    if not p: return bot.reply_to(message, "Profile not found. /start")
    
    exams = p.get("exams", [])
    if not exams: return bot.reply_to(message, "❌ Select exams with /mode first.")
    
    load_msg = bot.send_message(uid, "⏳ <b>Building Performance Graph...</b>", parse_mode="HTML")
    
    def process_graph():
        try:
            best_pct = get_user_stats(p)
            exam = exams[0]
            max_marks = EXAM_MAX.get(exam, 300)
            
            present_marks = int(max_marks * (best_pct / 100))
            
            # Future projection: +2% per 10 days (Assuming consistent practice)
            future_pct = min(90.0, best_pct + 15.0) # Max cap at 90%
            future_marks = int(max_marks * (future_pct / 100))
            
            target_marks = int(p.get("target_marks", max_marks * 0.5))
            
            chart_config = {
                "type": "line",
                "data": {
                    "labels": ["Today", "Day 10", "Day 20", "Day 30"],
                    "datasets": [
                        {
                            "label": "If you continue like this",
                            "data": [present_marks, int(present_marks + (future_marks-present_marks)*0.33), int(present_marks + (future_marks-present_marks)*0.66), future_marks],
                            "borderColor": "#2196F3",
                            "fill": False
                        },
                        {
                            "label": "Target Score",
                            "data": [target_marks, target_marks, target_marks, target_marks],
                            "borderColor": "#4CAF50",
                            "borderDash": [5, 5],
                            "fill": False
                        }
                    ]
                },
                "options": {"title": {"display": True, "text": f"{EXAM_NAMES.get(exam, exam)} Trajectory"}}
            }
            
            encoded = urllib.parse.quote(json.dumps(chart_config))
            chart_url = f"https://quickchart.io/chart?c={encoded}&w=600&h=300&backgroundColor=white"
            
            try: bot.delete_message(uid, load_msg.message_id)
            except: pass
            
            caption = f"📈 <b>Your Performance Trajectory</b>\n\n"
            caption += f"📍 Present: <b>{present_marks} marks</b>\n"
            caption += f"🚀 Future (30d): <b>{future_marks} marks</b>\n"
            caption += f"🎯 Target: {target_marks} marks\n\n"
            caption += f"💡 <i>Keep studying to close the gap!</i>"
            
            bot.send_photo(uid, chart_url, caption=caption, parse_mode="HTML")
            
        except Exception as e:
            err = traceback.format_exc()
            print(err)
            try: bot.edit_message_text(f"⚠️ Error: {e}", chat_id=uid, message_id=load_msg.message_id)
            except: pass
            
    threading.Thread(target=process_graph, daemon=True).start()

print("✅ c22_status_graph: Fully Loaded.", flush=True)
