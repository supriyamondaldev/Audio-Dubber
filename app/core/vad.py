import io
import wave
import numpy as np

class AudioBufferProcessor:
    """
    Utility class to manage live microphone audio chunks, detect voice activity, 
    and segment audio by voice silence.
    """
    def __init__(self, threshold=0.01, silence_duration_sec=1.5, sample_rate=16000):
        self.threshold = threshold  # RMS threshold for voice detection
        self.silence_duration_sec = silence_duration_sec
        self.sample_rate = sample_rate
        
        self.audio_frames = []
        self.is_speaking = False
        self.silent_chunks_count = 0
        
        # Calculate how many silent chunks correspond to the silence duration
        # Assuming chunks are ~100ms each
        self.max_silent_chunks = int(silence_duration_sec / 0.1)

    def process_chunk(self, audio_data: bytes) -> bytes | None:
        """
        Processes a raw 16-bit PCM audio chunk.
        Returns a complete WAV byte segment if a sentence/phrase has just finished,
        otherwise returns None.
        """
        # Convert bytes to numpy float array to compute energy (RMS)
        audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
        if len(audio_np) == 0:
            return None
            
        rms = np.sqrt(np.mean(audio_np**2))
        
        if rms > self.threshold:
            # Voice detected
            if not self.is_speaking:
                self.is_speaking = True
                print("[VAD] Voice started...")
            self.audio_frames.append(audio_data)
            self.silent_chunks_count = 0
        else:
            # Silence detected
            if self.is_speaking:
                self.audio_frames.append(audio_data)
                self.silent_chunks_count += 1
                
                # Check if silence duration exceeded the threshold
                if self.silent_chunks_count >= self.max_silent_chunks:
                    print("[VAD] Speech ended. Packaging utterance.")
                    # Speech ended, compile the WAV file
                    wav_data = self._compile_wav(self.audio_frames)
                    
                    # Reset state
                    self.audio_frames = []
                    self.is_speaking = False
                    self.silent_chunks_count = 0
                    
                    return wav_data
            else:
                # Keep a small buffer of pre-speech audio for better onset capture
                self.audio_frames.append(audio_data)
                if len(self.audio_frames) > 5:  # Keep last 500ms
                    self.audio_frames.pop(0)
                    
        return None

    def _compile_wav(self, frames: list[bytes]) -> bytes:
        """
        Compiles a list of raw PCM bytes into a standard WAV file.
        """
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 16-bit PCM
            wf.setframerate(self.sample_rate)
            wf.writeframes(b"".join(frames))
        return wav_buffer.getvalue()
