import asyncio
import edge_tts
from deep_translator import GoogleTranslator

class TTSEngine:
    """
    Handles speech synthesis using Microsoft Edge Neural TTS (free, expressive voices).
    Provides dynamic voice matching for 133 languages and fault-tolerant locational translation fallbacks.
    Requires no API keys or external credentials.
    """
    def __init__(self):
        # Comprehensive language to Edge TTS voice mapping (pleasant, professional female neural voices)
        self.edge_voice_map = {
            "en": "en-US-JennyNeural",
            "es": "es-MX-DaliaNeural",
            "fr": "fr-FR-DeniseNeural",
            "de": "de-DE-AmalaNeural",
            "it": "it-IT-ElsaNeural",
            "hi": "hi-IN-SwaraNeural",
            "ja": "ja-JP-NanamiNeural",
            "zh": "zh-CN-XiaoxiaoNeural",
            "pt": "pt-BR-FranciscaNeural",
            "ru": "ru-RU-SvetlanaNeural",
            "ko": "ko-KR-SunHiNeural",
            "ar": "ar-SA-ZariyahNeural",
            "tr": "tr-TR-EmelNeural",
            "nl": "nl-NL-ColetteNeural",
            "sv": "sv-SE-SofieNeural",
            "pl": "pl-PL-ZofiaNeural",
            "vi": "vi-VN-HoaiMyNeural",
            
            # Map Devanagari-based Indian regional languages directly to the high-quality Swara Hindi voice
            "bho": "hi-IN-SwaraNeural",
            "ne": "hi-IN-SwaraNeural",
            "sa": "hi-IN-SwaraNeural",
            "mai": "hi-IN-SwaraNeural",
            "doi": "hi-IN-SwaraNeural",
            "kok": "hi-IN-SwaraNeural"
        }

    async def get_edge_voice_async(self, lang_code: str) -> str:
        """
        Returns the best matching Microsoft Edge Neural voice for a language code.
        Queries Edge-TTS dynamically if the language is not pre-mapped, preferring female voices.
        """
        lang = lang_code.split("-")[0].lower() if "-" in lang_code else lang_code.lower()
        if lang in self.edge_voice_map:
            return self.edge_voice_map[lang]
            
        try:
            print(f"[TTS] Querying Edge-TTS dynamically for language '{lang}'...")
            voices_manager = await edge_tts.VoicesManager.create()
            matching_voices = voices_manager.find(Locale=lang)
            if not matching_voices:
                matching_voices = [v for v in voices_manager.voices if v["Locale"].split("-")[0].lower() == lang]
                
            if matching_voices:
                # Prefer female voices to keep a consistent single voice profile
                female_voices = [v for v in matching_voices if v.get("Gender") == "Female"]
                selected_voice = female_voices[0]["ShortName"] if female_voices else matching_voices[0]["ShortName"]
                print(f"[TTS] Dynamically mapped Edge voice for '{lang_code}': {selected_voice}")
                self.edge_voice_map[lang] = selected_voice
                return selected_voice
        except Exception as e:
            print(f"[TTS] Dynamic voice matching failed for '{lang}': {e}")
            
        return "en-US-JennyNeural"

    def synthesize(self, text: str, target_lang: str) -> bytes | None:
        """
        Synthesizes text into speech.
        Returns synthesized audio bytes (MP3 or WAV).
        """
        if not text.strip():
            return None
        return self._synthesize_edge(text, target_lang)

    def _synthesize_edge(self, text: str, target_lang: str) -> bytes:
        """
        Free synthesis using edge-tts. Runs the async operation in a sync runner.
        Falls back to Hindi or English if synthesis fails due to missing locale voice.
        """
        async def _run(v_lang):
            voice = await self.get_edge_voice_async(v_lang)
            print(f"[TTS] Synthesizing via Edge-TTS (Voice: {voice})...")
            communicate = edge_tts.Communicate(text, voice)
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data

        try:
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
            if loop.is_running():
                import nest_asyncio
                nest_asyncio.apply()
                res_audio = loop.run_until_complete(_run(target_lang))
            else:
                res_audio = loop.run_until_complete(_run(target_lang))
                
            if not res_audio or len(res_audio) < 100:
                raise Exception("Edge-TTS returned empty audio (likely unsupported language characters)")
                
            return res_audio
        except Exception as e:
            print(f"[TTS] Edge-TTS error: {e}. Triggering smart fallback...")
            return self._synthesize_fallback(text, target_lang)

    def _synthesize_fallback(self, text: str, target_lang: str) -> bytes:
        """
        Smart fallback when Edge-TTS fails (e.g. for unsupported Indian languages like Punjabi).
        Falls back to Hindi for Indian languages, or English for other international languages.
        """
        lang = target_lang.split("-")[0].lower() if "-" in target_lang else target_lang.lower()
        
        indian_langs = ['pa', 'gu', 'hi', 'bn', 'ta', 'te', 'kn', 'ml', 'mr', 'or', 'as', 'ur', 'sd', 'sa', 'ne', 'bho', 'mai', 'doi', 'kok', 'mni', 'ks', 'sat']
        fallback_lang = "hi" if lang in indian_langs else "en"
        
        print(f"[TTS Fallback] Language '{lang}' not natively supported by Edge-TTS. Translating and speaking in '{fallback_lang}' using Swara's consistent female voice...")
        
        try:
            fallback_text = GoogleTranslator(source=lang, target=fallback_lang).translate(text)
            print(f"[TTS Fallback] Successfully translated {lang} to {fallback_lang}: {fallback_text}")
            
            async def _run_fallback():
                voice = await self.get_edge_voice_async(fallback_lang)
                print(f"[TTS Fallback] Synthesizing fallback via Edge-TTS (Voice: {voice})...")
                communicate = edge_tts.Communicate(fallback_text, voice)
                audio_data = b""
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_data += chunk["data"]
                return audio_data

            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
            if loop.is_running():
                import nest_asyncio
                nest_asyncio.apply()
                return loop.run_until_complete(_run_fallback())
            else:
                return loop.run_until_complete(_run_fallback())
        except Exception as ex:
            print(f"[TTS Fallback] Critical failure in fallback synthesis: {ex}")
            return b""
