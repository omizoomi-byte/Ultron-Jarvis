import os, io, json, time, wave, base64, asyncio, subprocess, threading, socket
import tkinter as tk
from tkinter import messagebox
import numpy as np
import pyaudio, pyautogui, mss, pygame, edge_tts
from PIL import Image
from pynput import keyboard
from openwakeword.model import Model
from faster_whisper import WhisperModel
from openai import OpenAI

# --- 1. CONNECT TO OPENROUTER & TINY OFFLINE EARS ---
client = OpenAI(
    base_url="https://openrouter.ai" + "/api/v1",
    api_key=os.environ.get("OPENROUTER_API_KEY"),
    default_headers={"HTTP-Referer": "http://localhost", "X-Title": "MyUltron"}
)

ears = WhisperModel("tiny.en", device="cpu", compute_type="int8")
pygame.mixer.init()

TEXT_MODEL = "openrouter/free"
VISION_MODEL = "qwen/qwen2.5-vl-72b-instruct:free"

# --- 2. SAFE WINDOWS ACTIONS ---
def open_windows_app(app_name: str):
    whitelist = {
        "chrome": "start chrome",
        "edge": "start msedge",
        "spotify": "start spotify:",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "explorer": "explorer.exe",
        "settings": "start ms-settings:"
    }
    cmd = whitelist.get(app_name.lower().strip())
    if not cmd:
        return f"Blocked: '{app_name}' is not on your approved list."
    subprocess.Popen(cmd, shell=True)
    return f"Opened {app_name}."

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
    return f"Done: {action}."

def type_on_screen(text: str, press_enter: bool = False):
    pyautogui.write(text, interval=0.015)
    if press_enter:
        pyautogui.press("enter")
    return "Typed text on screen."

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
        "description": "Opens an approved Windows app (chrome, edge, spotify, notepad, calculator, explorer, settings).",
        "parameters": {"type": "object", "properties": {"app_name": {"type": "string"}}, "required": ["app_name"]}
    }},
    {"type": "function", "function": {
        "name": "media_or_keyboard",
        "description": "Controls media or volume (play_pause, next_track, prev_track, volume_up, volume_down, mute).",
        "parameters": {"type": "object", "properties": {"action": {"type": "string"}}, "required": ["action"]}
    }},
    {"type": "function", "function": {
        "name": "type_on_screen",
        "description": "Types text at the current cursor position on screen. Set press_enter to true if user says to submit or press enter.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "press_enter": {"type": "boolean"}
            },
            "required": ["text"]
        }
    }},
    {"type": "function", "function": {
        "name": "read_my_screen",
        "description": "Takes a one-time screenshot to answer questions about what is currently on the user's screen.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}
    }},
    {"type": "function", "function": {
        "name": "run_terminal_command",
        "description": "Runs a Windows command after showing a pop-up confirmation box to the user.",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}
    }}
]

# --- 3. VOICE OUTPUT ---
async def _make_voice(text, path="C:\\MyUltron\\reply.mp3"):
    communicate = edge_tts.Communicate(text, "en-GB-RyanNeural")
    await communicate.save(path)

def speak(text):
    print(f"Ultron: {text}")
    path = "C:\\MyUltron\\reply.mp3"
    asyncio.run(_make_voice(text, path))
    pygame.mixer.music.load(path)
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        time.sleep(0.05)
    pygame.mixer.music.unload()

# --- 4. GLOWING FLOATING ORB (HIDE/SHOW ON DOUBLE ESC) ---
is_busy = False
is_enabled = True
manual_trigger = False

class FloatingOrb:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True, "-transparentcolor", "black")
        self.root.geometry("80x80+100+100")
        self.canvas = tk.Canvas(self.root, width=80, height=80, bg="black", highlightthickness=0)
        self.canvas.pack()
        self.orb = self.canvas.create_oval(10, 10, 70, 70, fill="#00d2ff", outline="#ffffff", width=2)

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", lambda e: self.root.geometry(f"+{e.x_root - 40}+{e.y_root - 40}"))
        self.canvas.bind("<Button-3>", lambda e: os._exit(0))

    def on_click(self, event):
        global manual_trigger
        if is_enabled and not is_busy:
            manual_trigger = True

    def set_color(self, hex_color):
        self.root.after(0, lambda: self.canvas.itemconfig(self.orb, fill=hex_color))

    def set_visible(self, visible: bool):
        if visible:
            self.root.after(0, self.root.deiconify)
        else:
            self.root.after(0, self.root.withdraw)

# --- 5. DOUBLE-ESC TOGGLE LISTENER ---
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

# --- 6. LISTENING & THINKING LOOP ---
def record_voice(stream, rate=16000, chunk=1280, max_sec=10):
    frames, silent_chunks, has_spoken = [], 0, False
    for _ in range(0, int(rate / chunk * max_sec)):
        data = stream.read(chunk, exception_on_overflow=False)
        frames.append(data)
        level = np.abs(np.frombuffer(data, dtype=np.int16)).mean()
        if level > 60:
            has_spoken = True
            silent_chunks = 0
        elif has_spoken:
            silent_chunks += 1
        if has_spoken and silent_chunks > 18:
            break
    wav_path = "C:\\MyUltron\\input.wav"
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate)
        wf.writeframes(b"".join(frames))
    return wav_path

def handle_interaction(stream):
    global is_busy
    is_busy = True
    try:
        orb.set_color("#ff3b30")
        wav_path = record_voice(stream)

        orb.set_color("#a855f7")
        segments, _ = ears.transcribe(wav_path, beam_size=1)
        transcript = " ".join(seg.text for seg in segments).strip()

        if not transcript:
            print("Heard nothing.")
            return
        print(f"You: {transcript}")

        messages = [
            {"role": "system", "content": "You are a concise Windows voice assistant. Keep spoken replies under 2 sentences. Use type_on_screen when the user asks you to type or dictate text."},
            {"role": "user", "content": transcript}
        ]
        res = client.chat.completions.create(model=TEXT_MODEL, messages=messages, tools=TOOLS)
        msg = res.choices[0].message

        if msg.tool_calls:
            messages.append(msg)
            for call in msg.tool_calls:
                args = json.loads(call.function.arguments)
                fn_map = {
                    "open_windows_app": open_windows_app,
                    "media_or_keyboard": media_or_keyboard,
                    "type_on_screen": type_on_screen,
                    "read_my_screen": read_my_screen,
                    "run_terminal_command": run_terminal_command
                }
                result = fn_map[call.function.name](**args)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": str(result)})

            final = client.chat.completions.create(model=TEXT_MODEL, messages=messages)
            reply = final.choices[0].message.content
        else:
            reply = msg.content

        orb.set_color("#22c55e")
        speak(reply)
    except Exception as e:
        print("ERROR:", e)
        messagebox.showerror("Ultron Error", str(e))
    finally:
        orb.set_color("#00d2ff")
        is_busy = False

def wake_word_listener():
    global manual_trigger
    oww = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
    pa = pyaudio.PyAudio()
    stream = pa.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=1280)
    print("Ready! Double-tap Esc to hide/show, click the orb, or say 'Hey Jarvis'.")
    while True:
        pcm = np.frombuffer(stream.read(1280, exception_on_overflow=False), dtype=np.int16)
        if is_enabled and not is_busy:
            if manual_trigger or oww.predict(pcm).get("hey_jarvis", 0) > 0.5:
                manual_trigger = False
                handle_interaction(stream)
                oww.reset()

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
