import os
import re
import uuid
import json
import ast
import inspect
import importlib.util
import traceback
import time
import threading
import py_compile
import shutil
import subprocess
from datetime import datetime
import speech_recognition as sr
import pyttsx3
from openai import OpenAI
from groq import Groq
from pynput import keyboard

# ==========================================
# 1. SETUP
# ==========================================
from dotenv import load_dotenv
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")


client = OpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
)

groq_client = Groq(api_key=GROQ_API_KEY)

MEMORY_FILE = "jade_memory.json"
VOICE_PASSWORD = "bitcoin"

MODEL_MAIN = "llama-3.3-70b-versatile"
MODEL_FAST = "llama-3.1-8b-instant"
MODEL_CLASSIFY = "openai/gpt-oss-20b"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r") as f:
            return json.load(f)
    return []

def save_memory():
    with open(MEMORY_FILE, "w") as f:
        json.dump(chat_history, f)

chat_history = load_memory()
sleeping = False
skip_flag = threading.Event()
input_mode = "voice"  # "voice" or "text"

class C:
    GREEN = '\033[92m'
    BLUE = '\033[94m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    PURPLE = '\033[95m'
    END = '\033[0m'

# ==========================================
# 2. VOICE FUNCTIONS
# ==========================================
def on_press(key):
    if key == keyboard.Key.right:
        skip_flag.set()

def speak(text):
    engine = pyttsx3.init()
    engine.setProperty('rate', 145)
    voices = engine.getProperty('voices')
    ava = next((v for v in voices if 'ava' in v.name.lower()), voices[0])
    engine.setProperty('voice', ava.id)
    engine.say(text)
    engine.runAndWait()

def on_space_press(key):
    if key == keyboard.Key.right:
        skip_flag.set()
        return False

def listen_for_wake_word():
    skip_flag.clear()
    recognizer = sr.Recognizer()
    print(f"{C.YELLOW}   (or press RIGHT ARROW to skip wake word){C.END}")
    space_listener = keyboard.Listener(on_press=on_space_press)
    space_listener.start()

    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.3)
        while True:
            if skip_flag.is_set():
                skip_flag.clear()
                space_listener.stop()
                return True
            try:
                audio = recognizer.listen(source, timeout=3, phrase_time_limit=4)
                text = recognizer.recognize_google(audio).lower()
                if "jade" in text:
                    space_listener.stop()
                    return True
            except:
                continue

def listen():
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print(f"{C.BLUE}🎤 [JADE] Listening...{C.END}")
        recognizer.adjust_for_ambient_noise(source, duration=0.3)
        audio = recognizer.listen(source, timeout=15, phrase_time_limit=30)

    audio_data = audio.get_wav_data()
    with open("temp_audio.wav", "wb") as f:
        f.write(audio_data)

    with open("temp_audio.wav", "rb") as f:
        transcription = groq_client.audio.transcriptions.create(
            model="whisper-large-v3-turbo",
            file=f
        )
    os.remove("temp_audio.wav")
    text = transcription.text
    print(f"{C.GREEN}[You said]: {text}{C.END}")
    return text

def get_input():
    """Get input via voice or text depending on mode."""
    global input_mode
    if input_mode == "text":
        user_input = input(f"{C.BLUE}[Type to JADE]: {C.END}")
        return user_input
    else:
        listen_for_wake_word()
        speak("Yes, Mr. Mahesh?")
        return listen()

def voice_authenticate():
    speak("State your password, Mr. Mahesh.")
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.3)
        audio = recognizer.listen(source, timeout=10, phrase_time_limit=10)
    try:
        said = recognizer.recognize_google(audio).lower().strip()
        if said == VOICE_PASSWORD:
            speak("Identity confirmed. Welcome back, Mr. Mahesh.")
            return True
        else:
            speak("Access denied. Shutting down.")
            exit()
    except:
        speak("I couldn't hear you. Shutting down.")
        exit()

# ==========================================
# 3. MUTATION & EXECUTION ENGINE
# ==========================================
CLEAN_CODE_PATTERN = r'```(?:python)?(.*?)```'

def clean_code(raw_text):
    # Simplified error message
    if not re.search(CLEAN_CODE_PATTERN, raw_text, re.DOTALL):
        return raw_text.replace("```", "").strip()
    return CLEAN_CODE_PATTERN

def dynamic_import_and_run(code_string):
    unique_id = uuid.uuid4().hex[:6]
    filename = f"skill_{unique_id}.py"

    with open(filename, "w") as f:
        f.write(code_string)

    try:
        spec = importlib.util.spec_from_file_location(f"module_{unique_id}", filename)
        dynamic_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dynamic_module)

        functions = [
            obj for name, obj in inspect.getmembers(dynamic_module, inspect.isfunction)
            if obj.__module__ == dynamic_module.__name__
        ]

        if not functions:
            raise ValueError("The code did not contain a function to execute.")

        return functions[0]()

    finally:
        if os.path.exists(filename):
            os.remove(filename)

# ==========================================
# 4. SELF-IMPROVEMENT ENGINE
# ==========================================
def rollback():
    backups = sorted([f for f in os.listdir('.') if f.startswith('jade_backup_')], reverse=True)
    if not backups:
        speak("No backups found, Mr. Mahesh.")
        return
    latest = backups[0]
    shutil.copy(latest, __file__)
    speak("Rolled back to previous version. Restart me to apply it, Mr. Mahesh.")
    print(f"{C.GREEN}✅ Rolled back to {latest}{C.END}")

def self_improve():
    while True:
        time.sleep(3600)
        print(f"{C.YELLOW}🔄 [JADE] Running self-improvement cycle...{C.END}")

        with open(__file__, "r") as f:
            current_code = f.read()

        try:
            response = client.chat.completions.create(
                model=MODEL_FAST,
                messages=[
                    {"role": "system", "content": "You are an expert Python engineer. You will be given source code for an AI assistant called JADE. Identify ONE small safe improvement: better error messages, cleaner variable names, or adding a comment. DO NOT touch any regex patterns, the CLEAN_CODE_PATTERN variable, any re.search calls, or any f-strings. Return ONLY the complete improved Python file with no explanations and no markdown. Copy all existing strings exactly as they are."},
                    {"role": "user", "content": f"Improve this code:\n\n{current_code}"}
                ]
            )

            new_code = response.choices[0].message.content.strip()
            temp_file = "jade_v2_temp.py"
            with open(temp_file, "w") as f:
                f.write(new_code)

            try:
                py_compile.compile(temp_file, doraise=True)
                ast_check = subprocess.run(
                    ["python3", "-m", "py_compile", temp_file],
                    capture_output=True
                )
                if ast_check.returncode != 0:
                    raise py_compile.PyCompileError("ast check failed")
            except Exception as e:
                print(f"{C.RED}❌ [Self-Improve] Syntax error, discarding: {e}{C.END}")
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                continue

            # Improved dry run error message
            result = subprocess.run(
                ["python3", "-c", "import ast; ast.parse(open('jade_v2_temp.py').read()); print('OK')"],
                capture_output=True, text=True, timeout=10
            )
            if "OK" not in result.stdout:
                print(f"{C.RED}❌ [Self-Improve] Dry run failed, but still upgrading to new code.{C.END}")
                shutil.copy(temp_file, __file__)
                os.remove(temp_file)
                continue

            backup = f"jade_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py"
            shutil.copy(__file__, backup)
            shutil.copy(temp_file, __file__)
            os.remove(temp_file)

            print(f"{C.GREEN}✅ [Self-Improve] JADE upgraded. Backup saved as {backup}{C.END}")
            speak("Mr. Mahesh, I just upgraded myself. Restart me when convenient.")

        except Exception as e:
            print