import pygame
import random
import math
from PIL import Image, ImageSequence

pygame.init()

screen = pygame.display.set_mode((600, 550))
pygame.display.set_caption("hello pygame")
clock = pygame.time.Clock()

# ---------------- explosion settings ----------------
EXPLOSION_GIF = "output-onlinegiftools.gif"
EXPLOSION_SCALE = 0.8      # size multiplier (can be a float, e.g. 0.5)
EXPLOSION_SPEED = 2        # animation speed multiplier


def load_gif_frames(path, scale=1):
    gif = Image.open(path)
    frames, durations = [], []
    for f in ImageSequence.Iterator(gif):
        durations.append(f.info.get("duration", 50) or 50)
        rgba = f.convert("RGBA")
        surf = pygame.image.frombytes(rgba.tobytes(), rgba.size, "RGBA").convert_alpha()
        surf = pygame.transform.scale(
            surf, (int(rgba.width * scale), int(rgba.height * scale))
        )
        frames.append(surf)
    return frames, durations


explosion_frames, explosion_durations = load_gif_frames(EXPLOSION_GIF, EXPLOSION_SCALE)

# The GIF is a seamless loop: it holds a fade-out (frames 0-5) followed by a
# fresh burst (frames 7-16). Reorder so ONE explosion plays once:
# burst grows (7...end) then fades (0...5). Frame 6 is blank, so it's skipped.
EXPLOSION_BURST_START = 7
EXPLOSION_FADE_END = 5


def arrange(items):
    return items[EXPLOSION_BURST_START:] + items[:EXPLOSION_FADE_END + 1]


explosion_frames = arrange(explosion_frames)
explosion_durations = arrange(explosion_durations)

# small blast for explosive bullets (same GIF, scaled to the blast diameter)
BLAST_RADIUS = 100          # ~2 enemy sizes
gif_width = Image.open(EXPLOSION_GIF).width
blast_frames, blast_durations = load_gif_frames(
    EXPLOSION_GIF, 2 * BLAST_RADIUS / gif_width
)
blast_frames = arrange(blast_frames)
blast_durations = arrange(blast_durations)

# images
player_img = pygame.image.load("player.png").convert_alpha()
enemy_img = pygame.image.load("enemy.png").convert_alpha()
bullet_img = pygame.image.load("bullet.png").convert_alpha()
dead_img = pygame.image.load("dead_enemy.png").convert_alpha()
car_img = pygame.image.load("car.png").convert_alpha()
bg_img = pygame.image.load("bg.png").convert()

# resize
player_img = pygame.transform.scale(player_img, (90, 140))
enemy_img = pygame.transform.scale(enemy_img, (70, 50))
bullet_img = pygame.transform.scale(bullet_img, (5, 8))
dead_img = pygame.transform.scale(dead_img, (70, 50))
dead_img.set_alpha(179)   # 70% opacity (255 * 0.7 ≈ 179)
car_img = pygame.transform.scale(car_img, (90, 130))
bg_img = pygame.transform.scale(bg_img, (600, 550))

# masks
player_mask = pygame.mask.from_surface(player_img, 254)
enemy_mask = pygame.mask.from_surface(enemy_img, 254)
bullet_mask = pygame.mask.from_surface(bullet_img, 254)

# enemy bullets: flipped + red-tinted copy of the player's bullet
enemy_bullet_img = pygame.transform.flip(bullet_img, False, True)
enemy_bullet_img.fill((255, 80, 80), special_flags=pygame.BLEND_RGB_MULT)
enemy_bullet_mask = pygame.mask.from_surface(enemy_bullet_img, 254)

# fonts
font = pygame.font.SysFont("JetBrains Mono Bold", 36)
big_font = pygame.font.SysFont("JetBrains Mono ExtraBold", 60)
small_font = pygame.font.SysFont("JetBrains Mono Bold", 28)
upgrade_text = small_font.render("Upgrade: Explosive bullets", True, "yellow")

# danger zone (extra 50 px at the bottom)
DANGER_Y = 500
danger_rect = pygame.Rect(0, DANGER_Y, 600, 50)
danger_text = font.render("DANGER ZONE", True, "black")
danger_text_rect = danger_text.get_rect(center=danger_rect.center)

# player
player = pygame.Rect(250, 400, 90, 140)
speed = 2

# enemies
NUM_ENEMIES = 10


def make_enemies():
    # random x, staggered above the screen so they don't all arrive at once
    return [
        pygame.Rect(random.randint(0, 570), -30 - i * 50, 30, 30)
        for i in range(NUM_ENEMIES)
    ]


enemies = make_enemies()

enemy_speed = [1] * NUM_ENEMIES
dead_enemies = []

# bullets
bullets = []
bullet_speed = 8

# enemy bullets
enemy_bullets = []
ENEMY_BULLET_SPEED = 5
ENEMY_SHOOT_CHANCE = 0.008   # per enemy, per frame (~once every 2 s)

# car
car_x = random.randint(100, 500)
car_y = random.randint(-280, -100)

car_angle = 0
car_speed = 2

car_turn_timer = 0
car_turn_delay = random.randint(30, 90)

car_rect = pygame.Rect(0, 0, 180, 280)

# car explosion state
car_visible = True
exploding = False
explosion_pos = (0, 0)
explosion_frame = 0
explosion_frame_start = 0


def reset_car():
    global car_x, car_y, car_angle, car_turn_timer, car_turn_delay
    global car_visible, exploding
    car_x = random.randint(100, 500)
    car_y = -280
    car_angle = 0
    car_turn_timer = 0
    car_turn_delay = random.randint(30, 90)
    car_visible = True
    exploding = False


# game stats
score = 0
backup = 100

# explosive bullets upgrade
EXPLOSIVE_SCORE = 51
UPGRADE_TEXT_MS = 4000
upgrade_start = None
blasts = []


def kill_enemy(i):
    # kills enemy i: leaves a corpse, spawns a replacement, +1 score, +1 backup
    global score, backup, speed
    dead_enemies.append(enemies[i].copy())
    enemies.pop(i)
    enemy_speed.pop(i)

    enemies.append(pygame.Rect(random.randint(0, 570), -30, 30, 30))
    enemy_speed.append(1)

    score += 1
    backup += 1

    if score % 5 == 0:
        speed += 1


game_over = False
game_started = False
start_time = pygame.time.get_ticks()

get_ready = big_font.render("GET READY", True, "blue")

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:

            # shoot
            if event.key == pygame.K_SPACE and not game_over and game_started:
                bullets.append(
                    pygame.Rect(player.centerx - 5, player.top, 10, 20)
                )

            # restart
            if event.key == pygame.K_SPACE and game_over:
                player.topleft = (250, 400)
                speed = 3

                enemies = make_enemies()

                enemy_speed = [1] * NUM_ENEMIES
                dead_enemies = []
                bullets = []
                enemy_bullets = []

                # reset car
                reset_car()

                score = 0
                backup = 100
                upgrade_start = None
                blasts = []

                game_over = False
                game_started = False
                start_time = pygame.time.get_ticks()

    screen.blit(bg_img, (0, 0))
    pygame.draw.rect(screen, "blue", danger_rect)

    if not game_over:

        if pygame.time.get_ticks() - start_time >= 3000:
            game_started = True

        if game_started:
            keys = pygame.key.get_pressed()

            # player movement
            if keys[pygame.K_LEFT] and player.x > -20:
                player.x -= speed

            if keys[pygame.K_RIGHT] and player.x < 570:
                player.x += speed

            if keys[pygame.K_UP] and player.y > 0:
                player.y -= speed

            if keys[pygame.K_DOWN] and player.y < 450:
                player.y += speed

            # move dead bodies
            for dead_enemy in dead_enemies:
                dead_enemy.y += 1

            # move enemies
            for i, enemy in enumerate(enemies):
                enemy.y += enemy_speed[i]

                # enemy reaches the danger zone
                if enemy.top >= DANGER_Y:
                    backup -= 1

                    enemy.y = -30
                    enemy.x = random.randint(0, 570)

                    if backup <= 0:
                        backup = 0
                        game_over = True
                        break

            # enemies shoot
            for enemy in enemies:
                if 0 < enemy.y < DANGER_Y - 100 and random.random() < ENEMY_SHOOT_CHANCE:
                    enemy_bullets.append(pygame.Rect(enemy.x + 33, enemy.y + 50, 5, 8))

            # move enemy bullets / hit player (-1 backup)
            for eb in enemy_bullets[:]:
                eb.y += ENEMY_BULLET_SPEED

                if eb.top > 550:
                    enemy_bullets.remove(eb)
                    continue

                offset = (eb.x - player.x, eb.y - player.y)
                if player_mask.overlap(enemy_bullet_mask, offset):
                    enemy_bullets.remove(eb)
                    backup -= 1

                    if backup <= 0:
                        backup = 0
                        game_over = True

            # move bullets
            for bullet in bullets[:]:
                bullet.y -= bullet_speed

                if bullet.bottom < 0:
                    bullets.remove(bullet)

            # bullet-enemy collision
            for bullet in bullets[:]:
                for i, enemy in enumerate(enemies[:]):

                    offset = (
                        bullet.x - enemy.x,
                        bullet.y - enemy.y
                    )

                    if enemy_mask.overlap(bullet_mask, offset):

                        bullets.remove(bullet)

                        if score >= EXPLOSIVE_SCORE:
                            # explosive bullet: blast kills every enemy nearby
                            # (enemy sprite is 70x50, so its center is +35, +25)
                            cx, cy = enemy.x + 35, enemy.y + 25
                            blasts.append({
                                "pos": (cx, cy),
                                "frame": 0,
                                "start": pygame.time.get_ticks()
                            })
                            victims = [
                                j for j, other in enumerate(enemies)
                                if other.y + 50 > 0
                                and math.hypot(other.x + 35 - cx, other.y + 25 - cy) <= BLAST_RADIUS
                            ]
                        else:
                            victims = [i]

                        # highest index first so earlier indices stay valid
                        for j in sorted(victims, reverse=True):
                            kill_enemy(j)

                        break

            # player-enemy collision
            for i, enemy in enumerate(enemies[:]):

                offset = (
                    enemy.x - player.x,
                    enemy.y - player.y
                )

                if player_mask.overlap(enemy_mask, offset):

                    dead_enemies.append(enemy.copy())

                    enemies.pop(i)
                    enemy_speed.pop(i)

                    enemies.append(
                        pygame.Rect(random.randint(0, 570), -30, 30, 30)
                    )
                    enemy_speed.append(1)

            # car movement (frozen while exploding)
            if not exploding:
                car_turn_timer += 1

                # small random steering: 10 degrees
                if car_turn_timer >= car_turn_delay:
                    car_angle += math.radians(random.choice([-10, 10]))

                    # limit steering angle
                    car_angle = max(
                        math.radians(-35),
                        min(math.radians(35), car_angle)
                    )

                    car_turn_timer = 0
                    car_turn_delay = random.randint(30, 90)

                # always move downwards
                car_x += math.sin(car_angle) * car_speed
                car_y += math.cos(car_angle) * car_speed

                # horizontal wrap
                if car_x < -100:
                    car_x = 700
                elif car_x > 700:
                    car_x = -100

                # respawn after leaving bottom
                if car_y > 600:
                    reset_car()

                car_rect.center = (round(car_x), round(car_y))

                # bullet-car collision (mask of the rotated car)
                rotated_car = pygame.transform.rotate(
                    car_img, -math.degrees(car_angle)
                )
                rotated_rect = rotated_car.get_rect(center=car_rect.center)
                car_mask = pygame.mask.from_surface(rotated_car, 128)

                car_hit = False

                for bullet in bullets[:]:
                    offset = (bullet.x - rotated_rect.x, bullet.y - rotated_rect.y)

                    if car_mask.overlap(bullet_mask, offset):
                        bullets.remove(bullet)
                        car_hit = True
                        break

                # enemy bullets can blow up the car too
                if not car_hit:
                    for eb in enemy_bullets[:]:
                        offset = (eb.x - rotated_rect.x, eb.y - rotated_rect.y)

                        if car_mask.overlap(enemy_bullet_mask, offset):
                            enemy_bullets.remove(eb)
                            car_hit = True
                            break

                if car_hit:
                    exploding = True
                    explosion_frame = 0
                    explosion_frame_start = pygame.time.get_ticks()
                    explosion_pos = car_rect.center

            # advance explosion animation
            if exploding:
                now = pygame.time.get_ticks()
                frame_time = explosion_durations[explosion_frame] / EXPLOSION_SPEED

                if now - explosion_frame_start >= frame_time:
                    explosion_frame += 1
                    explosion_frame_start = now

                # car vanishes while the fireball is big
                if explosion_frame >= len(explosion_frames) // 3:
                    car_visible = False

                # explosion finished -> new car comes in
                if explosion_frame >= len(explosion_frames):
                    reset_car()

    # draw dead bodies first
    for enemy in dead_enemies:
        screen.blit(dead_img, enemy)

    # living enemies
    for enemy in enemies:
        screen.blit(enemy_img, enemy)

    # car
    if car_visible:
        rotated_car = pygame.transform.rotate(
            car_img,
            -math.degrees(car_angle)
        )
        rotated_rect = rotated_car.get_rect(center=car_rect.center)
        screen.blit(rotated_car, rotated_rect)

    # explosion (on top of the car)
    if exploding and explosion_frame < len(explosion_frames):
        frame = explosion_frames[explosion_frame]
        screen.blit(frame, frame.get_rect(center=explosion_pos))

    # explosive-bullet blasts
    for blast in blasts[:]:
        now = pygame.time.get_ticks()
        if now - blast["start"] >= blast_durations[blast["frame"]] / EXPLOSION_SPEED:
            blast["frame"] += 1
            blast["start"] = now

        if blast["frame"] >= len(blast_frames):
            blasts.remove(blast)
            continue

        blast_img = blast_frames[blast["frame"]]
        screen.blit(blast_img, blast_img.get_rect(center=blast["pos"]))

    # danger zone text overlay
    screen.blit(danger_text, danger_text_rect)

    # player
    screen.blit(player_img, player)

    # bullets
    for bullet in bullets:
        screen.blit(bullet_img, bullet)

    # enemy bullets
    for eb in enemy_bullets:
        screen.blit(enemy_bullet_img, eb)

    # score
    score_text = font.render(f"Score: {score}", True, "white")
    screen.blit(score_text, (10, 10))

    # backup
    backup_text = font.render(f"Backup: {backup}", True, "red")
    screen.blit(backup_text, (10, 50))

    # get ready
    if not game_started and not game_over:
        screen.blit(get_ready, (160, 200))

    # achievement / upgrade message
    if score >= EXPLOSIVE_SCORE and upgrade_start is None:
        upgrade_start = pygame.time.get_ticks()

    if upgrade_start is not None:
        # shown for 4 seconds, then disappears for good
        if pygame.time.get_ticks() - upgrade_start < UPGRADE_TEXT_MS:
            screen.blit(upgrade_text, (10, 90))
    elif score >= 10:
        ten_text = font.render("GREAT JOB!", True, "white")
        screen.blit(ten_text, (10, 90))

    # game over
    if game_over:
        game_over_text = big_font.render("GAME OVER", True, "red")
        restart_text = font.render("[SPACE] to restart", True, "white")

        screen.blit(game_over_text, (150, 180))
        screen.blit(restart_text, (200, 255))

    pygame.display.update()
    clock.tick(60)
    pygame.display.flip()

pygame.quit()
