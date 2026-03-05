"""
main.py – WordNest: Crossword-style word puzzle game.
Run:  python main.py
Requires: pip install pygame
"""
from __future__ import annotations
import sys
import math
import time
import random
import pygame

from dictionary_loader import DictionaryLoader
from level_generator import LevelGenerator
from crossword_builder import CrosswordBuilder, WordPlacement
from save_system import SaveSystem
from levels import LEVELS
from ui import (
    draw_gradient_bg, draw_rounded_rect, draw_text,
    draw_hud, draw_current_word,
    Button, LetterWheel, CrosswordDisplay, ExtraWordPanel, HintPopup,
    LevelButton,
    COL_WHITE, COL_GOLD, COL_GOLD2, COL_ACCENT, COL_ACCENT2,
    COL_DARK, COL_CELL_FOUND,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SW, SH = 900, 700
FPS = 60
HINT_COST = 15   # coins per hint

# Layout zones
HUD_H      = 58
GRID_RECT  = pygame.Rect(10,  HUD_H + 8,  510, 390)
PANEL_RECT = pygame.Rect(528, HUD_H + 8,  360, 440)
WORD_RECT  = pygame.Rect(150, HUD_H + 408, 600, 42)
WHEEL_CX, WHEEL_CY = 310, SH - 110
WHEEL_R    = 95
BTN_Y      = SH - 58


# ---------------------------------------------------------------------------
# Score helpers
# ---------------------------------------------------------------------------
def calc_score(word: str) -> int:
    base = len(word) * 10
    bonus = max(0, (len(word) - 3)) * 5
    return base + bonus


# ---------------------------------------------------------------------------
# Main Game Class
# ---------------------------------------------------------------------------
class WordNestGame:
    # ---- states ----
    STATE_START_MENU    = "START_MENU"
    STATE_LEVEL_SELECT  = "LEVEL_SELECT"
    STATE_PLAYING       = "PLAYING"
    STATE_WIN           = "LEVEL_COMPLETE"
    STATE_LOADING       = "LOADING"

    def __init__(self):
        pygame.init()
        pygame.font.init()

        self.screen = pygame.display.set_mode((SW, SH))
        pygame.display.set_caption("WordNest – Word Puzzle")
        self.clock = pygame.time.Clock()

        # Fonts
        self.f_title  = pygame.font.SysFont("Segoe UI", 48, bold=True)
        self.f_large  = pygame.font.SysFont("Segoe UI", 26, bold=True)
        self.f_med    = pygame.font.SysFont("Segoe UI", 20, bold=True)
        self.f_small  = pygame.font.SysFont("Segoe UI", 16)
        self.f_wheel  = pygame.font.SysFont("Segoe UI", 22, bold=True)
        self.f_cell   = pygame.font.SysFont("Segoe UI", 18, bold=True)

        # Core systems
        self.dl  = DictionaryLoader()
        self.lg  = LevelGenerator(self.dl)
        self.cb  = CrosswordBuilder()
        self.ss  = SaveSystem()
        self.save = self.ss.load()

        # UI state
        self.state = self.STATE_START_MENU
        self._flash_word = False
        self._flash_timer = 0.0
        self._msg: tuple[str, float, tuple] | None = None
        self._stars: list[dict] = []
        self._level_data: dict | None = None
        self._placements: list[WordPlacement] = []
        self._puzzle_set: set[str] = set()
        self._found_puzzle: set[str] = set()
        self._extra_set: set[str] = set()
        self._found_extra: list[str] = []

        # Components
        self.wheel: LetterWheel | None = None
        self.grid_disp: CrosswordDisplay | None = None
        self.extra_panel: ExtraWordPanel | None = None
        self.hint_popup: HintPopup | None = None
        
        self.level_buttons = []
        self.level_scroll_y = 0
        self.max_scroll_y = 0

        # Buttons
        self._init_buttons()

        # Background stars
        self._bg_stars = [
            {"x": random.randint(0, SW),
             "y": random.randint(0, SH),
             "r": random.uniform(0.5, 2.5),
             "speed": random.uniform(0.2, 0.8),
             "alpha": random.randint(60, 180)}
            for _ in range(80)
        ]

    def _init_buttons(self):
        bw, bh = 110, 38
        self.btn_submit  = Button((660, BTN_Y, bw, bh), "ENTER",  self.f_med, icon="✔")
        self.btn_clear   = Button((10,  BTN_Y, bw, bh), "CLEAR",  self.f_med, icon="✖",
                                   color=(120, 40, 40), hover_color=(180, 60, 60))
        self.btn_shuffle = Button((130, BTN_Y, bw, bh), "SHUFFLE", self.f_med, icon="⟳",
                                   color=(50, 90, 160), hover_color=(80, 130, 220))
        self.btn_hint    = Button((780, BTN_Y, bw, bh), f"HINT(-{HINT_COST})", self.f_small,
                                   icon="💡", color=(160, 100, 10), hover_color=(220, 150, 20))
        
        # Start Menu Buttons
        self.btn_play_now = Button((SW//2 - 100, 350, 200, 60), "PLAY NOW", self.f_large, icon="▶")
        self.btn_quit     = Button((SW//2 - 100, 430, 200, 60), "QUIT", self.f_large, icon="✖",
                                    color=(120, 40, 40), hover_color=(180, 60, 60))
        
        # Level Select Buttons
        self.btn_back_to_menu = Button((20, 20, 120, 40), "BACK", self.f_med, icon="⬅")
        
        # Puzzle Screen Back Button
        self.btn_back_to_levels = Button((10, HUD_H // 2 - 19, 40, 38), "", self.f_med, icon="⬅")

        # Win Screen Buttons
        self.btn_next_lvl = Button((SW//2 - 100, 450, 200, 60), "NEXT LEVEL", self.f_large, icon="▶")
        self.btn_win_back = Button((SW//2 - 100, 530, 200, 60), "LEVEL SELECT", self.f_large, icon="⬅")

    def _init_level_select(self):
        self.level_buttons = []
        self.level_scroll_y = 0
        cols = 4
        bw, bh = 80, 80
        gap = 25
        start_x = (SW - (cols * bw + (cols-1) * gap)) // 2
        start_y = 150
        
        unlocked = self.save.get("unlocked_level", 1)
        completed = self.save.get("completed_levels", [])
        
        total_levels = len(LEVELS)
        for i in range(total_levels):
            lvl_num = i + 1
            r = i // cols
            c = i % cols
            rect = (start_x + c * (bw + gap), start_y + r * (bh + gap), bw, bh)
            is_unlocked = lvl_num <= unlocked
            is_completed = lvl_num in completed
            self.level_buttons.append(LevelButton(rect, lvl_num, self.f_large, is_unlocked, is_completed))
            
        total_rows = math.ceil(total_levels / cols)
        # Calculate how far we can scroll
        content_end_y = start_y + total_rows * (bh + gap) + 50
        self.max_scroll_y = max(0, content_end_y - SH)

    def _start_level(self, level: int):
        self.state = self.STATE_LOADING
        self.save["current_level"] = level
        self.ss.save(self.save)

        if level not in LEVELS:
            # Revert to level 1 for now if out of bounds
            level = 1
            self.save["current_level"] = 1

        level_data = LEVELS[level]
        letters = level_data["letters"]
        puzzle_words = level_data["words"]
        
        # We still use level generator for extra words but with fixed base
        # Or we can just keep it simple with what's in levels.py
        extra_words = [] # For now, no extra words unless defined
        
        self._puzzle_set   = set(w.lower() for w in puzzle_words)
        self._extra_set    = set()
        self._found_puzzle = set()
        self._found_extra  = []

        # Build crossword
        self._placements, raw_grid = self.cb.build(puzzle_words)
        
        # IMPORTANT: Puzzle set must match the words actually placed in the crossword
        self._puzzle_set = set(p.word.lower() for p in self._placements)

        # UI components
        self.wheel = LetterWheel(letters, (WHEEL_CX, WHEEL_CY), WHEEL_R, self.f_wheel)
        self.grid_disp = CrosswordDisplay(GRID_RECT, self._placements, self.f_cell, self.f_cell)
        self.extra_panel = ExtraWordPanel(PANEL_RECT, self.f_small)
        self.hint_popup = HintPopup(self.f_large, self.f_med)

        self._msg = None
        self._flash_word = False
        self._stars = []

        # Restore Progress
        self._restore_progress(level)

        self.state = self.STATE_PLAYING

    def _restore_progress(self, level: int):
        """Load and apply saved progress for the given level."""
        progress_key = str(level)
        all_progress = self.save.get("level_progress", {})
        if progress_key not in all_progress:
            return

        lvl_data = all_progress[progress_key]
        
        # Restore found words
        self._found_puzzle = set(lvl_data.get("found_puzzle", []))
        self._found_extra = lvl_data.get("found_extra", [])

        # Restore grid reveal states
        saved_reveals = lvl_data.get("reveals", {}) # word: [bool, bool, ...]
        for p in self._placements:
            if p.word in saved_reveals:
                p.revealed = list(saved_reveals[p.word])
                # If word was fully revealed, ensure it's in found set (just in case)
                if p.is_complete:
                    self._found_puzzle.add(p.word.lower())

        # Update extra panel if needed
        if self.extra_panel:
            for w in self._found_extra:
                if w.upper() not in [word.upper() for word in self.extra_panel.words]:
                    self.extra_panel.add_word(w)

    def _save_current_progress(self):
        """Sync current level state into self.save and persist to disk."""
        level = self.save.get("current_level", 1)
        progress_key = str(level)
        
        if "level_progress" not in self.save:
            self.save["level_progress"] = {}
            
        reveals = {p.word: list(p.revealed) for p in self._placements}
        
        self.save["level_progress"][progress_key] = {
            "found_puzzle": list(self._found_puzzle),
            "found_extra": list(self._found_extra),
            "reveals": reveals
        }
        self.ss.save(self.save)

    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    self._quit()
                self._handle_event(event)

            self._update(dt)
            self._draw()
            pygame.display.flip()

    def _handle_event(self, event):
        if self.state == self.STATE_START_MENU:
            if self.btn_play_now.handle_event(event):
                self._init_level_select()
                self.state = self.STATE_LEVEL_SELECT
            if self.btn_quit.handle_event(event):
                self._quit()

        elif self.state == self.STATE_LEVEL_SELECT:
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 4: # Scroll Up
                    self.level_scroll_y = max(0, self.level_scroll_y - 60)
                elif event.button == 5: # Scroll Down
                    self.level_scroll_y = min(self.max_scroll_y, self.level_scroll_y + 60)

            if self.btn_back_to_menu.handle_event(event):
                self.state = self.STATE_START_MENU
            
            # Offset event pos for scrollable buttons
            if hasattr(event, "pos"):
                ox, oy = event.pos
                event.pos = (ox, oy + self.level_scroll_y)
                for btn in self.level_buttons:
                    if btn.handle_event(event):
                        self._start_level(btn.level_num)
                        event.pos = (ox, oy) # restore
                        return
                event.pos = (ox, oy) # restore

        elif self.state == self.STATE_PLAYING:
            if self.btn_back_to_levels.handle_event(event):
                self._init_level_select()
                self.state = self.STATE_LEVEL_SELECT

            if self.btn_submit.handle_event(event):
                self._submit_word()
            if self.btn_clear.handle_event(event):
                if self.wheel: self.wheel.clear()
            if self.btn_shuffle.handle_event(event):
                if self.wheel: self.wheel.shuffle()
            if self.btn_hint.handle_event(event):
                self._use_hint()

            if self.wheel and self.wheel.handle_event(event):
                pass

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self._submit_word()
                elif event.key == pygame.K_BACKSPACE:
                    if self.wheel and self.wheel.selected:
                        self.wheel.selected.pop()
                elif event.key == pygame.K_ESCAPE:
                    if self.wheel:
                        self.wheel.clear()

        elif self.state == self.STATE_WIN:
            if self.btn_next_lvl.handle_event(event):
                self._advance_level()
            if self.btn_win_back.handle_event(event):
                self._init_level_select()
                self.state = self.STATE_LEVEL_SELECT

    def _update(self, dt: float):
        # Update all buttons that could be active
        for btn in (self.btn_play_now, self.btn_quit, self.btn_back_to_menu, 
                    self.btn_back_to_levels, self.btn_submit, self.btn_clear, 
                    self.btn_shuffle, self.btn_hint, self.btn_next_lvl, self.btn_win_back):
            btn.update()

        if self.state == self.STATE_PLAYING:
            if self.grid_disp: self.grid_disp.update(dt)
            if self.hint_popup: self.hint_popup.update()

        # Particles & Effects
        if self._flash_timer > 0:
            self._flash_timer -= dt
            if self._flash_timer <= 0: self._flash_word = False

        if self._msg and time.time() > self._msg[1]:
            self._msg = None

        for s in self._bg_stars:
            s["y"] += s["speed"]
            if s["y"] > SH:
                s["y"] = 0
                s["x"] = random.randint(0, SW)

        for p in self._stars:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.15
            p["life"] -= dt
        self._stars = [p for p in self._stars if p["life"] > 0]

    def _draw(self):
        draw_gradient_bg(self.screen)
        self._draw_bg_stars()

        if self.state == self.STATE_START_MENU:
            self._draw_start_menu()
        elif self.state == self.STATE_LEVEL_SELECT:
            self._draw_level_select()
        elif self.state == self.STATE_PLAYING:
            self._draw_gameboard()
        elif self.state == self.STATE_WIN:
            self._draw_gameboard()
            self._draw_win_overlay()
        elif self.state == self.STATE_LOADING:
            draw_text(self.screen, "Loading Puzzle...", self.f_large, COL_GOLD, SW//2, SH//2, center=True)

    def _draw_bg_stars(self):
        for s in self._bg_stars:
            alpha = s["alpha"]
            pygame.draw.circle(self.screen, (alpha, alpha, alpha + 30),
                               (int(s["x"]), int(s["y"])), int(s["r"]))

    def _draw_start_menu(self):
        yt = 200
        draw_text(self.screen, "WordNest", self.f_title, COL_ACCENT, SW//2 + 4, yt + 4, center=True)
        draw_text(self.screen, "WordNest", self.f_title, COL_ACCENT2, SW//2, yt, center=True)
        
        self.btn_play_now.draw(self.screen)
        self.btn_quit.draw(self.screen)

    def _draw_level_select(self):
        draw_text(self.screen, "SELECT LEVEL", self.f_large, COL_GOLD, SW//2, 80, center=True)
        self.btn_back_to_menu.draw(self.screen)
        
        # Draw buttons with scroll offset
        for btn in self.level_buttons:
            orig_rect = btn.rect
            btn.rect = pygame.Rect(orig_rect).move(0, -self.level_scroll_y)
            if btn.rect.bottom > 120 and btn.rect.top < SH:
                btn.draw(self.screen)
            btn.rect = orig_rect
            
        # Scroll indicator
        if self.max_scroll_y > 0:
            scroll_percent = self.level_scroll_y / self.max_scroll_y
            bar_h = 100
            bar_y = 150 + (SH - 300) * scroll_percent
            pygame.draw.rect(self.screen, (100, 100, 100), (SW - 15, bar_y, 6, bar_h), border_radius=3)

    def _draw_gameboard(self):
        draw_hud(self.screen, pygame.Rect(0, 0, SW, HUD_H),
                 self.save["current_level"], self.save["score"],
                 self.save["high_score"], self.save["coins"],
                 self.f_large, self.f_med, self.f_large, show_back=True)
        self.btn_back_to_levels.draw(self.screen)

        if self.grid_disp: self.grid_disp.draw(self.screen)
        if self.extra_panel: self.extra_panel.draw(self.screen)
        
        # Wheel background
        draw_rounded_rect(self.screen, (20, 5, 48),
                          pygame.Rect(10, HUD_H + 403, SW - 20, SH - HUD_H - 410),
                          radius=16, alpha=180)

        word = self.wheel.get_word() if self.wheel else ""
        draw_current_word(self.screen, word, self.f_large, WORD_RECT, self._flash_word)

        if self.wheel: self.wheel.draw(self.screen)
        self.btn_submit.draw(self.screen)
        self.btn_clear.draw(self.screen)
        self.btn_shuffle.draw(self.screen)
        self.btn_hint.draw(self.screen)
        
        if self.hint_popup: self.hint_popup.draw(self.screen)
        self._draw_msg()
        self._draw_stars()

    def _draw_win_overlay(self):
        overlay = pygame.Surface((SW, SH), pygame.SRCALPHA)
        overlay.fill((10, 0, 30, 200))
        self.screen.blit(overlay, (0, 0))

        draw_text(self.screen, "Level Complete!", self.f_title, COL_GOLD, SW//2, 250, center=True)
        draw_text(self.screen, f"Reward: +30 💎", self.f_large, COL_WHITE, SW//2, 320, center=True)
        
        self.btn_next_lvl.draw(self.screen)
        self.btn_win_back.draw(self.screen)

    def _submit_word(self):
        if not self.wheel: return
        word = self.wheel.get_word().lower()
        self.wheel.clear()

        if len(word) < 2: return

        if not self.dl.is_valid_word(word):
            self._show_msg(f'"{word.upper()}" not in dictionary', (255, 80, 80), 1.8)
            self._flash_word = True
            self._flash_timer = 0.4
            return

        if word in self._found_puzzle or word in self._found_extra:
            self._show_msg("Already found!", COL_GOLD, 1.5)
            return

        # --- Puzzle word ---
        if word in self._puzzle_set:
            self._found_puzzle.add(word)
            pts = calc_score(word)
            self.save["score"] += pts
            self._show_msg(f"+{pts} pts ✔ {word.upper()}", COL_CELL_FOUND, 2.0)
            
            # Show meaning
            hindi = self.dl.get_hindi(word)
            self.hint_popup.show(word, hindi)

            for p in self._placements:
                if p.word.lower() == word:
                    p.reveal_all()
                    self.grid_disp.trigger_reveal(p)
            self._check_level_complete()
            
        # --- Extra word --- (Valid in dictionary and fits letters, but not in puzzle)
        else:
            # Verify letters (simplified)
            temp_letters = list(self.wheel.letters)
            can_form = True
            for char in word.upper():
                if char in temp_letters:
                    temp_letters.remove(char)
                else:
                    can_form = False
                    break
            
            if can_form:
                self._found_extra.append(word)
                pts = calc_score(word) + 5
                self.save["score"] += pts
                self.extra_panel.add_word(word)
                hindi = self.dl.get_hindi(word)
                self.hint_popup.show(word, hindi)
                self._show_msg(f"+{pts} BONUS ★ {word.upper()}", COL_GOLD, 2.5)
            else:
                self._show_msg("Not in puzzle", (200, 150, 80), 1.5)

        if self.save["score"] > self.save["high_score"]:
            self.save["high_score"] = self.save["score"]
        
        self._save_current_progress()

    def _check_level_complete(self):
        if self._found_puzzle >= self._puzzle_set:
            self.state = self.STATE_WIN
            lvl = self.save["current_level"]
            if lvl not in self.save["completed_levels"]:
                self.save["completed_levels"].append(lvl)
                self.save["coins"] += 30
            
            # Unlock next level
            if lvl + 1 > self.save["unlocked_level"]:
                self.save["unlocked_level"] = lvl + 1
            
            self.ss.save(self.save)
            self._spawn_stars()

    def _use_hint(self):
        coins = self.save.get("coins", 0)
        if coins < HINT_COST:
            self._show_msg(f"Need {HINT_COST} 💎 for hint!", (255, 80, 80), 2.0)
            return

        for p in self._placements:
            for idx, revealed in enumerate(p.revealed):
                if not revealed:
                    p.revealed[idx] = True
                    self.grid_disp.trigger_reveal(p)
                    if p.is_complete:
                        self._found_puzzle.add(p.word.lower())
                        self.save["score"] += calc_score(p.word)
                    self.save["coins"] -= HINT_COST
                    self._save_current_progress()
                    self._check_level_complete()
                    return

    def _advance_level(self):
        new_lvl = self.save["current_level"] + 1
        self._start_level(new_lvl)

    def _show_msg(self, text, color, duration):
        self._msg = (text, time.time() + duration, color)

    def _spawn_stars(self):
        for _ in range(50):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(2, 8)
            self._stars.append({
                "x": SW//2, "y": SH//2,
                "vx": math.cos(angle) * speed,
                "vy": math.sin(angle) * speed - 5,
                "color": random.choice([COL_GOLD, COL_GOLD2, COL_ACCENT2]),
                "r": random.uniform(3, 6),
                "life": random.uniform(1.0, 2.0)
            })

    def _draw_msg(self):
        if not self._msg: return
        text, end, color = self._msg
        if time.time() > end: return
        msg_surf = self.f_med.render(text, True, color)
        self.screen.blit(msg_surf, msg_surf.get_rect(center=(SW // 2, HUD_H + 392)))

    def _draw_stars(self):
        for p in self._stars:
            pygame.draw.circle(self.screen, p["color"], (int(p["x"]), int(p["y"])), int(p["r"]))

    def _quit(self):
        self.ss.save(self.save)
        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    game = WordNestGame()
    game.run()
