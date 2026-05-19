# ===== 3D Archery Simulator Game =====
from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
import math
import random
import time

# ===== WINDOW SETTINGS =====
WINDOW_WIDTH  = 1280
WINDOW_HEIGHT = 720
player_mode = 'shooting'
player_x=0.0
player_z=0.0
# ===== CAMERA =====
camera_yaw   = 0.0    # horizontal rotation (degrees)
camera_pitch = 10.0   # vertical tilt (degrees)
camera_zoom  = 10.0   # distance from archer
firstperson = False

# ===== PHYSICS CONSTANTS =====
GRAVITY      = -9.8   # m/s²
TIME_STEP    = 0.03   # simulation step

# ===== PLAYER / AIM =====
aim_yaw           = 0.0    # horizontal aim (degrees)
aim_pitch         = 0.0   # vertical aim (degrees) — determines trajectory
power             = 10   # arrow launch speed  (m/s)
right_button_held = False
negdeltaPower     = -0.10
posdeltaPower     = 0.10
POWER_MIN         = 10.0
POWER_MAX         = 50.0

# ===== WIND =====
wind_x = 0.0
wind_z = 0.0

# ===== WIND VISUAL PARTICLES =====
wind_particles = []

# ===== ARROW STATE =====
arrow_flying   = False
arrow_pos      = [0.0, 0.5, 0.45]
arrow_vel      = [0.0, 0.0, 0.0]
arrow_rot_pitch = 0.0   # visual pitch of arrow
arrow_stuck    = False
arrow_stuck_timer = 0.0

# ===== TARGETS =====
targets = []         # each: {x, y, z, size, hit, move_type, move_t, hit_ring}

# ===== SCORING =====
score    = 0
arrows_left = 10
combo    = 0
last_hit_time = 0.0

# ===== GAME STATE =====
# States: 'menu', 'playing', 'level_clear', 'game_over'
game_state   = 'menu'
current_level = 1
MAX_LEVELS    = 5
level_message = ''
level_msg_timer = 0.0
challengeMode = False
challengeTimer = 100

# ===== LEVEL DEFINITIONS =====
# Each level: list of target dicts
def build_level(level):
    global wind_x, wind_z, arrows_left, challengeMode
    tgts = []
    wind_x, wind_z = 0.0, 0.0
    arrows_left = 10

    if level == 1:
        # Static targets, close distance
        positions = [(-3, 2, -10), (0, 2, -12), (3, 2, -10)]
        for p in positions:
            tgts.append({'x': p[0], 'y': p[1], 'z': p[2],
                         'size': 1.0, 'hit': False, 'move_type': 'none',
                         'move_t': 0.0, 'base_x': p[0], 'base_z': p[2], 'hit_ring': 0})

    elif level == 2:
        # Longer distance, smaller targets
        positions = [(-4, 2.5, -20), (0, 2.5, -22), (4, 2.5, -20)]
        for p in positions:
            tgts.append({'x': p[0], 'y': p[1], 'z': p[2],
                         'size': 0.75, 'hit': False, 'move_type': 'none',
                         'move_t': 0.0, 'base_x': p[0], 'base_z': p[2], 'hit_ring': 0})

    elif level == 3:
        # Moving targets (linear oscillation)
        positions = [(-5, 2, -15), (0, 2, -18), (5, 2, -15)]
        for i, p in enumerate(positions):
            tgts.append({'x': p[0], 'y': p[1], 'z': p[2],
                         'size': 0.85, 'hit': False, 'move_type': 'linear',
                         'move_t': i * 1.2, 'base_x': p[0], 'base_z': p[2], 'hit_ring': 0})

    elif level == 4:
        # Complex motion (circular + linear)
        for i in range(4):
            angle = i * math.pi / 2
            bx = 5.0 * math.cos(angle)
            bz = -18 + 5.0 * math.sin(angle)
            tgts.append({'x': bx, 'y': 2.5, 'z': bz,
                         'size': 0.7, 'hit': False, 'move_type': 'circular',
                         'move_t': i * 0.8, 'base_x': bx, 'base_z': bz, 'hit_ring': 0})

    elif level == 5:
        # Wind + obstacles (wind set, smaller targets far)
        wind_x = random.uniform(-5.0, 5.0)
        wind_z = random.uniform(-1.0, 1.0)
        arrows_left = 8
        positions = [(-6, 3, -25), (-2, 3, -28), (2, 3, -28), (6, 3, -25)]
        for i, p in enumerate(positions):
            tgts.append({'x': p[0], 'y': p[1], 'z': p[2],
                         'size': 0.6, 'hit': False, 'move_type': 'linear',
                         'move_t': i * 0.9, 'base_x': p[0], 'base_z': p[2], 'hit_ring': 0})
    elif challengeMode:
        wind_x = random.uniform(-5.0, 5.0)
        wind_z = random.uniform(-1.0, 1.0)
        arrows_left = 8
        positions = [(random.randint(-7, 7), random.randint(1, 3), random.randint(-25, -10)),
                     (random.randint(-7, 7), random.randint(1, 3), random.randint(-25, -10)),
                     (random.randint(-7, 7), random.randint(1, 3), random.randint(-25, -10)),
                     (random.randint(-7, 7), random.randint(1, 3), random.randint(-25, -10)),
                     (random.randint(-7, 7), random.randint(1, 3), random.randint(-25, -10))]
        for i, p in enumerate(positions):
            tgts.append({'x': p[0], 'y': p[1], 'z': p[2],
                         'size': 0.6, 'hit': False, 'move_type': random.choice(['linear', 'circular']),
                         'move_t': i * 0.9, 'base_x': p[0], 'base_z': p[2], 'hit_ring': 0})

    return tgts


# ============================================================
# DRAWING HELPERS
# ============================================================

def draw_text_2d(x, y, text, font=GLUT_BITMAP_HELVETICA_18):
    """Render a string at 2D screen coordinates."""
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    glDisable(GL_DEPTH_TEST)
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))
    glEnable(GL_DEPTH_TEST)
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)


def draw_cylinder(radius, height, slices=12):
    """Draw a vertical cylinder (shaft) using GLUT quadrics."""
    quad = gluNewQuadric()
    gluCylinder(quad, radius, radius, height, slices, 1)


def draw_cone(base, height, slices=12):
    quad = gluNewQuadric()
    gluCylinder(quad, base, 0.0, height, slices, 1)


def draw_disk(inner, outer, slices=32):
    quad = gluNewQuadric()
    gluDisk(quad, inner, outer, slices, 1)

#review
# ============================================================
# SCENE ELEMENTS
# ============================================================

def draw_ground():
    """Tiled ground plane."""
    tile = 2.0
    half = 50
    for ix in range(-half, half):
        for iz in range(-20, 5):
            x0 = ix * tile
            z0 = iz * tile
            if (ix + iz) % 2 == 0:
                glColor3f(0.22, 0.55, 0.22)   # green
            else:
                glColor3f(0.18, 0.45, 0.18)   # dark green
            glBegin(GL_QUADS)
            glVertex3f(x0,        0, z0)
            glVertex3f(x0 + tile, 0, z0)
            glVertex3f(x0 + tile, 0, z0 + tile)
            glVertex3f(x0,        0, z0 + tile)
            glEnd()

cloud_offset = 0.0

def draw_sky():
    """
    Sky with:
    - Deep blue at TOP, lighter blue where it meets the ground
    - Smooth natural gradient
    - Circular puff clouds using GL_TRIANGLE_FAN
    - Layered sun glow
    - CLOUDS MOVING LEFT TO RIGHT
    """
    global cloud_offset

    glDisable(GL_DEPTH_TEST)
    glDisable(GL_LIGHTING)

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)

    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    W, H = WINDOW_WIDTH, WINDOW_HEIGHT

    # ════════════════════════════════════════════════════════════════════
    # 1. SKY GRADIENT
    #    TOP    → deep royal blue   (0.08, 0.20, 0.58)
    #    MIDDLE → cerulean          (0.25, 0.55, 0.88)
    #    BOTTOM → light sky blue    (0.53, 0.78, 0.98)  ← meets ground
    # ════════════════════════════════════════════════════════════════════

    top_col    = (0.08, 0.20, 0.58)   # deep blue zenith
    mid_col    = (0.25, 0.55, 0.88)   # cerulean mid-sky
    bottom_col = (0.53, 0.78, 0.98)   # pale sky blue at horizon

    # Bottom half — light blue → cerulean
    glBegin(GL_QUADS)
    glColor3f(*bottom_col); glVertex2f(0, 0)
    glColor3f(*bottom_col); glVertex2f(W, 0)
    glColor3f(*mid_col);    glVertex2f(W, H * 0.5)
    glColor3f(*mid_col);    glVertex2f(0, H * 0.5)
    glEnd()

    # Top half — cerulean → deep blue
    glBegin(GL_QUADS)
    glColor3f(*mid_col);    glVertex2f(0, H * 0.5)
    glColor3f(*mid_col);    glVertex2f(W, H * 0.5)
    glColor3f(*top_col);    glVertex2f(W, H)
    glColor3f(*top_col);    glVertex2f(0, H)
    glEnd()

    # ════════════════════════════════════════════════════════════════════
    # 2. SUN — layered circles using GL_TRIANGLE_FAN
    # ════════════════════════════════════════════════════════════════════
    sun_x = W * 0.75
    sun_y = H * 0.78    # high up in sky

    def draw_circle(cx, cy, r, red, grn, blu, segments=48):
        glColor3f(red, grn, blu)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for i in range(segments + 1):
            angle = 2.0 * math.pi * i / segments
            glVertex2f(cx + math.cos(angle) * r,
                       cy + math.sin(angle) * r)
        glEnd()

    # Outermost soft glow
    draw_circle(sun_x, sun_y, 90,  0.98, 0.92, 0.65, 32)
    draw_circle(sun_x, sun_y, 62,  0.99, 0.95, 0.72, 36)
    draw_circle(sun_x, sun_y, 40,  1.00, 0.97, 0.80, 40)
    draw_circle(sun_x, sun_y, 24,  1.00, 0.99, 0.90, 44)
    draw_circle(sun_x, sun_y, 13,  1.00, 1.00, 0.95, 48)
    draw_circle(sun_x, sun_y,  6,  1.00, 1.00, 1.00, 48)   # hot centre

    # ════════════════════════════════════════════════════════════════════
    # 3. CLOUDS — GL_TRIANGLE_FAN circles, grouped into puff clusters
    #    NOW MOVING LEFT TO RIGHT USING cloud_offset
    # ════════════════════════════════════════════════════════════════════

    def draw_cloud_puff(cx, cy, r, brightness, segments=36):
        """Single circular puff — bright white top, grey-blue underside."""
        # Main white circle
        draw_circle(cx, cy, r, brightness, brightness, brightness, segments)

        # Shadow underside — darker semi-circle at bottom of puff
        shadow_b = brightness - 0.14
        shadow_g = brightness - 0.10
        glColor3f(shadow_b, shadow_g, brightness)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy - r * 0.15)   # shadow centre slightly below
        for i in range(segments + 1):
            angle = math.pi + math.pi * i / segments   # bottom half only
            glVertex2f(cx + math.cos(angle) * r,
                       cy + math.sin(angle) * r * 0.6)
        glEnd()

    def draw_cloud(cx, cy, scale):
        """
        Full cloud: multiple overlapping circular puffs.
        cx, cy = cloud centre in screen coords
        scale  = overall size multiplier
        """
        # Each entry: (offset_x, offset_y, radius, brightness)
        puffs = [
            # Main body puffs
            ( 0.0,   0.0,  scale * 1.00, 0.97),   # centre
            (-scale * 0.85,  -scale * 0.15, scale * 0.80, 0.95),   # left
            ( scale * 0.82,  -scale * 0.18, scale * 0.78, 0.95),   # right
            # Top dome puffs
            (-scale * 0.38,   scale * 0.42, scale * 0.68, 0.98),   # top-left
            ( scale * 0.35,   scale * 0.38, scale * 0.65, 0.98),   # top-right
            ( 0.0,            scale * 0.55, scale * 0.58, 0.99),   # top-centre
            # Small accent puffs
            (-scale * 1.30,  -scale * 0.30, scale * 0.48, 0.93),   # far left
            ( scale * 1.25,  -scale * 0.25, scale * 0.46, 0.93),   # far right
            (-scale * 0.65,   scale * 0.70, scale * 0.38, 0.97),   # upper left
            ( scale * 0.60,   scale * 0.68, scale * 0.36, 0.97),   # upper right
        ]
        for (ox, oy, r, bright) in puffs:
            draw_cloud_puff(cx + ox, cy + oy, r, bright)

    # Cloud definitions: (x_fraction, y_fraction, scale)
    clouds = [
        (0.10, 0.82, 38),
        (0.32, 0.87, 45),
        (0.55, 0.80, 52),
        (0.76, 0.85, 40),
        (0.90, 0.78, 35),
        # Higher, smaller clouds
        (0.20, 0.91, 26),
        (0.48, 0.93, 30),
        (0.70, 0.92, 24),
    ]

    for (fx, fy, scale) in clouds:
        # ✅ APPLY cloud_offset FOR LEFT-TO-RIGHT MOVEMENT
        adjusted_x = (fx + cloud_offset) % 1.2  # Wrap around at 1.2
        draw_cloud(adjusted_x * W, fy * H, scale)

    # ── RESTORE MATRICES ─────────────────────────────────────────────────
    glMatrixMode(GL_MODELVIEW)
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

    glEnable(GL_DEPTH_TEST)


def draw_archer():
    """Simple stick-figure archer at origin."""
    global player_x,player_z
    glPushMatrix()
    glTranslatef(player_x, 0, player_z)
    glPushMatrix()
    glTranslatef(0, 0, 0)

    # Legs
    glColor3f(0.3, 0.3, 0.6)
    glPushMatrix()
    glTranslatef(-0.15, 0, 0)
    glScalef(0.15, 0.7, 0.15)
    glutSolidCube(1)
    glPopMatrix()

    glPushMatrix()
    glTranslatef(0.15, 0, 0)
    glScalef(0.15, 0.7, 0.15)
    glutSolidCube(1)
    glPopMatrix()

    # Torso
    glColor3f(0.6, 0.3, 0.2)
    glPushMatrix()
    glTranslatef(0, 0.9, 0)
    glScalef(0.5, 0.7, 0.3)
    glutSolidCube(1)
    glPopMatrix()

    # Head
    glColor3f(0.9, 0.7, 0.5)
    glPushMatrix()
    glTranslatef(0, 1.6, 0)
    glutSolidSphere(0.22, 12, 12)
    glPopMatrix()
    

    # Bow arm (rotated by aim_yaw)
    glPushMatrix()
    
    #Apply aiming rotations
    glRotatef(-aim_yaw, 0, 1, 0)
    glRotatef(-aim_pitch - 90, 1, 0, 0)

    # apply adjustments
    glRotatef(90, 1, 0, 0)   # rotate about X
    glRotatef(90, 0, 1, 0)   # rotate about Y

    glRotatef(10, 1, 0, 0)   # rotate about X

    glColor3f(0.55, 0.35, 0.1)

    glLineWidth(4.0)
    # Bow
    glBegin(GL_LINE_STRIP)
    for i in range(13):
        a = math.radians(-60 + i * 10)
        glVertex3f(math.cos(a), math.sin(a) + 1.1, 0)
    glEnd()

    # String
    glColor3f(1.0, 1.0, 1.0)
    glBegin(GL_LINES)
    glVertex3f(math.cos(math.radians(-60)), math.sin(math.radians(-60)) + 1.1, 0)
    glVertex3f(math.cos(math.radians(60)),  math.sin(math.radians(60))  + 1.1, 0)
    glEnd()

    # ---- Arrow (stationary, attached to bow) ----
    if not arrow_flying:
        glPushMatrix()

        # Move to string center

        glTranslatef(0, 1.1, 0)

        # Align arrow direction (IMPORTANT tweak this)
        # Your arrow model points along -Z, so rotate it forward
        glRotatef(90, 1, 0, 0)   # adjust if needed
        glRotatef(-90, 0, 1, 0)   # adjust if needed

        # Draw arrow centered (so it spans both sides of string)
        draw_arrow_object((0, 0, 0), 0, 0)

        glPopMatrix()

    glPopMatrix()

    glPopMatrix()
    glPopMatrix()


def draw_target(t):
    """Draw a circular archery target face + stand."""
    x, y, z, sz = t['x'], t['y'], t['z'], t['size']

    glPushMatrix()
    glTranslatef(x, 0, z)

    # Stand post
    glColor3f(0.45, 0.30, 0.10)
    glPushMatrix()
    glTranslatef(0, y / 2, 0)
    glScalef(0.07, y, 0.07)
    glutSolidCube(1)
    glPopMatrix()

    # Face: 5 concentric rings (drawn back to front, largest first)
    ring_colors = [
        (0.50, 0.50, 0.50),   # outer grey
        (0.10, 0.10, 0.80),   # blue
        (0.10, 0.70, 0.10),   # green
        (1.00, 0.85, 0.00),   # yellow (inner)
        (0.90, 0.10, 0.10),   # red bullseye
    ]
    ring_radii = [1.0, 0.80, 0.60, 0.40, 0.20]

    glPushMatrix()
    glTranslatef(0, y, 0)
    glRotatef(0, 0, 1, 0)      # face toward archer

    for i, (color, radius) in enumerate(zip(ring_colors, ring_radii)):
        glColor3f(*color)
        if t['hit'] and i == 4:        # bullseye flicker on hit
            glColor3f(1.0, 1.0, 0.0)
        glBegin(GL_TRIANGLE_FAN)
        glVertex3f(0, 0, 0.01 * i)    # slight z-offset to avoid z-fighting
        for j in range(37):
            angle = 2 * math.pi * j / 36
            glVertex3f(sz * radius * math.cos(angle),
                       sz * radius * math.sin(angle),
                       0.01 * i)
        glEnd()

    glPopMatrix()
    glPopMatrix()


def draw_arrow_object(pos, pitch_deg, yaw_deg):
    """Draw the 3D arrow at the given position."""
    glPushMatrix()
    glTranslatef(*pos)
    glRotatef(yaw_deg,   0, 1, 0)
    glRotatef(pitch_deg,  1, 0, 0)

    # Shaft
    glColor3f(0.72, 0.52, 0.25)
    glPushMatrix()
    glRotatef(180, 0, 1, 0)   # point along +Y
    draw_cylinder(0.025, 0.9)
    glPopMatrix()

    # Arrowhead
    glColor3f(0.75, 0.75, 0.78)
    glPushMatrix()
    glTranslatef(0, 0, -0.9)
    glRotatef(180, 0, 1, 0)
    draw_cone(0.06, 0.18)
    glPopMatrix()

    # Fletching (3 fins)
    glColor3f(0.85, 0.15, 0.15)
    glPushMatrix()
    glRotatef(90, 90, 0, 0)
    for k in range(3):
        glPushMatrix()
        glRotatef(k * 120, 0, 1, 0)
        glBegin(GL_TRIANGLES)
        glVertex3f(0,     0,     0)
        glVertex3f(0.09,  0.22,  0)
        glVertex3f(0,     0.22,  0)
        glEnd()
        glPopMatrix()
    glPopMatrix()

    glPopMatrix()


def draw_trees():
    """Decorative trees along the sides - more realistic with layered canopy."""
    positions = [(-12, 0, -5), (-14, 0, -15), (-13, 0, -25),
                  (12, 0, -5),  (14, 0, -15),  (13, 0, -25)]
    for (tx, ty, tz) in positions:
        glPushMatrix()
        glTranslatef(tx, 0, tz)
        
        # ════════════════════════════════════════════════════════════════
        # 1. TRUNK - More realistic with taper
        # ════════════════════════════════════════════════════════════════
        glColor3f(0.35, 0.22, 0.10)  # Darker brown
        glPushMatrix()
        glRotatef(-90, 1, 0, 0)
        
        # Base (thicker)
        glPushMatrix()
        glTranslatef(0, 0, 0)
        draw_cylinder(0.28, 0.8)
        glPopMatrix()
        
        # Middle (medium)
        glPushMatrix()
        glTranslatef(0, 0, 0.8)
        draw_cylinder(0.22, 0.8)
        glPopMatrix()
        
        # Top (thinner)
        glPushMatrix()
        glTranslatef(0, 0, 1.6)
        draw_cylinder(0.15, 0.8)
        glPopMatrix()
        
        glPopMatrix()
        
        # ════════════════════════════════════════════════════════════════
        # 2. CANOPY - Layered spheres for realistic foliage
        # ════════════════════════════════════════════════════════════════
        
        # Bottom layer (widest) - dark green
        glColor3f(0.10, 0.45, 0.10)
        glPushMatrix()
        glTranslatef(0, 2.2, 0)
        glutSolidSphere(1.4, 16, 16)
        glPopMatrix()
        
        # Middle layer - medium green
        glColor3f(0.15, 0.55, 0.15)
        glPushMatrix()
        glTranslatef(0, 3.0, 0)
        glutSolidSphere(1.2, 16, 16)
        glPopMatrix()
        
        # Top layer (peak) - lighter green
        glColor3f(0.20, 0.60, 0.20)
        glPushMatrix()
        glTranslatef(0, 3.8, 0)
        glutSolidSphere(0.9, 16, 16)
        glPopMatrix()
        
        # Highlight layer (sun-facing side)
        glColor3f(0.30, 0.70, 0.30)
        glPushMatrix()
        glTranslatef(0.3, 3.2, -0.3)
        glutSolidSphere(0.7, 12, 12)
        glPopMatrix()
        
        # ════════════════════════════════════════════════════════════════
        # 3. SHADOW DETAILS - Add depth
        # ════════════════════════════════════════════════════════════════
        
        # Dark shadow on one side of trunk
        glColor3f(0.20, 0.12, 0.05)
        glPushMatrix()
        glTranslatef(0.15, 1.0, 0)
        glRotatef(-90, 1, 0, 0)
        draw_cylinder(0.08, 1.8)
        glPopMatrix()
        
        glPopMatrix()


def draw_aim_indicator():
    """Draw aiming line with trajectory arc based on power and gravity."""
    glPushMatrix()
    glTranslatef(player_x, 1.2, player_z - 0.1)

    yaw_r = math.radians(aim_yaw)
    pitch_r = math.radians(aim_pitch)
    
    vel_x = power * math.sin(yaw_r) * math.cos(pitch_r)
    vel_y = -(power * math.sin(pitch_r))
    vel_z = -power * math.cos(yaw_r) * math.cos(pitch_r)
    
    pos_x = 0.0
    pos_y = 0.0
    pos_z = 0.0
    
    glLineWidth(2.0)
    glColor3f(1.0, 0.9, 0.2)
    glBegin(GL_LINES)
    
    old_pos_x = pos_x
    old_pos_y = pos_y
    old_pos_z = pos_z
    
    for step in range(50):
        dt = 0.05
        vel_y += GRAVITY * dt
        vel_x += wind_x * dt * 0.5
        vel_z += wind_z * dt * 0.5
        
        pos_x += vel_x * dt
        pos_y += vel_y * dt
        pos_z += vel_z * dt
        
        glVertex3f(old_pos_x, old_pos_y, old_pos_z)
        glVertex3f(pos_x, pos_y, pos_z)
        
        old_pos_x = pos_x
        old_pos_y = pos_y
        old_pos_z = pos_z
        
        if pos_y < 0:
            break
    
    glEnd()
    glLineWidth(1.0)
    glPopMatrix()


def init_wind_particles(count=80):
    global wind_particles
    wind_particles = []
    for _ in range(count):
        wind_particles.append([
            random.uniform(-20, 20),  # x
            random.uniform(1, 8),     # y
            random.uniform(-40, 5)    # z
        ])

def draw_wind():
    """Draw moving wind streaks based on wind_x and wind_z."""
    global wind_particles

    # If no wind, don't draw anything
    if abs(wind_x) < 0.05 and abs(wind_z) < 0.05:
        return

    glColor3f(1.0, 1.0, 1.0)
    glLineWidth(1.5)

    glBegin(GL_LINES)
    for p in wind_particles:
        x, y, z = p

        # Draw a short line in wind direction
        glVertex3f(x, y, z)
        glVertex3f(
            x - wind_x * 0.5,
            y,
            z - wind_z * 0.5
        )
    glEnd()

    # --- Update particle positions (movement) ---
    for p in wind_particles:
        # Move with wind
        p[0] += wind_x * 0.1
        p[2] += wind_z * 0.1

        # Reset if out of bounds
        if p[0] < -25 or p[0] > 25 or p[2] < -45 or p[2] > 10:
            p[0] = random.uniform(-20, 20)
            p[1] = random.uniform(1, 8)
            p[2] = random.uniform(-40, 5)


# ============================================================
# CAMERA SETUP
# ============================================================

def setup_camera():
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(60.0, WINDOW_WIDTH / WINDOW_HEIGHT, 0.1, 200.0)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    if not firstperson:
        yaw_r   = math.radians(camera_yaw)
        pitch_r = math.radians(camera_pitch)
        cx = camera_zoom * math.sin(yaw_r) * math.cos(pitch_r) + player_x
        cy = camera_zoom * math.sin(pitch_r)
        cz = camera_zoom * math.cos(yaw_r) * math.cos(pitch_r) + player_z

        gluLookAt(cx, cy + 1.2, cz,
                player_x, 1.2, player_z,
                0, 1, 0)
    else:
        yaw_r   = math.radians(camera_yaw)
        pitch_r = math.radians(camera_pitch)

        eye_x = player_x
        eye_y = 1.2
        eye_z = player_z

        dir_x = math.sin(yaw_r) * math.cos(pitch_r)
        dir_y = math.sin(pitch_r)
        dir_z = math.cos(yaw_r) * math.cos(pitch_r)

        gluLookAt(
            eye_x, eye_y+0.1, eye_z-0.1,
            eye_x + dir_x, eye_y + dir_y, eye_z - dir_z,
            0, 1, 0
        )



# ============================================================
# HUD
# ============================================================

def draw_hud():
    global challengeMode, challengeTimer
    glDisable(GL_DEPTH_TEST)
    glColor3f(1, 1, 1)
    draw_text_2d(20, WINDOW_HEIGHT - 30, f"Level: {current_level if current_level is not None else 'challengeMode'}   Score: {score}   Arrows: {arrows_left}")
    if challengeMode:
        glColor3f(0.8, 1.0, 0.8)
        draw_text_2d(300, WINDOW_HEIGHT - 30, f"Timer: {challengeTimer:.1f}")

    # Combo
    if combo > 1:
        glColor3f(1.0, 0.85, 0.0)
        draw_text_2d(20, WINDOW_HEIGHT - 55, f"COMBO x{combo}!")

    # Aim info
    glColor3f(0.8, 1.0, 0.8)
    draw_text_2d(20, 50, f"Aim Pitch: {aim_pitch:.1f}  Power: {power:.1f}  Yaw: {aim_yaw:.1f}")

    # Wind indicator (HUD)
    if abs(wind_x) > 0.05 or abs(wind_z) > 0.05:
        glColor3f(0.6, 0.9, 1.0)
        draw_text_2d(20, 75, f"Wind: X={wind_x:.1f}  Z={wind_z:.1f}")

    # Controls reminder
    glColor3f(0.6, 0.6, 0.6)
    draw_text_2d(WINDOW_WIDTH - 370, 50,
                 "WASD=Aim RMB=Power  LMB/Space=Shoot  R=Reset")

    # Level message
    if level_msg_timer > 0:
        glColor3f(1.0, 1.0, 0.3)
        draw_text_2d(WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT // 2,
                     level_message, GLUT_BITMAP_TIMES_ROMAN_24)
    

        glEnable(GL_DEPTH_TEST)


def draw_menu():
    glDisable(GL_DEPTH_TEST)

    # Background
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    glBegin(GL_QUADS)
    glColor3f(0.05, 0.08, 0.15)
    glVertex2f(0, 0)
    glVertex2f(WINDOW_WIDTH, 0)
    glColor3f(0.10, 0.18, 0.30)
    glVertex2f(WINDOW_WIDTH, WINDOW_HEIGHT)
    glVertex2f(0, WINDOW_HEIGHT)
    glEnd()

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

    glColor3f(1.0, 0.85, 0.2)
    draw_text_2d(WINDOW_WIDTH // 2 - 160, WINDOW_HEIGHT // 2 + 120,
                 "3D ARCHERY SIMULATOR", GLUT_BITMAP_TIMES_ROMAN_24)

    glColor3f(0.9, 0.9, 0.9)
    draw_text_2d(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 50,
                 "Press  ENTER  to Start")
    draw_text_2d(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 20,
                 "Press  1-5   to choose level")

    glColor3f(0.7, 0.85, 1.0)
    draw_text_2d(WINDOW_WIDTH // 2 - 160, WINDOW_HEIGHT // 2 - 30, "Controls:")
    controls = [
        "F           - First-Person",
        "C           - Challenge Mode",
        "W / S       - Aim Up / Down",
        "A / D       - Aim Left / Right",
        "LMB         - Shoot",
        "RMB         - Increase Power",
        "SPACE       - Shoot Arrow",
        "Arrow Keys  - Orbit Camera",
        "R           - Reset Level",
        "ESC         - Quit",
    ]
    for i, line in enumerate(controls):
        draw_text_2d(WINDOW_WIDTH // 2 - 160, WINDOW_HEIGHT // 2 - 55 - i * 22, line)

    glEnable(GL_DEPTH_TEST)


def draw_game_over():
    glDisable(GL_DEPTH_TEST)
    glColor3f(1.0, 0.25, 0.25)
    draw_text_2d(WINDOW_WIDTH // 2 - 130, WINDOW_HEIGHT // 2 + 40,
                 "GAME OVER!", GLUT_BITMAP_TIMES_ROMAN_24)
    glColor3f(1.0, 1.0, 1.0)
    draw_text_2d(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2,
                 f"Final Score: {score}")
    draw_text_2d(WINDOW_WIDTH // 2 - 140, WINDOW_HEIGHT // 2 - 30,
                 "Press R to restart or ESC to quit")
    glEnable(GL_DEPTH_TEST)


def draw_level_clear():
    glDisable(GL_DEPTH_TEST)
    glColor3f(0.2, 1.0, 0.4)
    draw_text_2d(WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT // 2 + 40,
                 "LEVEL CLEAR!", GLUT_BITMAP_TIMES_ROMAN_24)
    glColor3f(1.0, 1.0, 1.0)
    draw_text_2d(WINDOW_WIDTH // 2 - 140, WINDOW_HEIGHT // 2,
                 f"Score: {score}   Press ENTER for next level")
    glEnable(GL_DEPTH_TEST)

#review entire physics
# ============================================================
# PHYSICS
# ============================================================

def updatePower():
    global power
    if right_button_held and power<=POWER_MAX:
        power = power + posdeltaPower
    elif power>POWER_MIN:
        power = power + negdeltaPower

#fix arrow trajectory
def shoot_arrow():
    global arrow_flying, arrow_pos, arrow_vel, arrow_stuck, arrow_rot_pitch, arrows_left,player_x,player_z

    if arrow_flying or arrows_left <= 0:
        return

    arrows_left -= 1
    arrow_stuck  = False
    arrow_flying = True

    # Launch from archer's hand position
    arrow_pos = [player_x+0.3, 1.4, player_z]

    yaw_r   = math.radians(aim_yaw)
    pitch_r = math.radians(aim_pitch)

    # Velocity components
    arrow_vel[0] = power * math.sin(yaw_r) * math.cos(pitch_r)   # left/right
    arrow_vel[1] = -(power * math.sin(pitch_r))                       # up
    arrow_vel[2] = -power * math.cos(yaw_r) * math.cos(pitch_r)   # forward

    arrow_rot_pitch = aim_pitch


def update_physics(dt):
    global arrow_flying, arrow_pos, arrow_vel, arrow_stuck, arrow_stuck_timer, arrow_rot_pitch

    if not arrow_flying:
        return

    if arrow_stuck:
        arrow_stuck_timer -= dt
        if arrow_stuck_timer <= 0:
            arrow_flying = False
            arrow_stuck  = False
        return

    # Apply gravity
    arrow_vel[1] += GRAVITY * dt

    # Apply wind
    arrow_vel[0] += wind_x * dt * 0.5
    arrow_vel[2] += wind_z * dt * 0.5

    # Update position
    arrow_pos[0] += arrow_vel[0] * dt
    arrow_pos[1] += arrow_vel[1] * dt
    arrow_pos[2] += arrow_vel[2] * dt

    # Update visual pitch to follow velocity direction
    hspeed = math.sqrt(arrow_vel[0]**2 + arrow_vel[2]**2)
    if hspeed > 0.01:
        arrow_rot_pitch = math.degrees(math.atan2(arrow_vel[1], hspeed))

    # Ground collision
    if arrow_pos[1] <= 0:
        arrow_pos[1] = 0
        arrow_flying = False
        return

    # Check target collision
    check_arrow_hit()

    # Out of range
    if arrow_pos[2] < -60 or abs(arrow_pos[0]) > 40:
        arrow_flying = False


def check_arrow_hit():
    global arrow_flying, arrow_stuck, arrow_stuck_timer, arrows_left, score, combo, last_hit_time, targets, challengeMode, challengeTimer

    for t in targets:
        if t['hit']:
            continue

        dx = arrow_pos[0] - t['x']
        dy = arrow_pos[1] - t['y']
        dz = arrow_pos[2] - t['z']
        dist = math.sqrt(dx*dx + dy*dy + dz*dz)

        sz = t['size']
        if dist < sz * 1.05:
            t['hit'] = True
            arrow_stuck = True
            arrow_stuck_timer = 1.5

            # Calculate ring and score
            ring_dist = dist / sz   # 0=bullseye, 1=edge
            if ring_dist < 0.20:
                pts = 10; ring = 5   # bullseye
                if challengeMode:
                    challengeTimer += 10
                    arrows_left += 4
            elif ring_dist < 0.40:
                pts = 7;  ring = 4
                if challengeMode:
                    challengeTimer += 9
                    arrows_left += 3
            elif ring_dist < 0.60:
                pts = 5;  ring = 3
                if challengeMode:
                    arrows_left += 7
            elif ring_dist < 0.80:
                pts = 3;  ring = 2
                if challengeMode:
                    arrows_left += 6
            else:
                pts = 1;  ring = 1
                if challengeMode:
                    arrows_left += 5
            t['hit_ring'] = ring

            # Combo
            now = time.time()
            if now - last_hit_time < 5.0:
                combo += 1
            else:
                combo = 1
            last_hit_time = now

            bonus = int(pts * (1 + 0.5 * (current_level - 1)))
            score += bonus * combo
                
            break


def update_targets(dt):
    global targets, challengeMode

    for i, t in enumerate(targets):

        # Replace hit target in challenge mode
        if t['hit'] and challengeMode:
            targets[i] = replaceHitTarget()
            continue

        # Skip hit targets in normal mode
        if t['hit'] and not challengeMode:
            continue

        # Movement update
        t['move_t'] += dt
        mt = t['move_type']

        if mt == 'linear':
            t['x'] = t['base_x'] + 3.0 * math.sin(t['move_t'])

        elif mt == 'circular':
            t['x'] = t['base_x'] + 3.0 * math.cos(t['move_t'])
            t['z'] = t['base_z'] + 3.0 * math.sin(t['move_t'])


def replaceHitTarget():
    p = [random.randint(-7, 7), random.randint(1, 3), random.randint(-25, -10)]

    return {
        'x': p[0],
        'y': p[1],
        'z': p[2],
        'size': 0.6,
        'hit': False,
        'move_type': random.choice(['linear', 'circular']),
        'move_t': 0.0,
        'base_x': p[0],
        'base_z': p[2],
        'hit_ring': 0
    }

def all_targets_hit():
    return all(t['hit'] for t in targets)


# ============================================================
# GLUT CALLBACKS
# ============================================================

last_time = [time.time()]

#review
def showScreen():
    global last_time, challengeMode, challengeTimer

    now = time.time()
    dt  = min(now - last_time[0], 0.05)
    last_time[0] = now

    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()

    if game_state == 'menu':
        draw_menu()
        glutSwapBuffers()
        return

    if game_state == 'game_over':
        setup_camera()
        draw_sky()
        draw_ground()
        draw_game_over()
        glutSwapBuffers()
        return

    if game_state == 'level_clear':
        setup_camera()
        draw_sky()
        draw_ground()
        draw_level_clear()
        glutSwapBuffers()
        return

    # --- playing ---
    updatePower()
    update_targets(dt)
    update_physics(dt)
    if challengeMode:
        challengeTimer -= dt
        challengeTimer = max(0, challengeTimer)
    check_level_state()

    setup_camera()

    # Sky first (no depth test)
    draw_sky()

    # 3D Scene
    draw_ground()
    draw_trees()
    draw_archer()
    draw_wind()

    for t in targets:
        draw_target(t)

    if arrow_flying or arrow_stuck:
        yaw_deg = math.degrees(math.atan2(arrow_vel[0], -arrow_vel[2])) if (abs(arrow_vel[0]) > 0.001 or abs(arrow_vel[2]) > 0.001) else aim_yaw
        draw_arrow_object(arrow_pos, arrow_rot_pitch, -yaw_deg)

    draw_aim_indicator()
    draw_hud()

    glutSwapBuffers()

#review
def check_level_state():
    global game_state, level_message, level_msg_timer, level_msg_timer, challengeMode, challengeTimer

    if game_state != 'playing':
        return
    
    if not challengeMode:
        if all_targets_hit():
            game_state = 'level_clear'
            return

        if arrows_left <= 0 and not arrow_flying:
            if not all_targets_hit():
                game_state = 'game_over'
    elif challengeTimer <= 0 or (arrows_left <= 0 and not arrow_flying):
        game_state = 'game_over'


def start_level(level):
    global targets, arrow_flying, arrow_stuck, game_state, current_level, score

    current_level = level
    targets = build_level(level)
    arrow_flying = False
    arrow_stuck  = False
    game_state   = 'playing'

#code is following template
def keyboard_listener(key, x, y):
    global aim_pitch, aim_yaw, power, game_state, current_level, score, arrows_left
    global firstperson, camera_yaw, camera_pitch, camera_zoom, challengeMode, challengeTimer
    global player_mode, player_x, player_z, arrow_flying
    global power, last_time, right_button_held

    # --- Handle ESC to return to menu (global, always active) ---
    if key == b'\x1b':
        game_state = 'menu'
        score = 0
        challengeTimer = 100
        power = 10
        right_button_held = False
        last_time[0] = time.time()
        challengeMode = False
        player_mode = 'shooting'
        player_x = 0
        player_z = 0
        return

    # Menu
    if game_state == 'menu':
        if key == b'\r' or key == b'\n':
            start_level(current_level)
        elif key == b'c':
            challengeMode = True
            start_level(0)
        else:
            for lvl in range(1, MAX_LEVELS + 1):
                if key == str(lvl).encode():
                    current_level = lvl
                    start_level(lvl)
        return

    # Level clear
    if game_state == 'level_clear':
        if key == b'\r' or key == b'\n':
            if current_level < MAX_LEVELS:
                start_level(current_level + 1)
            else:
                game_state = 'menu'
        return

    # Game over
    if game_state == 'game_over':
        if key == b'r' or key == b'R':
            score = 0
            challengeTimer = 100
            power = 10
            right_button_held = False
            last_time[0] = time.time()
            player_mode = 'shooting'
            player_x = 0
            player_z = 0
            start_level(current_level)
        return

    # Mode switch stuff
    if game_state != 'playing':
        return

    if player_mode == 'movement':
        if key == b'w':
            if player_z - 0.5 > -20:
                player_z -= 0.5
        elif key == b's':
            if player_z + 0.5 < 5:  
                player_z += 0.5
        elif key == b'a':
            if player_x - 0.5 > -20:  
                player_x -= 0.5
        elif key == b'd':
            if player_x + 0.5 < 20:  
                player_x += 0.5
        elif key == b' ':
            player_mode = 'shooting'
        elif key == b'f':
            firstperson = not firstperson
        elif key == b'r' or key == b'R':
            score = 0
            challengeTimer = 100
            power = 10
            right_button_held = False
            last_time[0] = time.time()
            player_mode = 'shooting'
            player_x = 0
            player_z = 0
            start_level(current_level)
        return

    elif player_mode == 'shooting':
        if key == b'w':
            aim_pitch = max(aim_pitch - 1.0, -50.0)
        elif key == b's':
            aim_pitch = min(aim_pitch + 1.0, 50.0)
        elif key == b'a':
            aim_yaw -= 1.0
            if firstperson:
                camera_yaw -= 1.0
        elif key == b'd':
            aim_yaw += 1.0
            if firstperson:
                camera_yaw += 1.0
        elif key == b' ':
            player_mode = 'movement'
        elif key == b'f':
            firstperson = not firstperson
        elif key == b'r' or key == b'R':
            score = 0
            challengeTimer = 100
            power = 10
            right_button_held = False
            last_time[0] = time.time()
            player_mode = 'shooting'
            player_x = 0
            player_z = 0
            start_level(current_level)
        return

def special_key_listener(key, x, y):
    global camera_yaw, camera_pitch
    if key == GLUT_KEY_LEFT:
        camera_yaw -= 5.0
    elif key == GLUT_KEY_RIGHT:
        camera_yaw += 5.0
    elif key == GLUT_KEY_UP:
        camera_pitch = min(camera_pitch + 3.0, 80.0)
    elif key == GLUT_KEY_DOWN:
        camera_pitch = max(camera_pitch - 3.0, 2.0)

def mouse_listener(button, state, x, y):
    global right_button_held
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN:
        shoot_arrow()
    if button == GLUT_RIGHT_BUTTON:
        if state == GLUT_DOWN:
            right_button_held = True
        elif state == GLUT_UP:
            right_button_held = False

def idle():
    glutPostRedisplay()


def main():
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(WINDOW_WIDTH, WINDOW_HEIGHT)
    glutInitWindowPosition(50, 50)
    glutCreateWindow(b"3D Archery Simulator")

    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboard_listener)
    glutSpecialFunc(special_key_listener)
    glutMouseFunc(mouse_listener)
    glutIdleFunc(idle)
    init_wind_particles()

    glutMainLoop()

if __name__ == "__main__":
    main()