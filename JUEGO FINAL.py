from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import random
import math
import time as pytime

# INICIALIZACIÓN LIMPIA Y SEGURA
app = Ursina()

window.title = 'Synthwave Arena: Edición Definitiva'
window.exit_button.visible = False
window.fps_counter.enabled = True
window.color = color.hex('#080910') # Fondo oscuro cinemático

# ==========================================
# 1. ENTORNO Y LÍMITES SEGUROS
# ==========================================
suelo = Entity(model='plane', scale=(350, 1, 350), color=color.hex('#101223'), collider='box')

class MuroPerimetral(Entity):
    def __init__(self, position, scale):
        super().__init__(position=position, scale=scale, collider='box', visible=False)

# Muros invisibles perimetrales
MuroPerimetral(position=(0, 5, 160), scale=(350, 10, 2))
MuroPerimetral(position=(0, 5, -160), scale=(350, 10, 2))
MuroPerimetral(position=(160, 5, 0), scale=(2, 10, 350))
MuroPerimetral(position=(-160, 5, 0), scale=(2, 10, 350))

entidades_nivel = []
elementos_mapa = []

# ==========================================
# 2. ESTADOS Y CONTROL DE MISIÓN
# ==========================================
mision = {
    'estado': 'jugando',
    'nivel': 1,
    'puntos': 0,
    'enemigos_restantes': 0,
    'hp_jugador': 100,
    'arma_actual': 1 
}

armas = {
    1: {'nombre': 'Rifle de Plasma Menta', 'vel': 400, 'dano': 40, 'col': color.hex('#00ffcc'), 'cadencia': 0.12},
    2: {'nombre': 'Cañón de Gravitones', 'vel': 160, 'dano': 180, 'col': color.hex('#ff66cc'), 'cadencia': 0.75}
}
cooldown_disparo = 0.0
cooldown_dash = 0.0

# ==========================================
# 3. ARMA EN PRIMERA PERSONA Y SISTEMA DE APUNTADO (ADS)
# ==========================================
arma_view = Entity(parent=camera, position=(0.32, -0.25, 0.65), rotation=(0, -5, 0))
cuerpo_arma = Entity(parent=arma_view, model='cube', color=color.hex('#1c1f33'), scale=(0.09, 0.12, 0.5))
cañon_arma = Entity(parent=arma_view, model='cube', color=color.hex('#00ffcc'), scale=(0.035, 0.035, 0.55), position=(0, 0.05, 0.05))
luz_arma = Entity(parent=arma_view, model='sphere', color=color.yellow, scale=0.04, position=(0, 0.09, 0.1))
muzzle_flash = Entity(parent=arma_view, model='sphere', color=color.white, scale=0.25, position=(0, 0.05, 0.3), enabled=False)

def animar_disparo():
    arma_view.z = 0.55 
    arma_view.animate_position((0.32, -0.25, 0.65), duration=0.06) 
    muzzle_flash.enabled = True
    invoke(setattr, muzzle_flash, 'enabled', False, delay=0.03)

# ==========================================
# 4. INTERFAZ GRÁFICA (HUD) DINÁMICA
# ==========================================
mira_hud = Entity(parent=camera.ui, model='circle', color=color.hex('#00ffcc'), scale=0.004)

ui_titulo = Text(text="SYNTHWAVE ARENA", position=(-0.85, 0.46), scale=1.3, color=color.hex('#ff66cc'))
ui_nivel = Text(text="Oleada: 1", position=(-0.85, 0.41), scale=1.1, color=color.white)
ui_puntos = Text(text="Puntos: 0", position=(-0.85, 0.37), scale=1.1, color=color.hex('#00ffcc'))
ui_hp = Text(text="Integridad: 100%", position=(-0.85, 0.33), scale=1.2, color=color.hex('#55ff55'))
ui_dash = Text(text="Propulsor [SHIFT]: LISTO", position=(-0.85, 0.28), scale=1.0, color=color.hex('#ffbb00'))
ui_arma = Text(text="Arma: Rifle Menta", position=(-0.85, 0.24), scale=1.0, color=color.hex('#00ffcc'))
ui_ads = Text(text="[Clic Derecho] Apuntar / Zoom", position=(-0.85, 0.19), scale=0.9, color=color.hex('#8888aa'))

ui_centro = Text(text="", position=(0, 0.15), origin=(0,0), scale=2, color=color.white)

def mostrar_mensaje(texto, col, tiempo=2.5):
    if mision['estado'] == 'jugando':
        ui_centro.text = texto
        ui_centro.color = col
        invoke(limpiar_mensaje, delay=tiempo)

def limpiar_mensaje():
    if mision['estado'] == 'jugando': ui_centro.text = ""

def actualizar_hud():
    hp_val = max(0, int(mision['hp_jugador']))
    ui_hp.text = f"Integridad: {hp_val}%"
    ui_hp.color = color.hex('#55ff55') if hp_val > 40 else color.hex('#ff3333')
    ui_puntos.text = f"Puntos: {mision['puntos']}"

def sacudir_camara():
    if mision['estado'] == 'jugando':
        camera.x, camera.y = random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15)
        invoke(restaurar_camara, delay=0.08)

def restaurar_camara(): camera.x, camera.y = 0, 0

def procesar_game_over():
    if mision['hp_jugador'] <= 0 and mision['estado'] == 'jugando':
        mision['estado'] = 'game_over'
        mision['hp_jugador'] = 0
        actualizar_hud()
        jugador.speed = 0
        ui_centro.text = "SISTEMAS COLAPSADOS\n\nPresiona [ESC] para salir."
        ui_centro.scale = 2.5
        ui_centro.color = color.hex('#ff3333')
        Entity(parent=camera.ui, model='quad', color=color.rgba(120, 0, 0, 180), scale=(2,2), z=1)

# ==========================================
# 5. PARTÍCULAS Y BALÍSTICA (CON HEADSHOTS)
# ==========================================
class ParticulaEstilizada(Entity):
    def __init__(self, pos, col):
        super().__init__(model='sphere', scale=random.uniform(0.06, 0.18), color=col, position=pos)
        self.vel = Vec3(random.uniform(-8,8), random.uniform(4,14), random.uniform(-8,8))
        invoke(destroy, self, delay=random.uniform(0.4, 1.0))

    def update(self):
        self.position += self.vel * time.dt
        self.vel.y -= 22 * time.dt
        self.scale *= 1 - (time.dt * 3)

def generar_efecto(pos, col, cant=12):
    for _ in range(cant): ParticulaEstilizada(pos, col)

class Proyectil(Entity):
    def __init__(self, stats):
        pos_inicial = camera.world_position + (camera.forward * 0.8) + (camera.right * 0.2) + (camera.down * 0.08)
        super().__init__(
            model='sphere', color=stats['col'], scale=0.15, 
            position=pos_inicial, collider='box'
        )
        self.direccion = camera.forward
        self.velocidad = stats['vel']
        self.dano = stats['dano']
        self.vida = 1.2

    def update(self):
        if mision['estado'] != 'jugando': return
        self.position += self.direccion * self.velocidad * time.dt
        self.vida -= time.dt
        if self.vida <= 0:
            destroy(self)
            return

        hit = self.intersects()
        if hit.hit:
            if hasattr(hit.entity, 'recibir_dano'):
                # SISTEMA DE HEADSHOTS: Si el impacto ocurre en la parte superior (cabeza)
                es_headshot = False
                if hit.world_point.y >= hit.entity.world_y + 0.6:
                    es_headshot = True

                dano_final = self.dano * 2.5 if es_headshot else self.dano
                
                if es_headshot:
                    mostrar_mensaje("¡HEADSHOT CRÍTICO! 💥", color.hex('#ff00ff'), 0.8)
                    generar_efecto(hit.world_point, color.hex('#ff00ff'), 20)
                else:
                    generar_efecto(hit.world_point, self.color, 10)

                hit.entity.position += self.direccion * 0.6
                hit.entity.recibir_dano(dano_final)
            else:
                generar_efecto(self.position, color.white, 4)
            destroy(self)

# ==========================================
# 6. ENTORNO VIVO (Pilares, Anillos y Cubos de Datos)
# ==========================================
class PilarNeón(Entity):
    def __init__(self, pos, escala):
        super().__init__(model='cube', position=pos, scale=escala, color=color.hex('#1b1e30'), collider='box')
        Entity(parent=self, model='cube', color=color.hex('#00ffcc'), scale=(1.02, 0.08, 1.02), y=0.48)
        elementos_mapa.append(self)

class AnilloHolográfico(Entity):
    def __init__(self, pos):
        super().__init__(model='ring', color=color.hex('#ff66cc'), position=pos, scale=random.uniform(8, 15), rotation=(90, 0, 0))
        elementos_mapa.append(self)
    def update(self):
        self.rotation_z += 10 * time.dt

class CuboDeDatos(Entity):
    def __init__(self, pos):
        super().__init__(model='cube', color=color.hex('#00ffff'), position=pos, scale=random.uniform(1.5, 3.0))
        elementos_mapa.append(self)
    def update(self):
        self.rotation_x += 20 * time.dt
        self.rotation_y += 30 * time.dt

# ==========================================
# 7. PERSONAJES CON PERSONALIDAD Y FORMA REAL
# ==========================================
class PersonajeEstilizado(Entity):
    def __init__(self, x, z, rol):
        super().__init__(position=(x, 1.0, z), collider='box')
        self.rol = rol
        self.t_inicio = pytime.time()
        
        if rol == "aliado":
            self.hp_max, self.velocidad = 60, 3.5
            col_principal = color.hex('#00ffcc') 
            self.scale = (0.9, 1.7, 0.9)
            self.frases = ["¡Gracias por el rescate!", "¡Sácame de aquí!", "¡Eres increíble!", "¡Cuidado con los titanes!"]
        elif rol == "enemigo_veloz":
            self.hp_max, self.velocidad = 50 + (10 * mision['nivel']), 8.0 + (0.5 * mision['nivel'])
            col_principal = color.hex('#ff6699') 
            self.scale = (0.8, 1.4, 0.8)
        else: 
            self.hp_max, self.velocidad = 220 + (40 * mision['nivel']), 3.0
            col_principal = color.hex('#9966ff') 
            self.scale = (1.5, 2.2, 1.5)

        self.hp = self.hp_max
        self.col_base = col_principal

        self.torso = Entity(parent=self, model='cube', color=col_principal, scale=(0.7, 0.9, 0.5), y=0.2)
        self.cabeza = Entity(parent=self, model='sphere', color=color.hex('#2b2f45'), scale=0.6, y=0.9)
        
        if rol == "aliado":
            Entity(parent=self.cabeza, model='cube', color=color.hex('#00ffff'), scale=(0.7, 0.25, 0.4), z=0.25)
            self.antena = Entity(parent=self.cabeza, model='cylinder', color=color.white, scale=(0.08, 0.5, 0.08), y=0.4)
            Entity(parent=self.antena, model='sphere', color=color.yellow, scale=0.4, y=0.5)
        else:
            self.ojo = Entity(parent=self.cabeza, model='sphere', color=color.yellow, scale=0.35, z=0.3)
            Entity(parent=self.torso, model='cube', color=color.hex('#141622'), scale=(1.3, 0.3, 0.6), y=0.3)

        txt_etiq = "INGENIERO" if rol == "aliado" else ("GLITCH-R" if rol == "enemigo_veloz" else "TITÁN GOLEM")
        self.dialogo = Text(parent=self, text=txt_etiq, y=1.7, billboard=True, scale=3.5, color=col_principal, origin=(0,0))
        self.t_dialogo = random.uniform(1, 4)

        self.barra_hp = Entity(parent=self, model='quad', color=color.hex('#55ff55'), scale=(1.1, 0.12), y=1.4, billboard=True)
        entidades_nivel.append(self)

    def recibir_dano(self, cant):
        if mision['estado'] != 'jugando': return
        self.hp -= cant
        
        self.torso.color = color.white
        invoke(setattr, self.torso, 'color', self.col_base, delay=0.1)

        porc = max(self.hp / self.hp_max, 0)
        self.barra_hp.scale_x = 1.1 * porc
        if porc < 0.4: self.barra_hp.color = color.hex('#ff3333')

        if self.hp <= 0:
            if self.rol != "aliado":
                mision['enemigos_restantes'] -= 1
                mision['puntos'] += (250 if self.rol == "enemigo_tanque" else 100)
                generar_efecto(self.position, self.col_base, 20)
                actualizar_hud()
                verificar_victoria()
            else:
                mision['hp_jugador'] -= 50
                generar_efecto(self.position, color.hex('#ff3333'), 20)
                mostrar_mensaje("¡FUEGO AMIGO!\nPenalización: -50% Integridad", color.hex('#ff3333'))
                sacudir_camara()
                actualizar_hud()
                procesar_game_over()

            if self in entidades_nivel: entidades_nivel.remove(self)
            destroy(self)

    def update(self):
        if mision['estado'] != 'jugando': return
        dist = distance(jugador.position, self.position)

        if self.rol == "aliado":
            self.t_dialogo -= time.dt
            if self.t_dialogo <= 0:
                self.dialogo.text = random.choice(self.frases)
                self.t_dialogo = random.uniform(3, 7)
            self.torso.y = 0.2 + math.sin(pytime.time() * 6) * 0.08
        else:
            if 2.0 < dist < 70:
                self.look_at_2d(jugador.position, 'y')
                if self.rol == "enemigo_veloz":
                    desvio = math.sin(pytime.time() * 8) * 6
                    self.position += (self.forward * self.velocidad + self.right * desvio) * time.dt
                else:
                    self.position += self.forward * self.velocidad * time.dt
            elif dist <= 2.0:
                dano = (35 if self.rol == "enemigo_tanque" else 18) * time.dt
                mision['hp_jugador'] -= dano
                sacudir_camara()
                actualizar_hud()
                procesar_game_over()

class CelulaEnergia(Entity):
    def __init__(self, x, z):
        super().__init__(model='diamond', color=color.hex('#00ffcc'), position=(x, 0.8, z), collider='box', scale=(0.6, 0.9, 0.6))
        elementos_mapa.append(self)

    def update(self):
        if mision['estado'] != 'jugando': return
        self.rotation_y += 120 * time.dt
        self.y = 0.8 + math.sin(pytime.time() * 4) * 0.2
        
        if distance(self.position, jugador.position) < 2.0:
            mision['hp_jugador'] = min(100, mision['hp_jugador'] + 45)
            generar_efecto(self.position, color.hex('#00ffcc'), 15)
            actualizar_hud()
            mostrar_mensaje("+45% ENERGÍA RESTAURADA", color.hex('#00ffcc'))
            if self in elementos_mapa: elementos_mapa.remove(self)
            destroy(self)

# ==========================================
# 8. CONTROL DE OLEADAS Y MAPA
# ==========================================
jugador = FirstPersonController(y=2, speed=12, jump_height=1.5)

def verificar_victoria():
    if mision['enemigos_restantes'] <= 0 and mision['estado'] == 'jugando':
        mision['nivel'] += 1
        mision['hp_jugador'] = min(100, mision['hp_jugador'] + 30)
        actualizar_hud()
        mostrar_mensaje(f"¡OLEADA SUPERADA!\nIniciando Oleada {mision['nivel']}...", color.hex('#00ffcc'), 3)
        invoke(generar_nivel, delay=3)

def generar_nivel():
    for e in entidades_nivel: destroy(e)
    for o in elementos_mapa: destroy(o)
    entidades_nivel.clear()
    elementos_mapa.clear()

    nvl = mision['nivel']
    ui_nivel.text = f"Oleada: {nvl}"

    # Generación de pilares y entorno rico
    for _ in range(24):
        w = random.choice([3, 5])
        h = random.choice([4, 7, 10])
        d = random.choice([3, 5])
        x, z = random.randint(-90, 90), random.randint(20, 110)
        PilarNeón((x, h/2, z), (w, h, d))

    # Anillos holográficos y cubos de datos flotantes en el entorno
    for _ in range(5):
        AnilloHolográfico((random.randint(-100, 100), random.randint(25, 45), random.randint(40, 120)))
    for _ in range(4):
        CuboDeDatos((random.randint(-80, 80), random.randint(15, 30), random.randint(30, 100)))

    cant_veloz = 3 + nvl
    cant_tanques = nvl // 2
    mision['enemigos_restantes'] = cant_veloz + cant_tanques

    for _ in range(cant_veloz):
        PersonajeEstilizado(random.randint(-80, 80), random.randint(30, 100), "enemigo_veloz")
    for _ in range(cant_tanques):
        PersonajeEstilizado(random.randint(-80, 80), random.randint(35, 100), "enemigo_tanque")
    for _ in range(3):
        PersonajeEstilizado(random.randint(-60, 60), random.randint(15, 70), "aliado")
    for _ in range(2):
        CelulaEnergia(random.randint(-70, 70), random.randint(20, 90))

# ==========================================
# 9. CONTROLES Y BUCLE DE JUEGO (ADS y ZOOM)
# ==========================================
def input(key):
    global cooldown_dash
    if key in ('escape', 'q'):
        mouse.locked = False
        application.quit()

    if mision['estado'] == 'jugando':
        if key == 'shift' and cooldown_dash <= 0:
            jugador.position += camera.forward * 12
            cooldown_dash = 2.5
            ui_dash.text = "Propulsor: CARGANDO..."
            ui_dash.color = color.hex('#ff3333')
            sacudir_camara()

        if key == '1':
            mision['arma_actual'] = 1
            cañon_arma.color = armas[1]['col']
            ui_arma.text = "Arma: Rifle Menta"
            ui_arma.color = armas[1]['col']
        if key == '2':
            mision['arma_actual'] = 2
            cañon_arma.color = armas[2]['col']
            ui_arma.text = "Arma: Cañón Gravitón"
            ui_arma.color = armas[2]['col']

def update():
    global cooldown_disparo, cooldown_dash
    
    # SISTEMA DE APUNTADO (ADS): Clic derecho acerca la cámara (Zoom) para objetivos lejanos
    if held_keys['right mouse']:
        camera.fov = lerp(camera.fov, 45, 12 * time.dt)
        arma_view.position = lerp(arma_view.position, (0.0, -0.15, 0.5), 12 * time.dt)
    else:
        camera.fov = lerp(camera.fov, 90, 12 * time.dt)
        arma_view.position = lerp(arma_view.position, (0.32, -0.25, 0.65), 12 * time.dt)

    moviendose = held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d']
    frecuencia = 14 if moviendose else 3
    amplitud = 0.022 if moviendose else 0.005
    arma_view.y = (-0.25 if not held_keys['right mouse'] else -0.15) + math.sin(pytime.time() * frecuencia) * amplitud
    
    if cooldown_disparo > 0: cooldown_disparo -= time.dt
    if cooldown_dash > 0:
        cooldown_dash -= time.dt
        if cooldown_dash <= 0:
            ui_dash.text = "Propulsor [SHIFT]: LISTO"
            ui_dash.color = color.hex('#ffbb00')

    if held_keys['left mouse'] and cooldown_disparo <= 0 and mision['estado'] == 'jugando':
        arma_stats = armas[mision['arma_actual']]
        cooldown_disparo = arma_stats['cadencia']
        Proyectil(arma_stats)
        animar_disparo()

generar_nivel()
app.run()