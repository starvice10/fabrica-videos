import os, json, asyncio
import numpy as np
from google import genai
from google.genai import types
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
historial = "historial_temas.txt"
previos = open(historial, "r", encoding="utf-8").read().strip() if os.path.exists(historial) else ""

prompt = f"""
Actúa como el guionista de "Memorias de Pez". Escribe un guion educativo, entretenido y ágil sobre geopolítica actual.
NO repitas: [{previos}]. Debe durar unos 8 minutos al narrarlo (aproximadamente 1.250 palabras) dividido en 48 escenas.
Devuelve JSON válido:
{{"tema": "Título", "escenas": [{{"texto": "2 oraciones cortas (máx 25 palabras).", "titular": "GUERRA MODERNA", "subtitular": "NUEVAS REGLAS", "color": "#1D4ED8", "escena_tipo": "choque", "pais_1": "RUSIA", "pais_2": "UCRANIA", "dato": "-45% COMERCIO"}}]}}
En "escena_tipo" alterna entre: "choque", "candado", "tanques", "dinero" y "mapa".
En "color" alterna "#006400", "#DC2626" y "#1D4ED8".
"""

print("1. Generando guion de 8 minutos...")
res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.75))
datos = json.loads(res.text)
escenas = datos["escenas"]
open(historial, "a", encoding="utf-8").write(datos.get("tema", "Geopolítica") + "\n")

os.makedirs("temp", exist_ok=True)
clips = []

async def crear_audio(texto, ruta):
    await edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+16%", pitch="+2Hz").save(ruta)
def crear_mano(ruta_png):
    img = Image.new("RGBA", (320, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(15, 15), (45, 5), (150, 220), (115, 235)], fill="#CBD5E1", outline="#111827")
    d.polygon([(5, 2), (25, 10), (15, 22)], fill="#111827")
    d.ellipse([75, 110, 235, 290], fill="#FDBA74", outline="#111827", width=5)
    d.rounded_rectangle([65, 140, 145, 185], radius=18, fill="#FED7AA", outline="#111827", width=4)
    d.rounded_rectangle([75, 185, 155, 230], radius=18, fill="#FED7AA", outline="#111827", width=4)
    d.polygon([(140, 260), (260, 240), (310, 420), (160, 420)], fill="#1E293B", outline="#111827")
    img.save(ruta_png, "PNG")

def dibujar_countryball(d, cx, cy, r, c_top, c_bot, nombre, mirando="der", casco=False, font=None):
    d.ellipse([cx-r+10, cy-r+12, cx+r+10, cy+r+12], fill="#CBD5E1")
    d.pieslice([cx-r, cy-r, cx+r, cy+r], start=180, end=360, fill=c_top, outline="#111827", width=6)
    d.pieslice([cx-r, cy-r, cx+r, cy+r], start=0, end=180, fill=c_bot, outline="#111827", width=6)
    d.ellipse([cx-r, cy-r, cx+r, cy+r], outline="#111827", width=7)
    if casco:
        d.pieslice([cx-r-8, cy-r-18, cx+r+8, cy+10], start=180, end=360, fill="#4D7C0F", outline="#111827", width=6)
    dx = 22 if mirando == "der" else -22
    d.ellipse([cx-48+dx, cy-30, cx-8+dx, cy+18], fill="#FFFFFF", outline="#111827", width=5)
    d.ellipse([cx+8+dx, cy-30, cx+48+dx, cy+18], fill="#FFFFFF", outline="#111827", width=5)
    d.ellipse([cx-33+dx, cy-12, cx-21+dx, cy], fill="#111827")
    d.ellipse([cx+23+dx, cy-12, cx+35+dx, cy], fill="#111827")
    d.line([cx-52+dx, cy-38, cx-6+dx, cy-22], fill="#111827", width=6)
    d.line([cx+52+dx, cy-38, cx+6+dx, cy-22], fill="#111827", width=6)
    if font and nombre:
        d.rounded_rectangle([cx-110, cy+r+16, cx+110, cy+r+64], radius=12, fill="#F8FAFC", outline="#111827", width=4)
        tw = d.textbbox((0, 0), nombre[:14], font=font)[2]
        d.text((cx - tw//2, cy+r+24), nombre[:14], fill="#111827", font=font)
ruta_mano = "temp/mano.png"
crear_mano(ruta_mano)
mano_rgba = Image.open(ruta_mano).convert("RGBA")

def armar_escena(i, escena):
    r_aud = f"temp/a_{i}.mp3"
    asyncio.run(crear_audio(escena["texto"], r_aud))
    aud = AudioFileClip(r_aud)
    dur = aud.duration

    W, H = 1920, 1080
    lienzo = Image.new("RGB", (W, H), "#FFFFFF")
    d = ImageDraw.Draw(lienzo)
    try:
        f_tit = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 72)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        f_lbl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    except Exception: f_tit = f_sub = f_lbl = ImageFont.load_default()

    tit = escena.get("titular", "CLAVE GEOPOLÍTICA").upper()[:30]
    sub = escena.get("subtitular", "").upper()[:34]
    col = escena.get("color", "#1D4ED8")
    tipo = escena.get("escena_tipo", "choque")
    p1 = escena.get("pais_1", "POTENCIA A").upper()
    p2 = escena.get("pais_2", "POTENCIA B").upper()
    dato = escena.get("dato", "PUNTO CRÍTICO").upper()[:24]

    bbox = d.textbbox((0, 0), tit, font=f_tit)
    tx = (W - (bbox[2] - bbox[0])) // 2
    d.text((tx, 45), tit, fill=col, font=f_tit)
    if sub:
        sbbox = d.textbbox((0, 0), sub, font=f_sub)
        d.text(((W - (sbbox[2] - sbbox[0])) // 2, 132), sub, fill="#111827", font=f_sub)

    if tipo == "choque":
        dibujar_countryball(d, 480, 520, 145, "#2563EB", "#FACC15", p1, "der", True, f_lbl)
        dibujar_countryball(d, 1440, 520, 145, "#FFFFFF", "#DC2626", p2, "izq", True, f_lbl)
        d.polygon([(930, 340), (1010, 490), (950, 490), (990, 680), (890, 510), (950, 510)], fill="#FACC15", outline="#111827")
    elif tipo == "candado":
        dibujar_countryball(d, 460, 530, 140, "#1D4ED8", "#EF4444", p1, "der", False, f_lbl)
        d.arc([850, 310, 1070, 520], start=180, end=360, fill="#64748B", width=26)
        d.rounded_rectangle([820, 420, 1100, 670], radius=24, fill="#EF4444", outline="#111827", width=8)
        d.ellipse([935, 505, 985, 555], fill="#111827")
        d.polygon([(948, 545), (972, 545), (982, 605), (938, 605)], fill="#111827")
        dibujar_countryball(d, 1460, 530, 140, "#0284C7", "#FDE047", p2, "izq", False, f_lbl)
    elif tipo == "tanques":
        d.rectangle([280, 580, 740, 660], fill="#4D7C0F", outline="#111827", width=6)
        d.rounded_rectangle([340, 500, 660, 585], radius=20, fill="#65A30D", outline="#111827", width=6)
        d.rectangle([650, 525, 860, 550], fill="#3F6212", outline="#111827", width=5)
        for wx in (310, 410, 510, 610):
            d.ellipse([wx, 630, wx+65, 695], fill="#1F2937", outline="#111827", width=5)
        d.polygon([(780, 340), (880, 340), (915, 400), (880, 460), (780, 460), (745, 400)], fill="#DC2626", outline="#111827")
        d.text((775, 382), "STOP", fill="#FFFFFF", font=f_sub)
        dibujar_countryball(d, 1420, 530, 145, "#2563EB", "#FACC15", p1, "izq", True, f_lbl)
    elif tipo == "dinero":
        d.line([360, 720, 1560, 720], fill="#111827", width=8)
        d.line([360, 280, 360, 720], fill="#111827", width=8)
        for idx, (h_b, c_b) in enumerate([(160, "#93C5FD"), (250, "#3B82F6"), (340, "#FACC15"), (410, "#EF4444")]):
            x0 = 460 + idx * 260
            d.rectangle([x0, 720-h_b, x0+150, 720], fill=c_b, outline="#111827", width=6)
        d.rounded_rectangle([620, 250, 1300, 340], radius=18, fill="#DCFCE7", outline="#111827", width=6)
        d.text((665, 272), dato, fill="#14532D", font=f_sub)
    else:
        d.polygon([(260, 340), (760, 300), (840, 520), (680, 730), (240, 680)], fill="#FDE047", outline="#111827")
        d.polygon([(860, 320), (1620, 290), (1680, 720), (920, 740)], fill="#EF4444", outline="#111827")
        d.polygon([(1050, 490), (820, 490), (820, 450), (710, 525), (820, 600), (820, 560), (1050, 560)], fill="#FACC15", outline="#111827")
        d.text((380, 490), p1[:12], fill="#111827", font=f_sub)
        d.text((1180, 490), p2[:12], fill="#FFFFFF", font=f_sub)

    d.rounded_rectangle([540, 910, 1380, 995], radius=16, fill="#FEF08A", outline="#111827", width=5)
    dbbox = d.textbbox((0, 0), dato, font=f_sub)
    d.text(((W - (dbbox[2] - dbbox[0])) // 2, 930), dato, fill="#111827", font=f_sub)

    final_np = np.array(lienzo)
    t_anim = min(1.5, dur * 0.45)

    def frame_fn(t):
        if t >= t_anim: return final_np
        frame = np.full((H, W, 3), 255, dtype=np.uint8)
        p = t / max(0.01, t_anim)
        if p < 0.35:
            lim_x = int(tx + (bbox[2] - bbox[0]) * (p / 0.35))
            frame[35:195, :lim_x] = final_np[35:195, :lim_x]
            hx, hy = lim_x - 10, 105 + int(12 * np.sin(t * 35))
        elif p < 0.70:
            frame[35:195, :] = final_np[35:195, :]
            lim_y = int(220 + 660 * ((p - 0.35) / 0.35))
            frame[220:lim_y, 150:960] = final_np[220:lim_y, 150:960]
            hx, hy = 520 + int(160 * np.sin(t * 28)), lim_y - 10
        else:
            frame[35:195, :] = final_np[35:195, :]
            frame[220:890, 150:960] = final_np[220:890, 150:960]
            lim_y = int(220 + 790 * ((p - 0.70) / 0.30))
            frame[220:lim_y, 960:1800] = final_np[220:lim_y, 960:1800]
            frame[895:1010, :int(W * ((p - 0.70) / 0.30))] = final_np[895:1010, :int(W * ((p - 0.70) / 0.30))]
            hx, hy = 1360 + int(160 * np.cos(t * 28)), min(920, lim_y - 10)
        pil_f = Image.fromarray(frame)
        if 0 <= hx < W and 0 <= hy < H: pil_f.paste(mano_rgba, (int(hx), int(hy)), mano_rgba)
        return np.array(pil_f)

    return VideoClip(frame_fn, duration=dur).set_audio(aud)

for idx, esc in enumerate(escenas):
    print(f"2. Dibujando escena cómic {idx+1}/{len(escenas)}...")
    clips.append(armar_escena(idx, esc))

print("3. Exportando video 1080p de 8 minutos...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_listo.mp4", fps=24, codec="libx264", audio_codec="aac", bitrate="6000k", threads=4, preset="fast", ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
print("LISTO")
