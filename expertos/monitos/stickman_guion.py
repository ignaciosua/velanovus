import argparse, json, math, os, re, subprocess, sys, unicodedata, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stickman_base as E
import stickman_figura as F
import stickman_escena as S
import stickman_casa as C
import stickman_agua as A
import stickman_vuelo as V
from stickman_acciones import Monito, SUELO, escena_objetos, envolvente

# ---------- catalogo: tipos genericos (propiedades y geometria) y objetos con dibujo ----------
# props: sostenible (se toma con una mano), bebible, comestible, lanzable, empujable, asiento, superficie, cama, vehiculo, luz, contenedor
TIPOS = {
    "bebida": dict(props={"sostenible", "bebible"}, alto=56, ancla=(.5, .6), sprite="vaso"),
    "comida": dict(props={"sostenible", "comestible"}, alto=40, ancla=(.5, .55), sprite="vaso"),
    "cosa": dict(props={"sostenible"}, alto=50, ancla=(.5, .5), sprite="caja"),
    "pelota": dict(props={"sostenible", "lanzable"}, alto=44, ancla=(.5, .5), sprite="pelota"),
    "papel": dict(props={"sostenible"}, alto=72, ancla=(.5, .5), sprite="mapa"),
    "linterna": dict(props={"sostenible", "luz"}, alto=78, ancla=(.5, .04), sprite="linterna"),
    "caja": dict(props={"empujable", "cargable", "contenedor", "abrible"}, alto=130, ancla=(.5, 1.), sprite="caja", abierto="caja_abierta",
                 manija=(.5, .08), boca=(.5, .12), ancla_mano=(.5, .55)),
    "refri": dict(props={"abrible", "contenedor"}, alto=330, ancla=(.5, 1.), sprite="refri", abierto="refri_abierto", manija=(.12, .32), boca=(.5, .42)),
    "puerta": dict(props={"abrible"}, alto=260, ancla=(.5, 1.), sprite="puerta", abierto="puerta_abierta", manija=(.84, .55)),
    "tele": dict(props={"prendible"}, alto=170, ancla=(.5, 1.), sprite="tele", pantalla=(.05, .01, .95, .5), boton=(.5, .72)),
    "lampara": dict(props={"prendible"}, alto=320, ancla=(.5, 1.), sprite="lampara_pie", luz=(.5, .1), boton=(.5, .3)),
    "escoba": dict(props={"sostenible"}, alto=200, ancla=(.5, .22), sprite="escoba", uso="barrer"),
    "telefono": dict(props={"sostenible"}, alto=34, ancla=(.5, .5), sprite="telefono", uso="telefono"),
    "camara": dict(props={"sostenible"}, alto=30, ancla=(.5, .5), sprite="camara", uso="foto"),
    "libro": dict(props={"sostenible"}, alto=50, ancla=(.5, .5), sprite="libro", uso="lee"),
    "guitarra": dict(props={"sostenible"}, alto=180, ancla=(.5, .68), giro_mano=62, sprite="guitarra", uso="guitarra"),
    "estufa": dict(props={"superficie"}, alto=150, ancla=(.5, 1.), superficie=.78, sprite="estufa", uso="revolver"),
    "laptop": dict(props={"sostenible"}, alto=40, ancla=(.5, .9), sprite="laptop", uso="teclear"),
    "escalera_mano": dict(props={"trepable"}, alto=420, ancla=(.5, 1.), sprite="escalera_mano", peldanos=5),
    "silla": dict(props={"asiento"}, alto=170, ancla=(.5, 1.), asiento=.52, sprite="silla"),
    "banca": dict(props={"asiento", "largo"}, alto=150, ancla=(.5, 1.), asiento=86 / 150, sprite="banca"),
    "sofa": dict(props={"asiento", "largo"}, alto=140, ancla=(.5, 1.), asiento=.6, sprite="sofa"),
    "mesa": dict(props={"superficie"}, alto=130, ancla=(.5, 1.), superficie=.96, sprite="mesa"),
    "cama": dict(props={"cama", "asiento"}, alto=250, ancla=(.5, 1.), colchon=.55, almohada=.3, asiento=.45, sprite="cama"),
    "auto": dict(props={"vehiculo"}, alto=270, ancla=(.5, 1.), espejo=True, ventana=(.22, .08, .71, .40), sprite="auto", vehiculo="auto"),
    "bici": dict(props={"vehiculo"}, alto=190, ancla=(.5, 1.), sprite="bici", vehiculo="bici", sillin=(.34, .11), manubrio=(.63, .06), pedal=(.45, .70)),
    "escalera": dict(props={"escalera"}, alto=0, ancla=(.5, 1.)),
    "toalla": dict(props={"tumbable"}, alto=22, ancla=(.5, 1.), sprite="toalla"),
    "sombrilla": dict(props=set(), alto=330, ancla=(.5, .97), sprite="sombrilla"),
}
ALIAS = {"vaso": "bebida", "jugo": "bebida", "agua": "bebida", "refresco": "bebida", "cafe": "bebida", "taza": "bebida", "leche": "bebida",
         "te": "bebida", "glass": "bebida", "juice": "bebida", "cup": "bebida", "coffee": "bebida", "water": "bebida", "soda": "bebida",
         "manzana": "comida", "pan": "comida", "sandwich": "comida", "pizza": "comida", "galleta": "comida", "apple": "comida", "food": "comida",
         "comida": "comida", "fruta": "comida", "cookie": "comida", "bread": "comida", "pastel": "comida", "cake": "comida", "taco": "comida",
         "torta": "comida", "platano": "comida", "banana": "comida", "naranja": "comida", "orange": "comida", "helado": "comida", "ice_cream": "comida", "pelota": "pelota", "balon": "pelota", "ball": "pelota",
         "mapa": "papel", "carta": "papel", "libro": "libro", "cuaderno": "libro", "revista": "libro", "magazine": "libro", "hoja": "papel", "map": "papel", "letter": "papel", "book": "libro", "nota": "papel",
         "linterna": "linterna", "lantern": "linterna", "flashlight": "linterna", "caja": "caja", "box": "caja", "maleta": "caja",
         "lampara": "lampara", "lamp": "lampara", "refri": "refri", "refrigerador": "refri", "nevera": "refri", "fridge": "refri",
         "refrigerator": "refri", "puerta": "puerta", "door": "puerta", "tele": "tele", "television": "tele", "televisor": "tele", "tv": "tele",
         "escoba": "escoba", "broom": "escoba", "telefono": "telefono", "celular": "telefono", "phone": "telefono", "camara": "camara",
         "camera": "camara", "guitarra": "guitarra", "guitar": "guitarra", "estufa": "estufa", "stove": "estufa", "laptop": "laptop",
         "computadora": "laptop", "computer": "laptop", "escalera_mano": "escalera_mano", "ladder": "escalera_mano",
         "suitcase": "caja", "silla": "silla", "chair": "silla", "sillon": "silla", "sofa": "sofa", "banca": "banca", "banco": "banca",
         "bench": "banca", "couch": "sofa", "mesa": "mesa", "table": "mesa", "escritorio": "mesa", "desk": "mesa", "cama": "cama", "bed": "cama",
         "auto": "auto", "carro": "auto", "coche": "auto", "car": "auto", "taxi": "auto", "camioneta": "auto", "bici": "bici", "bicicleta": "bici",
         "bike": "bici", "bicycle": "bici", "escalera": "escalera", "escaleras": "escalera", "stairs": "escalera",
         "toalla": "toalla", "towel": "toalla", "camastro": "toalla", "sombrilla": "sombrilla", "parasol": "sombrilla", "umbrella": "sombrilla"}
SPRITE_PROPIO = {"vaso", "pelota", "mapa", "linterna", "caja", "silla", "banca", "mesa", "cama", "auto", "bici"}   # palabras con png propio
LUGARES = {"izquierda": -.36, "centro-izquierda": -.18, "centro": 0., "centro-derecha": .18, "derecha": .36,
           "left": -.36, "center-left": -.18, "center": 0., "center-right": .18, "right": .36}
PLANOS = {"delante": 930., "front": 930., "normal": 1000., "detras": 1300., "behind": 1300., "fondo": 1450., "back": 1450.}
VOZ_MUJER = {"ana", "nina"}
ZONAS = {"sala": "sala", "living": "sala", "living_room": "sala", "estancia": "sala", "casa": "sala", "house": "sala", "home": "sala",
         "cocina": "cocina", "kitchen": "cocina", "recamara": "recamara", "dormitorio": "recamara", "cuarto": "recamara", "bedroom": "recamara",
         "arriba": "recamara", "upstairs": "recamara", "segundo_piso": "recamara", "abajo": "sala", "downstairs": "sala",
         "calle": "calle", "afuera": "calle", "street": "calle", "outside": "calle"}
# vestirse: solo cambia la ropa (la piel y el cabello son del personaje)
ROPA = {"bano": dict(camisa=None, manga="sin", rayas=None, pantalon="#1f8fe0", pantalon_largo=False, falda=None, zapatos=None),
        "pijama": dict(camisa="#9db7e8", manga="larga", rayas="#f4f4f4", pantalon="#9db7e8", pantalon_largo=True, falda=None),
        "formal": dict(camisa="#262b36", manga="larga", rayas=None, pantalon="#262b36", pantalon_largo=True, falda=None, zapatos="#111111"),
        "abrigo": dict(camisa="#8a5a34", manga="larga", rayas=None),
        "espacial": dict(camisa="#f2f3f5", manga="larga", rayas=None, pantalon="#f2f3f5", pantalon_largo=True, falda=None, zapatos="#8d96a3", casco=True, gorra=None),
        "deporte": dict(camisa="#d23c3c", manga="sin", rayas=None, pantalon="#222222", pantalon_largo=False, falda=None, zapatos="#f4f4f4")}
ROPA_ALIAS = {"traje_espacial": "espacial", "espacial": "espacial", "astronauta": "espacial", "spacesuit": "espacial", "space_suit": "espacial", "traje_de_bano": "bano", "bano": "bano", "swimsuit": "bano", "trunks": "bano", "pijama": "pijama", "pajamas": "pijama",
              "pyjamas": "pijama", "traje": "formal", "formal": "formal", "suit": "formal", "abrigo": "abrigo", "chamarra": "abrigo",
              "coat": "abrigo", "jacket": "abrigo", "deporte": "deporte", "deportiva": "deporte", "sportswear": "deporte"}
TRANSICION = {"corte": 0., "cut": 0., "fundido": .9, "fade": .9, "viaje": 1.4, "travel": 1.4}   # segundos de fundido a negro al entrar y salir
FONDOS = {"ciudad", "cruce", "bosque", "cima", "recamara", "alberca", "playa", "aeropuerto", "cielo", "plataforma", "espacio", "luna", "estudio", "salon", "oficina", "mercado", "consultorio", "jardin"}
NAVES = {"avion", "avioneta", "plane", "airplane", "jet", "cohete", "nave", "rocket", "spaceship", "ship"}   # 'sube al avion'
EN_NAVE = {"avion", "plane", "airplane", "cohete", "rocket", "nave", "asiento", "seat", "cabina", "cabin", "capsula", "capsule"}   # donde empieza
AGUA = {"agua", "alberca", "piscina", "pool", "mar", "sea", "ocean", "oceano", "water"}   # 'entra al agua'



def llano(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn").strip()


def tipo_de(nombre, tipo=None):
    """tipo generico de un objeto por su tipo declarado o por las palabras de su nombre ('vaso de Ana' -> bebida)"""
    for w in [llano(tipo)] if tipo else []:
        if w in TIPOS: return w
        if w in ALIAS: return ALIAS[w]
    n = llano(nombre)
    if re.search(r"escalera de mano|step ?ladder|ladder", n): return "escalera_mano"
    for w in re.findall(r"[a-z]+", n):
        if w in ALIAS: return ALIAS[w]
    return "cosa"


VERBOS = {
    "camina": "camina caminar ir va anda andar walk go goes walks move", "corre": "corre correr run runs", "salta": "salta saltar brinca jump jumps",
    "voltea": "voltea voltear gira turn turns", "espera": "espera esperar wait waits pausa descansa descansar reposa rest rests relax relaxes", "cae": "cae caer tropieza resbala fall falls trip slip",
    "levanta": "levanta levantarse levantate parate stand standup get_up", "sienta": "sienta sentarse sientate sit sits",
    "acuesta": "acuesta acostarse lie liedown", "duerme": "duerme dormir sleep sleeps", "despierta": "despierta despertar wake wakeup",
    "toma": "toma tomar recoge recoger agarra agarrar coge take takes pick pickup grab", "deja": "deja dejar pon poner suelta put puts drop place",
    "guarda": "guarda guardar store pocket", "bebe": "bebe beber toma_de drink drinks sip", "come": "come comer eat eats",
    "da": "da dar entrega entregar give gives hand", "lanza": "lanza lanzar avienta tira throw throws toss", "empuja": "empuja empujar push pushes",
    "sube": "sube subir subirse monta montar enter_vehicle get_in board climb ride_on", "baja": "baja bajar bajarse get_out getout desciende descend",
    "maneja": "maneja manejar conduce conducir pedalea pedalear drive drives ride rides", "da_vuelta": "da_vuelta vuelta uturn u_turn turn_around",
    "abraza": "abraza abrazar hug hugs", "choca": "choca chocar choca_la_mano high_five highfive", "saluda": "saluda saludar wave waves greet",
    "celebra": "celebra celebrar festeja cheer cheers celebrate", "piensa": "piensa pensar think thinks", "triste": "triste llora llorar sad cry cries",
    "sorpresa": "sorprende sorprenderse sorpresa surprised surprise", "enojo": "enoja enojarse enojo angry", "asiente": "asiente asentir nod nods",
    "niega": "niega negar shake shakehead", "rie": "rie reir rie_se sonrie sonreir sonrisa laugh laughs smile smiles", "habla": "habla hablar gesticula talk talks gesture",
    "senala": "senala senalar apunta point points", "mira": "mira mirar observa ve look looks watch", "dice": "dice decir say says",
    "siente": "siente sentir emocion feel feels", "escalera": "sube_escalera baja_escalera",
    # fase 2
    "abre": "abre abrir open opens", "cierra": "cierra cerrar close closes shut", "mete": "mete meter guarda_en put_in puts_in",
    "saca": "saca sacar take_out takes_out", "carga": "carga cargar carry carries lift", "jala": "jala jalar arrastra arrastrar pull pulls drag",
    "usa": "usa usar use uses", "barre": "barre barrer sweep sweeps", "teclea": "teclea teclear escribe_en type types",
    "cocina": "cocina cocinar revuelve revolver cook cooks stir", "lava": "lava lavar wash washes", "toca": "toca tocar play plays",
    "cepilla": "cepilla cepillarse lavarse_los_dientes brush brushes", "pinta": "pinta pintar paint paints", "martilla": "martilla martillar hammer",
    "escribe": "escribe escribir write writes", "aplaude": "aplaude aplaudir clap claps applaud",
    "prende": "prende prender enciende encender turn_on switch_on", "apaga": "apaga apagar turn_off switch_off", "viste": "viste vestirse ponte ponerse se_pone cambiate change dress wear puts_on",
    "lee": "lee leer read reads", "telefono": "habla_por_telefono llama_por_telefono contesta phone call calls", "foto": "foto toma_foto fotografia photo picture snap",
    "arrodilla": "arrodilla arrodillarse hinca hincarse kneel kneels", "recarga": "recarga recargarse apoya apoyarse lean leans",
    "agacha": "agacha agacharse cuclillas crouch crouches squat", "gatea": "gatea gatear crawl crawls", "trepa": "trepa trepar escala climb_ladder",
    "alto": "alto detente detenerse para stop stops halt", "llama": "llama llamar_con_la_mano ven beckon beckons",
    "despide": "despide despedirse adios bye goodbye", "grita": "grita gritar shout shouts yell yells", "tiembla": "tiembla temblar tirita shiver shivers tremble",
    "bosteza": "bosteza bostezar yawn yawns", "baila": "baila bailar dance dances", "da_mano": "da_la_mano darse_la_mano saluda_de_mano shake_hands handshake",
    "de_la_mano": "de_la_mano camina_de_la_mano hand_in_hand", "persigue": "persigue perseguir chase chases",
    # fase 3
    "entra": "entra entrar enter enters go_in goes_in", "sale": "sale salir exit exits leave leaves go_out goes_out",
    # fase 4
    "aborda": "aborda abordar board boards embark embarks", "despega": "despega despegar takeoff take_off takes_off launch launches lift_off",
    "maroma": "maroma voltereta da_vueltas spin spins flip flips somersault",
    "atrapa": "atrapa atrapar cacha cachar catch catches", "aterriza": "aterriza aterrizar land lands landing",
    "nada": "nada nadar swim swims", "flota": "flota flotar float floats", "clavado": "clavado echa_un_clavado se_tira tirarse se_avienta dive dives jump_in",
}
CANON = {w: k for k, ws in VERBOS.items() for w in ws.split()}
CANON.update({k: k for k in VERBOS if k not in CANON})
USO_VERBO = {"barre": "barrer", "teclea": "teclear", "cocina": "revolver", "lava": "lavar", "cepilla": "cepillarse", "pinta": "pintar",
             "martilla": "martillar", "escribe": "escribir", "aplaude": "aplaudir", "toca": "guitarra"}


class Problema(Exception):
    pass


# ---------- ejecucion (sirve para validar y para el video) ----------

def orden_objetos(objs):
    """cada objeto despues de aquel donde/sobre/dentro del que va (Bonsai declaro maceta > brote > mesa al reves)"""
    nombres = {llano(o.get("nombre") or "") for o in objs}; puestos, out, resto = set(), [], list(objs)
    while resto:
        listo = next((o for o in resto if all(llano(o.get(q) or "") not in nombres - puestos for q in ("donde", "sobre", "dentro"))), resto[0])   # ciclo: el primero
        resto.remove(listo); out.append(listo); puestos.add(llano(listo.get("nombre") or ""))
    return out

class Ejecucion:
    def __init__(self, guion, voz=None):
        """voz(texto, quien) -> (audio 16 kHz, envolvente 100 Hz); None = se estima la duracion (validar sin sintetizar)"""
        self.g = guion; self.voz = voz; self.problemas = []; self.notas = []; self.escenas = []
        self.vest = {}; vistos = {}
        for p in guion.get("personajes", []):
            v = p.get("vestuario", llano(p.get("nombre", "")))
            if isinstance(v, dict): self.vest[p["nombre"]] = v; continue
            k = llano(v) if llano(v) in F.ESTILOS else "leo"; j = vistos.get(k, 0); vistos[k] = j + 1
            self.vest[p["nombre"]] = otra_ropa(F.ESTILOS[k], j)

    def mal(self, i, msg): self.problemas.append(f"escena {self.e + 1}, accion {i + 1}: {msg}")
    def nota(self, i, msg): self.notas.append(f"escena {self.e + 1}, accion {i + 1}: {msg}")

    def corre(self):
        for self.e, esc in enumerate(self.g.get("escenas", [])):
            np_, nn = len(self.problemas), len(self.notas); self.paralelo = True
            try: r = self.escena(esc)
            except Problema as ex: self.problemas.append(f"escena {self.e + 1}: {ex}"); continue
            if any("encimados" in x for x in self.problemas[np_:]):
                del self.problemas[np_:]; del self.notas[nn:]; self.paralelo = False
                try: r = self.escena(esc)
                except Problema as ex: self.problemas.append(f"escena {self.e + 1}: {ex}"); continue
            self.escenas.append(r)
        if not self.g.get("escenas"): self.problemas.append("el guion no tiene escenas")
        return self

    # --- armar la escena ---
    def escena(self, esc):
        fondo = llano(esc.get("fondo", "ciudad"))
        lugares = [llano(x.get(k) or "") for x in esc.get("acciones", []) + esc.get("personajes", []) + esc.get("objetos", []) for k in ("a", "donde", "hasta")]
        if (fondo in ZONAS and fondo not in FONDOS) or (fondo in ("ciudad", "cruce", "bosque") and not esc.get("casa") and any(ZONAS.get(z.replace(" ", "_"), "calle") != "calle" or (z in ("puerta", "door") and not any("puerta" in llano(o.get("nombre") or "") or "door" in llano(o.get("nombre") or "") for o in esc.get("objetos", []))) for z in lugares)):
            self.notas.append(f"escena {self.e + 1}: la casa va en el fondo «ciudad» con «casa»: true (se agrega)")
            esc = {**esc, "casa": True}; fondo = fondo if fondo in FONDOS else "ciudad"
        if fondo not in FONDOS: raise Problema(f"fondo «{fondo}» no existe; usa uno de {sorted(FONDOS)}")
        self.fondo = fondo; ancho = E.fondo(fondo).shape[1] / E.K; self.cx = ancho / 2; self.ancho = ancho
        self.obj, self.lug, self.zs, self.estr = {}, {}, {}, []; self.dentro_de = {}; self.abiertos = set(); self.ocupa = {}; self.ocupantes = {}
        self.zona_obj, self.piso_obj, self.casa = {}, {}, None
        self.agua = A.alberca(self.cx - 100, self.cx + 600) if fondo == "alberca" else A.mar(self.cx) if fondo == "playa" else None
        if self.agua: self.estr.append(self.agua)
        self.nave = None; self.abajo = 0
        if esc.get("avion") or (fondo == "cielo" and esc.get("avion", True)):
            if fondo not in ("aeropuerto", "cielo"): raise Problema("el avion va en el fondo «aeropuerto» (en tierra) o «cielo» (volando)")
            v = self.nave = V.avion(self.cx - 750, vuelo=fondo == "cielo"); self.estr.append(v)
            if fondo == "aeropuerto":
                self.estr.append(dict(v["escalera"], tipo="escalera", plataforma=40, baja=False, z=1004., color=(196, 198, 206),
                                      visible=lambda t, v=v: V.en_reposo(v, t) and not V.ida(v, t)))
            if esc.get("avion") == "aterriza": v["mov"].append((0., "aterriza"))
        elif esc.get("cohete"):
            if fondo != "plataforma": raise Problema("el cohete va en el fondo «plataforma»")
            v = self.nave = V.cohete(self.cx - 1000); self.estr.append(v)
            self.estr.append(dict(v["escalera"], tipo="escalera", plataforma=60, baja=False, z=1004.5, color=(150, 152, 160)))
        if esc.get("casa"):   # casa de dos pisos en corte: la calle a la izquierda y delante, la puerta en la fachada
            if fondo not in ("ciudad", "cruce", "bosque"): raise Problema("la casa va en un fondo de exterior (ciudad, cruce, bosque)")
            self.casa = C.casa(self.cx - 400); self.estr.append(self.casa)
            S.OBJ["puerta_casa"] = {**{k: v for k, v in TIPOS["puerta"].items() if k != "props"}, "alto": 370.}
        self.reservados = [self.cx + LUGARES[llano(p.get("donde", ""))] * 1400 for p in esc.get("personajes", []) if llano(p.get("donde", "")) in LUGARES]
        self.reservados += [self.x_lugar(p["donde"]) for p in esc.get("personajes", []) if self.zona(p.get("donde"))]
        self.zona_gente = next((z for z in (self.zona(p.get("donde")) for p in esc.get("personajes", [])) if z and z != "calle"), None)   # donde empieza la gente adentro
        for o in orden_objetos(esc.get("objetos", [])): self.pon_objeto(o)
        self.m = {}
        for k, p in enumerate(esc.get("personajes", [])):
            n = p.get("nombre")
            if n not in self.vest: raise Problema(f"el personaje «{n}» no esta en la lista de personajes del guion")
            por_omision = ["izquierda", "derecha", "centro-izquierda", "centro-derecha", "centro"][k % 5]
            try: x = self.x_lugar(p.get("donde", por_omision))
            except Problema:   # un lugar que no existe (un objeto no declarado): su lugar por omision
                self.notas.append(f"escena {self.e + 1}: «{p.get('donde')}» no es un lugar; {n} empieza en «{por_omision}»"); p = {**p, "donde": por_omision}; x = self.x_lugar(por_omision)
            libre = lambda x: not any(abs(o.p_x() - x) < 110 for o in self.m.values())
            if not libre(x):   # dos o mas en el mismo lugar (los cuatro en la cocina): el hueco libre mas cercano, a un lado o al otro
                lado = 1 if x < self.cx + 600 else -1
                x = next((x + d * 150 * k for k in range(1, 6) for d in (lado, -lado) if libre(x + d * 150 * k)), x)
            mira = llano(p.get("mira", "derecha" if x < self.cx else "izquierda"))
            m = Monito(x, -1 if mira in ("izquierda", "left") else 1, n, self.vest[n]); m.trae = None; m.postura = "parado"; m.vehiculo = None
            m.cargando = None; m.trepado = None; m.zona = self.zona(p.get("donde")) or "calle"; m.en_nave = None
            if self.nave and (llano(p.get("donde", "")) in EN_NAVE or self.nave.get("vuelo")): self.sienta_en_nave(m, 0.)
            if fondo in ("espacio", "luna"):   # sin aire: traje espacial (autocompletado)
                if not (m.estilo or {}).get("casco"): m.estilos = [(0., {**(m.estilo or F.ESTILOS["leo"]), **ROPA["espacial"]})]; m.estilo = m.estilos[0][1]
                if fondo == "espacio": m.ingravido = (0., 230.)
            if m.zona != "calle":   # empieza adentro (y arriba si es la recamara)
                m.eventos.append((0., "entra", "casa", None))
                if self.casa["zonas"][m.zona][2]: m.niveles = [(0., C.ALTO_PISO)]
            self.m[n] = m
        if not self.m: raise Problema("la escena no tiene personajes")
        narr = esc.get("narracion"); self.narr_audio = None; self.ini = self.fin = 0.; self.dialogos = []; self.acts = []
        if narr:   # la narracion va primero; las acciones empiezan cuando termina
            if self.voz: self.narr_audio = self.voz(narr, None)[0]; self.fin = len(self.narr_audio) / 16000 + .1 + PAUSA_TURNO
            else: self.fin = len(narr) * SEG_NARRADOR + .1 + PAUSA_TURNO
        if self.nave and self.nave["mov"]: self.fin = max(self.fin, V.DUR[("avion", "aterriza")] + .3)   # las acciones empiezan al detenerse
        self.t_narr = self.fin
        self.voz_hasta = self.fin; self.prev = None
        if narr and not (self.nave and self.nave["mov"]): self.ini = self.fin = min(self.fin, .4)
        for i, a in enumerate(esc.get("acciones", [])):
            try: self.accion(i, a)
            except Problema as ex: self.mal(i, str(ex))
            except ValueError as ex: self.mal(i, f"no se puede hacer: {ex}")
        self.encimados()
        return dict(narr_audio=self.narr_audio, t_narr=self.t_narr, fondo=fondo, monitos=list(self.m.values()), lugares=dict(self.lug), zs=dict(self.zs), estructuras=list(self.estr), narracion=narr,
                    dialogos=self.dialogos, acts=self.acts, transicion=TRANSICION.get(llano(esc.get("transicion", "")), .25), sprites={k: v["sprite"] for k, v in self.obj.items()})

    def encimados(self):
        """dos personajes de pie a menos de 45 de distancia por mas de 1 s se ven como uno solo: problema para que el guion los separe"""
        ms = list(self.m.values()); T = max(m.t for m in ms) + 1.5   # incluye la pose final que queda en cuadro
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                def llevado(m, t): return any(t0 <= t and (t1 is None or t < t1) for t0, t1, _ in m.sigue)
                def quieto(m, t): return abs(m.estado(t + .15)["hip"][0] - m.estado(t)["hip"][0]) < 6   # cruzarse caminando no cuenta
                ts = [t for t in np.arange(0, T, .25) if abs(a.estado(t)["hip"][0] - b.estado(t)["hip"][0]) < 45 and abs(a.estado(t)["hip"][1] - b.estado(t)["hip"][1]) < 100 and not llevado(a, t) and not llevado(b, t)
                      and quieto(a, t) and quieto(b, t)]
                if len(ts) > 4:
                    self.problemas.append(f"escena {self.e + 1}: {a.nombre} y {b.nombre} quedan encimados cerca de x={round(a.estado(ts[0])['hip'][0])} "
                                          f"(segundo {ts[0]:.0f}); que uno camine a otro lugar"); return

    def zona(self, donde):
        """zona de la casa a la que se refiere 'donde' (o None)"""
        return ZONAS.get(llano(donde or "").replace(" ", "_")) if self.casa else None

    def x_zona(self, z, m=None):
        if z == "calle": return self.casa["x0"] - 260
        a, b, _ = self.casa["zonas"][z]
        if m is not None and a <= m.p_x() <= b: return m.p_x()
        return (a + b) / 2

    def x_lugar(self, donde):
        d = llano(donde) or "centro"
        if self.zona(donde): return self.x_zona(self.zona(donde))
        if self.casa and d in ("puerta", "door", "entrada"): return self.x_zona("calle")
        if self.nave and d in EN_NAVE: return self.nave["asientos"][0]
        if d in LUGARES: x = self.cx + LUGARES[d] * 1400; return A.zona_seca(self.agua, x) if self.agua else x
        if d in self.obj: return self.lug[d][0]
        o = next((o for k, o in getattr(self, "m", {}).items() if llano(k) == d), None)
        if o: return o.p_x()
        raise Problema(f"lugar «{donde}» no existe; usa {sorted(k for k in LUGARES if '-' in k or k in ('izquierda', 'centro', 'derecha'))} o el nombre de un objeto")

    def pon_objeto(self, o):
        n = o.get("nombre");
        if not n: raise Problema("hay un objeto sin nombre")
        import stickman_catalogo as CAT
        nuevo = CAT.registro().get(CAT.slug(n)) if not any(w in SPRITE_PROPIO for w in re.findall(r"[a-z]+", llano(n))) else None   # creado al vuelo (catalogo abierto)
        n = llano(n); tp = tipo_de(n, o.get("tipo") or o.get("como") or (nuevo or {}).get("como")); t = TIPOS[tp]
        sp = next((w for w in re.findall(r"[a-z]+", n) if w in SPRITE_PROPIO), None) or (f"nuevo_{CAT.slug(n)}" if nuevo and os.path.exists(f"{E.DEMO}/obj_nuevo_{CAT.slug(n)}.png") else None) or t.get("sprite")
        S.OBJ[n] = {**{k: v for k, v in t.items() if k not in ("props",)}, "sprite": sp}
        tam = llano(o.get("tamano") or (nuevo or {}).get("tamano") or "")
        if (sp or "").startswith("nuevo_") and ((nuevo or {}).get("cm") or tam in CAT.TAMANO):
            from PIL import Image
            w, h = Image.open(f"{E.DEMO}/obj_{sp}.png").size
            S.OBJ[n]["alto"] = (CAT.alto_de_cm(nuevo["cm"]) if (nuevo or {}).get("cm") else CAT.TAMANO[tam]) * h / max(w, h)
        if self.casa and tp == "puerta":   # la casa ya tiene su puerta: una puerta suelta quedaria parada en un cuarto
            self.notas.append(f"escena {self.e + 1}: «{n}» es la puerta de la casa (no se dibuja otra)"); return
        self.obj[n] = dict(tipo=tp, props=t["props"], sprite=sp)
        if tp == "escalera":
            x = self.x_lugar(o.get("donde", "centro")); n_e = int(o.get("escalones", 5))
            self.estr.append(dict(tipo="escalera", x=x - n_e * 50 - 100, n=n_e, plataforma=200, baja=True, z=1004.)); self.obj[n]["estr"] = self.estr[-1]; return
        dentro = llano(o.get("dentro", ""))
        if dentro:   # escondido en un contenedor hasta que alguien lo saca
            if dentro not in self.obj or "contenedor" not in self.obj[dentro]["props"]: raise Problema(f"«{n}» va dentro de «{dentro}», que no es un contenedor declarado antes (caja, refri)")
            self.dentro_de[n] = dentro; return
        sobre = llano(o.get("sobre", "")); d0 = llano(o.get("donde", ""))
        if not sobre and d0 in self.obj and "superficie" in self.obj[d0]["props"] and "superficie" not in t["props"] and tam not in ("grande", "big", "large") and S.OBJ[n]["alto"] < 100:
            sobre = d0
        if sobre:
            if sobre not in self.obj or "superficie" not in self.obj[sobre]["props"]: raise Problema(f"«{n}» va sobre «{sobre}», que no es una mesa u otra superficie declarada antes")
            mx, my = self.lug[sobre]; y = SUELO + 2 - TIPOS[self.obj[sobre]["tipo"]]["alto"] * TIPOS[self.obj[sobre]["tipo"]]["superficie"] - t["alto"] * (1 - t["ancla"][1]) - 2
            x = mx - 20 + 40 * sum(1 for v in self.obj.values() if v.get("sobre") == sobre); self.obj[n]["sobre"] = sobre
            pz = self.piso_obj.get(sobre, 0.); self.zona_obj[n] = self.zona_obj.get(sobre); self.piso_obj[n] = pz
            self.lug[n] = (x, y - pz); self.zs[n] = self.zs[sobre] - 1; return
        if d0 in self.obj and d0 in self.lug and "sostenible" in t["props"] and not {"superficie", "vehiculo"} & self.obj[d0]["props"] and S.OBJ[n]["alto"] < S.OBJ[d0]["alto"] * 1.5:
            x0, y0 = self.lug[d0]; a0 = S.OBJ[d0]["alto"]; top = y0 - a0 * S.OBJ[d0]["ancla"][1] + .2 * a0
            self.lug[n] = (x0, top - S.OBJ[n]["alto"] * (1 - t["ancla"][1])); self.zs[n] = self.zs[d0] + 1
            if d0 in self.zona_obj: self.zona_obj[n] = self.zona_obj[d0]
            if d0 in self.piso_obj: self.piso_obj[n] = self.piso_obj[d0]
            return
        d = llano(o.get("donde", "centro")); zn = self.zona(d)
        if self.casa and self.zona_gente and not zn and d not in self.obj and "vehiculo" not in t["props"]:   # escena adentro: lo suelto va con la gente, no en la calle
            self.notas.append(f"escena {self.e + 1}: «{n}» va adentro, en «{self.zona_gente}»"); d = self.zona_gente; zn = self.zona(d)
        piso = self.casa["zonas"][zn][2] * C.ALTO_PISO if zn and zn != "calle" else 0.
        if d in self.obj:   # junto a otro objeto: a su izquierda (una silla junto a la mesa queda al alcance de la mano)
            x = self.lug[d][0] - S.ancho(d) / 2 - S.ancho(n) / 2 + 10
        else:
            try: x = self.x_lugar(d)
            except Problema: self.notas.append(f"escena {self.e + 1}: «{d}» no es un lugar; «{n}» va al centro"); x = self.x_lugar("centro")
            while any(abs(x - v[0]) < 60 for v in self.lug.values()) or any(abs(x - r) < 60 for r in self.reservados): x += 70   # no encimar
            if self.agua and A.zona_seca(self.agua, x) != x:   # nada de cosas flotando: a la orilla, hacia el lado seco
                x = A.zona_seca(self.agua, x)
                while any(abs(x - v[0]) < 60 for v in self.lug.values()) or any(abs(x - r) < 60 for r in self.reservados): x -= 70
        y = SUELO + 2 if t["ancla"][1] == 1. else SUELO - t["alto"] * (1 - t["ancla"][1]) - 2
        plano = llano(o.get("plano", "normal"))
        z = PLANOS.get(plano, 1000.)
        if plano in ("normal", "") and t["ancla"][1] == 1.: z = 1010. if tp in ("auto", "cama") else 1001.
        if self.casa:   # en la casa: lo de adentro va detras de quien esta adentro; lo de la calle, delante de la fachada
            if zn and zn != "calle": z = 1004.; self.zona_obj[n] = zn; self.piso_obj[n] = piso
            elif d in self.obj and self.zona_obj.get(d): z = 1004.; self.zona_obj[n] = self.zona_obj[d]; self.piso_obj[n] = self.piso_obj[d]; piso = self.piso_obj[d]
            else: z = min(z, 1001.)
        self.lug[n] = (x, y - piso); self.zs[n] = z

    # --- utilidades de estado ---
    def donde_obj(self, n, t):
        o, _ = escena_objetos(list(self.m.values()), t, self.lug)
        if n not in o and n in self.dentro_de: raise Problema(f"«{n}» esta dentro de «{self.dentro_de[n]}»: usa «saca»")
        if n not in o: raise Problema(f"«{n}» ya no esta en la escena (se guardo)")
        q, (x, y) = o[n]
        return (q, (x, y + self.piso_obj.get(n, 0.))) if q == "suelo" else o[n]   # y local: la del piso donde esta el objeto

    def zona_de(self, n):
        quien = next((o for o in self.m.values() if o.trae == n), None)
        return quien.zona if quien else self.zona_obj.get(n, "calle")

    # --- casa: rutas entre zonas (calle, sala, cocina, recamara) ---
    def va(self, i, m, zona):
        """lleva a m a la zona: entra o sale por la puerta y sube o baja la escalera interior si hace falta"""
        if not self.casa or zona is None or m.zona == zona: return
        if m.vehiculo: raise Problema(f"{m.nombre} va en «{m.vehiculo}»: primero «baja»")
        self.levanta_si(i, m); piso = lambda z: 0 if z == "calle" else self.casa["zonas"][z][2]
        if m.zona == "calle":
            if m.trae and m.fijos: raise Problema(f"{m.nombre} no puede abrir la puerta cargando «{m.trae}»")
            self.entra(m); m.zona = "sala"; self.nota(i, f"{m.nombre} entra a la casa")
        if zona == "calle":
            if piso(m.zona): self.escalera_casa(m, baja=True)
            self.sale(m); m.zona = "calle"; self.nota(i, f"{m.nombre} sale de la casa"); return
        if piso(m.zona) != piso(zona): self.escalera_casa(m, baja=piso(zona) == 0); self.nota(i, f"{m.nombre} {'baja' if piso(zona) == 0 else 'sube'} la escalera")
        m.zona = zona

    def entra(self, m):
        xp = self.casa["puerta"]; mx, my = S.punto("puerta_casa", xp, TIPOS["puerta"]["manija"])
        s = 1 if mx >= m.p_x() else -1; m.camina(mx - s * 62)
        if (mx - m.p_x()) * m.sentido < 0: m.voltea()
        m.abre("puerta_casa", mx, my); m.eventos.append((m.t, "entra", "casa", None))
        m.camina(xp + 130); m.eventos.append((m.t, "cierra", "puerta_casa", None)); m.sonidos.append((m.t, "puerta"))   # se cierra sola

    def sale(self, m):
        xp = self.casa["puerta"]; m.camina(xp + 30)
        m.eventos += [(m.t, "abre", "puerta_casa", None), (m.t + .1, "sale", "casa", None)]; m.sonidos.append((m.t, "puerta"))
        m.camina(xp - 170); m.eventos.append((m.t, "cierra", "puerta_casa", None)); m.sonidos.append((m.t, "puerta"))

    def escalera_casa(self, m, baja):
        e = self.casa["escalera"]   # sube hacia la derecha: se llega por abajo a la izquierda y por arriba a la derecha
        if baja:
            if m.p_x() < e["arriba"] + 40: m.camina(e["arriba"] + 70)
            if m.sentido != -1: m.voltea()
            m.escalera(e["arriba"], e["n"], e["huella"], e["peralte"], baja=True)
        else:
            if m.p_x() > e["x"] - 40: m.camina(e["x"] - 70)
            if m.sentido != 1: m.voltea()
            m.escalera(e["x"], e["n"], e["huella"], e["peralte"])

    def objeto(self, a, clave="objeto"):
        n = llano(a.get(clave) or "")
        if not n: raise Problema(f"falta «{clave}»")
        if n in self.obj: return n
        cand = [k for k in self.obj if n in k or k in n]
        if len(cand) == 1: return cand[0]
        cand = [k for k, v in self.obj.items() if v["tipo"] == tipo_de(n)] if tipo_de(n) != "cosa" else []
        if len(cand) == 1: return cand[0]
        raise Problema(f"no hay un objeto «{n}» en esta escena; objetos: {sorted(self.obj) or 'ninguno'}")

    def asegura(self, i, m, n):
        """autocompletado: m necesita traer n; si esta por ahi lo toma, y si lo tiene otro, ese se lo da"""
        if not n or m.trae == n or n not in self.obj: return
        self.v_toma(i, m, {"objeto": n}); self.nota(i, f"{m.nombre} toma «{n}» primero")

    def otro(self, m, a):
        """la persona de 'a' (o 'para', 'con'); sin ninguna y con una sola persona mas en la escena, esa"""
        if a.get("a") or a.get("para") or a.get("con"): return self.persona({"a": a.get("a") or a.get("para") or a.get("con")})
        otros = [o for o in self.m.values() if o is not m and o.postura != "ido"]
        if len(otros) == 1: self.nota(self._i, f"«a» quien: {otros[0].nombre}"); return otros[0]
        return self.persona(a)

    def persona(self, a, clave="a"):
        n = a.get(clave)
        for k in self.m:
            if llano(k) == llano(n or ""): return self.m[k]
        raise Problema(f"no hay un personaje «{n}» en esta escena; personajes: {sorted(self.m)}")

    def destino(self, m, a):
        """x del mundo para 'a': persona (queda a 130 de ella), objeto (queda junto), lugar, o 'fuera' (sale de cuadro por donde mira)"""
        d = a.get("a") or a.get("hasta") or a.get("objeto")
        if d is None:
            x = min(max(m.p_x() + m.sentido * 350, 300), self.ancho - 300); self.nota(self._i, f"{m.nombre} avanza unos pasos (sin «a»)")
            return A.zona_seca(self.agua, x) if self.agua and m.postura != "agua" else x
        dl = llano(d)
        if self.casa and self.zona(d):
            z = self.zona(d); self.va(self._i, m, z); return self.x_zona(z, m) if z != "calle" else self.x_zona(z)
        if self.agua and dl in AGUA:
            ag = self.agua; b = ag["xo"] if ag["tipo"] == "mar" else min((ag["xa"], ag["xb"]), key=lambda x: abs(x - m.p_x()))
            return b - 60 if b > m.p_x() else b + 60
        if dl in ("fuera", "out", "off", "afuera"):
            self.va(self._i, m, "calle"); return m.p_x() + m.sentido * 900
        if any(llano(k) == dl for k in self.m):
            o = self.persona(a); self.va(self._i, m, o.zona); s = 1 if o.p_x() > m.p_x() else -1; return o.p_x() - s * (130 if o.postura == "parado" else 200)   # sentado: sin pisarle las rodillas
        if dl in self.obj or any(dl in k for k in self.obj):
            n = self.objeto({"objeto": d}); self.va(self._i, m, self.zona_de(n)); x = self.donde_obj(n, m.t)[1][0]; s = 1 if x > m.p_x() else -1; return x - s * 100
        return self.x_lugar(d)

    def acerca(self, i, m, x, dist):
        """camina hasta quedar a 'dist' de x (por el lado donde ya esta) si hace falta (autocompletado)"""
        s = 1 if x >= m.p_x() else -1; meta = x - s * dist
        if any(abs(meta - o.p_x()) < 60 for o in self.m.values() if o is not m and o.postura != "cargado"):   # ese lado esta ocupado: el otro
            otro = x + s * dist
            if not any(abs(otro - o.p_x()) < 60 for o in self.m.values() if o is not m): meta = otro
        if abs(m.p_x() - meta) > 12:
            self.levanta_si(i, m); m.camina(meta); self.nota(i, f"{m.nombre} camina primero hasta {round(meta)}")
        if (x - m.p_x()) * m.sentido < 0: m.voltea()

    def levanta_si(self, i, m):
        if m.postura == "parado": return
        if m.vehiculo: raise Problema(f"{m.nombre} va en «{m.vehiculo}»: primero «baja»")
        if m.postura == "cargado": raise Problema(f"{m.nombre} va cargado por {m.cargado_por.nombre}: primero {m.cargado_por.nombre} lo «baja»")
        if m.postura == "trepado":
            x, n = m.trepado; m.trepa(x, n, baja=True); m.trepado = None; m.postura = "parado"; self.nota(i, f"{m.nombre} baja primero de la escalera"); return
        if m.postura == "agua": self.sale_agua(m); self.nota(i, f"{m.nombre} sale primero del agua"); return
        if getattr(m, "asiento", None): self.ocupa[m.asiento[0]].remove(m.asiento[1]); m.asiento = None
        {"sentado": m.levanta, "piso": m.levanta_piso, "cama": m.levanta_cama, "acostado": m.levanta_piso}[m.postura]()
        self.nota(i, f"{m.nombre} se levanta primero"); m.postura = "parado"

    # --- una accion ---
    def accion(self, i, a):
        quien = a.get("quien") or a.get("who")
        if quien is None: raise Problema("falta «quien»")
        if es_narrador(quien): return self.v_narra(i, a)
        m = self.persona({"a": quien})
        if m.postura == "ido": raise Problema(f"{m.nombre} ya se fue en {self.nave['tipo']}: sigue su historia en otra escena")
        verbo = llano(a.get("hace") or a.get("do") or ("dice" if a.get("dice") else "")).replace(" ", "_")
        v = CANON.get(verbo) or next((CANON[k] for k in sorted(CANON, key=len, reverse=True) if "_" in k and verbo.startswith(k)), None) or CANON.get(verbo.split("_")[0])
        if v is None and emocion_de(verbo):
            a = {**a, "emocion": emocion_de(verbo)}; v = "dice" if a.get("dice") else "siente"; a.setdefault("hace", v); a["hace"] = v; self.nota(i, f"«{verbo}» es una emocion: {v} con cara {a['emocion']}")
        if v is None:
            import difflib
            k = difflib.get_close_matches(verbo, list(CANON), 1, .8) if len(verbo) >= 6 else []
            if k: v = CANON[k[0]]; self.nota(i, f"«{verbo}» se leyo como «{k[0]}»")
        if v is None: raise Problema(f"verbo «{verbo}» desconocido; verbos: {sorted(VERBOS)}")
        self._i = i; par = a.get("a_la_vez") or a.get("together") or self.en_paralelo(m.nombre, v, a)
        inicio = self.ini if par else self.fin
        if a.get("dice") and v != "dice": inicio = max(inicio, self.voz_hasta - .6)   # lo que hace y dice: espera su turno antes, no a media accion (clavado)
        sobre = self.habla_sobre(v) if v == "dice" else None
        if sobre is not None and sobre < inicio:
            t0 = self.v_dice(i, m, a, en=sobre); self.fin = max(self.fin, self.voz_hasta - PAUSA_TURNO)
            self.acts.append((t0, self.voz_hasta - PAUSA_TURNO, m.nombre, v, None)); self.prev = (m.nombre, v, None, True, ""); return
        m.espera_hasta(inicio); t0 = m.t
        emo = llano(a.get("emocion") or ""); emo = emocion_de(emo) or emo
        if emo and emo not in F.EXPRESIONES: self.nota(i, f"emocion «{emo}» desconocida: se ignora"); emo = ""
        if emo and v != "siente": m.cara(emo)
        getattr(self, "v_" + v)(i, m, a)
        if v == "dice": t0 = self.dialogos[-1][0]   # la linea empieza cuando hay turno, no cuando se pidio
        if a.get("dice") and v != "dice": self.v_dice(i, m, a, en=max(t0 + .3, m.t - 3.))
        hasta = max(m.t, self.voz_hasta - PAUSA_TURNO) if a.get("dice") else m.t
        if emo and v != "siente": m.caras.append((t0, m.t, emo))
        otro = next((k for k in self.m if llano(k) == llano(a.get("a") or "")), None)
        self.acts.append((t0, m.t, m.nombre, v, otro))
        self.prev = (m.nombre, v, otro, bool(a.get("dice")) or v == "dice", llano(a.get("objeto") or ""))
        self.ini = t0; self.fin = max(self.fin, hasta) if par else hasta

    REACCION = {"asiente", "niega", "rie", "sorpresa", "enojo", "triste", "siente", "celebra", "aplaude", "mira", "piensa", "abraza", "choca", "da_mano"}

    def en_paralelo(self, quien, v, a):
        """la accion de otro personaje puede ir a la vez que la anterior (Ana camina; Leo camina) salvo que dependa de ella:
        reacciona a lo que se dijo o hizo (lo dicho ya no detiene a quien solo hace otra cosa), la toca a ella, es entre dos, o usa el mismo objeto (Ana deja la caja; Leo la toma)"""
        if not self.prev or not getattr(self, "paralelo", True): return False
        pq, pv, potro, pdice, pobj = self.prev
        otro = llano(a.get("a") or ""); obj = llano(a.get("objeto") or "")
        if v in self.REACCION and pv in self.REACCION and pq != quien and not pdice and v not in DOS_VERBOS and pv not in DOS_VERBOS:
            return True
        return not (pq == quien or (pdice and v in self.REACCION) or v in self.REACCION or pv in DOS_VERBOS or v in DOS_VERBOS or otro == llano(pq)
                    or llano(potro or "") == llano(quien) or (obj and obj == pobj))

    # moverse
    def v_camina(self, i, m, a):
        if m.vehiculo and m.postura == "vehiculo": self.nota(i, f"{m.nombre} va en «{m.vehiculo}»: maneja"); return self.v_maneja(i, m, a)
        self.levanta_si(i, m); self.anda(m, self.libre(m, self.destino(m, a)), m.camina)
    def v_corre(self, i, m, a):
        if m.vehiculo and m.postura == "vehiculo": return self.v_camina(i, m, a)
        self.levanta_si(i, m); self.anda(m, self.libre(m, self.destino(m, a)), m.corre)

    def libre(self, m, x):
        """si en x ya hay alguien parado en el mismo piso, se queda a un lado (del lado de donde viene)"""
        for _ in range(3):
            o = next((o for o in self.m.values() if o is not m and o.postura not in ("ido", "cargado") and abs(o.p_x() - x) < 70 and o.nivel() == m.nivel()), None)
            if o is None: return x
            x = o.p_x() + (-120 if m.p_x() < o.p_x() else 120); self.nota(self._i, f"{m.nombre} se queda junto a {o.nombre}, no encima")
        return x

    def anda(self, m, x, como):
        """caminar segun el lugar: en el espacio se vuela, en la Luna se va a saltitos"""
        if self.fondo == "espacio": m.vuela(x)
        elif self.fondo == "luna": m.brinca_luna(x, paso=200. if como == m.corre else 150.)
        else: como(x)

    def v_salta(self, i, m, a):
        if self.fondo == "espacio": return self.v_maroma(i, m, a)
        if self.fondo == "luna": self.levanta_si(i, m); return m.brinca_luna(m.p_x() + m.sentido * 220, paso=220., alto=170., T=1.7)
        self.levanta_si(i, m); [m.salta(70 if k == 0 else 50, 80) for k in range(int(a.get("veces", 1)))]
    def v_voltea(self, i, m, a): self.levanta_si(i, m); m.voltea()
    def v_espera(self, i, m, a): m.espera(float(a.get("duracion", 1.)))
    def v_cae(self, i, m, a): self.levanta_si(i, m); m.cae(); m.postura = "piso"

    def v_levanta(self, i, m, a):
        if m.postura == "parado": self.nota(i, f"{m.nombre} ya estaba de pie"); return
        self.levanta_si(i, m)

    def v_sienta(self, i, m, a):
        self.levanta_si(i, m); d = a.get("a") or a.get("en") or a.get("objeto")
        if not d or llano(d) in ("piso", "suelo", "floor", "ground"): m.sienta_piso(); m.postura = "piso"; return
        n = self.objeto({"objeto": d}); self.va(i, m, self.zona_de(n))
        if "vehiculo" in self.obj[n]["props"]: return self.v_sube(i, m, {"a": n})
        if self.obj[n]["tipo"] == "toalla":
            self.anda(m, self.lug[n][0], m.camina); m.sienta_piso(); m.postura = "piso"; return
        if "superficie" in self.obj[n]["props"]:
            x0 = self.lug[n][0]; sillas = sorted((k for k, v in self.obj.items() if "asiento" in v["props"] and not self.ocupa.get(k)
                                                  and abs(self.lug[k][0] - x0) < 400), key=lambda k: abs(self.lug[k][0] - x0))
            if sillas: self.nota(i, f"{m.nombre} se sienta en «{sillas[0]}», junto a «{n}»"); return self.v_sienta(i, m, {"a": sillas[0]})
        if "asiento" not in self.obj[n]["props"]: raise Problema(f"«{n}» no es para sentarse (sillas, bancas, sofas, camas)")
        x, _ = self.lug[n]; t = TIPOS[self.obj[n]["tipo"]]; y = SUELO + 2 - t["alto"] * t["asiento"]
        xs = x + (8 if self.obj[n]["tipo"] == "silla" else 0); ya = self.ocupa.setdefault(n, [])
        if "largo" in self.obj[n]["props"]:   # banca o sofa: lugares a los lados del centro, el mas cercano libre
            lib = [xx for xx in (x - 50, x + 50, x - 120, x + 120) if abs(xx - x) < S.ancho(n) / 2 - 40 and all(abs(xx - o) > 60 for o in ya)]
            lib = [xx for xx in lib if all(abs(xx - o.p_x()) > 60 for o in self.m.values() if o is not m)] or lib   # sin pasar sobre otro
            if not lib: raise Problema(f"«{n}» ya esta lleno")
            xs = min(lib, key=lambda xx: abs(xx - m.p_x()))
        elif ya: raise Problema(f"«{n}» ya esta ocupada")
        ya.append(xs); m.asiento = (n, xs)
        if abs(m.p_x() - xs) > 4: m.camina(xs)
        if m.sentido != 1 and self.obj[n]["tipo"] in ("silla", "sofa"): m.voltea()   # la silla y el sofa miran a la derecha
        m.sienta(xs, y); m.postura = "sentado"

    def v_acuesta(self, i, m, a):
        self.levanta_si(i, m); d = a.get("a") or a.get("en") or a.get("objeto")
        if not d or llano(d) in ("piso", "suelo", "floor", "arena", "sand"): m.acuesta(); m.postura = "acostado"; return
        n = self.objeto({"objeto": d}); self.va(i, m, self.zona_de(n))
        if self.obj[n]["tipo"] == "toalla":   # en la toalla: se acuesta en el piso con la cadera a la mitad
            x = self.lug[n][0]; xh = x
            if abs(m.p_x() - xh) > 4: m.camina(xh)
            m.acuesta(); m.postura = "acostado"; return
        if self.obj[n]["tipo"] != "cama": raise Problema(f"para acostarse usa una cama o el piso, no «{n}»")
        x, _ = self.lug[n]; w = S.ancho(n); t = TIPOS["cama"]
        if m.sentido != 1: m.camina(x - w / 2 + t["almohada"] * w + 100); m.voltea() if m.sentido != 1 else None
        m.acuesta_cama(x - w / 2 + t["almohada"] * w + 153, SUELO - t["alto"] * (1 - t["colchon"])); m.postura = "cama"

    def v_duerme(self, i, m, a):
        if m.postura == "sentado" and getattr(m, "asiento", None):   # se duerme sentado (avion, sofa): cabeza caida
            m.cara("dormido", float(a.get("duracion", 2.5)) + .4); return m.duerme(float(a.get("duracion", 2.5)))
        if m.postura not in ("cama", "acostado"):
            camas = [k for k, v in self.obj.items() if v["tipo"] == "cama"]
            self.v_acuesta(i, m, {"a": camas[0]} if camas else {}); self.nota(i, f"{m.nombre} se acuesta primero")
        m.duerme(float(a.get("duracion", 2.5)))

    def v_despierta(self, i, m, a):
        if m.postura == "acostado": m.despierta(); m.postura = "piso"
        else: m.cara("sorpresa", 1.); m.espera(.8)

    # objetos
    def v_toma(self, i, m, a):
        n = self.objeto(a)
        self.va(i, m, self.zona_de(n))
        if n in self.dentro_de: self.nota(i, f"{m.nombre} saca «{n}» de «{self.dentro_de[n]}»"); return self.v_saca(i, m, a)
        if "cargable" in self.obj[n]["props"]: return self.v_carga(i, m, a)
        if "sostenible" not in self.obj[n]["props"]: raise Problema(f"«{n}» no se puede tomar con la mano (usa «empuja» para cajas, «sienta» para muebles)")
        if m.trae == n: self.nota(i, f"{m.nombre} ya traia «{n}»"); return
        if m.trae: self.nota(i, f"{m.nombre} deja primero «{m.trae}»"); self.v_deja(i, m, {})
        q, (x, y) = self.donde_obj(n, m.t)
        if q == "mano":
            d = next(o for o in self.m.values() if o.trae == n)
            if d is m: return
            self.nota(i, f"{d.nombre} le da «{n}» a {m.nombre}"); return self.v_da(i, d, {"objeto": n, "a": m.nombre})
        if m.postura == "sentado" and abs(x - m.p_x()) < 110 and y < 740: m.toma(n, x, y)   # sentado alcanza la mesa, no el piso
        elif y < 690:   # alto (escoba parada, algo en un estante): sin agacharse
            self.levanta_si(i, m); self.acerca(i, m, x, 62); m.toma(n, x, y)
        else:
            self.levanta_si(i, m); self.acerca(i, m, x, 95); m.recoge(n, x, y)
        m.trae = n

    def v_deja(self, i, m, a):
        n = self.objeto(a) if a.get("objeto") else m.trae
        if not n or m.trae != n: raise Problema(f"{m.nombre} no trae «{n or 'nada'}»: primero «toma»")
        d = a.get("a") or a.get("en") or a.get("sobre")
        if d and llano(d) not in ("piso", "suelo", "floor"):
            s = self.objeto({"objeto": d})
            if "superficie" not in self.obj[s]["props"]: raise Problema(f"no se puede poner algo sobre «{s}»; usa una mesa o el piso")
            sx, _ = self.lug[s]; t = TIPOS[self.obj[s]["tipo"]]; tt = TIPOS[self.obj[n]["tipo"]]
            y = SUELO + 2 - t["alto"] * t["superficie"] - tt["alto"] * (1 - tt["ancla"][1]) - 2; x = sx + (-30 if m.p_x() < sx else 30)
            if m.postura == "sentado" and abs(x - m.p_x()) < 110: m.pon(n, x, y)
            else: self.levanta_si(i, m); self.acerca(i, m, x, 95); m.deja(n, x, y)
            self.zs[n] = self.zs[s] - 1
        elif m.fijos:   # lo carga con las dos manos
            tt = TIPOS[self.obj[n]["tipo"]]; x = m.p_x() + m.sentido * 100; m.descarga(n, x, SUELO - tt["alto"] * .45, SUELO + 2); self.zs[n] = 1001.
        else:
            self.levanta_si(i, m); tt = TIPOS[self.obj[n]["tipo"]]; x = m.p_x() + m.sentido * 95
            m.deja(n, x, SUELO + 2 if tt["ancla"][1] == 1. else SUELO - tt["alto"] * (1 - tt["ancla"][1]) - 2); self.zs[n] = 1000.
        self.zona_obj[n] = m.zona; self.piso_obj[n] = m.nivel(); self.zs[n] = 1004. if self.casa and m.zona != "calle" else self.zs.get(n, 1000.)
        m.trae = None

    def v_guarda(self, i, m, a):
        n = self.objeto(a) if a.get("objeto") else m.trae; self.asegura(i, m, n)
        if not n or m.trae != n: raise Problema(f"{m.nombre} no trae «{n or 'nada'}» para guardarlo")
        m.guarda(n); m.trae = None

    def _consume(self, i, m, a, prop, que):
        n = self.objeto(a) if a.get("objeto") else m.trae
        if n and "objeto" in a and m.trae != n and n in self.obj:
            self.v_toma(i, m, a); self.nota(i, f"{m.nombre} toma «{n}» primero")
        if not n and not m.trae:   # sin decir que: lo mas cercano que sirva
            cand = sorted((k for k, v in self.obj.items() if prop in v["props"] and k not in self.dentro_de and not any(o.trae == k for o in self.m.values())),
                          key=lambda k: abs(self.donde_obj(k, m.t)[1][0] - m.p_x()))
            if cand: self.asegura(i, m, cand[0])
        if not m.trae or prop not in self.obj[m.trae]["props"]: raise Problema(f"{m.nombre} no trae nada para {que}: primero «toma» algo {('bebible' if prop == 'bebible' else 'comestible')}")
        m.bebe(float(a.get("duracion", 1.4))) if prop == "bebible" else m.come(int(a.get("veces", 3)))

    def v_bebe(self, i, m, a): self._consume(i, m, a, "bebible", "beber")
    def v_come(self, i, m, a): self._consume(i, m, a, "comestible", "comer")

    def v_da(self, i, m, a):
        o = self.otro(m, a); n = self.objeto(a) if a.get("objeto") else m.trae
        if n and m.trae != n and not any(x.trae == n for x in self.m.values()):   # esta por ahi: primero lo toma (autocompletado)
            self.v_toma(i, m, {"objeto": n}); self.nota(i, f"{m.nombre} toma «{n}» primero")
        if not n or m.trae != n: raise Problema(f"{m.nombre} no trae «{n or 'nada'}» para darlo")
        if o.trae: raise Problema(f"{o.nombre} ya trae «{o.trae}»: que lo deje primero")
        self.levanta_si(i, m); self._junta(i, m, o, 140); m.da(o, n); m.trae, o.trae = None, n

    def _junta(self, i, m, o, dist):
        self.va(i, m, o.zona)
        t = max(m.t, o.t); m.espera_hasta(t); o.espera_hasta(t)
        if abs(abs(o.p_x() - m.p_x()) - dist) > 12: self.acerca(i, m, o.p_x(), dist)
        t = max(m.t, o.t); m.espera_hasta(t); o.espera_hasta(t)

    def v_lanza(self, i, m, a):
        o = self.otro(m, a); n = self.objeto(a) if a.get("objeto") else m.trae; self.asegura(i, m, n)
        if not n or m.trae != n: raise Problema(f"{m.nombre} no trae «{n or 'nada'}» para lanzarlo")
        if "lanzable" not in self.obj[n]["props"]: raise Problema(f"«{n}» no es para lanzar (pelotas)")
        if o.trae: raise Problema(f"{o.nombre} tiene las manos ocupadas con «{o.trae}»")
        d = abs(o.p_x() - m.p_x())
        if not 150 <= d <= 700: self._junta(i, m, o, 350)
        if (o.p_x() - m.p_x()) * m.sentido < 0: m.voltea()
        if (m.p_x() - o.p_x()) * o.sentido < 0: o.voltea()
        t = max(m.t, o.t); m.espera_hasta(t); o.espera_hasta(t)
        m.lanza(n, o.punto_atrapa(), .5 + abs(o.p_x() - m.p_x()) / 900); o.atrapa(n, m.llega); m.trae, o.trae = None, n

    def v_empuja(self, i, m, a):
        n = self.objeto(a)
        self.va(i, m, self.zona_de(n))
        if "empujable" not in self.obj[n]["props"]: raise Problema(f"«{n}» no se empuja (cajas, maletas)")
        x, _ = self.donde_obj(n, m.t)[1]; mw = S.ancho(n) / 2
        if a.get("a") or a.get("hasta"): hasta = self.destino(m, a)
        else: hasta = x + (300 if x >= m.p_x() else -300); self.nota(i, f"{m.nombre} empuja «{n}» un poco (sin «a»)")
        s = 1 if hasta > x else -1
        self.levanta_si(i, m); m.empuja(n, x - s * mw, hasta - s * mw)

    def v_sube(self, i, m, a):
        d = a.get("a") or a.get("objeto") or a.get("en")
        if self.nave and llano(d or "") in NAVES: return self.v_aborda(i, m, a)
        if self.casa and (self.zona(d) or llano(d or "") in ("escalera", "escaleras", "stairs")):   # sube al cuarto de arriba
            return self.va(i, m, self.zona(d) if self.zona(d) not in (None, "sala", "cocina", "calle") else "recamara")
        n = self.objeto({"objeto": d}); tp = self.obj[n]["tipo"]; self.va(i, m, self.zona_de(n))
        if tp == "escalera": return self.v_escalera(i, m, a, n)
        if "vehiculo" not in self.obj[n]["props"]: raise Problema(f"«{n}» no es un vehiculo ni una escalera")
        if m.trae: self.nota(i, f"{m.nombre} deja «{m.trae}» antes de subir"); self.v_deja(i, m, {})
        self.levanta_si(i, m); x, _ = self.donde_obj(n, m.t)[1]; ya = self.ocupantes.setdefault(n, [])
        if ya:
            if tp != "auto" or len(ya) > 1: raise Problema(f"en «{n}» ya no cabe nadie mas")
            c = ya[0]; L = c.estado(max(m.t, c.t)); m.sube_pasajero(c, n, L["hip"][0] - L["facing"] * .2 * S.ancho(n), L["hip"][1])
            m.vehiculo = n; m.postura = "pasajero"; ya.append(m); self.nota(i, f"{m.nombre} va de pasajero con {c.nombre}"); return
        ya.append(m)
        if tp == "auto": m.sube(n, x + .07 * S.ancho(n), 748)
        else: m.monta_bici(n, *S.puntos_bici(x) if n == "bici" else self._bici(n, x))
        m.vehiculo = n; m.postura = "vehiculo"

    def _bici(self, n, x):
        S.OBJ["bici"] = S.OBJ.get("bici", TIPOS["bici"]); o = TIPOS["bici"]
        (sx, sy), (mx, my), pd = S.punto(n, x, o["sillin"]), S.punto(n, x, o["manubrio"]), S.punto(n, x, o["pedal"]); return sx, sy, mx, my, pd

    def v_escalera(self, i, m, a, n=None):
        n = n or self.objeto(a); es = self.obj[n]["estr"]; baja = m.nivel() > 0
        x = es["x"] + (es["n"] * 50 + es["plataforma"] if baja else 0)
        self.levanta_si(i, m); m.escalera(x, es["n"], baja=baja)

    def v_baja(self, i, m, a):
        if m.en_nave: return self.baja_nave(i, m)
        if self.casa and m.vehiculo is None and not m.cargando and m.postura != "trepado" and m.nivel() > 0: return self.va(i, m, "sala")
        if m.cargando:
            o = m.cargando; m.baja_a(o); o.postura = "parado"; m.cargando = None; return
        if m.postura == "trepado": return self.levanta_si(i, m)
        if m.vehiculo is None:
            esc = [k for k, v in self.obj.items() if v["tipo"] == "escalera"]
            if m.nivel() > 0 and esc: return self.v_escalera(i, m, a, esc[0])
            raise Problema(f"{m.nombre} no va en ningun vehiculo")
        n = m.vehiculo; self.ocupantes[n].remove(m)
        if m.postura == "pasajero": m.baja_pasajero(n)
        else: m.baja(n) if self.obj[n]["tipo"] == "auto" else m.baja_bici(n)
        m.vehiculo = None; m.postura = "parado"

    def v_maneja(self, i, m, a):
        if m.vehiculo is None:
            vs = [k for k, v in self.obj.items() if "vehiculo" in v["props"] and not self.ocupantes.get(k)]
            if not vs: raise Problema(f"{m.nombre} no va en ningun vehiculo: primero «sube» al auto o la bici")
            self.nota(i, f"{m.nombre} sube primero a «{vs[0]}»"); self.v_sube(i, m, {"a": vs[0]})
        if m.postura == "pasajero": raise Problema(f"{m.nombre} va de pasajero: maneja {self.ocupantes[m.vehiculo][0].nombre}")
        x = self.libre(m, self.destino(m, a))
        if (x - m.p_x()) * m.sentido < 0:
            if self.obj[m.vehiculo]["tipo"] == "auto": m.da_vuelta(m.vehiculo); self.nota(i, f"{m.nombre} da vuelta en U primero")
            else: raise Problema("la bici solo va hacia adelante: el destino esta atras")
        m.maneja(m.vehiculo, x) if self.obj[m.vehiculo]["tipo"] == "auto" else m.pedalea(m.vehiculo, x)

    def v_da_vuelta(self, i, m, a):
        if m.vehiculo is None or self.obj[m.vehiculo]["tipo"] != "auto": raise Problema(f"{m.nombre} no va manejando un auto")
        m.da_vuelta(m.vehiculo)

    # fase 2: objetos con estado y contenedores
    def _punto(self, n, clave):
        x = self.donde_obj(n, max(o.t for o in self.m.values()))[1][0]; return S.punto(n, x, TIPOS[self.obj[n]["tipo"]][clave])

    def _alcanza(self, i, m, n, clave, dist=80):
        """camina junto al punto 'clave' del objeto (manija, boton, boca) y devuelve ese punto (y al alcance de la mano)"""
        self.va(i, m, self.zona_de(n)); self.levanta_si(i, m); px, py = self._punto(n, clave); self.acerca(i, m, px, dist); return px, min(max(py, 560.), SUELO - 10)

    def v_abre(self, i, m, a, cierra=False):
        if llano(a.get("objeto") or a.get("a") or "") in ("puerta", "door") and not any("puerta" in k or "door" in k for k in self.obj):
            self.nota(i, "no hay una puerta declarada: se omite (la de la casa se abre sola al entrar)"); return m.espera(.3)
        n = self.objeto(a if a.get("objeto") else {"objeto": a.get("a")})
        if self.obj[n]["tipo"] in ("libro", "papel") and not cierra: self.nota(i, f"abrir «{n}» = leerlo"); return self.v_lee(i, m, {"objeto": n})
        if "abrible" not in self.obj[n]["props"]: raise Problema(f"«{n}» no se abre (puertas, refris, cajas)")
        if (n in self.abiertos) != cierra: self.nota(i, f"«{n}» ya estaba {'cerrado' if cierra else 'abierto'}"); return
        if m.trae and not cierra: raise Problema(f"{m.nombre} trae «{m.trae}» en la mano: primero «deja»")
        x, y = self._alcanza(i, m, n, "manija", 70); m.abre(n, x, y, cierra); (self.abiertos.discard if cierra else self.abiertos.add)(n)

    def v_cierra(self, i, m, a): self.v_abre(i, m, a, cierra=True)

    def _boca(self, i, m, cont):
        if "abrible" in self.obj[cont]["props"] and cont not in self.abiertos:
            tr = m.trae; m.trae = None; self.v_abre(i, m, {"objeto": cont}); m.trae = tr; self.nota(i, f"{m.nombre} abre «{cont}» primero")
        return self._alcanza(i, m, cont, "boca", 85)

    def v_mete(self, i, m, a):
        n = self.objeto(a) if a.get("objeto") else m.trae; self.asegura(i, m, n)
        if not n or m.trae != n: raise Problema(f"{m.nombre} no trae «{n or 'nada'}» para meterlo")
        c = self.objeto({"objeto": a.get("a") or a.get("en")}, "objeto")
        if "contenedor" not in self.obj[c]["props"]: raise Problema(f"«{c}» no es un contenedor (caja, refri)")
        x, y = self._boca(i, m, c); m.mete(n, x, y); m.trae = None; self.dentro_de[n] = c

    def v_saca(self, i, m, a):
        n = self.objeto(a); c = self.dentro_de.get(n)
        if c is None: self.nota(i, f"«{n}» no estaba guardado: {m.nombre} lo toma"); return self.v_toma(i, m, a)
        if m.trae: raise Problema(f"{m.nombre} ya trae «{m.trae}»: primero «deja»")
        x, y = self._boca(i, m, c); m.saca(n, x, y); m.trae = n; del self.dentro_de[n]

    def v_carga(self, i, m, a):
        if a.get("a") and not a.get("objeto") and any(llano(k) == llano(a["a"]) for k in self.m): return self.v_carga_a(i, m, a)
        n = self.objeto(a)
        self.va(i, m, self.zona_de(n))
        if "cargable" not in self.obj[n]["props"]:
            if "sostenible" in self.obj[n]["props"]: return self.v_toma(i, m, a)
            raise Problema(f"«{n}» no se puede cargar")
        if m.trae: raise Problema(f"{m.nombre} ya trae «{m.trae}»")
        self.levanta_si(i, m); x, y = self.donde_obj(n, m.t)[1]; self.acerca(i, m, x, 100)
        m.carga(n, x, y - TIPOS[self.obj[n]["tipo"]]["alto"] * .45); m.trae = n

    def v_carga_a(self, i, m, a):
        o = self.persona(a)
        if m.trae or m.cargando: raise Problema(f"{m.nombre} tiene las manos ocupadas")
        self.levanta_si(i, m); self.levanta_si(i, o); m.carga_a(o); m.cargando = o; o.postura = "cargado"

    def v_jala(self, i, m, a):
        n = self.objeto(a)
        self.va(i, m, self.zona_de(n))
        if "empujable" not in self.obj[n]["props"]: raise Problema(f"«{n}» no se jala (cajas, maletas)")
        x, _ = self.donde_obj(n, m.t)[1]; mw = S.ancho(n) / 2
        if a.get("a") or a.get("hasta"): hasta = self.destino(m, a)
        else: hasta = x + (300 if x <= m.p_x() else -300); self.nota(i, f"{m.nombre} jala «{n}» hacia si (sin «a»)")
        s = 1 if hasta > x else -1
        self.levanta_si(i, m); m.jala(n, x + s * mw, hasta + s * mw)

    def v_prende(self, i, m, a, ev="prende"):
        n = self.objeto(a)
        if "prendible" not in self.obj[n]["props"]: raise Problema(f"«{n}» no se prende ni se apaga (lamparas, teles)")
        x, y = self._alcanza(i, m, n, "boton", 75); m.toca(n, x, y, ev)

    def v_apaga(self, i, m, a): self.v_prende(i, m, a, "apaga")

    def v_usa(self, i, m, a, modo=None):
        n = self.objeto(a) if a.get("objeto") else m.trae
        modo = modo or (TIPOS[self.obj[n]["tipo"]].get("uso") if n else None)
        if modo is None: raise Problema(f"no se como se usa «{n or 'eso'}»; usa un verbo: barre, teclea, cocina, lava, toca, lee, foto, telefono")
        if modo in ("lee", "foto", "telefono"): return getattr(self, "v_" + modo)(i, m, a)
        if n and "sostenible" in self.obj[n]["props"] and m.trae != n:
            if modo == "teclear":   # la laptop se usa en la mesa: sentado junto a ella
                sillas = [k for k, v in self.obj.items() if "asiento" in v["props"]]
                if m.postura != "sentado" and sillas: self.v_sienta(i, m, {"a": min(sillas, key=lambda k: abs(self.lug[k][0] - self.donde_obj(n, m.t)[1][0]))}); self.nota(i, f"{m.nombre} se sienta primero")
            else: self.v_toma(i, m, {"objeto": n}); self.nota(i, f"{m.nombre} toma «{n}» primero")
        elif n and m.trae != n:   # estufa y otros fijos: se pone frente a ellos
            x, _ = self.donde_obj(n, m.t)[1]; self.levanta_si(i, m); self.acerca(i, m, x, S.ancho(n) / 2 + 40)
        try: m.usa(modo, float(a.get("duracion", 2.4)))
        except ValueError: raise Problema(f"{m.nombre} no alcanza a {modo} asi: siéntalo a la mesa o acércalo")

    def v_lee(self, i, m, a): self._en_mano(i, m, a, "libro papel"); m.lee(float(a.get("duracion", 2.)))
    def v_foto(self, i, m, a): self._en_mano(i, m, a, "camara telefono"); m.foto()
    def v_telefono(self, i, m, a):
        self._en_mano(i, m, a, "telefono"); m.telefono(float(a.get("duracion", 2.)))

    def _en_mano(self, i, m, a, tipos):
        """si hay un objeto de esos tipos en la escena y no lo trae, lo toma primero (si no hay, el gesto va sin objeto)"""
        if m.trae and self.obj[m.trae]["tipo"] in tipos.split(): return
        n = self.objeto(a) if a.get("objeto") else next((k for k, v in self.obj.items() if v["tipo"] in tipos.split() and k not in self.dentro_de), None)
        if n and not any(o.trae == n for o in self.m.values()):
            if m.trae: raise Problema(f"{m.nombre} trae «{m.trae}»: primero «deja»")
            self.v_toma(i, m, {"objeto": n}); self.nota(i, f"{m.nombre} toma «{n}» primero")

    def v_barre(self, i, m, a): self.v_usa(i, m, dict(a, objeto=a.get("objeto") or next((k for k, v in self.obj.items() if v["tipo"] == "escoba"), None)), "barrer")
    def v_teclea(self, i, m, a): self.v_usa(i, m, dict(a, objeto=a.get("objeto") or next((k for k, v in self.obj.items() if v["tipo"] == "laptop"), None)), "teclear")
    def v_cocina(self, i, m, a): self.v_usa(i, m, dict(a, objeto=a.get("objeto") or next((k for k, v in self.obj.items() if v["tipo"] == "estufa"), None)), "revolver")
    def v_toca(self, i, m, a): self.v_usa(i, m, dict(a, objeto=a.get("objeto") or next((k for k, v in self.obj.items() if v["tipo"] == "guitarra"), None)), "guitarra")
    def v_lava(self, i, m, a): m.usa("lavar", float(a.get("duracion", 2.4)))
    def v_cepilla(self, i, m, a): m.usa("cepillarse", float(a.get("duracion", 2.)))
    def v_pinta(self, i, m, a): self.levanta_si(i, m); m.usa("pintar", float(a.get("duracion", 2.4)))
    def v_martilla(self, i, m, a): m.usa("martillar", float(a.get("duracion", 2.)))
    def v_escribe(self, i, m, a): m.usa("escribir", float(a.get("duracion", 2.4)))
    def v_aplaude(self, i, m, a): m.usa("aplaudir", float(a.get("duracion", 1.6)))

    def v_viste(self, i, m, a):
        r = ROPA_ALIAS.get(llano(a.get("ropa") or a.get("objeto") or a.get("a") or "").replace(" ", "_"))
        if r is None: raise Problema(f"ropa «{a.get('ropa') or a.get('objeto')}» desconocida; usa {sorted(set(ROPA_ALIAS))}")
        self.levanta_si(i, m); base = m.estilo_en(m.t) or F.ESTILOS["leo"]; nuevo = {**base, "casco": None, **ROPA[r]}
        if nuevo.get("zapatos") is None: nuevo["zapatos"] = base["piel"]   # descalzo
        m.viste(nuevo)

    # cuerpo
    def v_arrodilla(self, i, m, a): self.levanta_si(i, m); m.arrodilla(float(a.get("duracion", 1.5)))
    def v_agacha(self, i, m, a): self.levanta_si(i, m); m.agacha(float(a.get("duracion", 1.2)))
    def v_recarga(self, i, m, a): self.levanta_si(i, m); m.recarga(float(a.get("duracion", 2.)))
    def v_gatea(self, i, m, a): self.levanta_si(i, m); m.gatea(self.destino(m, a))
    def v_trepa(self, i, m, a):
        n = self.objeto({"objeto": a.get("a") or a.get("objeto")})
        if "trepable" not in self.obj[n]["props"]: raise Problema(f"«{n}» no se trepa (escalera de mano)")
        if m.trae: raise Problema(f"{m.nombre} necesita las dos manos para trepar: primero «deja» «{m.trae}»")
        self.levanta_si(i, m); x, _ = self.donde_obj(n, m.t)[1]; k = TIPOS["escalera_mano"]["peldanos"]
        m.trepa(x, k); m.trepado = (x, k); m.postura = "trepado"
    def v_alto(self, i, m, a): m.alto(float(a.get("duracion", 1.2)))
    def v_llama(self, i, m, a): m.llama(int(a.get("veces", 3)))
    def v_despide(self, i, m, a): m.cara("feliz", 1.6); m.saluda(int(a.get("veces", 3)))
    def v_grita(self, i, m, a): m.grita(float(a.get("duracion", 1.2)))
    def v_tiembla(self, i, m, a): m.tiembla(float(a.get("duracion", 1.6)))
    def v_bosteza(self, i, m, a): m.bosteza()
    def v_baila(self, i, m, a): self.levanta_si(i, m); m.baila(float(a.get("duracion", 3.)))

    # agua (fase 4): la alberca o el mar los pone el fondo; entrar y salir se autocompletan
    def entra_agua(self, i, m):
        if m.postura == "agua": return
        if not self.agua: raise Problema("aqui no hay agua: usa el fondo «alberca» o «playa»")
        self.levanta_si(i, m); a = self.agua; ys = a["ys"]
        if m.trae: self.nota(i, f"{m.nombre} deja «{m.trae}» antes de meterse al agua"); self.v_deja(i, m, {})
        if a["tipo"] == "mar": m.camina_fondo(A.x_hondo(a, 200), lambda x: A.fondo_y(a, x))   # queda parado con el agua al pecho
        else: m.entra_orilla(min((a["xa"], a["xb"]), key=lambda x: abs(x - m.p_x())), ys)
        m.postura = "agua"; self.nota(i, f"{m.nombre} se mete al agua")

    def sale_agua(self, m):
        a = self.agua; ys = a["ys"]
        if a["tipo"] == "mar":
            if m.p_x() > A.x_hondo(a, 180): m.nada(A.x_hondo(a, 180), ys)
            m.se_para_en_agua(lambda x: A.fondo_y(a, x)); m.camina_fondo(a["xo"] - 90, lambda x: A.fondo_y(a, x))
        else:
            b = min((a["xa"], a["xb"]), key=lambda x: abs(x - m.p_x())); s = 1 if b > m.p_x() else -1
            if abs(m.p_x() - (b - s * 50)) > 30: m.nada(b - s * 50, ys)
            m.sale_orilla(b, ys)
        m.postura = "parado"

    def x_agua(self, m, a):
        """a donde nada: persona, objeto o lugar llevado al agua; sin destino, al otro lado (alberca) o mar adentro"""
        ag = self.agua
        if a.get("a") or a.get("hasta"):
            d = llano(a.get("a") or a.get("hasta"))
            if any(llano(k) == d for k in self.m):   # junto a la persona; si la pared no deja, del otro lado
                o = self.persona(a); s = 1 if o.p_x() > m.p_x() else -1; x = A.en_agua(ag, min(o.p_x() - s * 150, self.ancho - 380))
                return x if abs(x - o.p_x()) >= 120 else A.en_agua(ag, o.p_x() + s * 150)
            x = self.lug[self.objeto({"objeto": d})][0] if d in self.obj else \
                (self.cx + LUGARES[d] * 1400 if d in LUGARES else None)
            if x is None and d not in AGUA: raise Problema(f"no se a donde nadar: «{d}»")
            if x is not None: return A.en_agua(ag, min(x, self.ancho - 380))
        if ag["tipo"] == "mar": return A.en_agua(ag, min(m.p_x() + 450, self.ancho - 380))   # sin salir del cuadro
        return A.en_agua(ag, ag["xb"] if m.p_x() - ag["xa"] < ag["xb"] - m.p_x() else ag["xa"])

    def v_nada(self, i, m, a):
        if self.fondo == "espacio": return self.anda(m, self.destino(m, a) if (a.get("a") or a.get("hasta")) else m.p_x() + m.sentido * 350, m.camina)
        self.entra_agua(i, m); x = self.x_agua(m, a)
        if abs(x - m.p_x()) > 20: m.nada(x, self.agua["ys"])
        else: m.patalea(self.agua["ys"], 1.2)

    def v_flota(self, i, m, a):
        if self.fondo == "espacio": return m.espera(float(a.get("duracion", 2.5)))
        self.entra_agua(i, m)
        x = A.en_agua(self.agua, m.p_x())   # para flotar hace falta espacio (el cuerpo acostado no cabe junto a la pared ni donde se toca)
        if abs(x - m.p_x()) > 5: m.nada(x, self.agua["ys"])
        m.flota(self.agua["ys"], float(a.get("duracion", 2.5)))

    def v_clavado(self, i, m, a):
        ag = self.agua
        if not ag: raise Problema("aqui no hay agua: usa el fondo «alberca»")
        if ag["tipo"] == "mar": raise Problema("en el mar no hay orilla alta para tirarse: usa «entra» o «nada»")
        if m.postura == "agua": self.sale_agua(m); self.nota(i, f"{m.nombre} sale primero para tirarse")
        self.levanta_si(i, m)
        if m.trae: raise Problema(f"{m.nombre} trae «{m.trae}»: primero «deja»")
        b = min((ag["xa"], ag["xb"]), key=lambda x: abs(x - m.p_x()))
        if A.hay_agua(ag, m.p_x()): raise Problema(f"{m.nombre} esta en el agua")
        m.clavado(b, ag["ys"], ag["prof"]); m.postura = "agua"

    # avion y cohete (fase 5)
    def sienta_en_nave(self, m, t):
        """lo sienta en el asiento libre mas cercano de la nave (empezando adentro si t == 0)"""
        v = self.nave; ya = self.ocupa.setdefault("nave", []); lib = [x for x in v["asientos"] if x not in ya]
        if not lib: raise Problema(f"ya no hay asientos libres en {v['tipo']} ({len(v['asientos'])})")
        if t == 0.:   # empieza sentado adentro
            xs = lib[len(ya) % len(lib)] if v["tipo"] == "avion" else lib[0]; dx = m.c(xs) - m.p["hip"][0]
            m.p = {k: ((q[0] + dx, q[1]) if isinstance(q, tuple) and len(q) == 2 and isinstance(q[0], (int, float)) else
                       tuple((f[0] + dx, f[1]) for f in q) if k == "feet" else q) for k, q in m.p.items()}
            m.eventos.append((0., "entra", v["tipo"], None)); m.niveles = [(0., SUELO - v["piso"])]
            if v["mov"]: m.sigue.append([0., V.DUR[("avion", "aterriza")], lambda tt, m=m: V.mueve_estado(v, tt, m.estado(tt, False))])
        else: xs = min(lib, key=lambda x: abs(x - m.p_x())); m.camina(xs) if abs(m.p_x() - xs) > 4 else None
        if m.sentido != 1: m.voltea()
        ya.append(xs); m.asiento = ("nave", xs); m.en_nave = v
        m.sienta(xs, SUELO + 2 - (v["piso"] - v["asiento_y"])); m.postura = "sentado"

    def v_aborda(self, i, m, a):
        v = self.nave
        if not v: raise Problema("no hay avion ni cohete en esta escena: agrega \"avion\": true (fondo aeropuerto) o \"cohete\": true (fondo plataforma)")
        if m.en_nave: self.nota(i, f"{m.nombre} ya estaba adentro"); return
        if V.ida(v, m.t) or not V.en_reposo(v, max(m.t, self.fin)): raise Problema(f"{v['tipo']} no esta detenido: no se puede subir")
        if v.get("vuelo"): raise Problema("el avion va volando")
        self.levanta_si(i, m)
        if m.trae: raise Problema(f"{m.nombre} trae «{m.trae}»: primero «deja» o «guarda»")
        e = v["escalera"]
        if m.p_x() > e["x"] - 40: m.camina(e["x"] - 70)   # la escalera sube hacia la derecha: se llega por la izquierda
        if m.sentido != 1: m.voltea()
        m.escalera(e["x"], e["n"], e["huella"], e["peralte"]); m.camina(v["puerta"] + 10); m.eventos.append((m.t, "entra", v["tipo"], None)); self.sienta_en_nave(m, m.t)

    def baja_nave(self, i, m):
        v = self.nave
        if v.get("vuelo"): raise Problema("el avion va volando: no se puede bajar")
        self.levanta_si(i, m); m.camina(v["puerta"] + 10); m.eventos.append((m.t, "sale", v["tipo"], None))
        e = v["escalera"]; m.escalera(e["x"] + e["n"] * e["huella"], e["n"], e["huella"], e["peralte"], baja=True)
        self.abajo = getattr(self, "abajo", 0) + 1; m.camina(e["x"] - 30 - 130 * self.abajo); m.en_nave = None   # cada quien en su lugar

    def v_despega(self, i, m, a):
        v = self.nave
        if not v or v.get("vuelo"): raise Problema("aqui no hay nada que despegue: avion (fondo aeropuerto) o cohete (fondo plataforma)")
        if any(q == "despega" for _, q in v["mov"]): raise Problema(f"{v['tipo']} ya despego")
        pas = [o for o in self.m.values() if o.en_nave]
        for o in pas:
            if o.postura != "sentado": self.levanta_si(i, o); self.sienta_en_nave(o, o.t); self.nota(i, f"{o.nombre} se sienta primero")
        T = V.DUR[(v["tipo"], "despega")]; t0 = max([self.fin, m.t] + [o.t for o in pas]); v["mov"].append((t0, "despega"))
        for o in pas:
            o.espera_hasta(t0); o.sigue.append([t0, None, lambda tt, o=o: V.mueve_estado(v, tt, o.estado(tt, False))]); o.espera(T); o.postura = "ido"
        if v["tipo"] == "cohete": m.iconos += [(t0 + k, t0 + k + .9, str(3 - k)) for k in range(3)]; m.sonidos.append((t0 + 2.5, "cohete"))
        else: m.sonidos.append((t0, "turbina"))
        m.espera_hasta(t0 + T)

    def v_maroma(self, i, m, a):
        if self.fondo != "espacio": raise Problema("dar vueltas en el aire es en el espacio (gravedad cero); en tierra usa «salta» o «baila»")
        m.gira(int(a.get("veces", 1)))

    # casa
    def v_entra(self, i, m, a):
        if self.nave and (not self.casa and not self.agua or llano(a.get("a") or "") in NAVES): return self.v_aborda(i, m, a)
        if self.agua and (not self.casa or llano(a.get("a") or "agua") in AGUA): return self.entra_agua(i, m)
        if not self.casa: raise Problema("no hay casa en esta escena: agrega \"casa\": true a la escena")
        self.va(i, m, self.zona(a.get("a")) if self.zona(a.get("a")) not in (None, "calle") else "sala")

    def v_sale(self, i, m, a):
        if m.en_nave: return self.baja_nave(i, m)
        if m.postura == "agua": self.sale_agua(m); return
        if not self.casa: raise Problema("no hay casa en esta escena")
        if m.zona == "calle": self.nota(i, f"{m.nombre} ya estaba afuera"); return
        self.va(i, m, "calle")

    # dos personas
    def v_da_mano(self, i, m, a): o = self.persona(a); self.levanta_si(i, m); self._junta(i, m, o, 118); m.da_mano(o)
    def v_de_la_mano(self, i, m, a):
        con = a.get("con") or a.get("with"); hasta = a.get("hasta") or (a.get("a") if con else None) or "derecha"
        o = self.persona({"a": con or a.get("a")}); self.levanta_si(i, m); self.levanta_si(i, o); m.de_la_mano(o, self.destino(m, {"a": hasta}))
    def v_persigue(self, i, m, a):
        o = self.persona(a); dest = a.get("hasta") or "fuera"; t = max(m.t, o.t); m.espera_hasta(t); o.espera_hasta(t)
        if dest in ("fuera", "out"): x = o.p_x() + (1 if o.p_x() >= m.p_x() else -1) * 900
        else: x = self.destino(o, {"a": dest})
        s = 1 if x > o.p_x() else -1
        if (o.p_x() - m.p_x()) * s < 0: raise Problema(f"{m.nombre} esta delante de {o.nombre}: para perseguirlo debe ir detras")
        o.corre(x); m.espera(.4); m.corre(x - s * 150)

    def v_abraza(self, i, m, a): o = self.persona(a); self.levanta_si(i, m); self._junta(i, m, o, 75); m.abraza(o, float(a.get("duracion", 1.6)))
    def v_choca(self, i, m, a): o = self.persona(a); self.levanta_si(i, m); self._junta(i, m, o, 115); m.choca(o)

    # gestos y emociones
    def v_atrapa(self, i, m, a): self.nota(i, "atrapar va incluido en «lanza» (quien lanza «a» quien)"); m.espera(.3)
    def v_aterriza(self, i, m, a): self.nota(i, "el aterrizaje lo hace la escena: «avion»: «aterriza» en el fondo «aeropuerto»"); m.espera(.3)
    def v_saluda(self, i, m, a): m.saluda(int(a.get("veces", 2)))
    def v_celebra(self, i, m, a): self.levanta_si(i, m); m.celebra(float(a.get("duracion", 1.6)))
    def v_piensa(self, i, m, a): m.piensa(float(a.get("duracion", 1.8)))
    def v_triste(self, i, m, a): m.triste(float(a.get("duracion", 1.8))) if m.postura == "parado" else m.cara("triste", 1.8).espera(1.8)
    def v_sorpresa(self, i, m, a): m.sorpresa(float(a.get("duracion", 1.))) if m.postura == "parado" else m.cara("sorpresa", 1.).espera(1.)
    def v_enojo(self, i, m, a): m.enojo(float(a.get("duracion", 1.8))) if m.postura == "parado" else m.cara("enojo", 1.8).espera(1.8)
    def v_asiente(self, i, m, a): m.asiente(int(a.get("veces", 2)))
    def v_niega(self, i, m, a): m.niega(int(a.get("veces", 3)))
    def v_rie(self, i, m, a): m.rie(float(a.get("duracion", 1.6))) if m.postura == "parado" else m.cara("risa", 1.6).espera(1.6)
    def v_habla(self, i, m, a):
        if m.postura == "parado": m.habla(float(a.get("duracion", 2.)))
        elif not a.get("dice"): m.espera(float(a.get("duracion", 2.)))   # sentado o acostado: habla sin manotear (lo dice el texto)
    def v_mira(self, i, m, a):
        if m.trae: return m.mira(float(a.get("duracion", 1.2)))
        d = a.get("a") or a.get("objeto")
        if d: x = self.destino(m, {"a": d}); m.voltea() if (x - m.p_x()) * m.sentido < 0 else None
        m.cara("piensa", 1.2); m.espera(float(a.get("duracion", 1.2)))
    def v_senala(self, i, m, a):
        x = self.destino(m, a) if (a.get("a") or a.get("hasta")) else m.p_x() + m.sentido * 600
        if (x - m.p_x()) * m.sentido < 0: m.voltea()
        m.senala(x, 450, float(a.get("duracion", 1.)))

    def v_siente(self, i, m, a):
        e = llano(a.get("emocion") or a.get("como") or "")
        if e not in F.EXPRESIONES: raise Problema(f"emocion «{e}» desconocida; usa {list(F.EXPRESIONES)}")
        m.cara(e, float(a.get("duracion", 0)) or None); m.espera(float(a.get("duracion", .6)))

    def v_narra(self, i, a):
        """el narrador a media escena (puente o cierre): solo voz, en fila con las demas voces; la toma se abre (no hay a quien mostrar)"""
        texto = a.get("dice") or a.get("texto")
        if not texto: raise Problema("el narrador solo habla: falta «dice»")
        if self.voz: audio, env = self.voz(texto, None)
        else: audio, env = None, np.full(max(60, int(len(texto) * SEG_NARRADOR * 100)), .6, np.float32)
        sobre = self.habla_sobre("dice"); t = max(self.voz_hasta, sobre if sobre is not None and sobre < self.fin else self.fin)
        d = len(env) / 100; self.dialogos.append((t, t + d, "", texto, audio)); self.voz_hasta = t + d + PAUSA_TURNO
        self.acts.append((t, t + d, "narrador", "dice", None)); self.prev = ("narrador", "dice", None, True, "")
        self.fin = max(self.fin, t + d); self.ini = t

    def habla_sobre(self, v):
        """desde cuando una linea puede ir encima de la accion larga (> 2.5 s) que sigue corriendo (sus ultimos 3 s); None si no hay"""
        if not getattr(self, "paralelo", True): return None
        largas = [(a, b) for a, b, _, w, _ in self.acts if w != "dice" and b - a > 2.5 and b > self.voz_hasta + 1]
        return max(self.voz_hasta, largas[-1][0] + 1., largas[-1][1] - 3.) if largas else None   # en los ultimos 3 s: lo de en medio lo corta la elipsis

    def v_dice(self, i, m, a, en=None):
        """en: la linea empieza ahi aunque m este a media accion (solo mueve la boca); devuelve cuando empieza"""
        texto = a.get("dice") or a.get("texto")
        if not texto: raise Problema("falta el texto en «dice»")
        if self.voz: audio, env = self.voz(texto, m.nombre, llano(a.get("emocion") or ""))
        else: audio, env = None, np.full(max(60, int(len(texto) * SEG_LETRA * 100)), .6, np.float32)
        t = max(en if en is not None else m.t, self.voz_hasta)   # dos voces nunca se enciman (la narracion tampoco)
        if t < m.t: m.voz.append((t, env))   # habla mientras hace otra cosa
        else: m.espera_hasta(t); m.dice(env, gesto=m.postura == "parado")
        self.dialogos.append((t, t + len(env) / 100, m.nombre, texto, audio)); self.voz_hasta = t + len(env) / 100 + PAUSA_TURNO; return t




ROPAS = [("#2e9e6a", "#3b3b3b", "#c9a227"), ("#8e44ad", "#4a3b2a", "#e8e8e8"), ("#e67e22", "#1f3a5f", "#5a2d0c"), ("#16a3b8", "#6b2d2d", "#d4a017")]   # camisa, pantalon/falda, cabello


def otra_ropa(base, j):
    """el j-esimo personaje con el mismo vestuario: mismos rasgos con otros colores (j = 0 se queda igual)"""
    if not j or not base: return base
    c, pt, ca = ROPAS[(j - 1) % len(ROPAS)]; r = {**base, "camisa": c}
    if r.get("pantalon"): r["pantalon"] = pt
    if r.get("falda"): r["falda"] = pt
    if r.get("rayas"): r["rayas"] = ca
    if r.get("gorra"): r["gorra"] = c
    if r.get("cabello") and r["cabello"][0] != "calvo": r["cabello"] = [r["cabello"][0], ca]
    return r


EMO_RAIZ = [("feliz", "feliz conten alegr orgullo alivi aliviad sonri entusias emocionad grat"), ("risa", "risa rie riendo divertid"),
            ("triste", "triste apenad decepcion llor desanim"), ("enojo", "enoj furios molest enfad frustrad"), ("sorpresa", "sorpre asombr impresion"),
            ("miedo", "miedo asustad nervios preocup temeros"), ("piensa", "piens pensativ duda dudos confundid curios reflexi"), ("neutro", "seri calm tranquil neutr")]


def emocion_de(palabra):
    """«preocupada» -> miedo, «orgullosa» -> feliz, «duda» -> piensa; None si no es emocion"""
    p = llano(palabra or "")
    if p in F.EXPRESIONES: return p
    return next((e for e, raices in EMO_RAIZ for r in raices.split() if p.startswith(r)), None) if len(p) >= 4 else None


def es_narrador(q): return llano(q or "") in ("narrador", "narradora", "narrator", "voz en off", "voiceover")


VEL_DIALOGO, VEL_NARRADOR, PAUSA_TURNO = .94, .9, .25   # velocidades de Kokoro
SEG_LETRA, SEG_NARRADOR = .053, .0625
DOS_VERBOS = {"abraza", "da", "lanza", "choca", "da_mano", "de_la_mano", "persigue", "empuja", "carga_a", "jala"}


def valida(guion):
    """(problemas, notas) del guion ejecutado en seco"""
    ej = Ejecucion(guion).corre(); return ej.problemas, ej.notas


# ---------- video ----------
def cintillo(im, titular, en_vivo, idioma="es", q=1.):
    """banda de noticiero en el tercio de abajo: etiqueta roja (NOTICIAS en el estudio, EN VIVO en el
    lugar de los hechos) y el titular en una barra blanca; en vertical arriba de los subtitulos"""
    if q <= 0 or not titular: return
    from PIL import ImageDraw
    d = ImageDraw.Draw(im, "RGBA"); Wi, Hi = im.size; vert = Hi > Wi; y = round(Hi * (.6 if vert else .79)); alto = 64 if vert else 58
    et = ("EN VIVO" if en_vivo else "NOTICIAS") if idioma == "es" else ("LIVE" if en_vivo else "NEWS"); fe = E.fuente(30 if vert else 28)
    x0 = round(Wi * .04); we = d.textlength(et, font=fe) + 36; a = round(255 * q)
    d.rectangle((x0, y, x0 + we, y + alto), fill=(200, 24, 32, a)); d.text((x0 + we / 2, y + alto / 2), et, font=fe, anchor="mm", fill=(255, 255, 255, a))
    tam = 34 if vert else 32; ancho = Wi - x0 * 2 - we - 24
    while tam > 20 and d.textlength(titular, font=E.fuente(tam)) > ancho: tam -= 2
    d.rectangle((x0 + we, y, Wi - x0, y + alto), fill=(255, 255, 255, round(235 * q)))
    d.rectangle((x0, y + alto, Wi - x0, y + alto + 8), fill=(20, 28, 60, a))
    d.text((x0 + we + 14, y + alto / 2), titular, font=E.fuente(tam), anchor="lm", fill=(15, 20, 40, a))


def _caja(d, xy, texto, f, fondo, tinta, q, pad=16, radio=14):
    x, y = xy; w = d.textlength(texto, font=f); h = f.size * 1.25
    d.rounded_rectangle((x, y, x + w + 2 * pad, y + h + pad), radio, fill=fondo[:3] + (round(fondo[3] * q),))
    d.text((x + pad, y + pad / 2), texto, font=f, fill=tinta + (round(255 * q),)); return x + w + 2 * pad, y + h + pad


def graficos(im, guion, ie, ne, fondo, t, T, tv, habla=None):
    """lo que distingue a cada formato en pantalla. ie/ne: escena y cuantas; t y T: tiempo y duracion
    de la escena; tv: tiempo del video; habla: quien habla ahora. Va arriba en vertical (los subtitulos van abajo) y abajo en horizontal"""
    from PIL import ImageDraw
    fh = guion.get("formato_historia"); idioma = guion.get("idioma", "es")
    if not fh: return im
    Wi, Hi = im.size; vert = Hi > Wi; d = ImageDraw.Draw(im, "RGBA"); x0 = round(Wi * .05); yb = round(Hi * (.07 if vert else .80))
    esc = (guion.get("escenas") or [{}])[ie] if ie < len(guion.get("escenas") or []) else {}; rot = str(esc.get("rotulo") or "").strip()
    entra = lambda a, b: max(0., min(1., (t - a) / .3, (b - t) / .3))   # entra y sale con fundido
    if fh == "noticiero": cintillo(im, guion.get("gancho"), fondo != "estudio", idioma, min(1, (tv - 2.6) / .3))
    elif fh == "documental" and rot:   # lugar y fecha, como en los documentales
        q = entra(.4, min(T, 4.2)); d.rectangle((x0, yb, x0 + 8, yb + 46), fill=(244, 189, 53, round(255 * q))); d.text((x0 + 20, yb + 4), rot, font=E.fuente(34 if vert else 32), fill=(255, 255, 255, round(255 * q)), stroke_width=3, stroke_fill=(0, 0, 0, round(180 * q)))
    elif fh in ("top", "pasos"):   # numero grande de la escena (punto de la lista o paso)
        q = entra(.1, T + 1); r = 54 if vert else 46; cx, cy = x0 + r, yb + r
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(244, 189, 53, round(255 * q))); d.text((cx, cy), str(ie + 1), font=E.fuente(round(r * 1.3)), anchor="mm", fill=(20, 20, 20, round(255 * q)))
        if rot: _caja(d, (cx + r + 14, cy - 26), rot, E.fuente(30 if vert else 28), (0, 0, 0, 170), (255, 255, 255), entra(.3, T + 1))
    elif fh == "mito" and ie < 2:   # sello rojo MITO / verde REALIDAD, grande al entrar y despues chico en la esquina
        et = ("MITO", (200, 30, 40)) if ie == 0 else ("REALIDAD" if idioma == "es" else "REALITY", (30, 150, 70))
        if ie == 0 and idioma != "es": et = ("MYTH", et[1])
        q = entra(.1, T + 1); f = E.fuente(40 if vert else 36); x1, y1 = _caja(d, (x0, yb), et[0], f, et[1] + (235,), (255, 255, 255), q, 18, 8)
        if rot: _caja(d, (x0, y1 + 10), rot, E.fuente(28 if vert else 26), (0, 0, 0, 170), (255, 255, 255), entra(.4, T + 1))
    elif fh == "clase" and esc.get("pizarron"):   # pizarron chico con la palabra clave en gis
        q = entra(.5, T + 1); f = E.fuente(40 if vert else 34); w = d.textlength(str(esc["pizarron"]), font=f) + 60; h = 96 if vert else 84; xs = Wi - x0 - w
        d.rounded_rectangle((xs - 8, yb - 8, xs + w + 8, yb + h + 8), 10, fill=(120, 80, 40, round(255 * q))); d.rectangle((xs, yb, xs + w, yb + h), fill=(34, 84, 56, round(250 * q)))
        d.text((xs + w / 2, yb + h / 2), str(esc["pizarron"]), font=f, anchor="mm", fill=(240, 240, 230, round(255 * q)))
    elif fh == "debate" and habla:   # nombre y postura de quien habla
        pos = next((p.get("postura") for p in guion.get("personajes", []) if p.get("nombre") == habla and p.get("postura")), None)
        if pos: _caja(d, (x0, yb), f"{habla} · {pos}", E.fuente(32 if vert else 30), (20, 28, 60, 220), (255, 255, 255), 1.)
    elif fh == "trailer":   # franjas de cine y la frase de trailer al centro
        bh = round(Hi * (.08 if vert else .1)); d.rectangle((0, 0, Wi, bh), fill=(0, 0, 0, 255)); d.rectangle((0, Hi - bh, Wi, Hi), fill=(0, 0, 0, 255))
        if rot: q = entra(.2, min(T, 2.6)); d.text((Wi / 2, Hi * .3), rot.upper(), font=E.fuente(52 if vert else 56), anchor="mm", fill=(255, 255, 255, round(255 * q)), stroke_width=4, stroke_fill=(0, 0, 0, round(200 * q)))
    elif fh == "pov" and ie == 0:
        txt = rot or str(guion.get("gancho") or ""); txt = txt if llano(txt).startswith("pov") else f"POV: {txt}"
        _caja(d, (x0, yb), txt, E.fuente(32 if vert else 30), (255, 255, 255, 230), (15, 15, 15), entra(2.9 - (tv - t), T + 1) if tv < 3 else 1.)
    elif fh == "fabula":   # marco de libro de cuentos
        d.rectangle((6, 6, Wi - 7, Hi - 7), outline=(244, 220, 160, 200), width=6); d.rectangle((16, 16, Wi - 17, Hi - 17), outline=(160, 110, 50, 160), width=2)
    return im



def q_gancho(tv): return max(0., min(1., (2.8 - tv) / .4))


def rotulo(im, texto, q, dorado=False):
    """texto grande al centro sobre una banda oscura (gancho al inicio, idea clave al final); q = opacidad 0..1"""
    if q <= 0 or not texto: return
    from PIL import ImageDraw
    d = ImageDraw.Draw(im, "RGBA"); Wi, Hi = im.size; tam = 64 if Wi > Hi else 54; f = E.fuente(tam)
    rs = []
    for p in str(texto).split():
        if rs and d.textlength(rs[-1] + " " + p, font=f) <= Wi * .84: rs[-1] += " " + p
        else: rs.append(p)
    alto = len(rs) * tam * 1.25; y0 = Hi * .42 - alto / 2
    d.rounded_rectangle((Wi * .05, y0 - 26, Wi * .95, y0 + alto + 20), 24, fill=(0, 0, 0, round(150 * q)))
    for j, r in enumerate(rs):
        d.text((Wi / 2, y0 + j * tam * 1.25), r, font=f, anchor="ma", fill=((244, 189, 53) if dorado else (255, 255, 255)) + (round(255 * q),), stroke_width=3, stroke_fill=(0, 0, 0, round(200 * q)))


CIERRE = 2.4


def cierre(OW, OH, idioma="es", _cache={}):
    """tarjeta negra final: «Hecho con Velanovus»"""
    k = (OW, OH, idioma)
    if k not in _cache:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (OW, OH)); ImageDraw.Draw(im).text((OW // 2, OH // 2), "Hecho con Velanovus" if idioma == "es" else "Made with Velanovus", font=E.fuente(round(min(OW, OH) * .065)), fill="white", anchor="mm")
        _cache[k] = im
    return _cache[k]


def carta(im, OW, OH):
    """(cuadro OW x OH, y, alto): la imagen horizontal en medio y arriba y abajo ella misma ampliada y desenfocada (como en los shorts)"""
    from PIL import ImageFilter, ImageEnhance
    k = OH / im.height; fondo = im.resize((round(im.width * k), OH)).crop((round((im.width * k - OW) / 2), 0, round((im.width * k - OW) / 2) + OW, OH))
    fondo = ImageEnhance.Brightness(fondo.filter(ImageFilter.GaussianBlur(18))).enhance(.7); oy = (OH - im.height) // 2
    fondo.paste(im, (0, oy)); return fondo, oy, im.height


EN_CURSO = {}
def video(guion, salida, **k):
    try: return _video(guion, salida, **k)
    except BaseException:   # sin archivos a medias
        ff = EN_CURSO.get(salida)
        if ff: ff.kill(); ff.wait()
        for x in (".v.mp4", ".wav", ""):
            if os.path.exists(salida + x): os.remove(salida + x)
        raise
    finally: EN_CURSO.pop(salida, None)


def _video(guion, salida, humo=False, llama=None, camara=True, formato="horizontal", musica=None):
    """llama: como orquesta.llama (el trabajador pasa una que entra por la cola de la GPU, para no bloquear a los demas);
    camara=False: la toma abierta de siempre (para comparar); formato: "horizontal" (1280x720) o "vertical" (720x1280, shorts).
    musica=None conserva la biblioteca, False deja voz y efectos, una función suministra el instrumental original."""
    import stickman_director as DIR, stickman_mezcla as MZ
    tomas_usadas = []
    tono = MZ.tono(guion)
    if llama is None: llama = E._llama
    idioma = guion.get("idioma", "es"); generos = {p["nombre"]: p.get("voz", "mujer" if llano(p.get("vestuario", "")) in VOZ_MUJER else "hombre") for p in guion.get("personajes", [])}

    hechas = {}
    tonos = MZ.tonos(guion.get("personajes", []), generos)
    def voz(texto, quien, emocion=""):   # quien None = narrador; una escena repetida en fila no vuelve a pedir la misma voz
        k = (texto, quien, emocion)
        if k in hechas: return hechas[k]
        a = llama("habla", textos=[texto], idioma=idioma, voz=generos.get(quien, "hombre") if quien else "mujer", velocidad=VEL_DIALOGO if quien else VEL_NARRADOR)[0]
        a = MZ.cambia_tono(a, tonos.get(quien, 1.))
        a = MZ.recorta(a); hechas[k] = (a, envolvente(a, 16000)); return hechas[k]
    ej = Ejecucion(guion, voz).corre()
    graves = [x for x in ej.problemas if "encimados" not in x]
    if graves: raise ValueError("guion con problemas:\n" + "\n".join(graves))
    escenas = ej.escenas[:1] if humo else ej.escenas
    narr = [e["narr_audio"] for e in escenas]
    W, H, FPS, SR = E.W, E.H, E.FPS, E.SR
    vert = formato == "vertical"; OW, OH = (H, W) if vert else (W, H); AR = OW / OH
    durs = [DIR.duracion(e) for e in escenas]
    cortes = [DIR.elipsis(e, T) if camara else [] for e, T in zip(escenas, durs)]   # el centro de las caminatas largas no se ve
    duraciones = [T - sum(b - a for a, b in c) for T, c in zip(durs, cortes)]
    total = sum(duraciones)
    original, nombre_pista, cred, aviso = MZ.banda(guion, duraciones, total + CIERRE, SR, musica)
    if aviso:
        ej.notas.append(aviso)
    cred = "\n".join(x for x in (cred, MZ.credito_ambiente(e["fondo"] for e in escenas)) if x)
    mezcla = np.zeros(int(total * SR) + SR, np.float32)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", f"{salida}.v.mp4"], stdin=subprocess.PIPE)
    EN_CURSO[salida] = ff
    from PIL import Image, ImageDraw
    son = dict(E.SONIDO, turbina=("yaroslav-car-pass/car1.wav", .6), cohete=("antum-fire/fire-1.wav", .7), motor=("looneybits-engine-start/generic_car_startengine.wav", .4), puerta=("looneybits-car-door/door_closing.wav", .35),
               chapuzon=("rubberduck-water-40/splash_03.ogg", .5), brazada=("rubberduck-water-40/splash_08.ogg", .12))
    t0 = 0.; hablan = []; fcred = E.fuente(22); caps_out = []; subs_out = []
    for ie, (e, T, nv, cor) in enumerate(zip(escenas, durs, narr, cortes)):
        mm, ss = divmod(int(round(t0)), 60)
        esc_src = (guion.get("escenas") or [{}])[ie] if ie < len(guion.get("escenas") or []) else {}
        caps_out.append({"tiempo": f"{mm}:{ss:02d}", "seg": round(t0, 1), "titulo": str(esc_src.get("rotulo") or esc_src.get("fondo") or f"Escena {ie + 1}")})
        esc = S.Escena(e["fondo"], [(m, 1000., None) for m in e["monitos"]], e["lugares"], e["zs"], estructuras=e["estructuras"])
        plan = DIR.tomas(e, T, cor, cerca=320 if vert else 700, minimo=1. if guion.get("formato_historia") == "trailer" else None) if camara else [(0., T, "abierta", ())]; nombres = [m.nombre for m in e["monitos"]]; tomas_usadas.extend(plan)
        Tv = T - sum(b - a for a, b in cor)
        for k in range(int(round(Tv * FPS))):
            t = DIR.a_escena(k / FPS, cor); _, ests = esc.orden(t); camc = esc.camara(t, None, ests)
            tm = next((x for x in plan if x[0] <= t < x[1]), plan[-1])   # director: recorte de la toma con su acercamiento lento
            u = (t - tm[0]) / max(.1, tm[1] - tm[0]); l, tp, cw, ch = DIR.caja(esc, ests, camc, tm, u, nombres, AR, OH)
            if vert and not DIR.cabe(esc, ests, camc, tm, nombres, l, cw):   # el grupo no cabe a lo alto: la toma horizontal en medio, fondo desenfocado arriba y abajo
                l, tp, cw, ch = DIR.caja(esc, ests, camc, tm, u, nombres); im, oy, oh = carta(esc.cuadro(t, None, (l, tp, cw, ch), (OW, round(OW * ch / cw))), OW, OH)
            else: im = esc.cuadro(t, None, (l, tp, cw, ch), (OW, OH)); oy, oh = 0, OH
            d = ImageDraw.Draw(im, "RGBA")
            for m, s in zip(e["monitos"], ests):   # los iconos (ja, ?, !) a su tamano, en el lugar de la cabeza dentro del recorte
                hx, hy = esc.pant_v(*s["head"], 1000., camc)
                for a, b, sim in m.iconos: E.icono(d, sim, (hx - l) * OW / cw, oy + (hy - tp) * oh / ch, t, a, b)
            ysub = round(OH * .74) if vert else 46   # en vertical, en el tercio de abajo
            dl = next(((a, b, q, tx) for a, b, q, tx, _ in e["dialogos"] if a - .1 <= t <= b + .5), None)
            if dl: E.subtitulo(im, f"{dl[2]}: {dl[3]}" if dl[2] else dl[3], f"{dl[2]}:" if dl[2] else "", t, dl[0] - .1, dl[1] + .5, ysub, avance=(t - dl[0]) / max(.1, dl[1] - dl[0]))
            elif e.get("narracion") and t < e["t_narr"] + .3 and not (t0 + t < 2.8 and e["narracion"] == guion.get("gancho")):   # el gancho ya esta en grande
                E.subtitulo(im, e["narracion"], "", t, .1, e["t_narr"], ysub, avance=(t - .1) / max(.1, len(e["narr_audio"]) / 16000 if e.get("narr_audio") is not None else e["t_narr"] - .35))
            fe = e.get("transicion", .25); fade = min(1, t / fe + .2 if t0 else 1, (T - t) / fe + .2) if fe else 1.
            if fade < 1: im = Image.blend(Image.new("RGB", (OW, OH)), im, max(0, fade))
            tv = t0 + k / FPS   # gancho al empezar y la idea clave al terminar, en grande (que quede claro de que se trata)
            rotulo(im, guion.get("gancho"), q_gancho(tv))
            graficos(im, guion, ie, len(escenas), e["fondo"], t, T, tv, dl[2] if dl else None)
            rotulo(im, guion.get("idea"), min(1, (tv - (total - 3.4)) / .4, (total - .2 - tv) / .3) if tv > total - 3.4 else 0, dorado=True)
            if cred and t0 + k / FPS > total - 3:
                lineas = (cred.replace(" Kevin", "\nKevin").replace(" Antoine", "\nAntoine") if vert else cred).splitlines()
                for j, ren in enumerate(reversed(lineas)):
                    ImageDraw.Draw(im, "RGBA").text((OW - 20, OH - 16 - j * 28), ren, font=fcred, fill=(255, 255, 255, 170), anchor="rb", stroke_width=2, stroke_fill=(0, 0, 0, 120))
            ff.stdin.write(im.tobytes())
        av = lambda x: DIR.a_video(x, cor)   # tiempos de la escena al video (None: cae en un corte y no suena)
        nT = int(Tv * SR); ra, ga = MZ.AMBIENTE.get(e["fondo"], MZ.AMBIENTE["ciudad"]); amb = E.en_bucle(E.lee(f"{E.BIB}/{ra}"), nT)
        E.suma(mezcla, amb * np.minimum(1, np.minimum(np.arange(nT), np.arange(nT)[::-1]) / (.5 * SR)), t0, ga)   # cada lugar con su ambiente, que se cruza con el de la escena siguiente
        def a48(v): return np.interp(np.arange(int(len(v) * SR / 16000)) / SR, np.arange(len(v)) / 16000, v).astype(np.float32)
        if nv is not None:
            E.suma(mezcla, a48(nv), t0 + .1, .9); hablan.append((t0 + .1, t0 + .1 + len(nv) / 16000))
            if e.get("narracion"): subs_out.append({"a": round(t0 + .1, 2), "b": round(t0 + .1 + len(nv) / 16000, 2), "texto": str(e["narracion"])})
        for a, _, q, tx, au in e["dialogos"]:
            if au is not None and av(a) is not None:
                E.suma(mezcla, a48(au), t0 + av(a), 1.); hablan.append((t0 + av(a), t0 + av(a) + len(au) / 16000))
                if tx: subs_out.append({"a": round(t0 + av(a), 2), "b": round(t0 + av(a) + len(au) / 16000, 2), "texto": f"{q}: {tx}" if q else str(tx)})
        for m in e["monitos"]:
            for j, p in enumerate(sorted(m.pasos)):
                if av(p) is not None: E.suma(mezcla, E.lee(f"{E.BIB}/kenney-impact/footstep_{E.PASO.get(e['fondo'], 'wood') if e['fondo'] in E.PASO else 'wood'}_00{j % 5}.ogg", .35), t0 + av(p), .16)
            for ts, nom in m.sonidos:
                if nom in son and av(ts) is not None: E.suma(mezcla, E.lee(f"{E.BIB}/{son[nom][0]}", 2.5), t0 + av(ts), son[nom][1])
        t0 += Tv
    fin = cierre(OW, OH, idioma); nf = int(CIERRE * FPS)
    for k in range(nf): ff.stdin.write(Image.blend(Image.new("RGB", (OW, OH)), fin, min(1, k / (.3 * FPS), (nf - k) / (.3 * FPS))).tobytes())   # entra y sale de negro
    ff.stdin.close(); assert ff.wait() == 0
    mezcla = np.concatenate([mezcla, np.zeros(int(CIERRE * SR), np.float32)])   # la tarjeta suena con la cola de la musica (si no, -shortest la cortaba)
    if original is not None:
        E.suma(mezcla, MZ.ajusta_pista(original, round((total + CIERRE) * SR), SR, hablan), 0, .35)
    elif musica is None:
        mus = E.lee(f"{E.BIB}/music/bgm-{nombre_pista}.mp3", total + CIERRE); nn = len(mus)
        env = np.minimum(1, np.minimum(np.arange(nn) / SR / 1., (nn / SR - np.arange(nn) / SR - 1) / 2.5).clip(0)); E.suma(mezcla, mus * env * MZ.ducking(nn, hablan, SR), 0, .16)
        if tono in MZ.REMATE: rem = E.lee(f"{E.BIB}/kenney-jingles/{MZ.REMATE[tono]}.ogg", 3); E.suma(mezcla, rem, max(0, total - len(rem) / SR - .3), .3)
    mezcla = (mezcla / max(1e-6, np.abs(mezcla).max()) * .89 * 32767).astype(np.int16)   # el volumen final lo pone loudnorm (-16 LUFS)
    with wave.open(f"{salida}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(mezcla.tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{salida}.v.mp4", "-i", f"{salida}.wav", "-c:v", "copy", "-af", MZ.loudnorm(f"{salida}.wav"), "-ar", "48000", "-c:a", "aac", "-b:a", "160k",
                    "-metadata", f"comment={cred}", "-movflags", "+faststart", "-shortest", salida], check=True)
    os.remove(f"{salida}.v.mp4"); os.remove(f"{salida}.wav"); video.tomas = tomas_usadas; video.musica = (tono, nombre_pista, cred); video.capitulos = caps_out; video.subtitulos = subs_out; return salida, round(total + CIERRE, 1), ej.notas
