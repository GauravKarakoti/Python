#!/usr/bin/env python3
"""
Jeweltris
A hybrid of Tetris and Bejeweled — drop gem-filled tetrominoes, match 3+ of the same color,
trigger cascading gravity, and rack up insane combos.

Controls:
  ← →     Move
  ↑       Rotate
  ↓       Soft drop
  Space   Hard drop
  P       Pause
  R       Restart (on game over)
  Esc     Quit / back to menu

Requires: pygame (pip install pygame)
"""

import pygame
import random
import math
import sys
from collections import deque

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 900, 780
GRID_W, GRID_H = 10, 20
CELL = 32
GRID_OX = (WIDTH - GRID_W * CELL) // 2 - 80
GRID_OY = 60

FPS = 60

# Gem colors (bright, jewel-like)
COLORS = [
    (220, 60, 70),    # Ruby
    (50, 140, 220),   # Sapphire
    (60, 180, 90),    # Emerald
    (240, 190, 40),   # Topaz
    (160, 70, 200),   # Amethyst
    (240, 130, 40),   # Amber
    (80, 200, 210),   # Aquamarine
]
COLOR_NAMES = ["Ruby", "Sapphire", "Emerald", "Topaz", "Amethyst", "Amber", "Aquamarine"]

BG_COLOR = (12, 14, 28)
GRID_BG = (22, 26, 42)
GRID_LINE = (40, 46, 68)
TEXT_COLOR = (230, 235, 245)
ACCENT = (120, 180, 255)

# Tetromino shapes (relative offsets)
SHAPES = [
    [(0,0),(1,0),(0,1),(1,1)],           # O
    [(0,0),(1,0),(2,0),(3,0)],           # I
    [(0,0),(1,0),(2,0),(2,1)],           # L
    [(0,1),(1,1),(2,1),(2,0)],           # J
    [(0,0),(1,0),(1,1),(2,1)],           # S
    [(1,0),(2,0),(0,1),(1,1)],           # Z
    [(0,0),(1,0),(2,0),(1,1)],           # T
]

# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------
def lerp(a, b, t):
    return a + (b - a) * t

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def darken(color, factor=0.65):
    return tuple(int(c * factor) for c in color)

def lighten(color, factor=1.4):
    return tuple(min(255, int(c * factor)) for c in color)

# ---------------------------------------------------------------------------
# Particle system
# ---------------------------------------------------------------------------
class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        angle = random.uniform(0, math.tau)
        speed = random.uniform(1.5, 6.5)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - random.uniform(0, 2)
        self.life = random.uniform(0.4, 0.9)
        self.max_life = self.life
        self.color = color
        self.size = random.uniform(3, 7)

    def update(self, dt):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.vy += 0.15 * dt * 60  # gravity
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        if self.life <= 0:
            return
        alpha = self.life / self.max_life
        s = self.size * alpha
        c = tuple(int(v * alpha) for v in self.color)
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), int(s))

# ---------------------------------------------------------------------------
# Piece
# ---------------------------------------------------------------------------
class Piece:
    def __init__(self, shape_idx=None, colors=None):
        self.shape_idx = shape_idx if shape_idx is not None else random.randrange(len(SHAPES))
        self.base = [list(p) for p in SHAPES[self.shape_idx]]
        self.rot = 0
        self.x = GRID_W // 2 - 1
        self.y = 0
        if colors:
            self.colors = colors
        else:
            self.colors = [random.randrange(len(COLORS)) for _ in range(4)]

    def cells(self):
        """Return list of (gx, gy, color_idx) in world space."""
        result = []
        for i, (dx, dy) in enumerate(self.base):
            # Apply rotation
            for _ in range(self.rot):
                dx, dy = -dy, dx
            result.append((self.x + dx, self.y + dy, self.colors[i]))
        return result

    def try_rotate(self, grid):
        old = self.rot
        self.rot = (self.rot + 1) % 4
        if self.collides(grid):
            # Simple wall-kick attempts
            for kick in [-1, 1, -2, 2]:
                self.x += kick
                if not self.collides(grid):
                    return True
                self.x -= kick
            self.rot = old
            return False
        return True

    def collides(self, grid, ox=0, oy=0):
        for gx, gy, _ in self.cells():
            gx += ox
            gy += oy
            if gx < 0 or gx >= GRID_W or gy >= GRID_H:
                return True
            if gy >= 0 and grid[gy][gx] is not None:
                return True
        return False

# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------
class Jeweltris:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Jeweltris — Tetris × Bejeweled")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font_large = pygame.font.SysFont("segoeui", 64, bold=True)
        self.font_med = pygame.font.SysFont("segoeui", 28, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 20)
        self.font_tiny = pygame.font.SysFont("segoeui", 16)

        self.state = "menu"  # menu / play / pause / gameover
        self.high_score = 0
        self.reset()

    def reset(self):
        self.grid = [[None for _ in range(GRID_W)] for _ in range(GRID_H)]
        self.current = None
        self.next_pieces = deque(Piece() for _ in range(3))
        self.spawn()
        self.fall_timer = 0.0
        self.fall_speed = 0.8  # seconds per cell
        self.level = 1
        self.score = 0
        self.matches_cleared = 0
        self.combo = 0
        self.particles = []
        self.clear_anims = []  # list of (x,y,color,time)
        self.game_over = False
        self.paused = False
        self.message = ""
        self.message_timer = 0

    def spawn(self):
        self.current = self.next_pieces.popleft()
        self.next_pieces.append(Piece())
        self.current.x = GRID_W // 2 - 1
        self.current.y = -1
        # Drop until visible or collision
        while any(gy < 0 for _, gy, _ in self.current.cells()) and not self.current.collides(self.grid):
            self.current.y += 1
        if self.current.collides(self.grid):
            self.game_over = True
            self.state = "gameover"
            if self.score > self.high_score:
                self.high_score = self.score

    def lock_piece(self):
        for gx, gy, c in self.current.cells():
            if 0 <= gy < GRID_H and 0 <= gx < GRID_W:
                self.grid[gy][gx] = c
        self.resolve_matches()
        self.spawn()

    def find_matches(self):
        matched = set()
        # Horizontal
        for y in range(GRID_H):
            run = 1
            for x in range(1, GRID_W):
                if self.grid[y][x] is not None and self.grid[y][x] == self.grid[y][x-1]:
                    run += 1
                else:
                    if run >= 3:
                        for i in range(run):
                            matched.add((x-1-i, y))
                    run = 1
            if run >= 3:
                for i in range(run):
                    matched.add((GRID_W-1-i, y))
        # Vertical
        for x in range(GRID_W):
            run = 1
            for y in range(1, GRID_H):
                if self.grid[y][x] is not None and self.grid[y][x] == self.grid[y-1][x]:
                    run += 1
                else:
                    if run >= 3:
                        for i in range(run):
                            matched.add((x, y-1-i))
                    run = 1
            if run >= 3:
                for i in range(run):
                    matched.add((x, GRID_H-1-i))
        return matched

    def apply_gravity(self):
        moved = False
        for x in range(GRID_W):
            write = GRID_H - 1
            for y in range(GRID_H - 1, -1, -1):
                if self.grid[y][x] is not None:
                    if write != y:
                        self.grid[write][x] = self.grid[y][x]
                        self.grid[y][x] = None
                        moved = True
                    write -= 1
        return moved

    def resolve_matches(self):
        total_cleared = 0
        chain = 0
        while True:
            matched = self.find_matches()
            if not matched:
                break
            chain += 1
            self.combo = max(self.combo, chain)
            # Clear and spawn particles / anims
            for gx, gy in matched:
                color = COLORS[self.grid[gy][gx]]
                self.grid[gy][gx] = None
                px = GRID_OX + gx * CELL + CELL // 2
                py = GRID_OY + gy * CELL + CELL // 2
                for _ in range(12):
                    self.particles.append(Particle(px, py, color))
                self.clear_anims.append([gx, gy, color, 0.35])
            total_cleared += len(matched)
            # Gravity
            while self.apply_gravity():
                pass
            # Small score per chain step
            self.score += len(matched) * 10 * chain * self.level

        if total_cleared > 0:
            self.matches_cleared += total_cleared
            bonus = total_cleared * 50 * (chain if chain > 1 else 1)
            self.score += bonus
            if chain >= 2:
                self.message = f"CHAIN x{chain}!"
                self.message_timer = 1.2
            # Level up every 30 matches
            new_level = 1 + self.matches_cleared // 30
            if new_level > self.level:
                self.level = new_level
                self.fall_speed = max(0.12, 0.8 - (self.level - 1) * 0.07)
                self.message = f"LEVEL {self.level}!"
                self.message_timer = 1.4
        else:
            self.combo = 0

    def ghost_y(self):
        if not self.current:
            return 0
        dy = 0
        while not self.current.collides(self.grid, oy=dy + 1):
            dy += 1
        return dy

    def hard_drop(self):
        if not self.current or self.game_over:
            return
        dy = self.ghost_y()
        self.current.y += dy
        self.score += dy * 2
        self.lock_piece()

    def update(self, dt):
        if self.state != "play" or self.game_over or self.paused:
            # Still update particles and anims
            self.particles = [p for p in self.particles if p.update(dt)]
            new_anims = []
            for a in self.clear_anims:
                a[3] -= dt
                if a[3] > 0:
                    new_anims.append(a)
            self.clear_anims = new_anims
            if self.message_timer > 0:
                self.message_timer -= dt
            return

        # Fall
        self.fall_timer += dt
        if self.fall_timer >= self.fall_speed:
            self.fall_timer = 0
            if not self.current.collides(self.grid, oy=1):
                self.current.y += 1
            else:
                self.lock_piece()

        # Particles & anims
        self.particles = [p for p in self.particles if p.update(dt)]
        new_anims = []
        for a in self.clear_anims:
            a[3] -= dt
            if a[3] > 0:
                new_anims.append(a)
        self.clear_anims = new_anims
        if self.message_timer > 0:
            self.message_timer -= dt

    def draw_gem(self, surf, x, y, color_idx, scale=1.0, alpha=255):
        color = COLORS[color_idx]
        cx = x + CELL // 2
        cy = y + CELL // 2
        r = int((CELL * 0.42) * scale)
        # Shadow
        pygame.draw.circle(surf, darken(color, 0.35), (cx + 2, cy + 3), r)
        # Main body
        pygame.draw.circle(surf, color, (cx, cy), r)
        # Highlight
        hl = lighten(color, 1.6)
        pygame.draw.circle(surf, hl, (cx - r//3, cy - r//3), r // 3)
        # Inner shine
        pygame.draw.circle(surf, (255, 255, 255), (cx - r//4, cy - r//4), max(2, r // 6))

    def draw_grid(self):
        # Background panel
        panel = pygame.Rect(GRID_OX - 8, GRID_OY - 8, GRID_W * CELL + 16, GRID_H * CELL + 16)
        pygame.draw.rect(self.screen, (18, 22, 38), panel, border_radius=12)
        pygame.draw.rect(self.screen, (60, 80, 120), panel, 3, border_radius=12)

        # Cells
        for y in range(GRID_H):
            for x in range(GRID_W):
                rect = pygame.Rect(GRID_OX + x * CELL, GRID_OY + y * CELL, CELL, CELL)
                pygame.draw.rect(self.screen, GRID_BG, rect)
                pygame.draw.rect(self.screen, GRID_LINE, rect, 1)
                if self.grid[y][x] is not None:
                    self.draw_gem(self.screen, rect.x, rect.y, self.grid[y][x])

        # Clear animations (fade + scale)
        for gx, gy, color, t in self.clear_anims:
            if t > 0:
                scale = 1.0 + (0.35 - t) * 2
                alpha = int(255 * (t / 0.35))
                px = GRID_OX + gx * CELL
                py = GRID_OY + gy * CELL
                # Draw with temporary surface for alpha if needed, but simple scale is fine
                self.draw_gem(self.screen, px, py, COLORS.index(color) if color in COLORS else 0, scale=scale)

        # Ghost
        if self.current and not self.game_over:
            dy = self.ghost_y()
            for gx, gy, c in self.current.cells():
                gy += dy
                if 0 <= gy < GRID_H:
                    px = GRID_OX + gx * CELL
                    py = GRID_OY + gy * CELL
                    # Faint outline
                    rect = pygame.Rect(px + 4, py + 4, CELL - 8, CELL - 8)
                    pygame.draw.rect(self.screen, (*COLORS[c], 80), rect, 2, border_radius=6)

        # Current piece
        if self.current and not self.game_over:
            for gx, gy, c in self.current.cells():
                if gy >= 0:
                    self.draw_gem(self.screen, GRID_OX + gx * CELL, GRID_OY + gy * CELL, c)

    def draw_sidebar(self):
        sx = GRID_OX + GRID_W * CELL + 40
        # Next pieces
        title = self.font_med.render("NEXT", True, TEXT_COLOR)
        self.screen.blit(title, (sx, 80))
        for i, piece in enumerate(self.next_pieces):
            by = 130 + i * 90
            # Mini preview background
            pygame.draw.rect(self.screen, (30, 36, 54), (sx - 10, by - 10, 140, 80), border_radius=8)
            # Use relative offsets for preview (ignore piece world position)
            for i, (rdx, rdy) in enumerate(piece.base):
                c = piece.colors[i]
                # Apply current rotation for accurate preview
                for _ in range(piece.rot):
                    rdx, rdy = -rdy, rdx
                px = sx + 40 + rdx * 18
                py = by + 20 + rdy * 18
                mini_r = 8
                color = COLORS[c]
                pygame.draw.circle(self.screen, color, (px, py), mini_r)
                pygame.draw.circle(self.screen, lighten(color), (px - 2, py - 2), 3)

        # Score panel
        panel_y = 420
        pygame.draw.rect(self.screen, (30, 36, 54), (sx - 15, panel_y, 200, 220), border_radius=12)
        labels = [
            ("SCORE", str(self.score)),
            ("LEVEL", str(self.level)),
            ("MATCHES", str(self.matches_cleared)),
            ("COMBO", str(self.combo) if self.combo else "-"),
            ("BEST", str(self.high_score)),
        ]
        for i, (lab, val) in enumerate(labels):
            ly = panel_y + 18 + i * 40
            self.screen.blit(self.font_tiny.render(lab, True, (160, 170, 190)), (sx, ly))
            self.screen.blit(self.font_med.render(val, True, ACCENT), (sx, ly + 14))

    def draw_message(self):
        if self.message_timer > 0 and self.message:
            alpha = min(255, int(255 * (self.message_timer / 0.3))) if self.message_timer < 0.3 else 255
            text = self.font_med.render(self.message, True, (255, 220, 100))
            text.set_alpha(alpha)
            rect = text.get_rect(center=(WIDTH // 2 - 40, 40))
            self.screen.blit(text, rect)

    def draw_particles(self):
        for p in self.particles:
            p.draw(self.screen)

    def draw_menu(self):
        self.screen.fill(BG_COLOR)
        # Decorative gems
        for i in range(12):
            x = 80 + (i % 6) * 140
            y = 180 + (i // 6) * 160
            self.draw_gem(self.screen, x, y, i % len(COLORS), scale=1.4)

        title = self.font_large.render("JEWELTRIS", True, ACCENT)
        sub = self.font_med.render("Tetris × Bejeweled", True, (180, 200, 230))
        prompt = self.font_small.render("Press SPACE or ENTER to start", True, TEXT_COLOR)
        controls = [
            "← → Move    ↑ Rotate    ↓ Soft Drop",
            "SPACE Hard Drop    P Pause    ESC Quit",
        ]
        self.screen.blit(title, title.get_rect(center=(WIDTH//2, 280)))
        self.screen.blit(sub, sub.get_rect(center=(WIDTH//2, 340)))
        self.screen.blit(prompt, prompt.get_rect(center=(WIDTH//2, 480)))
        for i, line in enumerate(controls):
            t = self.font_tiny.render(line, True, (140, 150, 170))
            self.screen.blit(t, t.get_rect(center=(WIDTH//2, 560 + i * 28)))

        if self.high_score:
            hs = self.font_small.render(f"High Score: {self.high_score}", True, (255, 210, 80))
            self.screen.blit(hs, hs.get_rect(center=(WIDTH//2, 640)))

    def draw_gameover(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))
        go = self.font_large.render("GAME OVER", True, (255, 80, 90))
        sc = self.font_med.render(f"Score: {self.score}", True, TEXT_COLOR)
        best = self.font_med.render(f"Best: {self.high_score}", True, (255, 210, 80))
        restart = self.font_small.render("Press R to restart    ESC for menu", True, (180, 190, 210))
        self.screen.blit(go, go.get_rect(center=(WIDTH//2, HEIGHT//2 - 60)))
        self.screen.blit(sc, sc.get_rect(center=(WIDTH//2, HEIGHT//2 + 10)))
        self.screen.blit(best, best.get_rect(center=(WIDTH//2, HEIGHT//2 + 50)))
        self.screen.blit(restart, restart.get_rect(center=(WIDTH//2, HEIGHT//2 + 120)))

    def draw_pause(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        self.screen.blit(overlay, (0, 0))
        p = self.font_large.render("PAUSED", True, ACCENT)
        self.screen.blit(p, p.get_rect(center=(WIDTH//2, HEIGHT//2)))

    def draw(self):
        self.screen.fill(BG_COLOR)

        if self.state == "menu":
            self.draw_menu()
        else:
            self.draw_grid()
            self.draw_sidebar()
            self.draw_particles()
            self.draw_message()
            if self.state == "gameover":
                self.draw_gameover()
            elif self.paused:
                self.draw_pause()

        pygame.display.flip()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.state == "play":
                        self.state = "menu"
                    else:
                        return False
                if self.state == "menu":
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self.reset()
                        self.state = "play"
                elif self.state == "play":
                    if event.key == pygame.K_p:
                        self.paused = not self.paused
                    if self.paused or self.game_over:
                        continue
                    if event.key == pygame.K_LEFT and not self.current.collides(self.grid, ox=-1):
                        self.current.x -= 1
                    elif event.key == pygame.K_RIGHT and not self.current.collides(self.grid, ox=1):
                        self.current.x += 1
                    elif event.key == pygame.K_DOWN:
                        if not self.current.collides(self.grid, oy=1):
                            self.current.y += 1
                            self.score += 1
                            self.fall_timer = 0
                    elif event.key == pygame.K_UP:
                        self.current.try_rotate(self.grid)
                    elif event.key == pygame.K_SPACE:
                        self.hard_drop()
                elif self.state == "gameover":
                    if event.key == pygame.K_r:
                        self.reset()
                        self.state = "play"
                    elif event.key == pygame.K_ESCAPE:
                        self.state = "menu"
        return True

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            running = self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()

# ---------------------------------------------------------------------------
if __name__ == "__main__":
    Jeweltris().run()
