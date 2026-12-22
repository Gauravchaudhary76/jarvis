# In Backened/SpeechToText.py

import whisper
import pyaudio
import wave
import threading
import mtranslate as mt
from dotenv import dotenv_values
import os
import time
import audioop

# Optional imports (we'll fallback gracefully if they're missing)
try:
    import webrtcvad
except Exception:
    webrtcvad = None

try:
    import numpy as np
except Exception:
    np = None

try:
    import noisereduce as nr
except Exception:
    nr = None

# --- Configuration ---
env_vars = dotenv_values(".env")
# InputLanguage can be like 'en', 'en-IN', 'hi', etc. We'll normalize when calling Whisper.
InputLanguage = env_vars.get("InputLanguage", "en-IN")
# Make model configurable via .env (e.g. MODEL_SIZE=small.en or medium)
MODEL_SIZE = env_vars.get("MODEL_SIZE", "base.en")

# Audio settings
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
# Target sample rate for Whisper (Whisper models expect 16000 Hz audio in many setups)
RATE = 16000
TEMP_WAVE_FILE = os.path.join("Data", "temp_recording.wav")

class JarvisSpeechRecognition:
    def __init__(self):
        print("Initializing Whisper STT Engine...")
        # Load model (may download on first run)
        try:
            self.model = whisper.load_model(MODEL_SIZE)
        except Exception as e:
            print(f"Failed to load Whisper model '{MODEL_SIZE}': {e}")
            raise

        # PyAudio instance
        self.p = pyaudio.PyAudio()
        print(f"Whisper STT Engine (model: {MODEL_SIZE}) Ready.")

    def _record_audio(self):
        """Records audio from the microphone using VAD (if available) and saves a WAV file.

        Behavior:
        - Tries to use the input device's native sample rate and resamples to RATE (16kHz) for Whisper.
        - If webrtcvad is installed, recording will start when speech is detected and stop after a short silence.
        - Falls back to a fixed 5-second recording if VAD is not available.
        """

        # Discover default device sample rate where possible
        try:
            dev_info = self.p.get_default_input_device_info()
            device_rate = int(dev_info.get('defaultSampleRate', RATE))
            print(f"Using input device: {dev_info.get('name')} (rate={device_rate})")
        except Exception:
            device_rate = RATE

        # Choose frame size for VAD: webrtcvad accepts 10/20/30 ms frames
        frame_ms = 30
        frame_len = int(device_rate * frame_ms / 1000)

        stream = self.p.open(format=FORMAT,
                             channels=1,
                             rate=device_rate,
                             input=True,
                             frames_per_buffer=frame_len)

        print("Listening... Speak now!")
        frames = []

        use_vad = False
        vad = None
        if webrtcvad is not None:
            try:
                vad = webrtcvad.Vad(2)  # 0-3 aggressive
                use_vad = True
            except Exception:
                use_vad = False

        started = False
        silence_ms = 700
        max_silence_chunks = int(silence_ms / frame_ms)
        silent_chunks = 0
        max_duration = 15  # absolute max seconds
        start_time = time.time()

        try:
            while True:
                data = stream.read(frame_len, exception_on_overflow=False)
                frames.append(data)

                if use_vad:
                    try:
                        is_speech = vad.is_speech(data, device_rate)
                    except Exception:
                        is_speech = False

                    if is_speech:
                        started = True
                        silent_chunks = 0
                    elif started:
                        silent_chunks += 1

                    if started and silent_chunks > max_silence_chunks:
                        # end of utterance
                        break
                else:
                    # fallback: record fixed interval (5s)
                    if time.time() - start_time > 5:
                        break

                if time.time() - start_time > max_duration:
                    break

        except KeyboardInterrupt:
            print("Recording stopped by user.")
        finally:
            try:
                stream.stop_stream()
                stream.close()
            except Exception:
                pass

        # Join raw audio
        raw_audio = b''.join(frames)

        # Resample to target RATE if needed (use audioop.ratecv which is in stdlib)
        converted = raw_audio
        try:
            if device_rate != RATE:
                # width=2 bytes (paInt16), nchannels=1
                converted, _ = audioop.ratecv(raw_audio, 2, 1, device_rate, RATE, None)
        except Exception as e:
            print(f"Resampling failed, using original rate ({device_rate}): {e}")
            converted = raw_audio

        # Optional noise reduction if numpy + noisereduce are available
        final_bytes = converted
        if np is not None:
            try:
                audio_np = np.frombuffer(converted, dtype=np.int16).astype(np.float32) / 32768.0
                if nr is not None:
                    try:
                        audio_np = nr.reduce_noise(y=audio_np, sr=RATE)
                    except Exception:
                        pass
                # back to int16
                audio_np = (audio_np * 32767.0).clip(-32768, 32767).astype(np.int16)
                final_bytes = audio_np.tobytes()
            except Exception:
                final_bytes = converted

        # Save WAV file
        os.makedirs("Data", exist_ok=True)
        wf = wave.open(TEMP_WAVE_FILE, 'wb')
        wf.setnchannels(1)
        wf.setsampwidth(self.p.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(final_bytes)
        wf.close()

        return TEMP_WAVE_FILE

    def _transcribe_audio(self, audio_path):
        """Transcribes the given audio file using Whisper."""
        try:
            # Provide some transcription options for better accuracy
            lang_code = InputLanguage.split('-')[0] if InputLanguage else 'en'
            result = self.model.transcribe(audio_path, fp16=False, language=lang_code, task='transcribe', temperature=0.0)
            text = result.get("text", "").strip()
            print(f"Whisper recognized: {text}")
            return text
        except Exception as e:
            print(f"Error during transcription: {e}")
            return ""

    def query_modifier(self, query: str) -> str:
        """Modifies the query by adding proper punctuation."""
        if not query:
            return ""
        new_query = query.strip()
        # Whisper is good at punctuation, but we can still capitalize
        if new_query and not new_query.endswith(('.', '?', '!')):
            new_query += "."
        return new_query.capitalize()

    def universal_translate(self, text: str) -> str:
        """Translate text to English."""
        try:
            return mt.translate(text, "en", "auto").capitalize()
        except Exception as e:
            print(f"Translation error: {e}")
            return text

    def recognize(self):
        """Main execution method for a single recognition."""
        # Step 1: Record audio
        audio_file = self._record_audio()
        
        # Step 2: Transcribe the audio
        recognized_text = self._transcribe_audio(audio_file)
        
        if not recognized_text:
            return ""

        # Step 3: Translate if necessary and format
        if not InputLanguage.lower().startswith("en"):
            recognized_text = self.universal_translate(recognized_text)
            
        return self.query_modifier(recognized_text)

    def cleanup(self):
        """Clean up resources."""
        self.p.terminate()

# Standalone testing
if __name__ == "__main__":
    jarvis_stt = JarvisSpeechRecognition()
    try:
        while True:
            input("\nPress Enter to start recording for 5 seconds...")
            recognized_text = jarvis_stt.recognize()
            if recognized_text:
                print(f"--> FINAL COMMAND: {recognized_text}")
    except KeyboardInterrupt:
        print("\nStopping Jarvis...")
    finally:
        jarvis_stt.cleanup()