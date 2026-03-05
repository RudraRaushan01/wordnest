"""
crossword_builder.py – Places words in a crossword grid pattern.
Returns a list of WordPlacement objects and the 2-D character grid.
"""
from __future__ import annotations
import dataclasses
from typing import List, Optional


GRID_SIZE = 20  # internal grid dimensions


@dataclasses.dataclass
class WordPlacement:
    word: str
    row: int
    col: int
    horizontal: bool
    revealed: List[bool] = dataclasses.field(default_factory=list)

    def __post_init__(self):
        if not self.revealed:
            self.revealed = [False] * len(self.word)

    def cell_indices(self):
        """Return list of (row, col) for every letter in this word."""
        result = []
        for i in range(len(self.word)):
            if self.horizontal:
                result.append((self.row, self.col + i))
            else:
                result.append((self.row + i, self.col))
        return result

    def reveal_all(self):
        self.revealed = [True] * len(self.word)

    @property
    def is_complete(self) -> bool:
        return all(self.revealed)


class CrosswordBuilder:
    """Greedily intersects words to create a crossword layout."""

    def build(self, words: List[str]) -> tuple[List[WordPlacement], List[List[str]]]:
        grid: List[List[str]] = [[" "] * GRID_SIZE for _ in range(GRID_SIZE)]
        placements: List[WordPlacement] = []

        if not words:
            return placements, grid

        # Sort words longest-first so we anchor on the biggest word
        sorted_words = sorted(words, key=len, reverse=True)

        # Place the first word horizontally near the center
        first = sorted_words[0]
        start_row = GRID_SIZE // 2
        start_col = max(0, (GRID_SIZE - len(first)) // 2)
        p0 = WordPlacement(first, start_row, start_col, True)
        placements.append(p0)
        self._write(grid, p0)

        # Try to place remaining words
        for word in sorted_words[1:]:
            placement = self._find_best_placement(grid, placements, word)
            if placement:
                placements.append(placement)
                self._write(grid, placement)

        return placements, grid

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _write(self, grid, p: WordPlacement):
        for i, ch in enumerate(p.word):
            r, c = (p.row, p.col + i) if p.horizontal else (p.row + i, p.col)
            grid[r][c] = ch

    def _find_best_placement(
        self, grid, placements: List[WordPlacement], word: str
    ) -> Optional[WordPlacement]:
        """Try every (placed_word, letter_index, word_letter_index) combo."""
        for ep in placements:
            for i, ep_letter in enumerate(ep.word):
                for j, w_letter in enumerate(word):
                    if ep_letter.lower() != w_letter.lower():
                        continue
                    # New word perpendicular to ep
                    new_horiz = not ep.horizontal
                    if ep.horizontal:
                        # ep horizontal → new is vertical
                        new_row = ep.row - j
                        new_col = ep.col + i
                    else:
                        # ep vertical → new is horizontal
                        new_row = ep.row + i
                        new_col = ep.col - j

                    candidate = WordPlacement(word, new_row, new_col, new_horiz)
                    if self._can_place(grid, placements, candidate):
                        return candidate
        return None

    def _can_place(
        self, grid, placements: List[WordPlacement], p: WordPlacement
    ) -> bool:
        cells = p.cell_indices()
        # Bounds check
        for r, c in cells:
            if r < 0 or r >= GRID_SIZE or c < 0 or c >= GRID_SIZE:
                return False

        for idx, (r, c) in enumerate(cells):
            existing = grid[r][c]
            letter = p.word[idx]
            if existing != " " and existing.lower() != letter.lower():
                return False  # Letter conflict

        # Prevent parallel adjacency (words touching side-by-side)
        for r, c in cells:
            if p.horizontal:
                # Check cells directly above/below (not at shared intersections)
                for dr in (-1, 1):
                    nr = r + dr
                    if 0 <= nr < GRID_SIZE and grid[nr][c] != " ":
                        # Make sure that cell belongs to a crossing word
                        if not self._cell_belongs_to_intersection(
                            grid, placements, nr, c, False
                        ):
                            return False
            else:
                for dc in (-1, 1):
                    nc = c + dc
                    if 0 <= nc < GRID_SIZE and grid[r][nc] != " ":
                        if not self._cell_belongs_to_intersection(
                            grid, placements, r, nc, True
                        ):
                            return False

        # Check nothing immediately before word start or after word end
        if p.horizontal:
            before_c = p.col - 1
            after_c = p.col + len(p.word)
            if before_c >= 0 and grid[p.row][before_c] != " ":
                return False
            if after_c < GRID_SIZE and grid[p.row][after_c] != " ":
                return False
        else:
            before_r = p.row - 1
            after_r = p.row + len(p.word)
            if before_r >= 0 and grid[before_r][p.col] != " ":
                return False
            if after_r < GRID_SIZE and grid[after_r][p.col] != " ":
                return False

        return True

    def _cell_belongs_to_intersection(
        self, grid, placements, r, c, check_horizontal: bool
    ) -> bool:
        """Return True if the cell (r,c) is part of a word going in the given direction."""
        for ep in placements:
            if ep.horizontal == check_horizontal:
                for er, ec in ep.cell_indices():
                    if er == r and ec == c:
                        return True
        return False
