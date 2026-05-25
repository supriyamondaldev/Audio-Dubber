from deep_translator import GoogleTranslator

class TranslationEngine:
    """
    Translates text between languages using deep-translator (free Google Translate).
    Requires no API keys or external credentials.
    """
    def __init__(self):
        self.free_translator = GoogleTranslator()

    def translate(self, text: str, target_lang: str, source_lang: str = "auto") -> dict:
        """
        Translates text to target_lang.
        target_lang can be 'es', 'fr', 'de', 'hi', etc.
        Returns a dict: {"translated_text": str, "success": bool, "error": str}
        """
        if not text.strip():
            return {"translated_text": "", "success": True, "error": None}

        # Standardize target_lang codes
        target_code = target_lang.split("-")[0] if "-" in target_lang else target_lang
        source_code = source_lang.split("-")[0] if "-" in source_lang else source_lang
        
        if source_code == "auto":
            source_code = "auto"

        try:
            print(f"[Translator] Translating via Google Translate (Free) from '{source_code}' to '{target_code}'...")
            
            self.free_translator.source = source_code
            self.free_translator.target = target_code
            
            translated_text = self.free_translator.translate(text)
            
            return {
                "translated_text": translated_text,
                "success": True,
                "error": None
            }
        except Exception as e:
            print(f"[Translator] Google Translate error: {e}. Retrying with source=auto...")
            try:
                fallback = GoogleTranslator(source='auto', target=target_code)
                translated_text = fallback.translate(text)
                return {
                    "translated_text": translated_text,
                    "success": True,
                    "error": None
                }
            except Exception as e2:
                return {
                    "translated_text": text,
                    "success": False,
                    "error": f"Free translation failed: {str(e2)}"
                }
