"""
ui.py – Reusable Pygame UI components for WordNest.
Includes: gradient background, Button, LetterWheel, CrosswordDisplay,
          ExtraWordPanel, HintPopup, and various draw helpers.
"""
from __future__ import annotations
import math
import time
import pygame
from typing import List, Optional, Callable

from crossword_builder import WordPlacement

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
COL_BG_TOP      = (38,  0,  80)
COL_BG_BOT      = (10,  0,  35)
COL_ACCENT      = (140, 60, 240)
COL_ACCENT2     = (200,120, 255)
COL_GOLD        = (255,200,  50)
COL_GOLD2       = (255,240, 120)
COL_WHITE       = (255,255, 255)
COL_GRAY        = (180,180, 200)
COL_DARK        = ( 20, 10,  40)
COL_CELL_EMPTY  = ( 55, 20, 100)
COL_CELL_FOUND  = ( 80,220, 130)
COL_CELL_BORDER = (120, 60, 200)
COL_PANEL_BG    = ( 30, 10,  60, 200)
COL_BTN         = ( 90, 30, 170)
COL_BTN_HOVER   = (130, 60, 220)
COL_BTN_TEXT    = (255,255, 255)
COL_WHEEL_TILE  = ( 70, 20, 140)
COL_WHEEL_SEL   = (200,150,  40)
COL_WHEEL_HOVER = (110, 50, 200)
COL_LINE        = (255,200, 100, 160)


# ---------------------------------------------------------------------------
# Gradient background
# ---------------------------------------------------------------------------
def draw_gradient_bg(surface: pygame.Surface,
                     top: tuple = COL_BG_TOP,
                     bot: tuple = COL_BG_BOT) -> None:
    w, h = surface.get_size()
    for y in range(h):
        t = y / h
        r = int(top[0] * (1 - t) + bot[0] * t)
        g = int(top[1] * (1 - t) + bot[1] * t)
        b = int(top[2] * (1 - t) + bot[2] * t)
        pygame.draw.line(surface, (r, g, b), (0, y), (w, y))


# ---------------------------------------------------------------------------
# Rounded-rect helper
# ---------------------------------------------------------------------------
def draw_rounded_rect(surface, color, rect, radius=10, alpha=255):
    rect = pygame.Rect(rect)
    if alpha < 255:
        surf = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(surf, (*color[:3], alpha), surf.get_rect(), border_radius=radius)
        surface.blit(surf, rect.topleft)
    else:
        pygame.draw.rect(surface, color, rect, border_radius=radius)


# ---------------------------------------------------------------------------
# Text helper
# ---------------------------------------------------------------------------
def draw_text(surface, text, font, color, x, y, center=False, shadow=False):
    if shadow:
        s = font.render(text, True, (0, 0, 0))
        sr = s.get_rect()
        if center:
            sr.center = (x + 2, y + 2)
        else:
            sr.topleft = (x + 2, y + 2)
        surface.blit(s, sr)
    rendered = font.render(text, True, color)
    r = rendered.get_rect()
    if center:
        r.center = (x, y)
    else:
        r.topleft = (x, y)
    surface.blit(rendered, r)
    return r


# ---------------------------------------------------------------------------
# Button
# ---------------------------------------------------------------------------
class Button:
    def __init__(self, rect, text, font,
                 color=COL_BTN, hover_color=COL_BTN_HOVER,
                 text_color=COL_BTN_TEXT, radius=12,
                 icon: str = ""):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.font = font
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.radius = radius
        self.icon = icon
        self.hovered = False
        self._press_anim = 0      # countdown frames
        self.enabled = True

    def handle_event(self, event) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self._press_anim = 8
                return True
        return False

    def update(self):
        if self._press_anim > 0:
            self._press_anim -= 1

    def draw(self, surface: pygame.Surface):
        scale = 0.93 if self._press_anim > 0 else (1.02 if self.hovered else 1.0)
        color = self.hover_color if self.hovered else self.color
        if not self.enabled:
            color = (60, 30, 80)

        w = int(self.rect.w * scale)
        h = int(self.rect.h * scale)
        r = pygame.Rect(0, 0, w, h)
        r.center = self.rect.center

        # Glow
        if self.hovered and self.enabled:
            glow = pygame.Surface((w + 16, h + 16), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*color, 60),
                             glow.get_rect(), border_radius=self.radius + 6)
            surface.blit(glow, (r.x - 8, r.y - 8))

        pygame.draw.rect(surface, color, r, border_radius=self.radius)
        # Inner highlight
        highlight = pygame.Surface((w, h // 3), pygame.SRCALPHA)
        pygame.draw.rect(highlight, (255, 255, 255, 30),
                         highlight.get_rect(), border_radius=self.radius)
        surface.blit(highlight, r.topleft)

        label = (self.icon + " " if self.icon else "") + self.text
        txt = self.font.render(label, True, self.text_color if self.enabled else COL_GRAY)
        surface.blit(txt, txt.get_rect(center=r.center))


# ---------------------------------------------------------------------------
# Letter Wheel
# ---------------------------------------------------------------------------
class LetterWheel:
    TILE_R = 26  # tile radius

    def __init__(self, letters: List[str], center: tuple, radius: int, font: pygame.font.Font):
        self.letters = [l.upper() for l in letters]
        self.center = center
        self.radius = radius
        self.font = font
        self.selected: List[int] = []   # indices in order of selection
        self._hover: int = -1

    # ---- geometry ----
    def _positions(self) -> List[tuple]:
        n = len(self.letters)
        pos = []
        for i in range(n):
            angle = (2 * math.pi * i / n) - math.pi / 2
            x = int(self.center[0] + self.radius * math.cos(angle))
            y = int(self.center[1] + self.radius * math.sin(angle))
            pos.append((x, y))
        return pos

    def _hit(self, pos, positions) -> int:
        mx, my = pos
        for idx, (x, y) in enumerate(positions):
            if math.hypot(mx - x, my - y) <= self.tile_r:
                return idx
        return -1

    @property
    def tile_r(self):
        return max(self.TILE_R, 18)

    # ---- events ----
    def handle_event(self, event) -> bool:
        positions = self._positions()
        changed = False
        if event.type == pygame.MOUSEMOTION:
            self._hover = self._hit(event.pos, positions)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            idx = self._hit(event.pos, positions)
            if idx == -1:
                return False
            if idx in self.selected:
                # Deselect if it is the last selected
                if self.selected[-1] == idx:
                    self.selected.pop()
                    changed = True
            else:
                self.selected.append(idx)
                changed = True
        return changed

    # ---- word ----
    def get_word(self) -> str:
        return "".join(self.letters[i] for i in self.selected)

    def clear(self):
        self.selected = []

    def shuffle(self):
        import random
        random.shuffle(self.letters)
        self.selected = []

    # ---- draw ----
    def draw(self, surface: pygame.Surface):
        positions = self._positions()
        cx, cy = self.center

        # Centre dot
        pygame.draw.circle(surface, COL_ACCENT, (cx, cy), 8)
        pygame.draw.circle(surface, COL_ACCENT2, (cx, cy), 5)

        # Connection lines
        if len(self.selected) >= 2:
            line_surf = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            for i in range(len(self.selected) - 1):
                p1 = positions[self.selected[i]]
                p2 = positions[self.selected[i + 1]]
                pygame.draw.line(line_surf, COL_LINE, p1, p2, 4)
            surface.blit(line_surf, (0, 0))
        if self.selected:
            pygame.draw.line(surface, (255, 200, 80, 120),
                             (cx, cy), positions[self.selected[0]], 3)

        # Tiles
        for i, (letter, pos) in enumerate(zip(self.letters, positions)):
            is_sel = i in self.selected
            is_hov = i == self._hover
            tr = self.tile_r

            if is_sel:
                tile_col = COL_WHEEL_SEL
                border_col = COL_GOLD2
                text_col = COL_DARK
            elif is_hov:
                tile_col = COL_WHEEL_HOVER
                border_col = COL_ACCENT2
                text_col = COL_WHITE
            else:
                tile_col = COL_WHEEL_TILE
                border_col = COL_ACCENT
                text_col = COL_WHITE

            # Shadow
            shadow_surf = pygame.Surface((tr * 2 + 4, tr * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(shadow_surf, (0, 0, 0, 80),
                               (tr + 2, tr + 2), tr + 2)
            surface.blit(shadow_surf, (pos[0] - tr - 2, pos[1] - tr - 2))

            pygame.draw.circle(surface, border_col, pos, tr + 3)
            pygame.draw.circle(surface, tile_col, pos, tr)

            # Highlight
            hl = pygame.Surface((tr * 2, tr * 2), pygame.SRCALPHA)
            pygame.draw.ellipse(hl, (255, 255, 255, 40),
                                (2, 2, tr * 2 - 4, tr - 2))
            surface.blit(hl, (pos[0] - tr, pos[1] - tr))

            txt = self.font.render(letter, True, text_col)
            surface.blit(txt, txt.get_rect(center=pos))

            # Selection order number
            if is_sel:
                order = str(self.selected.index(i) + 1)
                sm = pygame.font.SysFont("Segoe UI", 12, bold=True)
                ot = sm.render(order, True, COL_DARK)
                surface.blit(ot, (pos[0] + tr - 8, pos[1] - tr))


# ---------------------------------------------------------------------------
# Crossword Display
# ---------------------------------------------------------------------------
class CrosswordDisplay:
    """Renders the crossword grid within a given pygame.Rect area."""

    MIN_CELL = 28
    MAX_CELL = 44

    def __init__(self, rect: pygame.Rect,
                 placements: List[WordPlacement],
                 font: pygame.font.Font,
                 font_small: pygame.font.Font):
        self.rect = rect
        self.placements = placements
        self.font = font
        self.font_small = font_small
        self._anims: dict[tuple, float] = {}   # (r,c) -> 0..1 pop scale
        self._calc_bounds()
        self._calc_cell_size()

    def _calc_bounds(self):
        if not self.placements:
            self.min_r = self.max_r = self.min_c = self.max_c = 0
            return
        all_cells = [cell for p in self.placements for cell in p.cell_indices()]
        rows = [r for r, c in all_cells]
        cols = [c for r, c in all_cells]
        self.min_r, self.max_r = min(rows), max(rows)
        self.min_c, self.max_c = min(cols), max(cols)

    def _calc_cell_size(self):
        if not self.placements:
            self.cell = self.MIN_CELL
            return
        grid_w = (self.max_c - self.min_c + 1)
        grid_h = (self.max_r - self.min_r + 1)
        pad = 16
        cell_by_w = (self.rect.w - pad * 2) // max(grid_w, 1)
        cell_by_h = (self.rect.h - pad * 2) // max(grid_h, 1)
        self.cell = max(self.MIN_CELL, min(self.MAX_CELL, cell_by_w, cell_by_h))

    def _screen_pos(self, row, col):
        """Convert grid (row,col) to screen (x,y) top-left of cell."""
        grid_w = (self.max_c - self.min_c + 1) * self.cell
        grid_h = (self.max_r - self.min_r + 1) * self.cell
        ox = self.rect.x + (self.rect.w - grid_w) // 2
        oy = self.rect.y + (self.rect.h - grid_h) // 2
        x = ox + (col - self.min_c) * self.cell
        y = oy + (row - self.min_r) * self.cell
        return x, y

    def trigger_reveal(self, placement: WordPlacement):
        """Start pop animation for each cell in this placement."""
        for idx, (r, c) in enumerate(placement.cell_indices()):
            self._anims[(r, c)] = 0.0   # will animate 0 → 1

    def update(self, dt: float):
        keys_done = []
        for key in self._anims:
            self._anims[key] = min(1.0, self._anims[key] + dt * 4.0)
            if self._anims[key] >= 1.0:
                keys_done.append(key)
        for k in keys_done:
            del self._anims[k]

    def draw(self, surface: pygame.Surface):
        if not self.placements:
            return

        # Build a set of all filled cells and revealed cells
        all_cells: dict[tuple, str] = {}
        revealed_cells: set[tuple] = set()
        for p in self.placements:
            for idx, (r, c) in enumerate(p.cell_indices()):
                all_cells[(r, c)] = p.word[idx].upper()
                if p.revealed[idx]:
                    revealed_cells.add((r, c))

        for (r, c), letter in all_cells.items():
            x, y = self._screen_pos(r, c)
            revealed = (r, c) in revealed_cells
            anim_scale = 1.0

            if (r, c) in self._anims:
                t = self._anims[(r, c)]
                # Ease: overshoot then settle
                anim_scale = 1.0 + 0.35 * math.sin(t * math.pi)

            cs = int(self.cell * anim_scale)
            cx = x + self.cell // 2
            cy = y + self.cell // 2
            cell_rect = pygame.Rect(cx - cs // 2, cy - cs // 2, cs, cs)

            if revealed:
                draw_rounded_rect(surface, COL_CELL_FOUND, cell_rect, radius=6)
                pygame.draw.rect(surface, (255, 255, 255, 80), cell_rect,
                                 border_radius=6, width=2)
                txt = self.font_small.render(letter, True, COL_DARK)
                surface.blit(txt, txt.get_rect(center=cell_rect.center))
            else:
                draw_rounded_rect(surface, COL_CELL_EMPTY, cell_rect, radius=6)
                pygame.draw.rect(surface, COL_CELL_BORDER, cell_rect,
                                 border_radius=6, width=2)
                # Show a faint ? or nothing
                txt = self.font_small.render("?", True, (100, 60, 160))
                surface.blit(txt, txt.get_rect(center=cell_rect.center))


# ---------------------------------------------------------------------------
# Extra Word Panel
# ---------------------------------------------------------------------------
class ExtraWordPanel:
    """Scrollable panel listing bonus/extra words found by the player."""

    def __init__(self, rect: pygame.Rect, font: pygame.font.Font):
        self.rect = rect
        self.font = font
        self.words: List[str] = []
        self._scroll = 0

    def add_word(self, word: str):
        if word.lower() not in [w.lower() for w in self.words]:
            self.words.insert(0, word.upper())

    def draw(self, surface: pygame.Surface):
        # Panel background
        draw_rounded_rect(surface, (25, 8, 55), self.rect, radius=12, alpha=220)
        pygame.draw.rect(surface, COL_ACCENT, self.rect, border_radius=12, width=2)

        # Title
        draw_text(surface, "✦ BONUS WORDS", self.font,
                  COL_GOLD2, self.rect.centerx, self.rect.y + 18, center=True)

        # Word list
        line_h = 28
        y = self.rect.y + 42
        for word in self.words:
            if y + line_h > self.rect.bottom - 8:
                break
            draw_rounded_rect(surface, (60, 20, 110), (self.rect.x + 8, y, self.rect.w - 16, line_h - 4), radius=6)
            draw_text(surface, word, self.font, COL_WHITE,
                      self.rect.centerx, y + (line_h - 4) // 2, center=True)
            y += line_h

        if not self.words:
            draw_text(surface, "Find extra words!", self.font, (120, 80, 160),
                      self.rect.centerx, self.rect.centery, center=True)


# ---------------------------------------------------------------------------
# Hint Popup  (timed, shows Hindi meaning)
# ---------------------------------------------------------------------------
class HintPopup:
    DURATION = 3.5  # seconds

    def __init__(self, font_word: pygame.font.Font, font_meaning: pygame.font.Font):
        self.font_word = font_word
        self.font_meaning = font_meaning
        self._word = ""
        self._meaning = ""
        self._end_time = 0.0
        self.active = False

    def show(self, word: str, meaning: str):
        self._word = word.upper()
        self._meaning = meaning if meaning else "—"
        self._end_time = time.time() + self.DURATION
        self.active = True

    def update(self):
        if self.active and time.time() >= self._end_time:
            self.active = False

    def draw(self, surface: pygame.Surface):
        if not self.active:
            return
        remaining = self._end_time - time.time()
        alpha = min(255, int(255 * min(remaining, 0.5) / 0.5))
        alpha = min(alpha, int(255 * min(self.DURATION - remaining + 0.01, 0.5) / 0.5))

        sw, sh = surface.get_size()
        box_w, box_h = 340, 90
        box = pygame.Rect((sw - box_w) // 2, sh - 200, box_w, box_h)

        popup = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        pygame.draw.rect(popup, (30, 8, 60, int(alpha * 0.92)),
                         popup.get_rect(), border_radius=14)
        pygame.draw.rect(popup, (*COL_GOLD, alpha),
                         popup.get_rect(), border_radius=14, width=2)
        surface.blit(popup, box.topleft)

        draw_text(surface, f"  {self._word}  ", self.font_word, (*COL_GOLD2, alpha),
                  box.centerx, box.y + 24, center=True)
        draw_text(surface, self._meaning, self.font_meaning, (*COL_WHITE, alpha),
                  box.centerx, box.y + 58, center=True)


# ---------------------------------------------------------------------------
# Word Input Display  (shows currently building word)
# ---------------------------------------------------------------------------
def draw_current_word(surface: pygame.Surface, word: str,
                      font: pygame.font.Font, rect: pygame.Rect,
                      flash=False):
    draw_rounded_rect(surface, (40, 12, 80), rect, radius=10, alpha=200)
    pygame.draw.rect(surface, COL_ACCENT, rect, border_radius=10, width=2)

    display = word if word else "tap letters…"
    color = COL_GOLD if word else (100, 60, 140)

    if flash:
        t = time.time()
        v = int(200 + 55 * math.sin(t * 12))
        color = (v, v, 60)

    draw_text(surface, display.upper(), font, color,
              rect.centerx, rect.centery, center=True, shadow=True)


# ---------------------------------------------------------------------------
# Level Button
# ---------------------------------------------------------------------------
class LevelButton:
    def __init__(self, rect, level_num, font, unlocked=False, completed=False):
        self.rect = pygame.Rect(rect)
        self.level_num = level_num
        self.font = font
        self.unlocked = unlocked
        self.completed = completed
        self.hovered = False

    def handle_event(self, event) -> bool:
        if not self.unlocked:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                return True
        return False

    def draw(self, surface: pygame.Surface):
        color = COL_BTN if self.unlocked else (80, 80, 90)
        if self.hovered and self.unlocked:
            color = COL_BTN_HOVER
        if self.completed:
            color = (40, 160, 100) # Green for completed

        pygame.draw.rect(surface, color, self.rect, border_radius=12)
        
        # Border
        border_col = COL_ACCENT if self.unlocked else (50, 50, 60)
        pygame.draw.rect(surface, border_col, self.rect, border_radius=12, width=2)

        txt_col = COL_WHITE if self.unlocked else COL_GRAY
        txt = self.font.render(str(self.level_num), True, txt_col)
        surface.blit(txt, txt.get_rect(center=self.rect.center))

        if not self.unlocked:
            # Draw a lock icon (simplified as a small rect)
            lock_rect = pygame.Rect(0, 0, 10, 10)
            lock_rect.center = (self.rect.right - 12, self.rect.top + 12)
            pygame.draw.rect(surface, (200, 200, 200), lock_rect, border_radius=2)

# ---------------------------------------------------------------------------
# Score / HUD bar
# ---------------------------------------------------------------------------
def draw_hud(surface: pygame.Surface, rect: pygame.Rect,
             level: int, score: int, high_score: int, coins: int,
             font_large: pygame.font.Font, font_med: pygame.font.Font,
             title_font: pygame.font.Font, show_back=False):
    draw_rounded_rect(surface, (20, 5, 50), rect, radius=0, alpha=230)
    pygame.draw.line(surface, COL_ACCENT, (0, rect.bottom), (rect.right, rect.bottom), 2)

    # Title
    start_x = 16
    if show_back:
        start_x = 60 # Make room for back button icon area if needed
    
    draw_text(surface, "WordNest", title_font, COL_ACCENT2,
              rect.x + start_x, rect.centery, center=False)
    draw_text(surface, "WordNest", title_font, COL_ACCENT,
              rect.x + start_x - 2, rect.centery - 2, center=False)

    # Metrics
    items = [
        (f"LVL {level}", COL_GOLD, rect.w * 0.42),
        (f"⭐ {score}", COL_WHITE, rect.w * 0.58),
        (f"🏆 {high_score}", COL_GOLD2, rect.w * 0.74),
        (f"💎 {coins}", (120, 220, 255), rect.w * 0.90),
    ]
    for label, color, frac_x in items:
        draw_text(surface, label, font_med, color,
                  int(rect.x + frac_x), rect.centery, center=True)
