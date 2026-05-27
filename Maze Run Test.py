import pygame
import sys
import math
import random
from collections import deque
import os

pygame.init()
pygame.mixer.init()


# Colors
BLACK = (0, 0, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
WHITE = (255, 255, 255)
PURPLE = (160, 32, 240)

FPS = 60
FONT = pygame.font.SysFont(None, 30)

infoObject = pygame.display.Info()
SCREEN_WIDTH, SCREEN_HEIGHT = infoObject.current_w, infoObject.current_h

clock = pygame.time.Clock()

def generate_maze(rows, cols):
    maze = [[1 for _ in range(cols)] for _ in range(rows)]

    def carve_passages(cx, cy):
        directions = [(2,0), (-2,0), (0,2), (0,-2)]
        random.shuffle(directions)
        for dx, dy in directions:
            nx, ny = cx + dx, cy + dy
            if 0 < nx < cols-1 and 0 < ny < rows-1 and maze[ny][nx] == 1:
                maze[cy + dy//2][cx + dx//2] = 0
                maze[ny][nx] = 0
                carve_passages(nx, ny)

    maze[1][1] = 0
    carve_passages(1, 1)

    for r in range(rows-2, 0, -1):
        for c in range(cols-2, 0, -1):
            if maze[r][c] == 0:
                maze[r][c] = 2
                return maze, (c, r)
    maze[rows-2][cols-2] = 2
    return maze, (cols-2, rows-2)

class Pacman:
    def __init__(self, x, y, speed):
        self.x = x
        self.y = y
        self.speed = min(speed, TILE_SIZE / 2)
        self.radius = TILE_SIZE // 2 - 2
        self.dir_x = 0
        self.dir_y = 0
        self.next_dir_x = 0
        self.next_dir_y = 0

    def points_around(self, x, y):
        points = []
        r = self.radius
        for angle_deg in range(0, 360, 45):
            rad = math.radians(angle_deg)
            px = x + r * math.cos(rad)
            py = y + r * math.sin(rad)
            points.append((px, py))
        return points

    def collides(self, x, y, maze):
        for px, py in self.points_around(x, y):
            col = int(px // TILE_SIZE)
            row = int(py // TILE_SIZE)
            if row < 0 or row >= len(maze) or col < 0 or col >= len(maze[0]) or maze[row][col] == 1:
                return True
        return False

    def try_change_direction(self, new_dir_x, new_dir_y, maze):
        if (new_dir_x, new_dir_y) == (-self.dir_x, -self.dir_y):
            return

        test_x = self.x + new_dir_x * self.speed
        test_y = self.y + new_dir_y * self.speed
        if not self.collides(test_x, test_y, maze):
            self.dir_x = new_dir_x
            self.dir_y = new_dir_y
            if self.dir_x != 0:
                self.y = int(self.y // TILE_SIZE) * TILE_SIZE + TILE_SIZE / 2
            elif self.dir_y != 0:
                self.x = int(self.x // TILE_SIZE) * TILE_SIZE + TILE_SIZE / 2

    def move(self, maze):
        if (self.next_dir_x, self.next_dir_y) != (self.dir_x, self.dir_y):
            self.try_change_direction(self.next_dir_x, self.next_dir_y, maze)

        new_x = self.x + self.dir_x * self.speed
        if not self.collides(new_x, self.y, maze):
            self.x = new_x
        else:
            self.dir_x = 0

        new_y = self.y + self.dir_y * self.speed
        if not self.collides(self.x, new_y, maze):
            self.y = new_y
        else:
            self.dir_y = 0

    def current_tile(self):
        return (int(self.x // TILE_SIZE), int(self.y // TILE_SIZE))

    def draw(self, screen, offset_x, offset_y):
        pygame.draw.circle(screen, YELLOW, (int(self.x) + offset_x, int(self.y) + offset_y), self.radius)

class Ghost:
    def __init__(self, x, y, speed, start_tile):
        self.x = x
        self.y = y
        self.speed = speed
        self.radius = TILE_SIZE // 2 - 2
        self.path = []
        self.target_tile = None
        self.start_tile = start_tile

    def current_tile(self):
        return (int(self.x // TILE_SIZE), int(self.y // TILE_SIZE))

    def update_path(self, target_tile, maze, flee=False, pacman_pos=None):
        start = self.current_tile()
        goal = target_tile

        if flee and pacman_pos:
            max_dist = -1
            best_tile = None
            for y in range(len(maze)):
                for x in range(len(maze[0])):
                    if maze[y][x] == 0:
                        dist = math.hypot(x - pacman_pos[0], y - pacman_pos[1])
                        if dist > max_dist:
                            max_dist = dist
                            best_tile = (x, y)
            goal = best_tile if best_tile else goal

        queue = deque([start])
        came_from = {start: None}

        while queue:
            current = queue.popleft()
            if current == goal:
                break
            for dx, dy in [(1,0), (-1,0), (0,1), (0,-1)]:
                nx, ny = current[0] + dx, current[1] + dy
                if 0 <= ny < len(maze) and 0 <= nx < len(maze[0]) and maze[ny][nx] != 1:
                    if (nx, ny) not in came_from:
                        queue.append((nx, ny))
                        came_from[(nx, ny)] = current

        path = []
        cur = goal
        while cur != start and cur in came_from:
            path.append(cur)
            cur = came_from[cur]
        path.reverse()
        self.path = path
        self.target_tile = self.path[0] if self.path else None

    def move(self):
        if not self.path or not self.target_tile:
            return
        tx = self.target_tile[0] * TILE_SIZE + TILE_SIZE / 2
        ty = self.target_tile[1] * TILE_SIZE + TILE_SIZE / 2
        dx = tx - self.x
        dy = ty - self.y
        dist = math.hypot(dx, dy)
        if dist < self.speed:
            self.x = tx
            self.y = ty
            self.path.pop(0)
            self.target_tile = self.path[0] if self.path else None
        else:
            self.x += self.speed * dx / dist
            self.y += self.speed * dy / dist

    def respawn(self):
        self.x = self.start_tile[0] * TILE_SIZE + TILE_SIZE / 2
        self.y = self.start_tile[1] * TILE_SIZE + TILE_SIZE / 2
        self.path = []
        self.target_tile = None

    def draw(self, screen, offset_x, offset_y):
        pygame.draw.circle(screen, RED, (int(self.x) + offset_x, int(self.y) + offset_y), self.radius)

def draw_maze(screen, maze, offset_x, offset_y, powerup_positions):
    for y, row in enumerate(maze):
        for x, tile in enumerate(row):
            rect = pygame.Rect(x*TILE_SIZE + offset_x, y*TILE_SIZE + offset_y, TILE_SIZE, TILE_SIZE)
            if tile == 1:
                pygame.draw.rect(screen, BLUE, rect)
            elif tile == 2:
                pygame.draw.rect(screen, GREEN, rect)

    for px, py in powerup_positions:
        center_x = px * TILE_SIZE + TILE_SIZE // 2 + offset_x
        center_y = py * TILE_SIZE + TILE_SIZE // 2 + offset_y
        pygame.draw.circle(screen, PURPLE, (center_x, center_y), TILE_SIZE // 4)

def draw_text(screen, text, x, y, color=WHITE):
    img = FONT.render(text, True, color)
    screen.blit(img, (x, y))

def jumpscare_effect(screen):
    center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
    big_radius = SCREEN_HEIGHT // 3

    flash = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    flash.fill(WHITE)
    flash.set_alpha(180)
    screen.blit(flash, (0, 0))

    pygame.draw.circle(screen, RED, center, big_radius)
    eye_radius = big_radius // 8
    pygame.draw.circle(screen, WHITE, (center[0] - big_radius // 3, center[1] - big_radius // 4), eye_radius)
    pygame.draw.circle(screen, WHITE, (center[0] + big_radius // 3, center[1] - big_radius // 4), eye_radius)
    pygame.draw.circle(screen, BLACK, (center[0] - big_radius // 3, center[1] - big_radius // 4), eye_radius // 2)
    pygame.draw.circle(screen, BLACK, (center[0] + big_radius // 3, center[1] - big_radius // 4), eye_radius // 2)

    for i in range(20):
        x = random.randint(0, SCREEN_WIDTH)
        y = random.randint(0, SCREEN_HEIGHT)
        w = random.randint(10, 50)
        h = 2
        glitch_color = (random.randint(150, 255), 0, 0)
        pygame.draw.rect(screen, glitch_color, (x, y, w, h))

def run_level(level):
    level_data = {
        1: (10, 10, 0.3),
        2: (20, 20, 0.6),
        3: (30, 30, 0.9),
        4: (40, 40, 1.2),
        5: (50, 50, 1.4),
    }
    ROWS, COLS, ghost_speed_factor = level_data.get(level, (10, 10, 0.3))

    global TILE_SIZE
    TILE_SIZE = max(min(SCREEN_WIDTH // COLS, SCREEN_HEIGHT // ROWS), 12)
    WIDTH = COLS * TILE_SIZE
    HEIGHT = ROWS * TILE_SIZE

    offset_x = (SCREEN_WIDTH - WIDTH) // 2
    offset_y = (SCREEN_HEIGHT - HEIGHT) // 2

    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.FULLSCREEN)

    maze, exit_tile = generate_maze(ROWS, COLS)

    base_speed = TILE_SIZE * 0.075
    pacman_speed = base_speed if level < 5 else base_speed * 1.2
    ghost_speed = base_speed * ghost_speed_factor

    pacman_speed = min(pacman_speed, 10)
    ghost_speed = min(ghost_speed, 5)

    pacman = Pacman(1 * TILE_SIZE + TILE_SIZE // 2, 1 * TILE_SIZE + TILE_SIZE // 2, pacman_speed)
    ghost_start_tile = (1, 1)
    ghost = Ghost(ghost_start_tile[0] * TILE_SIZE + TILE_SIZE / 2, ghost_start_tile[1] * TILE_SIZE + TILE_SIZE / 2, ghost_speed, ghost_start_tile)

    ghost_spawned = False
    timer = 10 * FPS
    game_over = False
    win = False
    retry_rect = pygame.Rect(SCREEN_WIDTH // 2 - 60, SCREEN_HEIGHT // 2 + 40, 120, 40)
    next_rect = pygame.Rect(SCREEN_WIDTH // 2 - 60, SCREEN_HEIGHT // 2 + 90, 120, 40)
    swipe_start = None

    num_powerups = min(level, 5)
    empty_tiles = [(x, y) for y in range(ROWS) for x in range(COLS)
                   if maze[y][x] == 0 and (x, y) != (1, 1) and (x, y) != exit_tile]
    random.shuffle(empty_tiles)
    powerup_positions = empty_tiles[:num_powerups]
    powerup_active = False
    powerup_timer = 0

    while True:
        screen.fill(BLACK)
        clock.tick(FPS)
        swipe_end = None

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.MOUSEBUTTONDOWN and not game_over:
                swipe_start = pygame.Vector2(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and not game_over:
                if swipe_start is None:
                    continue
                swipe_end = pygame.Vector2(event.pos)
                swipe = swipe_end - swipe_start
                if swipe.length() > 10:
                    if abs(swipe.x) > abs(swipe.y):
                        pacman.next_dir_x, pacman.next_dir_y = (1, 0) if swipe.x > 0 else (-1, 0)
                    else:
                        pacman.next_dir_x, pacman.next_dir_y = (0, 1) if swipe.y > 0 else (0, -1)
            elif event.type == pygame.MOUSEBUTTONDOWN and game_over:
                if retry_rect.collidepoint(event.pos):
                    return level
                if next_rect.collidepoint(event.pos) and win and level < 5:
                    return level + 1

        if not game_over:
            pacman.move(maze)
            px, py = pacman.current_tile()

            if maze[py][px] == 2:
                win = True
                game_over = True

            if (px, py) in powerup_positions:
                powerup_active = True
                powerup_timer = 5 * FPS
                powerup_positions.remove((px, py))

            if not ghost_spawned:
                timer -= 1
                if timer <= 0:
                    ghost_spawned = True

            if ghost_spawned:
                if powerup_active:
                    ghost.update_path(pacman.current_tile(), maze, flee=True, pacman_pos=pacman.current_tile())
                else:
                    ghost.update_path(pacman.current_tile(), maze)
                ghost.move()

                dist = math.hypot(ghost.x - pacman.x, ghost.y - pacman.y)
                if dist < ghost.radius + pacman.radius:
                    if powerup_active:
                        ghost.respawn()
                    else:
                        if scream:
                            scream.play()
                        if scream2:
                            scream2.play()
                        game_over = True

            if powerup_active:
                powerup_timer -= 1
                if powerup_timer <= 0:
                    powerup_active = False

        shake_x, shake_y = 0, 0
        danger_tint = 0
        if ghost_spawned and not game_over:
            dist = math.hypot(ghost.x - pacman.x, ghost.y - pacman.y)
            if dist < TILE_SIZE * 5:
                factor = max(0, (TILE_SIZE * 5 - dist) / (TILE_SIZE * 5))
                shake_x = random.randint(-4, 4) * factor
                shake_y = random.randint(-4, 4) * factor
                danger_tint = int(100 * factor)

        draw_maze(screen, maze, offset_x + shake_x, offset_y + shake_y, powerup_positions)
        pacman.draw(screen, offset_x + shake_x, offset_y + shake_y)
        if ghost_spawned:
            ghost.draw(screen, offset_x + shake_x, offset_y + shake_y)

        if danger_tint > 0:
            red_overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            red_overlay.set_alpha(danger_tint)
            red_overlay.fill((255, 0, 0))
            screen.blit(red_overlay, (0, 0))

        draw_text(screen, f"Level: {level}", 10, 10)
        if not ghost_spawned and not game_over:
            draw_text(screen, f"Ghost spawns in: {timer // FPS}", SCREEN_WIDTH - 220, 10)

        if game_over:
            if win:
                draw_text(screen, "You Win!", SCREEN_WIDTH // 2 - 50, SCREEN_HEIGHT // 2 - 20, GREEN)
                pygame.draw.rect(screen, BLUE, next_rect)
                draw_text(screen, "Next Level", next_rect.x + 10, next_rect.y + 8)
            else:
                draw_text(screen, "Game Over!", SCREEN_WIDTH // 2 - 60, SCREEN_HEIGHT // 2 - 20, RED)
                jumpscare_effect(screen)
                pygame.draw.rect(screen, BLUE, retry_rect)
                draw_text(screen, "Retry", retry_rect.x + 40, retry_rect.y + 8)

        pygame.display.flip()

def main():
    level = 1
    while level <= 5:
        level = run_level(level)
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
