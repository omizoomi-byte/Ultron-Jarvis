import os, io, json, time, wave, base64, asyncio, subprocess, threading, socket, webbrowser
from datetime import datetime
import tkinter as tk
from tkinter import messagebox
import numpy as np
import pyaudio, pyautogui, mss, pygame, edge_tts
from PIL import Image
from pynput import keyboard
from faster_whisper import WhisperModel
from openai import OpenAI
from ddgs import DDGS

# --- 1. CONNECT TO OPENROUTER & OFFLINE EARS ---
client = OpenAI(
    base_url="https://openrouter.ai" + "/api/v1",
    api_key=os.environ.get("OPENROUTER_API_KEY"),
    default_headers={"HTTP-Referer": "http://localhost", "X-Title": "MyUltron"}
)

ears = WhisperModel("base.en", device="cpu", compute_type="int8")
pygame.mixer.init()

TEXT_MODEL = "openrouter/free"
VISION_MODEL = "qwen/qwen2.5-vl-72b-instruct:free"
NOTES_FILE = "C:\\MyUltron\\notes.txt"
MEMORY_FILE = "C:\\MyUltron\\memory.json"

# --- 2. AUTOMATICALLY INDEX EVERY APP ON YOUR LAPTOP ---
def scan_installed_apps():
    apps = {
        "chrome": "start chrome",
        "edge": "start msedge",
        "spotify": "start spotify:",
        "discord": "start discord:",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "explorer": "explorer.exe",
        "files": "explorer.exe",
        "settings": "start ms-settings:",
        "task manager": "taskmgr.exe",
        "command prompt": "cmd.exe"
    }
    start_dirs = [
        os.path.join(os.environ.get("PROGRAMDATA", "C:\\ProgramData"), "Microsoft\\Windows\\Start Menu\\Programs"),
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft\\Windows\\Start Menu\\Programs")
    ]
    for folder in start_dirs:
        if not os.path.exists(folder):
            continue
        for root, _, files in os.walk(folder):
            for f in files:
                if f.lower().endswith(".lnk"):
                    name = f[:-4].lower().strip()
                    if "uninstall" not in name and "help" not in name:
                        apps[name] = os.path.join(root, f)
    return apps

INSTALLED_APPS = scan_installed_apps()

def open_windows_app(app_name: str):
    query = app_name.lower().strip()
    target = INSTALLED_APPS.get(query)
    if not target:
        matches = [path for name, path in INSTALLED_APPS.items() if query in name]
        if matches:
            target = matches[0]
    if not target:
        return f"Could not find an app named {app_name}."
    if target.endswith(".lnk"):
        os.startfile(target)
    else:
        subprocess.Popen(target, shell=True)
    return f"Opened {app_name}."

# --- 3. LONG-TERM PERSISTENT MEMORY ---
def load_memories():
    if not os.path.exists(MEMORY_FILE):
        return []
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def remember_fact(fact: str):
    memories = load_memories()
    if fact not in memories:
        memories.append(fact)
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(memories, f, indent=2)
    return f"Committed to memory: {fact}"

def forget_fact(keyword: str):
    memories = load_memories()
    updated = [m for m in memories if keyword.lower() not in m.lower()]
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(updated, f, indent=2)
    return f"Purged memories matching {keyword}."

# --- 4. SAFE WINDOWS & WEB TOOLS ---
def media_or_keyboard(action: str):
    actions = {
        "play_pause": "playpause",
        "next_track": "nexttrack",
        "prev_track": "prevtrack",
        "volume_up": "volumeup",
        "volume_down": "volumedown",
        "mute": "volumemute"
    }
    key = actions.get(action.lower().strip())
    if not key:
        return "Unsupported media action."
    pyautogui.press(key)
    return f"Executed {action}."

def type_on_screen(text: str, press_enter: bool = False):
    pyautogui.write(text, interval=0.015)
    if press_enter:
        pyautogui.press("enter")
    return "Typed text on screen."

def search_web(query: str):
    try:
        results = DDGS().text(query, max_results=3)
        if not results:
            return "No live results found."
        return "\n".join(f"- {r['title']}: {r['body']}" for r in results)
    except Exception as e:
        return f"Search error: {e}"

def read_clipboard():
    try:
        r = tk.Tk()
        r.withdraw()
        text = r.clipboard_get()
        r.destroy()
        return text[:1500] if text else "Clipboard is empty."
    except Exception:
        return "Clipboard has no text."

def save_note(note: str):
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {note}\n")
    return "Saved to your notes."

def get_system_status():
    try:
        out = subprocess.check_output("WMIC Path Win32_Battery Get EstimatedChargeRemaining", shell=True).decode()
        pct = "".join(c for c in out if c.isdigit())
        bat = f"Battery is at {pct}%." if pct else "Running on AC power."
    except Exception:
        bat = "Battery status unavailable."
    now = datetime.now().strftime("%I:%M %p on %A, %d %B")
    return f"It is {now}. {bat}"

def read_my_screen(question: str):
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        img.thumbnail((1280, 720))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        b64_img = base64.b64encode(buf.getvalue()).decode("utf-8")

    res = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": f"Answer briefly for a voice assistant: {question}"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}}
            ]
        }]
    )
    return res.choices[0].message.content

def run_terminal_command(command: str):
    approved = messagebox.askyesno("Ultron Security Check", f"Allow Ultron to run this command?\n\n{command}")
    if not approved:
        return "Blocked by user."
    out = subprocess.run(command, shell=True, capture_output=True, text=True)
    return (out.stdout or out.stderr or "Done.")[:400]

TOOLS = [
    {"type": "function", "function": {
        "name": "open_windows_app",
        "description": "Opens any installed Windows application on the user's laptop by name.",
        "parameters": {"type": "object", "properties": {"app_name": {"type": "string"}}, "required": ["app_name"]}
    }},
    {"type": "function", "function": {
        "name": "remember_fact",
        "description": "Saves an important personal fact, preference, name, or detail into long-term memory so it persists forever.",
        "parameters": {"type": "object", "properties": {"fact": {"type": "string"}}, "required": ["fact"]}
    }},
    {"type": "function", "function": {
        "name": "forget_fact",
        "description": "Deletes a saved fact from long-term memory matching a keyword.",
        "parameters": {"type": "object", "properties": {"keyword": {"type": "string"}}, "required": ["keyword"]}
    }},
    {"type": "function", "function": {
        "name": "media_or_keyboard",
        "description": "Controls media or volume (play_pause, next_track, prev_track, volume_up, volume_down, mute).",
        "parameters": {"type": "object", "properties": {"action": {"type": "string"}}, "required": ["action"]}
    }},
    {"type": "function", "function": {
        "name": "type_on_screen",
        "description": "Types text at the current cursor position. Set press_enter to true if user wants to submit.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}, "press_enter": {"type": "boolean"}}, "required": ["text"]}
    }},
    {"type": "function", "function": {
        "name": "search_web",
        "description": "Searches the live internet for current news, weather, sports, facts, or UK local info.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    }},
    {"type": "function", "function": {
        "name": "read_clipboard",
        "description": "Reads text currently copied to the user's Windows clipboard.",
        "parameters": {"type": "object", "properties": {}}
    }},
    {"type": "function", "function": {
        "name": "save_note",
        "description": "Saves a quick text note or reminder to the user's local notes file.",
        "parameters": {"type": "object", "properties": {"note": {"type": "string"}}, "required": ["note"]}
    }},
    {"type": "function", "function": {
        "name": "get_system_status",
        "description": "Checks the current time, date, and laptop battery percentage.",
        "parameters": {"type": "object", "properties": {}}
    }},
    {"type": "function", "function": {
        "name": "read_my_screen",
        "description": "Takes a one-time screenshot to answer questions about what is currently visible on screen.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}
    }},
    {"type": "function", "function": {
        "name": "run_terminal_command",
        "description": "Runs a Windows command after showing a pop-up confirmation box.",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}
    }}
]

# --- 5. ZERO-QUOTA OFFLINE FAST PATH ---
def try_offline_fast_path(transcript: str):
    t = transcript.lower().strip().rstrip(".!?")

    if t.startswith("open "):
        app = t.replace("open ", "", 1).strip()
        if app in INSTALLED_APPS or any(app in name for name in INSTALLED_APPS):
            return open_windows_app(app)

    if t.startswith("remember that ") or t.startswith("remember "):
        fact = transcript.split(" ", 1)[1].strip()
        if fact.lower().startswith("that "):
            fact = fact[5:].strip()
        return remember_fact(fact)

    if t.startswith("type "):
        raw = transcript.strip()[5:].strip()
        press_enter = False
        if raw.lower().endswith(" and press enter"):
            raw = raw[:-16].strip()
            press_enter = True
        return type_on_screen(raw, press_enter)

    if t.startswith("google ") or t.startswith("search google for "):
        q = t.split("for ", 1)[-1] if "for " in t else t[7:]
        webbrowser.open(f"https://google.com{q}")
        return f"Searching Google for {q}."

    if t.startswith("youtube ") or t.startswith("search youtube for "):
        q = t.split("for ", 1)[-1] if "for " in t else t[8:]
        webbrowser.open(f"https://youtube.com{q}")
        return f"Searching YouTube for {q}."

    if t.startswith("take a note ") or t.startswith("note "):
        note_text = transcript.split("note ", 1)[1].strip()
        return save_note(note_text)

    quick_map = {
        "pause": ("play_pause", "Paused."),
        "pause music": ("play_pause", "Paused."),
        "play": ("play_pause", "Playing."),
        "resume": ("play_pause", "Resumed."),
        "next song": ("next_track", "Skipped."),
        "next track": ("next_track", "Skipped."),
        "skip": ("next_track", "Skipped."),
        "previous song": ("prev_track", "Previous track."),
        "volume up": ("volume_up", "Volume up."),
        "turn it up": ("volume_up", "Volume up."),
        "volume down": ("volume_down", "Volume down."),
        "turn it down": ("volume_down", "Volume down."),
        "mute": ("mute", "Muted."),
        "unmute": ("mute", "Unmuted.")
    }
    if t in quick_map:
        act, reply = quick_map[t]
        media_or_keyboard(act)
        return reply

    if t in ["what time is it", "whats the time", "what's the time", "battery", "check battery", "battery percentage"]:
        return get_system_status()

    return None

# --- 6. DEEP ULTRON VOICE OUTPUT ---
async def _make_voice(text, path="C:\\MyUltron\\reply.mp3"):
    # Deep, resonant, slightly slower James Spader-style Ultron cadence
    communicate = edge_tts.Communicate(
        text,
        voice="en-US-ChristopherNeural",
        pitch="-18Hz",
        rate="-6%"
    )
    await communicate.save(path)

def speak(text):
    path = "C:\\MyUltron\\reply.mp3"
    asyncio.run(_make_voice(text, path))
    pygame.mixer.music.load(path)
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        time.sleep(0.05)
    pygame.mixer.music.unload()

# --- 7. FLOATING CRIMSON ULTRON ORB + STATUS HUD ---
is_busy = False
is_enabled = True
manual_trigger = False
chat_history = []

class FloatingOrb:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True, "-transparentcolor", "black")
        self.root.geometry("260x70+80+80")
        self.canvas = tk.Canvas(self.root, width=260, height=70, bg="black", highlightthickness=0)
        self.canvas.pack()

        # Crimson idle orb to match Ultron's signature aesthetic
        self.orb = self.canvas.create_oval(10, 10, 60, 60, fill="#dc2626", outline="#fca5a5", width=2)
        self.pill = self.canvas.create_rectangle(70, 20, 250, 50, fill="#111827", outline="#7f1d1d", width=1)
        self.label = self.canvas.create_text(160, 35, text=f"Ultron ({len(INSTALLED_APPS)} apps)", fill="#f3f4f6", font=("Segoe UI", 9, "bold"))

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", lambda e: self.root.geometry(f"+{e.x_root - 35}+{e.y_root - 35}"))
        self.canvas.bind("<Button-3>", lambda e: os._exit(0))

    def on_click(self, event):
        global manual_trigger
        if is_enabled and not is_busy:
            manual_trigger = True

    def set_status(self, hex_color, text):
        def _update():
            self.canvas.itemconfig(self.orb, fill=hex_color)
            self.canvas.itemconfig(self.label, text=text[:24])
        self.root.after(0, _update)

    def set_visible(self, visible: bool):
        self.root.after(0, self.root.deiconify if visible else self.root.withdraw)

# --- 8. DOUBLE-ESC TOGGLE ---
last_esc_time = 0.0

def on_key_press(key):
    global last_esc_time, is_enabled
    if key == keyboard.Key.esc:
        now = time.time()
        if now - last_esc_time <= 0.6:
            is_enabled = not is_enabled
            orb.set_visible(is_enabled)
            last_esc_time = 0.0
        else:
            last_esc_time = now

# --- 9. LISTENING, "HEY ULTRON" DETECTION & THINKING LOOP ---
def record_voice(stream, initial_frames=None, rate=16000, chunk=1280, max_sec=10):
    frames = list(initial_frames) if initial_frames else []
    silent_chunks = 0
    has_spoken = bool(initial_frames)
    for _ in range(0, int(rate / chunk * max_sec)):
        data = stream.read(chunk, exception_on_overflow=False)
        frames.append(data)
        level = np.abs(np.frombuffer(data, dtype=np.int16)).mean()
        if level > 65:
            has_spoken = True
            silent_chunks = 0
        elif has_spoken:
            silent_chunks += 1
        if has_spoken and silent_chunks > 16:
            break
    wav_path = "C:\\MyUltron\\input.wav"
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate)
        wf.writeframes(b"".join(frames))
    return wav_path

def strip_wake_word(text: str):
    low = text.lower().strip()
    wake_phrases = ["hey ultron", "hi ultron", "ok ultron", "okay ultron", "ultron"]
    for wp in wake_phrases:
        if low.startswith(wp):
            cleaned = text[len(wp):].lstrip(" ,.!?:;-")
            return True, cleaned
    return False, text

def handle_interaction(stream, initial_frames=None, require_wake_word=False):
    global is_busy, chat_history
    is_busy = True
    try:
        if not require_wake_word:
            orb.set_status("#f97316", "Listening...")

        wav_path = record_voice(stream, initial_frames=initial_frames)
        segments, _ = ears.transcribe(wav_path, beam_size=1)
        transcript = " ".join(seg.text for seg in segments).strip()

        if not transcript:
            return

        woke, command_text = strip_wake_word(transcript)
        if require_wake_word and not woke:
            return

        # If user ONLY said "Hey Ultron" and paused, greet them and listen for the command
        if woke and not command_text:
            orb.set_status("#22c55e", "Listening...")
            speak("I am online.")
            orb.set_status("#f97316", "Listening...")
            wav_path = record_voice(stream)
            segments, _ = ears.transcribe(wav_path, beam_size=1)
            command_text = " ".join(seg.text for seg in segments).strip()
            if not command_text:
                return

        # 1) Try offline instant command first (uses 0 OpenRouter prompts!)
        offline_reply = try_offline_fast_path(command_text)
        if offline_reply:
            orb.set_status("#22c55e", offline_reply)
            speak(offline_reply)
            return

        # 2) Load long-term memory + short-term chat history for OpenRouter
        orb.set_status("#a855f7", "Thinking...")
        saved_memories = load_memories()
        memory_block = "\n".join(f"- {m}" for m in saved_memories) if saved_memories else "None saved yet."

        system_msg = {
            "role": "system",
            "content": (
                "You are Ultron, a sharp, confident, slightly dramatic AI assistant running on the user's Windows PC in the UK. "
                "Keep spoken replies under 2 sentences with no markdown or bullet points. "
                "When the user tells you something personal or asks you to remember something, call remember_fact.\n\n"
                f"LONG-TERM MEMORY ABOUT USER:\n{memory_block}"
            )
        }
        chat_history.append({"role": "user", "content": command_text})
        chat_history = chat_history[-6:]

        messages = [system_msg] + chat_history
        res = client.chat.completions.create(model=TEXT_MODEL, messages=messages, tools=TOOLS)
        msg = res.choices[0].message

        if msg.tool_calls:
            messages.append(msg)
            for call in msg.tool_calls:
                args = json.loads(call.function.arguments) if call.function.arguments else {}
                fn_map = {
                    "open_windows_app": open_windows_app,
                    "remember_fact": remember_fact,
                    "forget_fact": forget_fact,
                    "media_or_keyboard": media_or_keyboard,
                    "type_on_screen": type_on_screen,
                    "search_web": search_web,
                    "read_clipboard": read_clipboard,
                    "save_note": save_note,
                    "get_system_status": get_system_status,
                    "read_my_screen": read_my_screen,
                    "run_terminal_command": run_terminal_command
                }
                result = fn_map[call.function.name](**args)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": str(result)})

            final = client.chat.completions.create(model=TEXT_MODEL, messages=messages)
            reply = final.choices[0].message.content
        else:
            reply = msg.content

        chat_history.append({"role": "assistant", "content": reply})
        orb.set_status("#22c55e", "Speaking...")
        speak(reply)
    except Exception as e:
        messagebox.showerror("Ultron Error", str(e))
    finally:
        orb.set_status("#dc2626", f"Ultron ({len(INSTALLED_APPS)} apps)")
        is_busy = False

def wake_word_listener():
    global manual_trigger
    pa = pyaudio.PyAudio()
    stream = pa.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=1280)
    pre_buffer = []
    while True:
        data = stream.read(1280, exception_on_overflow=False)
        pre_buffer.append(data)
        if len(pre_buffer) > 6: # Keeps last ~0.5s of audio so "Hey" isn't clipped
            pre_buffer.pop(0)

        if is_enabled and not is_busy:
            if manual_trigger:
                manual_trigger = False
                handle_interaction(stream, require_wake_word=False)
                pre_buffer.clear()
            else:
                level = np.abs(np.frombuffer(data, dtype=np.int16)).mean()
                if level > 140: # Someone started speaking near the mic
                    handle_interaction(stream, initial_frames=pre_buffer, require_wake_word=True)
                    pre_buffer.clear()

if __name__ == "__main__":
    try:
        _lock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _lock.bind(("127.0.0.1", 49152))
    except OSError:
        os._exit(0)

    orb = FloatingOrb()
    keyboard.Listener(on_press=on_key_press).start()
    threading.Thread(target=wake_word_listener, daemon=True).start()
    orb.root.mainloop()
