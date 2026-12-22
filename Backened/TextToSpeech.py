# In Backened/TextToSpeech.py

import os
import pygame
import random
import asyncio 
import edge_tts
import io # Import the io library
from dotenv import dotenv_values

env_vars = dotenv_values(".env")
AssistantVoice = env_vars.get("AssistantVoice")

async def _text_to_audio_bytes(text: str) -> bytes:
    """
    Converts text to audio bytes in memory without saving to a file.
    """
    communicate = edge_tts.Communicate(text, voice=AssistantVoice, pitch='+5Hz', rate='+13%')
    
    # Use a BytesIO object to hold the audio data in memory
    audio_stream = io.BytesIO()
    
    # Stream the audio into the BytesIO object
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_stream.write(chunk["data"])
    
    # Move the stream's position to the beginning
    audio_stream.seek(0)
    return audio_stream.read()

def _play_audio_from_bytes(audio_bytes: bytes, func=lambda r=None: True):
    """
    Plays audio directly from a byte stream using pygame.mixer.Sound.
    """
    try:
        pygame.mixer.init()
        
        # Create a file-like object from the bytes
        audio_file = io.BytesIO(audio_bytes)
        
        # Use pygame.mixer.Sound for in-memory audio, it's generally faster for this use case
        sound = pygame.mixer.Sound(file=audio_file)
        sound.play()
        
        # Wait for the sound to finish playing
        while pygame.mixer.get_busy():
            if not func():
                break
            pygame.time.Clock().tick(10)
        return True
    except Exception as e:
        print(f"Error in TTS playback: {e}")
        return False
    finally:
        try:
            # No need to stop music, as we are using Sound which plays once
            pygame.mixer.quit()
        except Exception:
            pass

def TextToSpeech(Text, func=lambda r=None: True):
    """This function converts text to speech and plays it from memory."""
    Data = str(Text).split(".")
    responses = [
        "The rest of the result has been printed to the chat screen, kindly check it out sir.",
        "The rest of the text is now on the chat screen, sir, please check it.",
        "You can see the rest of the text on the chat screen, sir.",
    ]
    final_text = Text
    if len(Data) > 4 and len(Text) >= 250:
        final_text = " ".join(Text.split(".")[0:2]) + ". " + random.choice(responses)
    
    # Main change here: Generate bytes and play from bytes
    audio_bytes = asyncio.run(_text_to_audio_bytes(final_text))
    _play_audio_from_bytes(audio_bytes, func)


if __name__ == "__main__":
    while True:
        TextToSpeech(input("Enter text to convert to speech: "))