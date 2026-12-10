import asyncio
from dataclasses import dataclass

import pygame as pg

WIDTH, HEIGHT = 960, 540
FLOOR, END = 411, 3030
TOUCH = [
    ("<", pg.Rect(22, 454, 66, 66)),
    (">", pg.Rect(102, 454, 66, 66)),
    ("UP", pg.Rect(638, 454, 66, 66)),
    ("HIT", pg.Rect(716, 454, 66, 66)),
    ("ART", pg.Rect(794, 454, 66, 66)),
    ("TAG", pg.Rect(872, 454, 66, 66)),
]


@dataclass(frozen=True)
class Ranger:
    name: str
    color: str
    reach: int
    damage: int
    recovery: float
    art: str
    art_reach: int
    art_damage: int


TEAM = (
    Ranger("RED", "#ff5366", 92, 24, .29, "SOLAR CLEAVE", 190, 70),
    Ranger("BLUE", "#52c9ff", 192, 16, .34, "GLACIER LANCE", 500, 56),
    Ranger("YELLOW", "#ffe06e", 57, 19, .19, "THUNDER RING", 226, 64),
)


@dataclass
class Enemy:
    x: float
    hp: int
    boss: bool = False
    timer: float = .45
    intent: float = 0
    direction: int = -1
    flash: float = 0
    stun: float = 0

    @property
    def rect(self):
        w, h = (102, 116) if self.boss else (42, 53)
        return pg.Rect(self.x - w / 2, FLOOR - h, w, h)


class Game:
    def __init__(self):
        self.x, self.y, self.vy = 100, FLOOR, 0
        self.hp, self.energy, self.selected = 100, 35, 0
        self.direction = 1
        self.combo = self.best = 0
        self.combo_time = self.recovery = self.safe = 0
        self.camera = 0
        self.arena = False
        self.enemies = [Enemy(x, 46) for x in (370, 650, 840, 1160, 1450, 1650, 1910)]
        self.boss = Enemy(2780, 290, True)
        self.effects = []
        self.state = "ready"

    @property
    def ranger(self):
        return TEAM[self.selected]

    @property
    def rect(self):
        return pg.Rect(self.x - 16, self.y - 60, 32, 60)

    def strike(self, art=False):
        if self.recovery > 0 or (art and self.energy < 35):
            return
        ranger = self.ranger
        reach = ranger.art_reach if art else ranger.reach
        self.recovery = .56 if art else ranger.recovery
        if art:
            self.energy -= 35
            self.safe = max(self.safe, .28)
        wide = art and ranger.name == "YELLOW"
        left = self.x - reach if wide or self.direction < 0 else self.x - 6
        hit = pg.Rect(left, self.y - (94 if art else 61),
                      2 * reach if wide else reach + 6, 101 if art else 64)
        self.effects.append((hit, ranger.color, .24 if art else .13, art))
        targets = self.enemies + ([self.boss] if self.arena else [])
        for enemy in targets:
            if enemy.hp <= 0 or not hit.colliderect(enemy.rect):
                continue
            self.combo += 1
            self.best = max(self.best, self.combo)
            self.combo_time = 1.85
            damage = ranger.art_damage if art else ranger.damage
            enemy.hp -= damage + min(self.combo - 1, 8) * 2
            enemy.flash = .15
            if not art:
                self.energy = min(100, self.energy + 9)
            if art and ranger.name == "BLUE":
                enemy.stun = 1.0
                enemy.intent = 0
            if not enemy.boss:
                enemy.x += self.direction * (35 if art else 19)
                if enemy.hp <= 0:
                    self.hp = min(100, self.hp + 6)

    def attack_zone(self, enemy):
        if enemy.boss and enemy.hp <= 145:
            return pg.Rect(enemy.x - 225, FLOOR - 42, 450, 42)
        reach = 144 if enemy.boss else 59
        x = enemy.x - reach if enemy.direction < 0 else enemy.x
        return pg.Rect(x, FLOOR - (73 if enemy.boss else 52), reach, 73 if enemy.boss else 52)

    def update(self, dt, held, pressed):
        if self.state != "play":
            return
        self.safe = max(0, self.safe - dt)
        self.recovery = max(0, self.recovery - dt)
        self.combo_time -= dt
        if self.combo_time <= 0:
            self.combo = 0
        self.effects = [(r, c, t - dt, a) for r, c, t, a in self.effects if t > dt]
        for idx in range(len(TEAM)):
            if str(idx + 1) in pressed:
                self.selected = idx
        if "TAG" in pressed:
            self.selected = (self.selected + 1) % len(TEAM)
        movement = int(">" in held) - int("<" in held)
        if movement:
            self.direction = movement
        self.x = max(24, min(END - 25, self.x + movement * 310 * dt))
        if "UP" in pressed and self.y >= FLOOR:
            self.vy = -575
        self.vy += 1510 * dt
        self.y = min(FLOOR, self.y + self.vy * dt)
        if self.y == FLOOR:
            self.vy = 0
        self.arena = self.arena or self.x >= 2170
        if self.arena:
            self.x = max(2170, self.x)
        self.camera = max(0, min(END - WIDTH, self.x - 330))
        if "ART" in pressed:
            self.strike(True)
        elif "HIT" in held or "HIT" in pressed:
            self.strike()
        if self.boss.hp <= 0:
            self.state = "clear"
            return
        for enemy in self.enemies + ([self.boss] if self.arena else []):
            if enemy.hp <= 0 or abs(self.x - enemy.x) > 620:
                continue
            enemy.flash = max(0, enemy.flash - dt)
            enemy.stun = max(0, enemy.stun - dt)
            if enemy.stun:
                continue
            if enemy.intent > 0:
                enemy.intent -= dt
                if enemy.intent <= 0:
                    zone = self.attack_zone(enemy)
                    self.effects.append((zone, "#ff6939", .18, True))
                    if zone.colliderect(self.rect) and self.safe == 0:
                        self.hp = max(0, self.hp - (20 if enemy.boss else 10))
                        self.safe = .75
                        self.combo = 0
                continue
            enemy.timer -= dt
            delta = self.x - enemy.x
            enemy.direction = 1 if delta > 0 else -1
            distance = (160 if enemy.hp <= 145 else 96) if enemy.boss else 45
            if abs(delta) > distance:
                enemy.x += enemy.direction * dt * (143 if enemy.boss else 116)
            elif enemy.timer <= 0:
                enemy.intent = .62 if enemy.boss else .40
                enemy.timer = .73 if enemy.boss else .96
        if self.hp <= 0:
            self.state = "lost"


def draw_text(screen, font, value, x, y, color="#edf7ff", centered=False):
    image = font.render(value, True, color)
    screen.blit(image, image.get_rect(midtop=(x, y)) if centered else (x, y))


def bar(screen, x, y, width, fraction, color):
    pg.draw.rect(screen, "#29344e", (x, y, width, 11), border_radius=5)
    if fraction > 0:
        pg.draw.rect(screen, color, (x, y, round(width * fraction), 11), border_radius=5)


def fighter(screen, rect, color, direction, boss=False):
    x, y, w, h = rect
    ink = "#111629"
    pg.draw.ellipse(screen, "#0d1723", (x - 8, rect.bottom - 5, w + 16, 13))
    for offset in (w // 4, 3 * w // 4):
        pg.draw.line(screen, ink, (x + offset, y + h * .57), (x + offset, rect.bottom), max(8, w // 5))
        pg.draw.line(screen, color, (x + offset, y + h * .8), (x + offset, rect.bottom - 4), max(5, w // 8))
    pg.draw.rect(screen, color, (x + 2, y + h * .36, w - 4, h * .4), border_radius=7)
    pg.draw.polygon(screen, "#edf7ff", [(x+w*.25,y+h*.45),(x+w*.75,y+h*.45),(x+w*.5,y+h*.65)])
    pg.draw.ellipse(screen, color, (x + w * .12, y, w * .76, h * .42))
    pg.draw.rect(screen, ink, (x + w * .19, y + h * .14, w * .62, h * .14), border_radius=4)
    pg.draw.line(screen, "#ffffff", (x+w*.47,y+h*.19), (x+w*(.73 if direction > 0 else .27),y+h*.19), 2)
    if boss:
        for side in (x, x + w):
            pg.draw.circle(screen, color, (side, y + h // 2), 13)


def render(screen, g, fonts):
    small, medium, large = fonts
    screen.fill("#101b35")
    pg.draw.circle(screen, "#f4b0a1", (743, 157), 60)
    pg.draw.rect(screen, "#1b2b49", (0, 264, WIDTH, FLOOR - 264))
    for i in range(-2, 14):
        x = i * 113 - int(g.camera * .28) % 113
        height = 54 + (i * 79) % 145
        pg.draw.rect(screen, "#233654", (x, FLOOR - height, 96, height))
        for j in range(3):
            pg.draw.rect(screen, "#3a5677", (x + 12 + j * 24, FLOOR - height + 15, 12, 4))
    pg.draw.rect(screen, "#172438", (0, FLOOR, WIDTH, HEIGHT - FLOOR))
    pg.draw.line(screen, "#70c5c6", (0, FLOOR), (WIDTH, FLOOR), 3)
    for x in range(-int(g.camera) % 94, WIDTH, 94):
        pg.draw.line(screen, "#294258", (x, FLOOR + 4), (x - 24, HEIGHT), 1)
    offset = int(g.camera)
    for enemy in g.enemies + [g.boss]:
        if enemy.hp <= 0 or abs(enemy.x - g.camera - WIDTH / 2) > WIDTH / 2 + 110:
            continue
        if enemy.intent > 0:
            pg.draw.rect(screen, "#ff853b", g.attack_zone(enemy).move(-offset, 0), 3, border_radius=8)
        color = "#fff3e7" if enemy.flash else "#60dbfc" if enemy.stun else "#e18d55" if enemy.boss else "#a38cef"
        fighter(screen, enemy.rect.move(-offset, 0), color, enemy.direction, enemy.boss)
        if not enemy.boss:
            bar(screen, int(enemy.x) - offset - 21, FLOOR - 66, 42, enemy.hp / 46, color)
    for rect, color, remaining, art in g.effects:
        r = rect.move(-offset, 0)
        pg.draw.ellipse(screen, color, r.inflate(0, -8), 4 if art else 2)
        pg.draw.line(screen, "#f9fcff", r.midleft, r.midright, 2 if remaining > .08 else 1)
    if g.safe == 0 or int(g.safe * 20) % 2:
        fighter(screen, g.rect.move(-offset, 0), g.ranger.color, g.direction)
    pg.draw.rect(screen, "#0e1529", (0, 0, WIDTH, 92))
    draw_text(screen, medium, f"{g.ranger.name}   HP {g.hp}", 22, 12, g.ranger.color)
    bar(screen, 22, 40, 222, g.hp / 100, "#ff5366")
    bar(screen, 22, 63, 222, g.energy / 100, "#64dcff")
    pg.draw.line(screen, "#edf7ff", (100, 63), (100, 74))
    draw_text(screen, small, f"{g.ranger.art}  /  {g.energy}", 257, 58)
    draw_text(screen, medium, f"{g.combo} HIT", 444, 16, "#ffe06e")
    if g.arena or g.boss.hp < 290:
        draw_text(screen, small, "STAGE BOSS  /  IRON WARDEN", 721, 17, "#ffad74")
        bar(screen, 721, 45, 216, max(0, g.boss.hp / 290), "#ff853b")
    else:
        draw_text(screen, small, "01  /  ORBITAL FOUNDRY", 721, 17)
        bar(screen, 721, 45, 216, min(1, g.x / 2170), "#72d6ba")
    for name, rect in TOUCH:
        pg.draw.rect(screen, "#253551", rect, border_radius=13)
        pg.draw.rect(screen, "#627391", rect, 2, border_radius=13)
        draw_text(screen, small, name, rect.centerx, rect.y + 23, centered=True)
    if g.state != "play":
        veil = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        veil.fill((6, 12, 29, 211))
        screen.blit(veil, (0, 0))
        title = {"ready": "PRISM VANGUARD", "clear": "STAGE CLEAR", "lost": "MISSION FAILED"}[g.state]
        draw_text(screen, large, title, WIDTH // 2, 131, "#79e6e0", True)
        if g.state == "ready":
            draw_text(screen, medium, "RED / BLADE     BLUE / LANCE     YELLOW / GAUNTLETS", WIDTH // 2, 222, centered=True)
            draw_text(screen, small, "A/D or arrows: Move   Space: Jump   J: Attack   K: Art   1-3: Tag", WIDTH // 2, 271, centered=True)
            draw_text(screen, small, "Fill the blue meter to 35 to use an Art. Jump over the boss shockwave.", WIDTH // 2, 302, centered=True)
        else:
            draw_text(screen, medium, f"BEST COMBO   {g.best}", WIDTH // 2, 245, centered=True)
        draw_text(screen, medium, "PRESS ENTER OR TAP TO " + ("START" if g.state == "ready" else "RETRY"), WIDTH // 2, 363, "#ffe06e", True)


KEYS = {
    pg.K_LEFT: "<", pg.K_a: "<", pg.K_RIGHT: ">", pg.K_d: ">",
    pg.K_SPACE: "UP", pg.K_UP: "UP", pg.K_w: "UP",
    pg.K_j: "HIT", pg.K_k: "ART", pg.K_1: "1", pg.K_2: "2", pg.K_3: "3",
    pg.K_TAB: "TAG",
}


def touch_action(pos):
    return next((name for name, rect in TOUCH if rect.collidepoint(pos)), None)


async def main():
    pg.init()
    screen = pg.display.set_mode((WIDTH, HEIGHT), pg.SCALED)
    pg.display.set_caption("Prism Vanguard")
    fonts = tuple(pg.font.Font(None, size) for size in (23, 30, 72))
    clock = pg.time.Clock()
    game = Game()
    fingers = {}
    keyboard = set()
    while True:
        dt = min(clock.tick(60) / 1000, .04)
        pressed = set()
        for event in pg.event.get():
            if event.type == pg.QUIT:
                pg.quit()
                return
            if event.type == pg.WINDOWFOCUSLOST:
                fingers.clear()
                keyboard.clear()
            if event.type == pg.KEYUP:
                keyboard.discard(event.key)
            if event.type == pg.FINGERUP:
                fingers.pop(event.finger_id, None)
            if event.type == pg.MOUSEBUTTONUP and event.button == 1 and not event.touch:
                fingers.pop("mouse", None)
            click = event.type == pg.FINGERDOWN or (
                event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and not event.touch
            )
            if game.state != "play" and (click or (event.type == pg.KEYDOWN and event.key == pg.K_RETURN)):
                game = Game()
                game.state = "play"
                fingers.clear()
                keyboard.clear()
                continue
            if event.type == pg.KEYDOWN and event.key in KEYS:
                if event.key not in keyboard:
                    pressed.add(KEYS[event.key])
                keyboard.add(event.key)
            if event.type in (pg.FINGERDOWN, pg.FINGERMOTION):
                action = touch_action((int(event.x * WIDTH), int(event.y * HEIGHT)))
                if action and action != fingers.get(event.finger_id):
                    pressed.add(action)
                fingers[event.finger_id] = action
            if click and event.type == pg.MOUSEBUTTONDOWN:
                action = touch_action(event.pos)
                if action:
                    fingers["mouse"] = action
                    pressed.add(action)
        game.update(dt, {KEYS[key] for key in keyboard} | set(fingers.values()), pressed)
        render(screen, game, fonts)
        pg.display.flip()
        await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())
