import os, json, time, asyncio, textwrap, urllib.request
import numpy as np
from google import genai
from google.genai import types
import edge_tts
from ddgs import DDGS
from PIL import Image, ImageDraw, ImageFont, ImageOps
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
historial = "historial_temas.txt"
previos = open(historial, "r", encoding="utf-8").read().strip() if os.path.exists(historial) else ""

prompt = f"""
Actúa como el guionista de "Memorias de Pez". Escribe un guion rápido y entretenido de geopolítica actual.
NO repitas: [{previos}]. Divide el guion en 32 escenas (cada escena tendrá 2 elementos visuales que van apareciendo).
Devuelve JSON válido:
{{"tema": "Título", "escenas": [{{"texto": "2 oraciones cortas (máx 28 palabras).", "titular": "2014: PUNTO DE RUPTURA", "color_titular": "#006400", "busqueda_1": "cartoon vector illustration protest flag white background", "busqueda_2": "countryball russia ukraine cartoon"}}]}}
Varía "busqueda_1" y "busqueda_2" en inglés usando siempre términos como "cartoon vector illustration ... white background" o "comic style drawing ...".
En "color_titular" alterna "#006400" (verde oscuro), "#DC2626" (rojo) y "#111827" (negro).
"""

print("1. Generando guion...")
res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.75))
datos = json.loads(res.text)
escenas = datos["escenas"]
open(historial, "a", encoding="utf-8").write(datos.get("tema", "Geopolítica") + "\n")

os.makedirs("temp", exist_ok=True)
clips, urls_usadas = [], set()
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

async def crear_audio(texto, ruta):
    await edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+18%", pitch="+2Hz").save(ruta)
def crear_mano_rotulador(ruta_png):
    img = Image.new("RGBA", (320, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Rotulador gris con punta negra
    d.polygon([(15, 15), (45, 5), (150, 220), (115, 235)], fill="#CBD5E1", outline="#111827")
    d.polygon([(5, 2), (25, 10), (15, 22)], fill="#111827")
    # Mano estilo ilustración sujetando el marcador
    d.ellipse([75, 110, 235, 290], fill="#FDBA74", outline="#111827", width=5)
    d.rounded_rectangle([65, 140, 145, 185], radius=18, fill="#FED7AA", outline="#111827", width=4)
    d.rounded_rectangle([75, 185, 155, 230], radius=18, fill="#FED7AA", outline="#111827", width=4)
    d.polygon([(140, 260), (260, 240), (310, 420), (160, 420)], fill="#1E293B", outline="#111827")
    img.save(ruta_png, "PNG")

def descargar_dibujo(consulta, ruta_salida):
    try:
        with DDGS() as ddgs:
            for item in ddgs.images(consulta, region="wt-wt", safesearch="moderate", max_results=8):
                url = item.get("image")
                if not url or url in urls_usadas or item.get("width", 500) < 400: continue
                try:
                    req = urllib.request.Request(url, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        data = resp.read()
                        if len(data) > 15000:
                            open(ruta_salida, "wb").write(data)
                            im = Image.open(ruta_salida).convert("RGB")
                            im = ImageOps.contain(im, (760, 620), method=Image.Resampling.LANCZOS)
                            im.save(ruta_salida, "PNG")
                            urls_usadas.add(url)
                            return True
                except Exception: continue
    except Exception: pass
    return False
ruta_mano = "temp/mano.png"
crear_mano_rotulador(ruta_mano)
mano_rgba = Image.open(ruta_mano).convert("RGBA")

def armar_escena_whiteboard(i, escena):
    r_aud, r_d1, r_d2 = f"temp/a_{i}.mp3", f"temp/d1_{i}.png", f"temp/d2_{i}.png"
    asyncio.run(crear_audio(escena["texto"], r_aud))
    aud = AudioFileClip(r_aud)
    dur = aud.duration

    ok1 = descargar_dibujo(escena.get("busqueda_1", "cartoon vector geopolitics white background"), r_d1)
    time.sleep(0.4)
    ok2 = descargar_dibujo(escena.get("busqueda_2", "countryball comic illustration"), r_d2)
    time.sleep(0.4)

    W, H = 1920, 1080
    final_canvas = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(final_canvas)
    try: f_tit = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 74)
    except Exception: f_tit = ImageFont.load_default()

    titular = escena.get("titular", "CLAVE GEOPOLÍTICA").upper()[:32]
    col_t = escena.get("color_titular", "#006400")
    bbox = draw.textbbox((0, 0), titular, font=f_tit)
    tx = (W - (bbox[2] - bbox[0])) // 2
    draw.text((tx, 55), titular, fill=col_t, font=f_tit)

    if ok1:
        im1 = Image.open(r_d1).convert("RGB")
        final_canvas.paste(im1, (140, 220))
    if ok2:
        im2 = Image.open(r_d2).convert("RGB")
        final_canvas.paste(im2, (1010, 220))

    final_np = np.array(final_canvas)
    t_tit, t_d1, t_d2 = dur * 0.25, dur * 0.60, dur * 0.90

    def frame_animado(t):
        frame = np.full((H, W, 3), 255, dtype=np.uint8)
        hx, hy, dibujar_mano = -500, -500, False
        if t < t_tit:
            p = t / max(0.01, t_tit)
            lim_x = int(tx + (bbox[2] - bbox[0]) * p)
            frame[45:160, :lim_x] = final_np[45:160, :lim_x]
            hx, hy, dibujar_mano = lim_x - 10, 105 + int(12 * np.sin(t * 35)), True
        elif t < t_d1:
            frame[45:160, :] = final_np[45:160, :]
            p = (t - t_tit) / max(0.01, (t_d1 - t_tit))
            lim_y = int(220 + 620 * p)
            frame[220:lim_y, 120:920] = final_np[220:lim_y, 120:920]
            hx, hy, dibujar_mano = 520 + int(180 * np.sin(t * 28)), lim_y - 10, True
        elif t < t_d2:
            frame[45:160, :] = final_np[45:160, :]
            frame[220:860, 120:920] = final_np[220:860, 120:920]
            p = (t - t_d1) / max(0.01, (t_d2 - t_d1))
            lim_y = int(220 + 620 * p)
            frame[220:lim_y, 990:1800] = final_np[220:lim_y, 990:1800]
            hx, hy, dibujar_mano = 1380 + int(180 * np.cos(t * 28)), lim_y - 10, True
        else:
            frame = final_np.copy()

        if dibujar_mano and 0 <= hx < W and 0 <= hy < H:
            pil_f = Image.fromarray(frame)
            pil_f.paste(mano_rgba, (int(hx), int(hy)), mano_rgba)
            return np.array(pil_f)
        return frame

    return VideoClip(frame_animado, duration=dur).set_audio(aud)

for idx, esc in enumerate(escenas):
    print(f"2. Dibujando escena {idx+1}/{len(escenas)}...")
    clips.append(armar_escena_whiteboard(idx, esc))

print("3. Renderizando Full HD 1080p...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_listo.mp4", fps=24, codec="libx264", audio_codec="aac", bitrate="6000k", threads=4, preset="fast", ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
print("LISTO")
