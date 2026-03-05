"""
save_system.py – Manages persistent game progress via a JSON file.
"""
import json
import os

SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save_data.json")

DEFAULT_SAVE = {
    "current_level": 1,
    "unlocked_level": 1,
    "completed_levels": [],
    "score": 0,
    "high_score": 0,
    "coins": 50,
    "level_progress": {},
}


class SaveSystem:
    def load(self) -> dict:
        if os.path.exists(SAVE_FILE):
            try:
                with open(SAVE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Fill in any missing keys with defaults
                for key, val in DEFAULT_SAVE.items():
                    if key not in data:
                        data[key] = val
                return data
            except (json.JSONDecodeError, IOError):
                pass
        return DEFAULT_SAVE.copy()

    def save(self, data: dict) -> None:
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"[ERROR] Could not save game: {e}")

    def reset(self) -> dict:
        data = DEFAULT_SAVE.copy()
        self.save(data)
        return data
