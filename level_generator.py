"""
level_generator.py – Generates letter sets and valid word lists for each level.
Uses permutations of chosen letters vs the offline dictionary.
"""
from __future__ import annotations
import random
from itertools import permutations
from typing import List, Tuple

from dictionary_loader import DictionaryLoader


class LevelGenerator:
    MIN_PUZZLE_WORDS = 2
    MAX_PUZZLE_WORDS = 6  # words placed in the crossword
    MIN_WORD_LEN = 3       # shortest word allowed in puzzle/extra

    # Curated letter sets known to produce many words – used as fallback
    FALLBACK_SETS = {
        4: ["STAR", "CARE", "RATE", "LATE", "LANE", "SALE", "TALE", "BARE", "RACE"],
        5: ["SCART", "LEAST", "STARE", "CRANE", "TARES", "STONE", "SNORE", "RAISE"],
        6: ["TRACES", "STONER", "MASTER", "PLANTS", "GLARES", "STRAIN", "CASTLE"],
        7: ["STRANGE", "MONSTER", "LANTERN", "PATTERN", "ATHERS", "DANGERS"],
    }

    def __init__(self, dictionary_loader: DictionaryLoader):
        self.dl = dictionary_loader
        self._by_len: dict[int, List[str]] = {}
        for word in self.dl.words:
            n = len(word)
            self._by_len.setdefault(n, []).append(word)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_letter_count(self, level: int) -> int:
        if level <= 5:
            return 4
        elif level <= 10:
            return 5
        elif level <= 20:
            return 6
        else:
            return 7

    def generate(self, level: int) -> dict:
        """Return dict with keys: letters, puzzle_words, extra_words, level."""
        letter_count = self.get_letter_count(level)

        # Try random seeds up to 40 times
        for attempt in range(40):
            letters, puzzle_words, extra_words = self._try_seed(letter_count)
            if len(puzzle_words) >= self.MIN_PUZZLE_WORDS:
                return {
                    "letters": letters,
                    "puzzle_words": puzzle_words,
                    "extra_words": extra_words,
                    "level": level,
                }

        # Fallback to curated sets
        return self._fallback(letter_count, level)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _try_seed(self, letter_count: int) -> Tuple[List[str], List[str], List[str]]:
        words_of_len = self._by_len.get(letter_count, [])
        if not words_of_len:
            return [], [], []

        seed_word = random.choice(words_of_len)
        letters = list(seed_word.upper())

        all_valid = self._find_all_valid(letters)
        return self._split(letters, all_valid)

    def _fallback(self, letter_count: int, level: int) -> dict:
        options = self.FALLBACK_SETS.get(letter_count, self.FALLBACK_SETS[4])
        seed = random.choice(options)
        letters = list(seed.upper())
        all_valid = self._find_all_valid(letters)
        puzzle_words, extra_words = self._split(letters, all_valid)[1:]
        return {
            "letters": letters,
            "puzzle_words": puzzle_words if puzzle_words else [seed.lower()],
            "extra_words": extra_words,
            "level": level,
        }

    def _find_all_valid(self, letters: List[str]) -> List[str]:
        """Generate all valid words from the given letters via permutations."""
        found: set[str] = set()
        lower_letters = [l.lower() for l in letters]
        n = len(lower_letters)

        for length in range(self.MIN_WORD_LEN, n + 1):
            for perm in set(permutations(lower_letters, length)):
                word = "".join(perm)
                if self.dl.is_valid_word(word):
                    found.add(word)

        return list(found)

    def _split(
        self, letters: List[str], all_valid: List[str]
    ) -> Tuple[List[str], List[str], List[str]]:
        # Sort by length descending, then alphabetically for stability
        sorted_words = sorted(all_valid, key=lambda w: (-len(w), w))

        # Puzzle words: longest ones (prefer length >= 3) up to MAX_PUZZLE_WORDS
        puzzle = []
        extra = []
        for w in sorted_words:
            if len(w) >= self.MIN_WORD_LEN and len(puzzle) < self.MAX_PUZZLE_WORDS:
                puzzle.append(w)
            else:
                extra.append(w)

        return letters, puzzle, extra
