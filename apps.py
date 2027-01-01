from ursina import *
import math
import random

app = Ursina()
window.title = 'Python 3D Drift Simulator'
window.borderless = False
window.fps_counter.enabled = True

# --- ŚWIAT I OŚWIETLENIE ---
Sky()
sun = DirectionalLight()
sun.look_at(Vec3(1, -1.2, 1))
AmbientLight(color=color.hex('#787885'))

# Asfaltowy plac do driftu
ground = Entity(
    model='plane',
    scale=(220, 1, 220),
    color=color.hex('#25252b'),
    texture='white_cube',
    texture_scale=(55, 55)
)

# Rondo w środku i przeszkody (pachołki + bandy)
center_island = Entity(
    model='cylinder',
    scale=(18, 0.8, 18),
    position=(0, 0.4, 0),
    color=color.hex('#3a3a42')
)

# Biało-czerwone krawężniki wokół ronda
for i in range(24):
    angle = math.radians(i * 15)
    c = color.red if i % 2 == 0 else color.white
    Entity(
        model='cube',
        scale=(2.2, 0.45, 0.8),
        position=(math.sin(angle) * 9.5, 0.22, math.cos(angle) * 9.5),
        rotation_y=math.degrees(angle),
        color=c
    )

# Pachołki do slalomu i beczki do oblatywania bokiem
for pos in [(30, 0, 20), (45, 0, 0), (30, 0, -25), (-35, 0, 25), (-40, 0, -20), (0, 0, 45)]:
    Entity(model='cone', scale=(1.5, 2.5, 1.5), position=(pos[0], 1.25, pos[2]), color=color.orange)

# Bandy na krawędziach mapy
for bx, bz, sx, sz in [(0, 100, 200, 2), (0, -100, 200, 2), (100, 0, 2, 200), (-100, 0, 2, 200)]:
    Entity(model='cube', position=(bx, 1.5, bz), scale=(sx, 3, sz), color=color.hex('#44444e'))

# --- MODEL 3D AUTA (można podmienić na własny plik .glb/.obj) ---
car = Entity(position=(0, 0.55, -28))
car_body = Entity(parent=car)  # osobny obiekt, żeby przechylał się w zakrętach

# Karoseria, kabina i spoiler
chassis = Entity(parent=car_body, model='cube', scale=(2.1, 0.65, 4.4), position=(0, 0.25, 0), color=color.hex('#e63946'))
cabin = Entity(parent=car_body, model='cube', scale=(1.75, 0.55, 2.1), position=(0, 0.78, -0.25), color=color.hex('#1d1f24'))
spoiler_wing = Entity(parent=car_body, model='cube', scale=(2.05, 0.08, 0.45), position=(0, 0.95, -2.05), color=color.black)
Entity(parent=car_body, model='cube', scale=(0.1, 0.4, 0.2), position=(-0.65, 0.72, -2.0), color=color.black)
Entity(parent=car_body, model='cube', scale=(0.1, 0.4, 0.2), position=(0.65, 0.72, -2.0), color=color.black)

# Światła przednie i tylne (stop)
Entity(parent=car_body, model='cube', scale=(0.45, 0.18, 0.1), position=(-0.7, 0.3, 2.2), color=color.hex('#fff3b0'))
Entity(parent=car_body, model='cube', scale=(0.45, 0.18, 0.1), position=(0.7, 0.3, 2.2), color=color.hex('#fff3b0'))
tail_l = Entity(parent=car_body, model='cube', scale=(0.55, 0.18, 0.1), position=(-0.68, 0.32, -2.2), color=color.hex('#780000'))
tail_r = Entity(parent=car_body, model='cube', scale=(0.55, 0.18, 0.1), position=(0.68, 0.32, -2.2), color=color.hex('#780000'))

# Koła (przednie skrętne)
wheel_positions = [(-1.05, -0.1, 1.35), (1.05, -0.1, 1.35), (-1.05, -0.1, -1.35), (1.05, -0.1, -1.35)]
wheels = []
for wp in wheel_positions:
    w = Entity(parent=car, model='cube', scale=(0.35, 0.68, 0.68), position=wp, color=color.hex('#141414'))
    wheels.append(w)
fl_wheel, fr_wheel, rl_wheel, rr_wheel = wheels

# --- ZMIENNE FIZYKI DRIFTU ---
velocity = Vec3(0, 0, 0)
engine_power = 44.0
max_speed = 50.0
drag = 0.42
steer_speed = 135.0

total_score = 0.0
current_drift = 0.0
drift_timer = 0.0
smoke_particles = []
smoke_cooldown = 0.0

# --- INTERFEJS (HUD) ---
speed_text = Text(text='0 km/h', position=(-0.85, 0.45), scale=1.8, color=color.white)
score_text = Text(text='WYNIK: 0', position=(-0.85, 0.38), scale=1.3, color=color.hex('#ffd166'))
drift_text = Text(text='', position=(0, 0.38), origin=(0, 0), scale=2.0, color=color.hex('#06d6a0'))
help_text = Text(
    text='W/S: Gaz/Hamulec  |  A/D: Skret  |  SPACJA: Reczny (Drift)  |  R: Reset',
    position=(0, -0.46), origin=(0, 0), scale=0.95, color=color.light_gray
)


def spawn_smoke(world_pos):
    p = Entity(
        model='sphere',
        position=world_pos + Vec3(random.uniform(-0.15, 0.15), -0.15, random.uniform(-0.15, 0.15)),
        scale=0.35,
        color=color.light_gray,
        alpha=0.55
    )
    smoke_particles.append([p, 0.75])  # [obiekt, czas życia]


def update():
    global velocity, total_score, current_drift, drift_timer, smoke_cooldown

    dt = min(time.dt, 0.05)

    # Reset pozycji
    if held_keys['r']:
        car.position = Vec3(0, 0.55, -28)
        car.rotation_y = 0
        velocity = Vec3(0, 0, 0)
        current_drift = 0

    throttle = 1.0 if held_keys['w'] or held_keys['up arrow'] else 0.0
    brake = 1.0 if held_keys['s'] or held_keys['down arrow'] else 0.0
    steer = (1.0 if held_keys['d'] or held_keys['right arrow'] else 0.0) - (1.0 if held_keys['a'] or held_keys['left arrow'] else 0.0)
    handbrake = held_keys['space']

    # Rozkład prędkości na składową wzdłużną (przód) i boczną (poślizg)
    fwd = car.forward
    right = car.right
    forward_speed = velocity.x * fwd.x + velocity.z * fwd.z
    lateral_speed = velocity.x * right.x + velocity.z * right.z

    # Skręcanie zależne od prędkości
    speed_factor = min(abs(forward_speed) / 5.5, 1.0)
    direction = 1.0 if forward_speed >= -0.1 else -1.0
    turn_rate = steer_speed * (1.25 if handbrake else 1.0)
    car.rotation_y += steer * turn_rate * speed_factor * direction * dt

    # Przelicz wektory po obrocie
    fwd = car.forward
    right = car.right

    # Przyspieszanie i hamowanie
    if throttle > 0:
        forward_speed += engine_power * dt
    if brake > 0:
        if forward_speed > 1.0:
            forward_speed -= 58.0 * dt
        else:
            forward_speed -= 20.0 * dt  # wsteczny

    # Opór powietrza i toczenia
    forward_speed *= max(0.0, 1.0 - drag * dt)
    forward_speed = clamp(forward_speed, -15.0, max_speed)

    # MODEL PRZYCZEPNOŚCI (serce driftu)
    if handbrake:
        grip = 1.45  # zrywamy przyczepność na ręcznym
    elif abs(lateral_speed) > 5.5 and throttle > 0:
        grip = 2.15  # podtrzymanie driftu gazem (powerslide)
    else:
        grip = 5.6   # normalna jazda z przyczepnością

    lateral_speed *= max(0.0, 1.0 - grip * dt)

    # Złożenie końcowego wektora prędkości
    velocity = fwd * forward_speed + right * lateral_speed
    car.position += velocity * dt

    # Ograniczenie do areny (odbicie od band)
    if abs(car.x) > 96:
        car.x = clamp(car.x, -96, 96)
        velocity.x *= -0.4
    if abs(car.z) > 96:
        car.z = clamp(car.z, -96, 96)
        velocity.z *= -0.4

    # Animacja skrętu przednich kół i przechyłu nadwozia (body roll)
    fl_wheel.rotation_y = lerp(fl_wheel.rotation_y, steer * 32, dt * 10)
    fr_wheel.rotation_y = lerp(fr_wheel.rotation_y, steer * 32, dt * 10)
    car_body.rotation_z = lerp(car_body.rotation_z, clamp(lateral_speed * 0.65, -8, 8), dt * 8)
    car_body.rotation_x = lerp(car_body.rotation_x, -throttle * 2.5 + brake * 3.5, dt * 8)

    # Światła stopu
    stop_color = color.hex('#ff1e1e') if (brake > 0 or handbrake) else color.hex('#780000')
    tail_l.color = stop_color
    tail_r.color = stop_color

    # Wykrywanie driftu, dym i punkty
    is_drifting = abs(lateral_speed) > 4.2 and abs(forward_speed) > 6.5
    if is_drifting:
        current_drift += (abs(lateral_speed) * 14.0) * dt
        drift_timer = 1.1
        drift_text.text = f'DRIFT! +{int(current_drift)}'
    else:
        if drift_timer > 0:
            drift_timer -= dt
        elif current_drift > 0:
            total_score += current_drift
            current_drift = 0
            drift_text.text = ''

    # Dym spod tylnych opon
    smoke_cooldown -= dt
    if (is_drifting or (handbrake and abs(forward_speed) > 6.0)) and smoke_cooldown <= 0:
        spawn_smoke(rl_wheel.world_position)
        spawn_smoke(rr_wheel.world_position)
        smoke_cooldown = 0.035

    for item in smoke_particles[:]:
        p, life = item
        life -= dt
        item[1] = life
        p.scale += Vec3(1.8, 1.8, 1.8) * dt
        p.y += 1.2 * dt
        p.alpha = max(0, life * 0.7)
        if life <= 0:
            destroy(p)
            smoke_particles.remove(item)

    # Dynamiczna kamera pościgowa (lekko opóźniona, żeby było widać kąt driftu)
    cam_target = car.position - fwd * 11.5 + Vec3(0, 4.4, 0) - right * clamp(lateral_speed * 0.12, -2.5, 2.5)
    camera.position = lerp(camera.position, cam_target, dt * 6.5)
    camera.look_at(car.position + Vec3(0, 1.0, 0) + fwd * 3.0)

    # Aktualizacja HUD
    kmh = int(velocity.length() * 3.6)
    speed_text.text = f'{kmh} km/h'
    score_text.text = f'WYNIK: {int(total_score)}'


app.run()
