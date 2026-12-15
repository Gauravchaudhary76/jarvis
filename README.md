# Jarvis Desktop AI Assistant

A Python desktop voice & chat assistant with a PyQt5 graphical interface, multi-intent routing, real-time web search, desktop app automation, reminders, text-to-speech, and image generation.

## Features

- **Intent Routing (`Backened/Model.py`):** Uses Cohere to classify user queries across general chat, real-time search, desktop automation (`open`, `close`, `play`, `system`, `content`, `google search`, `youtube search`), reminders, and image generation.
- **Conversational Chat & Live Search (`Backened/Chatbot.py`, `Backened/RealtimeSearchEngine.py`):** Uses Groq LLM completions and Google search context with persistent JSON chat history (`Data/ChatLog.json`).
- **Voice Input & Output (`Backened/SpeechToText.py`, `Backened/TextToSpeech.py`):** Browser-backed speech recognition (`Data/Voice.html` + Selenium) with translation support and `edge-tts` + `pygame` audio playback.
- **Desktop Automation & Reminders (`Backened/Automation.py`, `Backened/ReminderSystem.py`):** Opens/closes Windows applications (`AppOpener`), plays YouTube/web content, controls system actions, and monitors scheduled reminders.
- **Image Generation (`Backened/ImageGeneration.py`):** Generates images via Hugging Face Stable Diffusion XL (`stabilityai/stable-diffusion-xl-base-1.0`).
- **Desktop GUI (`Frontend/GUI.py`):** PyQt5 desktop interface for microphone toggling and live conversation display.

## Project Structure

```text
jarvis/
├── Main.py                     # Application entry point & execution loop
├── Backened/
│   ├── Automation.py           # App/system/web automation
│   ├── Chatbot.py              # Groq general chatbot
│   ├── ImageGeneration.py      # Hugging Face SDXL generator
│   ├── Model.py                # Cohere intent router (FirstLayerDMW)
│   ├── RealtimeSearchEngine.py # Web search + Groq synthesis
│   ├── ReminderSystem.py       # Background reminder monitor
│   ├── SpeechToText.py         # Selenium + Web Speech API recognizer
│   └── TextToSpeech.py         # edge-tts + pygame speech output
├── Frontend/
│   └── GUI.py                  # PyQt5 graphical user interface
├── Data/
│   └── Voice.html              # Web Speech API page for STT
├── .env.example                # Required environment variables template
└── requirements.txt            # Python dependencies
```

## Setup & Usage

1. **Clone and create a virtual environment:**
   ```bash
   git clone https://github.com/Gauravchaudhary76/jarvis.git
   cd jarvis
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your API keys (`GroqAPIKey`, `CohereAPIKey`, `HUGGINGFACE_API_KEY`) and assistant settings.

4. **Run the assistant:**
   ```bash
   python Main.py
   ```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
