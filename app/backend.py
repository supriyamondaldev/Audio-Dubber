import sys
import os
import uuid
import base64
import shutil
import tempfile
from typing import Dict
from fastapi import FastAPI, UploadFile, File, Form, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# Force UTF-8 encoding for standard outputs on Windows to prevent Unicode charmap print crashes
try:
    if sys.platform.startswith('win'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

from app.core.vad import AudioBufferProcessor
from app.core.stt import SpeechToTextEngine
from app.core.translator import TranslationEngine
from app.core.tts import TTSEngine

# Initialize backend server
app = FastAPI(title="Real-Time Language Dubbing Assistant API (Lite Edition)")

# Mount Static Files and Templates
current_dir = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")), name="static")

@app.get("/")
async def get_index():
    """
    Serves the main web dashboard front-end.
    """
    return FileResponse(os.path.join(current_dir, "templates", "index.html"))

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Force browser to not cache any responses (prevents stale static files/HTML rendering)
@app.middleware("http")
async def add_no_cache_headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Instantiate engines
stt_engine = SpeechToTextEngine()
translator_engine = TranslationEngine()
tts_engine = TTSEngine()

@app.get("/api/languages")
async def get_languages():
    """
    Returns lists of supported target and source languages dynamically from deep-translator (Google Translate library).
    """
    try:
        from deep_translator import GoogleTranslator
        # Fetch the complete list of 100+ supported languages from Google Translate
        langs_dict = GoogleTranslator().get_supported_languages(as_dict=True)
        
        target_languages = []
        for name, code in langs_dict.items():
            display_name = name.title()
            if code == "es":
                display_name = "Spanish (Español)"
            elif code == "fr":
                display_name = "French (Français)"
            elif code == "de":
                display_name = "German (Deutsch)"
            elif code == "hi":
                display_name = "Hindi (हिन्दी)"
            elif code == "ja":
                display_name = "Japanese (日本語)"
            elif code == "zh":
                display_name = "Chinese (中文)"
            elif code == "en":
                display_name = "English"
            elif code == "bho":
                display_name = "Bhojpuri (भोजपुरी)"
            elif code == "or":
                display_name = "Odia (ଓଡ଼ିଆ)"
                
            target_languages.append({"code": code, "name": display_name})
            
        # Sort languages alphabetically by name
        target_languages.sort(key=lambda x: x["name"])
        source_languages = [{"code": "auto", "name": "Auto Detect Language"}] + target_languages
        
        return {
            "target_languages": target_languages,
            "source_languages": source_languages
        }
    except Exception as e:
        print(f"[Backend] Error loading languages dynamically: {e}")
        fallback_list = [
            {"code": "en", "name": "English"},
            {"code": "es", "name": "Spanish (Español)"},
            {"code": "fr", "name": "French (Français)"},
            {"code": "de", "name": "German (Deutsch)"},
            {"code": "it", "name": "Italian (Italiano)"},
            {"code": "hi", "name": "Hindi (हिन्दी)"},
            {"code": "ja", "name": "Japanese (日本語)"},
            {"code": "zh", "name": "Chinese (中文)"},
            {"code": "pt", "name": "Portuguese (Português)"},
            {"code": "ru", "name": "Russian (Русский)"}
        ]
        return {
            "target_languages": fallback_list,
            "source_languages": [{"code": "auto", "name": "Auto Detect Language"}] + fallback_list
        }

@app.websocket("/ws/live-dub")
async def websocket_live_dub(websocket: WebSocket):
    """
    WebSocket endpoint for real-time live microphone dubbing.
    Streams 16kHz PCM audio bytes in, streams translations and dubbed audio back.
    """
    await websocket.accept()
    print("[WS] Client connected to live-dub WebSocket.")
    
    target_lang = "es"
    source_lang = "auto"
    # Optimized low-latency VAD
    vad_processor = AudioBufferProcessor(threshold=0.008, silence_duration_sec=0.5)
    
    try:
        while True:
            message = await websocket.receive()
            
            if "text" in message:
                text_msg = message["text"]
                if text_msg.startswith("config:"):
                    parts = text_msg.split(":")
                    if len(parts) >= 4:
                        target_lang = parts[2]
                        source_lang = parts[3]
                        print(f"[WS] Configured target: {target_lang}, source: {source_lang}")
                        await websocket.send_json({"type": "status", "message": "Pipeline connected and configured!"})
            
            elif "bytes" in message:
                audio_chunk = message["bytes"]
                wav_bytes = vad_processor.process_chunk(audio_chunk)
                
                if wav_bytes:
                    await websocket.send_json({"type": "status", "message": "Voice captured. Translating..."})
                    
                    # 1. Speech-to-Text
                    stt_res = stt_engine.transcribe(wav_bytes, source_lang=source_lang)
                    
                    if not stt_res["success"] or not stt_res["text"].strip():
                        await websocket.send_json({"type": "status", "message": "Could not recognize speech."})
                        continue
                        
                    transcription = stt_res["text"]
                    detected_lang = stt_res["detected_lang"]
                    
                    # Print dynamically checking characters safely
                    safe_trans = transcription.encode('utf-8', errors='replace').decode('utf-8')
                    print(f"[WS] Transcribed ({detected_lang}): {safe_trans}")
                    
                    await websocket.send_json({
                        "type": "transcription",
                        "text": transcription,
                        "detected_lang": detected_lang
                    })
                    
                    # 2. Translate
                    trans_res = translator_engine.translate(
                        text=transcription,
                        target_lang=target_lang,
                        source_lang=detected_lang
                    )
                    
                    translation = trans_res["translated_text"]
                    
                    # Print dynamically checking characters safely
                    safe_trans_out = translation.encode('utf-8', errors='replace').decode('utf-8')
                    print(f"[WS] Translated: {safe_trans_out}")
                    
                    await websocket.send_json({
                        "type": "translation",
                        "text": translation
                    })
                    
                    # 3. Text-to-Speech
                    tts_bytes = tts_engine.synthesize(
                        text=translation,
                        target_lang=target_lang
                    )
                    
                    if tts_bytes:
                        audio_b64 = base64.b64encode(tts_bytes).decode("utf-8")
                        await websocket.send_json({
                            "type": "audio",
                            "audio": audio_b64
                        })
                        await websocket.send_json({"type": "status", "message": "Translated speech playing."})
                    else:
                        await websocket.send_json({"type": "status", "message": "Speech synthesis failed."})

    except WebSocketDisconnect:
        print(f"[WS] Client disconnected from live-dub.")
    except Exception as e:
        print(f"[WS] General WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": f"Server error: {str(e)}"})
        except Exception:
            pass
