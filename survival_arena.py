import pygame, random, math, sys
pygame.init()

# --- НАСТРОЙКИ ДИСПЛЕЯ ---
RESOLUTIONS   = [(1280, 720), (1600, 900), (1920, 1080)]
DISPLAY_MODES = ["В окне", "Полный экран", "Без рамки"]
res_idx = 2; display_mode = 1
WIDTH, HEIGHT = RESOLUTIONS[res_idx]
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Survival Arena")
clock = pygame.time.Clock()

def apply_display():
    global screen, WIDTH, HEIGHT
    WIDTH, HEIGHT = RESOLUTIONS[res_idx]
    flags = {1: pygame.FULLSCREEN, 2: pygame.NOFRAME}.get(display_mode, 0)
    screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)

# --- АССЕТЫ ---
def load_img(path, size):
    return pygame.transform.scale(pygame.image.load(path).convert_alpha(), size)

PLAYER_W, PLAYER_H = 48, 72
ENEMY_W,  ENEMY_H  = 48, 72

background_img = pygame.transform.scale(pygame.image.load("assets/background.png"), (1920, 1080))
bullet_img     = load_img("assets/bullet.png", (32, 32))
enemy_img      = load_img("assets/enemy_walk.png", (ENEMY_W, ENEMY_H))

_img_LR = load_img("assets/player_L+R.png", (PLAYER_W, PLAYER_H))
player_imgs = {
    "DOWN":  load_img("assets/player_D.png", (PLAYER_W, PLAYER_H)),
    "UP":    load_img("assets/player_U.png", (PLAYER_W, PLAYER_H)),
    "RIGHT": _img_LR,
    "LEFT":  pygame.transform.flip(_img_LR, True, False),
}

# --- ХИТБОКСЫ ---
# Хитбоксы чуть меньше спрайта для честных столкновений
ENEMY_HIT  = (8, 8, 32, 56) # x, y, w, h внутри спрайта
PLAYER_HIT = (8, 8, 32, 56)


def enemy_rect(e):  return pygame.Rect(e[0]+ENEMY_HIT[0],  e[1]+ENEMY_HIT[1],  ENEMY_HIT[2],  ENEMY_HIT[3])
def player_rect(px, py): return pygame.Rect(px+PLAYER_HIT[0], py+PLAYER_HIT[1], PLAYER_HIT[2], PLAYER_HIT[3])

# --- ШРИФТЫ ---
font_big   = pygame.font.SysFont(None, 72)
font_mid   = pygame.font.SysFont(None, 52)
font_small = pygame.font.SysFont(None, 38)

# --- СОСТОЯНИЯ ---
MENU, GAME, GAME_OVER, SETTINGS = 0, 1, 2, 3
game_state = MENU

# --- КОНСТАНТЫ ГЕЙМПЛЕЯ ---
PLAYER_SPEED = 6
BULLET_SPEED = 18
BULLET_SIZE  = 32

# --- ПЕРКИ ---
PERK_SHIELD = "shield"       # поглощает одно касание врага
PERK_DOUBLE = "double_shot"  # двойной выстрел
PERK_SLOW   = "slow_enemies" # замедляет врагов на 60%
PERK_DURATION = {PERK_SHIELD: 8000, PERK_DOUBLE: 10000, PERK_SLOW: 8000}
PERK_COLORS   = {PERK_SHIELD: (80,160,255), PERK_DOUBLE: (255,220,50), PERK_SLOW: (180,80,255)}
PERK_LABELS   = {PERK_SHIELD: "SHIELD",     PERK_DOUBLE: "x2 SHOT",    PERK_SLOW: "SLOW"}

# --- НАПРАВЛЕНИЯ ---
DIRECTIONS     = {"UP":(0,-1), "DOWN":(0,1), "LEFT":(-1,0), "RIGHT":(1,0)}
BULLET_OFFSETS = {"UP":(6,0), "DOWN":(6,26), "LEFT":(2,20), "RIGHT":(12,20)}
DOUBLE_PERP    = {"UP":(-10,0), "DOWN":(10,0), "LEFT":(0,-10), "RIGHT":(0,10)}

# --- ИГРОВЫЕ ПЕРЕМЕННЫЕ ---
survival_time = 0.0
player_x = player_y = 0.0
bullets = []; enemies = []; particles = []; field_perks = []
active_perks = {}
score = 0; last_direction = "DOWN"
enemy_spawn_timer = 0; last_score_check = 0

def reset_game():
    global survival_time, player_x, player_y, bullets, enemies
    global score, last_direction, enemy_spawn_timer, last_score_check
    global particles, field_perks, active_perks
    survival_time = 0.0
    player_x = WIDTH//2 - PLAYER_W//2
    player_y = HEIGHT//2 - PLAYER_H//2
    bullets=[]; enemies=[]; particles=[]; field_perks=[]; active_perks={}
    score=0; last_direction="DOWN"; enemy_spawn_timer=0; last_score_check=0

reset_game()

# --- МЕНЮ ---
menu_items     = ["ИГРАТЬ", "НАСТРОЙКИ", "ВЫХОД"]
settings_items = ["Разрешение", "Режим экрана", "Назад"]
menu_sel = 0; settings_sel = 0

# Координаты пунктов меню — используются и при отрисовке, и при обработке мыши
def menu_item_y(i):     return HEIGHT//2 - 10 + i*80
def settings_item_y(i): return HEIGHT//2 - 60 + i*80

# Координаты кнопок на экране Game Over
GO_BUTTONS = ["В МЕНЮ", "ВЫХОД"]
def go_btn_y(i): return HEIGHT//2 + 160 + i*65

# --- УТИЛИТЫ ---
def normalize(dx, dy):
    d = math.hypot(dx, dy)
    return (dx/d, dy/d) if d else (0,0)

def draw_centered(surf, text, font, color, cx, cy):
    s = font.render(text, True, color)
    surf.blit(s, s.get_rect(center=(cx, cy)))

def draw_overlay(surf, alpha=160):
    # Полупрозрачный чёрный фон для меню
    ov = pygame.Surface((WIDTH, HEIGHT)); ov.set_alpha(alpha); ov.fill((0,0,0))
    surf.blit(ov, (0,0))

def get_bg():
    return pygame.transform.scale(background_img, (WIDTH, HEIGHT))

# --- ЧАСТИЦЫ (взрыв при смерти врага) ---
def spawn_particles(x, y):
    for _ in range(12):
        a = random.uniform(0, 2*math.pi); sp = random.uniform(2,7); li = random.randint(20,45)
        particles.append([x, y, math.cos(a)*sp, math.sin(a)*sp, li, li,
                          random.choice([(255,80,0),(255,200,0),(255,50,50)])])

def update_particles():
    for p in particles: p[0]+=p[2]; p[1]+=p[3]; p[4]-=1
    particles[:] = [p for p in particles if p[4]>0]

def draw_particles(surf):
    for p in particles:
        pygame.draw.circle(surf, p[6], (int(p[0]),int(p[1])), max(2, int(5*p[4]/p[5])))

# --- ПЕРКИ НА ПОЛЕ ---
def draw_field_perks(surf):
    for fp in field_perks:
        fp[3] += 1
        cx, cy = int(fp[0]), int(fp[1] + math.sin(fp[3]*0.08)*5)
        pygame.draw.circle(surf, PERK_COLORS[fp[2]], (cx,cy), 22)
        pygame.draw.circle(surf, (255,255,255), (cx,cy), 22, 2)
        s = font_small.render(PERK_LABELS[fp[2]], True, (10,10,10))
        surf.blit(s, s.get_rect(center=(cx,cy)))

# --- HUD перков (правый верхний угол) ---
def draw_perk_hud(surf):
    y = 20
    for perk, rem in active_perks.items():
        s = font_small.render(f"{PERK_LABELS[perk]} {rem/1000:.1f}s", True, PERK_COLORS[perk])
        surf.blit(s, s.get_rect(topright=(WIDTH-20, y))); y += 36

# --- СТРЕЛЬБА ---
def fire(direction):
    ox, oy = BULLET_OFFSETS.get(direction, (6,20))
    bx, by = player_x+ox, player_y+oy
    dx, dy = DIRECTIONS[direction]
    bullets.append([float(bx), float(by), float(dx), float(dy)])
    if PERK_DOUBLE in active_perks:  # вторая пуля сбоку
        px2, py2 = DOUBLE_PERP.get(direction, (0,0))
        bullets.append([float(bx+px2*2), float(by+py2*2), float(dx), float(dy)])

def keys_to_dir(keys):
    if keys[pygame.K_w]: return "UP"
    if keys[pygame.K_s]: return "DOWN"
    if keys[pygame.K_a]: return "LEFT"
    if keys[pygame.K_d]: return "RIGHT"
    return None

# --- ГЛАВНЫЙ ЦИКЛ ---
running = True
while running:
    dt = clock.tick(60)

    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False

        if event.type == pygame.KEYDOWN:
            if game_state == MENU:
                if   event.key == pygame.K_ESCAPE: running = False
                elif event.key in (pygame.K_UP,   pygame.K_w): menu_sel = (menu_sel-1) % len(menu_items)
                elif event.key in (pygame.K_DOWN, pygame.K_s): menu_sel = (menu_sel+1) % len(menu_items)
                elif event.key == pygame.K_RETURN:
                    if   menu_sel==0: reset_game(); game_state=GAME; pygame.mouse.set_visible(False)
                    elif menu_sel==1: game_state=SETTINGS; settings_sel=0
                    elif menu_sel==2: running=False

            elif game_state == SETTINGS:
                if   event.key == pygame.K_ESCAPE: game_state=MENU
                elif event.key in (pygame.K_UP,   pygame.K_w): settings_sel=(settings_sel-1)%len(settings_items)
                elif event.key in (pygame.K_DOWN, pygame.K_s): settings_sel=(settings_sel+1)%len(settings_items)
                elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                    d = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                    if settings_sel==0: res_idx=(res_idx+d)%len(RESOLUTIONS); apply_display()
                    elif settings_sel==1: display_mode=(display_mode+d)%len(DISPLAY_MODES); apply_display()
                elif event.key==pygame.K_RETURN:
                    if settings_sel==2: game_state=MENU

            elif game_state == GAME:
                if   event.key == pygame.K_ESCAPE: game_state=GAME_OVER; pygame.mouse.set_visible(True)
                elif event.key == pygame.K_SPACE:  fire(last_direction)

            elif game_state == GAME_OVER:
                if   event.key == pygame.K_ESCAPE:  running=False
                elif event.key == pygame.K_RETURN:  game_state=MENU; pygame.mouse.set_visible(True)

        if event.type == pygame.MOUSEMOTION:
            mx, my = event.pos
            if game_state == MENU:
                for i in range(len(menu_items)):
                    if abs(my - menu_item_y(i)) < 30: menu_sel = i
            elif game_state == SETTINGS:
                for i in range(len(settings_items)):
                    if abs(my - settings_item_y(i)) < 30: settings_sel = i

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if game_state == MENU:
                for i in range(len(menu_items)):
                    if abs(my-menu_item_y(i))<30 and abs(mx-WIDTH//2)<200:
                        menu_sel=i
                        if   i==0: reset_game(); game_state=GAME; pygame.mouse.set_visible(False)
                        elif i==1: game_state=SETTINGS; settings_sel=0
                        elif i==2: running=False
                        break
            elif game_state == SETTINGS:
                for i, item in enumerate(settings_items):
                    if abs(my-settings_item_y(i))<30 and abs(mx-WIDTH//2)<250:
                        settings_sel=i
                        if   item=="Назад": game_state=MENU
                        elif item=="Разрешение": res_idx=(res_idx+1)%len(RESOLUTIONS); apply_display()
                        elif item=="Режим экрана": display_mode=(display_mode+1)%len(DISPLAY_MODES); apply_display()
                        break
            elif game_state == GAME_OVER:
                for i, btn in enumerate(GO_BUTTONS):
                    if abs(my-go_btn_y(i))<30 and abs(mx-WIDTH//2)<200:
                        if btn=="В МЕНЮ": game_state=MENU
                        else: running=False
                        break

    # --- ИГРОВАЯ ЛОГИКА ---
    if game_state == GAME:
        keys = pygame.key.get_pressed()
        dir_k = keys_to_dir(keys)
        if dir_k:
            last_direction = dir_k
            if not keys[pygame.K_LCTRL]:  # CTRL — только прицел, без движения
                nx, ny = normalize(*DIRECTIONS[dir_k])
                player_x = max(0, min(WIDTH-PLAYER_W,  player_x + nx*PLAYER_SPEED))
                player_y = max(0, min(HEIGHT-PLAYER_H, player_y + ny*PLAYER_SPEED))

        survival_time     += dt/1000
        enemy_spawn_timer += dt

        slow    = 0.4 if PERK_SLOW in active_perks else 1.0
        e_speed = (1.5 + survival_time*0.025) * slow   # скорость врагов растёт со временем
        e_delay = max(400, 1500 - int(survival_time*12)) # интервал спауна сокращается

        if enemy_spawn_timer >= e_delay:
            side = random.randint(0,3)
            ex,ey = [(random.randint(0,WIDTH),-ENEMY_H),
                     (random.randint(0,WIDTH),HEIGHT),
                     (-ENEMY_W,random.randint(0,HEIGHT)),
                     (WIDTH,random.randint(0,HEIGHT))][side]
            enemies.append([float(ex),float(ey)]); enemy_spawn_timer=0

        # Движение пуль
        for b in bullets: b[0]+=b[2]*BULLET_SPEED; b[1]+=b[3]*BULLET_SPEED
        bullets[:] = [b for b in bullets if 0<=b[0]<=WIDTH and 0<=b[1]<=HEIGHT]

        # Движение врагов к игроку + расталкивание
        px_c = player_x+PLAYER_W/2; py_c = player_y+PLAYER_H/2
        for i, e in enumerate(enemies):
            nx, ny = normalize(px_c-e[0], py_c-e[1])
            sx=sy=0.0
            for j, o in enumerate(enemies):
                if i==j: continue
                ddx=e[0]-o[0]; ddy=e[1]-o[1]; dist=math.hypot(ddx,ddy)
                if 0<dist<60: sx+=ddx/dist*(60-dist)*0.15; sy+=ddy/dist*(60-dist)*0.15
            e[0]+=nx*e_speed+sx; e[1]+=ny*e_speed+sy

        pr = player_rect(player_x, player_y)

        # Столкновение игрока с врагом
        for e in enemies[:]:
            if pr.colliderect(enemy_rect(e)):
                if PERK_SHIELD in active_perks:
                    del active_perks[PERK_SHIELD]; spawn_particles(e[0]+35,e[1]+45); enemies.remove(e)
                else:
                    game_state=GAME_OVER; pygame.mouse.set_visible(True)
                break

        # Попадания пуль
        b_rem=set(); e_rem=set()
        for bi,b in enumerate(bullets):
            if bi in b_rem: continue
            br=pygame.Rect(b[0],b[1],BULLET_SIZE,BULLET_SIZE)
            for ei,e in enumerate(enemies):
                if ei in e_rem: continue
                if br.colliderect(enemy_rect(e)):
                    b_rem.add(bi); e_rem.add(ei); score+=1; spawn_particles(e[0]+35,e[1]+45); break
        bullets[:] = [b for i,b in enumerate(bullets) if i not in b_rem]
        enemies[:] = [e for i,e in enumerate(enemies) if i not in e_rem]

        # Спавн перка каждые 10 убийств
        if score!=last_score_check and score%10==0:
            last_score_check=score
            field_perks.append([random.randint(80,WIDTH-80), random.randint(80,HEIGHT-80),
                                 random.choice([PERK_SHIELD,PERK_DOUBLE,PERK_SLOW]), 0])

        # Подбор перков
        for fp in field_perks[:]:
            if pr.colliderect(pygame.Rect(fp[0]-22,fp[1]-22,44,44)):
                active_perks[fp[2]]=PERK_DURATION[fp[2]]; field_perks.remove(fp)

        # Таймеры активных перков
        for perk in list(active_perks):
            active_perks[perk]-=dt
            if active_perks[perk]<=0: del active_perks[perk]

        update_particles()

    # --- ОТРИСОВКА ---
    screen.blit(get_bg(), (0,0))

    if game_state == MENU:
        pygame.mouse.set_visible(True)
        draw_overlay(screen)
        draw_centered(screen, "SURVIVAL ARENA", font_big, (255,80,60), WIDTH//2, HEIGHT//2-100)
        for i, item in enumerate(menu_items):
            draw_centered(screen, item, font_mid,
                          (255,220,50) if i==menu_sel else (200,200,200),
                          WIDTH//2, menu_item_y(i))

    elif game_state == SETTINGS:
        pygame.mouse.set_visible(True)
        draw_overlay(screen)
        draw_centered(screen, "НАСТРОЙКИ", font_big, (255,220,50), WIDTH//2, HEIGHT//2-140)
        for i, item in enumerate(settings_items):
            iy  = settings_item_y(i)
            col = (255,220,50) if i==settings_sel else (200,200,200)
            if item=="Разрешение":
                w,h = RESOLUTIONS[res_idx]
                draw_centered(screen, f"Разрешение:  < {w}x{h} >", font_mid, col, WIDTH//2, iy)
            elif item=="Режим экрана":
                draw_centered(screen, f"Экран:  < {DISPLAY_MODES[display_mode]} >", font_mid, col, WIDTH//2, iy)
            else:
                draw_centered(screen, item, font_mid, col, WIDTH//2, iy)

    elif game_state == GAME:
        if PERK_SHIELD in active_perks:  # аура щита
            pulse = int(180+60*math.sin(pygame.time.get_ticks()*0.01))
            aura  = pygame.Surface((PLAYER_W+40,PLAYER_H+40), pygame.SRCALPHA)
            pygame.draw.ellipse(aura, (80,160,255,pulse//3), (0,0,PLAYER_W+40,PLAYER_H+40))
            screen.blit(aura, (player_x-20, player_y-20))
        screen.blit(player_imgs[last_direction], (int(player_x),int(player_y)))
        for b in bullets: screen.blit(bullet_img, (int(b[0]),int(b[1])))
        for e in enemies: screen.blit(enemy_img,  (int(e[0]),int(e[1])))
        draw_particles(screen); draw_field_perks(screen)
        screen.blit(font_mid.render(f"Счёт: {score}",                True,(255,255,255)), (20,20))
        screen.blit(font_mid.render(f"Время: {int(survival_time)}с", True,(255,255,255)), (20,72))
        draw_perk_hud(screen)

    elif game_state == GAME_OVER:
        pygame.mouse.set_visible(True)
        draw_overlay(screen)
        cx = WIDTH//2; top = HEIGHT//2 - 120
        draw_centered(screen, "ИГРА ОКОНЧЕНА",              font_big,   (220,40,40),    cx, top)
        draw_centered(screen, f"Счёт: {score}",             font_mid,   (255,255,255),  cx, top+90)
        draw_centered(screen, f"Время: {int(survival_time)}с", font_mid,(255,255,255),  cx, top+150)
        mx_c, my_c = pygame.mouse.get_pos()
        for i, btn in enumerate(GO_BUTTONS):
            by_ = go_btn_y(i)
            hov = abs(my_c-by_)<30
            draw_centered(screen, btn, font_mid,
                          (255,220,50) if hov else (200,200,200), cx, by_)

    pygame.display.flip()

pygame.quit(); sys.exit()