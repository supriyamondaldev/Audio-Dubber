import os
import sys
import webbrowser
import threading
import time
import uvicorn

# Force UTF-8 encoding for standard outputs on Windows to prevent Unicode charmap print crashes
try:
    if sys.platform.startswith('win'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

def open_browser():
    """
    Waits briefly for the server to initialize, then opens the default web browser.
    """
    time.sleep(1.5)
    print("\n[Launcher] Launching web browser dashboard...")
    webbrowser.open("http://127.0.0.1:8001")

def print_banner():
    """
    Prints a beautiful startup ASCII header for the Lite Edition.
    """
    banner = r"""
    ===============================================================
       _   _      ____  ____        _ _                 
      | \ | | ___| __ )|  _ \  __ _(_)_ __  ___         
      |  \| |/ _ \  _ \| |_) |/ _` | | '_ \/ __|        
      | |\  | (_) | |_) |  _ <| (_| | | | | \__ \        
      |_| \_|\___/|____/|_| \_\\__,_|_|_| |_|___/        
                     NOBRAINS INTERPRETER
                 LITE KEY-FREE DUBBER SYSTEM
    ===============================================================
    * 100% Free & Unlimited Translation Pipeline Active.
    * No Cloud AI keys required, Zero risk of key exposure.
    * Live streaming microphone pipeline configured.
    * Responsive dynamic VAD active (Cut in 0.5s!).
    ===============================================================
    """
    print(banner)

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, current_dir)
    
    print_banner()
    
    # Run browser launch on a separate thread
    threading.Thread(target=open_browser, daemon=True).start()
    
    print("[Launcher] Starting FastAPI server on http://127.0.0.1:8001 ...")
    uvicorn.run("app.backend:app", host="127.0.0.1", port=8001, reload=False)
