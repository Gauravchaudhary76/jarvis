import json
import datetime
import os
import time
import threading
from typing import List, Dict, Any, Optional
import re

# Constants
REMINDERS_FILE = os.path.join("Data", "reminders.json")
NOTIFICATION_INTERVAL_SECONDS = 5 # How often to check for due reminders

class Reminder:
    def __init__(self, message: str, timestamp: datetime.datetime, original_query: str):
        self.message = message
        self.timestamp = timestamp
        self.original_query = original_query # Store original query for context or debugging
        self.id = self._generate_id()

    def _generate_id(self) -> str:
        # Simple ID generation, could be more robust
        return str(int(self.timestamp.timestamp() * 1000)) # Milliseconds since epoch

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(), # Store as ISO string
            "original_query": self.original_query
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]):
        return cls(
            message=data["message"],
            timestamp=datetime.datetime.fromisoformat(data["timestamp"]),
            original_query=data["original_query"]
        )

# Global list of reminders
_reminders: List[Reminder] = []
_reminder_monitor_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()

def _load_reminders():
    global _reminders
    if not os.path.exists(REMINDERS_FILE):
        _reminders = []
        return

    try:
        with open(REMINDERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            _reminders = [Reminder.from_dict(d) for d in data]
    except (json.JSONDecodeError, FileNotFoundError) as e:
        print(f"[ERROR] Could not load reminders from {REMINDERS_FILE}: {e}")
        _reminders = []

def _save_reminders():
    os.makedirs(os.path.dirname(REMINDERS_FILE), exist_ok=True)
    try:
        with open(REMINDERS_FILE, "w", encoding="utf-8") as f:
            json.dump([r.to_dict() for r in _reminders], f, indent=4)
    except Exception as e:
        print(f"[ERROR] Could not save reminders to {REMINDERS_FILE}: {e}")

def _parse_datetime_from_query(query_parts: List[str]) -> Optional[datetime.datetime]:
    """
    Parses a date and time from the query parts using a basic heuristic.
    This is a simplification; a robust solution would use a library like 'dateutil.parser' or 'parsedatetime'.
    """
    now = datetime.datetime.now()
    dt_str = " ".join(query_parts) # Reconstruct string for parsing

    # Basic handling for 'today'
    if "today" in dt_str.lower():
        dt_str = dt_str.lower().replace("today", "").strip()
        day = now.day
        month = now.month
        year = now.year
    else:
        day = None
        month = None
        year = None

    parsed_time = None
    # Look for common time formats like '5 PM', '5:00 PM', '17:00'
    time_match = None
    # Regex to find common time formats
    # Examples: "5 PM", "5pm", "5:00 PM", "5:00pm", "17:00", "in 30 minutes"
    time_patterns = [
        r"(\d{1,2}(?::\d{2})?)\s*(?:am|pm)?", # e.g., "5 pm", "5:00", "17:00"
        r"in\s+(\d+)\s+(minute|hour)s?", # e.g., "in 30 minutes"
    ]

    for pattern in time_patterns:
        match = re.search(pattern, dt_str, re.IGNORECASE)
        if match:
            time_match = match
            break

    if time_match:
        if "in" in time_match.group(0).lower(): # "in X minutes/hours"
            value = int(time_match.group(1))
            unit = time_match.group(2).lower()
            if "minute" in unit:
                parsed_time = now + datetime.timedelta(minutes=value)
            elif "hour" in unit:
                parsed_time = now + datetime.timedelta(hours=value)
            dt_str = dt_str.replace(time_match.group(0), "").strip() # Remove "in X minutes" from string
        else:
            time_str = time_match.group(1)
            am_pm = ""
            if len(time_match.groups()) > 1 and time_match.group(2):
                am_pm = time_match.group(2).lower() # Capture "am" or "pm"

            try:
                # Try parsing with AM/PM
                if am_pm:
                    time_obj = datetime.datetime.strptime(f"{time_str} {am_pm}", "%I:%M %p").time()
                else:
                    # Try parsing 24-hour first, then 12-hour without AM/PM
                    try:
                        time_obj = datetime.datetime.strptime(time_str, "%H:%M").time()
                    except ValueError:
                        time_obj = datetime.datetime.strptime(time_str, "%I:%M").time() # For 5:00
            except ValueError:
                try: # Try just hour (e.g., 5pm)
                    if am_pm:
                        time_obj = datetime.datetime.strptime(f"{time_str.split(':')[0]} {am_pm}", "%I %p").time()
                    else:
                        time_obj = datetime.datetime.strptime(time_str.split(':')[0], "%H").time()
                except ValueError:
                    time_obj = None

            if time_obj:
                parsed_time = now.replace(hour=time_obj.hour, minute=time_obj.minute, second=0, microsecond=0)
                # If the parsed time is in the past, assume it's for tomorrow
                if parsed_time <= now:
                    parsed_time += datetime.timedelta(days=1)
                dt_str = dt_str.replace(time_match.group(0), "").strip() # Remove time from string


    # This part is highly simplified. A real system would use a robust NLP date/time parser.
    # For now, we'll try to guess if only time was given for today/tomorrow.
    if parsed_time:
        if day and month and year:
            return parsed_time.replace(day=day, month=month, year=year)
        else: # If no specific date was mentioned, assume today or tomorrow
            return parsed_time
    else:
        # Fallback if no specific time or date was easily parsed, assume now + 1 hour as a basic reminder
        return now + datetime.timedelta(hours=1)


def add_reminder(full_query: str) -> str:
    """Adds a new reminder."""
    # The DMW should ideally give us a structured output like 'reminder <time> <message>'
    # We expect 'full_query' to start with 'reminder '.
    query_content = full_query.replace("reminder", "").strip()
    parts = query_content.split()

    if not parts:
        return "I need a time and a message for the reminder."

    # Attempt to parse datetime (this is the most complex part)
    # For simplicity here, we'll assume the DMW extracts time/date first, then message.
    # e.g., "today 5:00 PM call mom" -> ["today", "5:00", "PM", "call", "mom"]
    # We need a more robust parser. For now, let's make a naive one.

    # Find the natural split between datetime and message
    # This is a heuristic and will need improvement.
    dt_end_index = -1
    for i, part in enumerate(parts):
        if i > 0 and (part.lower() == "to" or part.lower() == "for" or len(part) > 5): # heuristic for start of message
            dt_end_index = i
            break
    if dt_end_index == -1: # If no clear split, assume first 3 words are date/time
        dt_end_index = min(len(parts), 3)

    datetime_str_parts = parts[:dt_end_index]
    message_parts = parts[dt_end_index:]

    if not datetime_str_parts:
        return "I couldn't find a time for your reminder."
    if not message_parts:
        return "I couldn't find a message for your reminder."


    parsed_timestamp = _parse_datetime_from_query(datetime_str_parts)
    message = " ".join(message_parts).strip()

    if not parsed_timestamp:
        return f"I couldn't understand the time for your reminder: '{' '.join(datetime_str_parts)}'. Please try again."

    new_reminder = Reminder(message, parsed_timestamp, full_query)
    _reminders.append(new_reminder)
    _save_reminders()
    print(f"[INFO] Reminder set for {parsed_timestamp.strftime('%Y-%m-%d %H:%M:%S')}: {message}")
    return f"Reminder set for {parsed_timestamp.strftime('%I:%M %p on %A, %B %d')}: {message}."

def get_upcoming_reminders() -> str:
    """Returns a formatted string of upcoming reminders."""
    _load_reminders() # Ensure latest state
    now = datetime.datetime.now()
    upcoming = [r for r in _reminders if r.timestamp > now]
    upcoming.sort(key=lambda r: r.timestamp)

    if not upcoming:
        return "You have no upcoming reminders."

    response = "Your upcoming reminders:\n"
    for r in upcoming:
        response += f"- {r.message} at {r.timestamp.strftime('%I:%M %p on %A, %B %d')}\n"
    return response

# --- Reminder Monitoring Thread ---
_tts_func = None # Placeholder for the TextToSpeech function

def _reminder_monitor():
    while not _stop_event.is_set():
        _load_reminders() # Reload reminders to catch external changes/new ones
        now = datetime.datetime.now()
        due_reminders = []
        reminders_to_keep = []

        for r in _reminders:
            if r.timestamp <= now:
                due_reminders.append(r)
            else:
                reminders_to_keep.append(r)

        for r in due_reminders:
            print(f"[REMINDER DUE] {r.message} at {r.timestamp}")
            if _tts_func:
                _tts_func(f"Here's a reminder: {r.message}")
            # Optionally, trigger a GUI notification as well.
            # This would require a mechanism to pass data back to the GUI thread.

        if due_reminders:
            _reminders[:] = reminders_to_keep # Update global list, keeping references
            _save_reminders() # Save the updated list (without due reminders)

        _stop_event.wait(NOTIFICATION_INTERVAL_SECONDS) # Wait or stop

def start_reminder_monitor(tts_function):
    """Starts the background thread to monitor for due reminders."""
    global _reminder_monitor_thread, _tts_func
    if _reminder_monitor_thread is None or not _reminder_monitor_thread.is_alive():
        _tts_func = tts_function
        _stop_event.clear()
        _reminder_monitor_thread = threading.Thread(target=_reminder_monitor, daemon=True)
        _reminder_monitor_thread.start()
        print("[INFO] Reminder monitor started.")

def stop_reminder_monitor():
    """Stops the background thread."""
    if _reminder_monitor_thread and _reminder_monitor_thread.is_alive():
        _stop_event.set()
        _reminder_monitor_thread.join()
        print("[INFO] Reminder monitor stopped.")

# Load reminders on module import
_load_reminders()


if __name__ == "__main__":
    # Simple test setup for ReminderSystem
    print("Reminder System Test:")

    # Create Data directory for testing
    os.makedirs("Data", exist_ok=True)

    # Mock TTS function for testing
    def mock_tts(text):
        print(f"[Mock TTS] {text}")

    start_reminder_monitor(mock_tts)

    print("\nAdding reminders...")
    add_reminder("reminder in 10 seconds test reminder in 10 sec")
    add_reminder("reminder today 17:30 call a friend") # Adjust time for your test
    add_reminder("reminder 2025-01-01 09:00 New Year's Day meeting")
    print(get_upcoming_reminders())

    print("\nWaiting for 15 seconds to check for due reminders...")
    time.sleep(15)

    print("\nAfter check:")
    print(get_upcoming_reminders())

    stop_reminder_monitor()
    print("Test finished.")