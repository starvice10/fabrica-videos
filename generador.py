import os, json, time, asyncio, urllib.request, urllib.parse
import numpy as np
from google import genai
from google.genai import types
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
historial = "historial_temas.txt"
previos = open(historial, "r", encoding="utf-8").read().strip() if os.path.exists(historial) else ""

prompt = f"""
Actúa como el guionista de "Memorias de Pez". Escribe un guion educativo, entretenido y ágil sobre geopolítica actual.
NO repitas: [{previos}]. Debe durar unos 8 minutos al narrarlo (aproximadamente 1.250 palabras) dividido en 48 escenas.
Devuelve JSON válido:
{{"tema": "Título", "escenas": [{{"texto": "2 oraciones cortas (máx 25 palabras).", "titular": "EL ESTRECHO DE ORMUZ", "subtitular": "RUTA CLAVE", "color": "#006400", "dibujo_1": "cargo ship cartoon", "dibujo_2": "oil barrel icon"}}]}}
En "dibujo_1" y "dibujo_2" pon 2 palabras en inglés buscando dibujos, caricaturas, mapas o iconos (ej: "tank cartoon", "money bag icon", "world map", "soldier cartoon", "flag map", "political caricature").
En "color" alterna "#006400", "#DC2626" y "#1D4ED8".
"""

print("1. Generando guion de 8 minutos...")
res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.75))
datos = json.loads(res.text)
escenas = datos["escenas"]
open(historial, "a", encoding="utf-8").write(datos.get("tema", "Geopolítica") + "\n")

os.makedirs("temp", exist_ok=True)
clips, cache_dibujos, usadas = [], {}, set()
HEADERS = {'User-Agent': 'MemoriasBot/1.0 (https://github.com; bot@example.org)'}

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

def buscar_caricatura(consulta, ruta_salida):
    host = ".".join(["commons", "wikimedia", "org"])
    api = "/" + "w" + "/" + "api.php"
    for termino in [consulta, "political cartoon", "world map vector"]:
        if not termino: continue
        if termino not in cache_dibujos:
            urls = []
            try:
                q = urllib.parse.quote(f"filetype:drawing {termino}")
                url_q = f"https://{host}{api}?action=query&generator=search&gsrsearch={q}&gsrnamespace=6&gsrlimit=6&prop=imageinfo&iiprop=url&iiurlwidth=800&format=json"
                req = urllib.request.Request(url_q, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    for pid, pinfo in data.get("query", {}).get("pages", {}).items():
                        ii = pinfo.get("imageinfo", [{}])[0]
                        u = ii.get("thumburl") or ii.get("url")
                        if u and any(u.lower().endswith(ext) for ext in [".png", ".jpg", ".jpeg"]):
                            urls.append(u)
            except Exception: pass
            cache_dibujos[termino] = urls
        for u in cache_dibujos[termino]:
            if u not in usadas:
                try:
                    req = urllib.request.Request(u, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=10) as r:
                        data = r.read()
                        if len(data) > 10000:
                            open(ruta_salida, "wb").write(data)
                            im = Image.open(ruta_salida).convert("RGBA")
                            fondo_b = Image.new("RGBA", im.size, (255, 255, 255, 255))
                            fondo_b.paste(im, (0, 0), im)
                            final_im = ImageOps.contain(fondo_b.convert("RGB"), (740, 580), method=Image.Resampling.LANCZOS)
                            final_im.save(ruta_salida, "PNG")
                            usadas.add(u)
                            time.sleep(0.4)
                            return True
                except Exception: continue
    return False
ruta_mano = "temp/mano.png"
crear_mano(ruta_mano)
mano_rgba = Image.open(ruta_mano).convert("RGBA")

def armar_escena(i, escena):
    r_aud, r_d1, r_d2 = f"temp/a_{i}.mp3", f"temp/d1_{i}.png", f"temp/d2_{i}.png"
    asyncio.run(crear_audio(escena["texto"], r_aud))
    aud = AudioFileClip(r_aud)
    dur = aud.duration

    ok1 = buscar_caricatura(escena.get("dibujo_1", "world map"), r_d1)
    ok2 = buscar_caricatura(escena.get("dibujo_2", "political cartoon"), r_d2)

    W, H = 1920, 1080
    lienzo = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(lienzo)
    try:
        f_tit = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 70)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 42)
    except Exception: f_tit = f_sub = ImageFont.load_default()

    tit = escena.get("titular", "CLAVE GEOPOLÍTICA").upper()[:30]
    sub = escena.get("subtitular", "").upper()[:34]
    col = escena.get("color", "#006400")
    bbox = draw.textbbox((0, 0), tit, font=f_tit)
    tx = (W - (bbox[2] - bbox[0])) // 2
    draw.text((tx, 45), tit, fill=col, font=f_tit)
    if sub:
        sbbox = draw.textbbox((0, 0), sub, font=f_sub)
        draw.text(((W - (sbbox[2] - sbbox[0])) // 2, 132), sub, fill="#111827", font=f_sub)

    if ok1:
        im1 = Image.open(r_d1).convert("RGB")
        lienzo.paste(im1, (150, 230))
    if ok2:
        im2 = Image.open(r_d2).convert("RGB")
        lienzo.paste(im2, (1020, 230))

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
            lim_y = int(220 + 640 * ((p - 0.35) / 0.35))
            frame[220:lim_y, 120:950] = final_np[220:lim_y, 120:950]
            hx, hy = 520 + int(160 * np.sin(t * 28)), lim_y - 10
        else:
            frame[35:195, :] = final_np[35:195, :]
            frame[220:880, 120:950] = final_np[220:880, 120:950]
            lim_y = int(220 + 640 * ((p - 0.70) / 0.30))
            frame[220:lim_y, 980:1820] = final_np[220:lim_y, 980:1820]
            hx, hy = 1380 + int(160 * np.cos(t * 28)), lim_y - 10
        pil_f = Image.fromarray(frame)
        if 0 <= hx < W and 0 <= hy < H: pil_f.paste(mano_rgba, (int(hx), int(hy)), mano_rgba)
        return np.array(pil_f)

    return VideoClip(frame_fn, duration=dur).set_audio(aud)

for idx, esc in enumerate(escenas):
    print(f"2. Renderizando escena {idx+1}/{len(escenas)}...")
    clips.append(armar_escena(idx, esc))

print("3. Exportando video 1080p de 8 minutos...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_listo.mp4", fps=24, codec="libx264", audio_codec="aac", bitrate="6000k", threads=4, preset="fast", ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
print("LISTO")
