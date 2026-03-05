"""
dictionary_loader.py – Loads the offline word dictionary and Hindi meanings.
"""
import json
import os


class DictionaryLoader:
    def __init__(self):
        base = os.path.dirname(os.path.abspath(__file__))
        dict_path = os.path.join(base, "data", "offline_dictionary.txt")
        hindi_path = os.path.join(base, "data", "hindi_meaning.json")

        self.words: set[str] = set()
        if os.path.exists(dict_path):
            with open(dict_path, "r", encoding="utf-8") as f:
                for line in f:
                    w = line.strip().lower()
                    if w and w.isalpha():
                        self.words.add(w)
        else:
            print(f"[WARNING] Dictionary file not found: {dict_path}")

        self.hindi: dict[str, str] = {}
        if os.path.exists(hindi_path):
            with open(hindi_path, "r", encoding="utf-8") as f:
                self.hindi = json.load(f)
        else:
            print(f"[WARNING] Hindi meanings file not found: {hindi_path}")

    def is_valid_word(self, word: str) -> bool:
        return word.lower() in self.words

    def get_hindi(self, word: str) -> str:
        return self.hindi.get(word.lower(), "")

    def __len__(self):
        return len(self.words)
