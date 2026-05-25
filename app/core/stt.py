import io
import speech_recognition as sr
import concurrent.futures

class SpeechToTextEngine:
    """
    Handles free speech-to-text transcription using Google Web Speech API.
    Provides parallel multi-lingual auto-language detection for Hindi, Bengali, and English
    using a smart phrase-coherency decision matrix and standard locale mappings.
    Requires no API keys or external AI accounts.
    """
    def __init__(self):
        self.recognizer = sr.Recognizer()
        # Locale mapping from standard 2-character language codes to standard Google Speech 5-character locales
        self.locale_map = {
            "hi": "hi-IN",
            "bn": "bn-IN",
            "pa": "pa-IN",
            "gu": "gu-IN",
            "ta": "ta-IN",
            "te": "te-IN",
            "kn": "kn-IN",
            "ml": "ml-IN",
            "mr": "mr-IN",
            "ur": "ur-IN",
            "en": "en-US",
            "es": "es-ES",
            "fr": "fr-FR",
            "de": "de-DE",
            "ja": "ja-JP",
            "zh": "zh-CN",
            "pt": "pt-PT",
            "ru": "ru-RU",
            "ko": "ko-KR"
        }

    def transcribe(self, wav_bytes: bytes, source_lang: str = "auto") -> dict:
        """
        Transcribes WAV audio bytes and returns transcribed text.
        """
        if not wav_bytes:
            return {"text": "", "detected_lang": "", "success": False, "error": "Empty audio data"}

        def _try_recognize(locale_code: str) -> dict:
            try:
                audio_file = io.BytesIO(wav_bytes)
                with sr.AudioFile(audio_file) as source:
                    audio_data = self.recognizer.record(source)
                # Query Google Web Speech API with confidence metric
                text, confidence = self.recognizer.recognize_google(
                    audio_data, 
                    language=locale_code, 
                    with_confidence=True
                )
                return {
                    "text": text,
                    "confidence": confidence,
                    "lang": locale_code.split("-")[0],
                    "success": True
                }
            except Exception:
                return {
                    "text": "",
                    "confidence": -1.0,
                    "lang": locale_code.split("-")[0],
                    "success": False
                }

        # Resolve source language code
        source_lang = source_lang.lower().strip()
        if source_lang == "auto":
            # Run parallel checks for English, Hindi, and Bengali for smart auto-detection
            test_locales = ["en-US", "hi-IN", "bn-IN"]
            print(f"[STT] Auto-detecting speech between {test_locales} in parallel...")
            
            results = {}
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                futures = {executor.submit(_try_recognize, loc): loc for loc in test_locales}
                for future in concurrent.futures.as_completed(futures):
                    res = future.result()
                    if res["success"] and res["text"].strip():
                        results[res["lang"]] = res
                        print(f"[STT Auto] Check succeeded for '{res['lang']}' (Confidence: {res['confidence']:.4f}): '{res['text']}'")
            
            # Smart Phrase-Coherency Decision Matrix:
            # 1. If English succeeded and is a coherent phrase (>= 3 words and >= 12 chars), prefer English.
            # This prevents English speech from being falsely captured as phonetic Bengali/Hindi.
            if "en" in results:
                en_text = results["en"]["text"].strip()
                word_count = len(en_text.split())
                if word_count >= 3 and len(en_text) >= 12:
                    print(f"[STT] Auto-detected English (Coherent phrase: {word_count} words, {len(en_text)} chars)")
                    return {
                        "text": results["en"]["text"],
                        "detected_lang": "en",
                        "success": True,
                        "error": None
                    }
            
            # 2. Otherwise, select between Hindi and Bengali based on transcription length
            best_res = None
            for lang in ["hi", "bn"]:
                if lang in results:
                    if best_res is None or len(results[lang]["text"]) > len(best_res["text"]):
                        best_res = results[lang]
            
            # 3. Fallback to English if no Indian language succeeded (even if short)
            if best_res is None and "en" in results:
                best_res = results["en"]
                
            if best_res and best_res["text"].strip():
                print(f"[STT] Auto-detected language: '{best_res['lang']}'")
                return {
                    "text": best_res["text"],
                    "detected_lang": best_res["lang"],
                    "success": True,
                    "error": None
                }
            else:
                return {
                    "text": "",
                    "detected_lang": "",
                    "success": False,
                    "error": "Speech was unintelligible"
                }
        else:
            # Map code to full locale
            locale_code = self.locale_map.get(source_lang, source_lang)
            if "-" not in locale_code and len(locale_code) == 2:
                # Default country suffix if 2-char code is unmapped
                locale_code = f"{locale_code}-{locale_code.upper()}"

            print(f"[STT] Transcribing single language locale: {locale_code}...")
            res = _try_recognize(locale_code)
            if res["success"]:
                return {
                    "text": res["text"],
                    "detected_lang": res["lang"],
                    "success": True,
                    "error": None
                }
            else:
                return {
                    "text": "",
                    "detected_lang": "",
                    "success": False,
                    "error": "Speech was unintelligible"
                }
