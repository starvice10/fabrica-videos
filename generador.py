import os, json, time, asyncio, textwrap, urllib.request
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import cartopy.io.shapereader as shpreader
from google import genai
from google.genai import types
import edge_tts
from ddgs import DDGS
from PIL import Image, ImageDraw, ImageFont, ImageOps
from moviepy.editor import ImageClip, CompositeVideoClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
historial_path = "historial_temas.txt"
temas_previos = open(historial_path, "r", encoding="utf-8").read().strip() if os.path.exists(historial_path) else ""

prompt = f"""
Actúa como el director de animación de "Memorias de Pez".
Escribe un guion dinámico y rápido sobre un tema fascinante de geopolítica actual.
NO repitas estos temas: [{temas_previos}].
El guion debe tener unas 950 palabras dividido en 60 micro-escenas muy cortas (1 sola oración por escena, máximo 15 palabras).
Devuelve un JSON válido con esta estructura exacta:
{{"tema_general": "Título", "escenas": [{{"texto": "1 oración corta.", "tipo": "ilustracion", "busqueda": "cartoon vector illustration cargo ship white background", "personaje": "azul_serio", "paises": ["China", "Taiwan"], "lat": 23.7, "lon": 121.0, "zoom": 14.0, "rotulo": "PUNTO CLAVE", "cifra": "90% CHIPS"}}]}}
Usa "tipo": "ilustracion" en 50% de escenas (variando "busqueda" en inglés en CADA escena) y "tipo": "mapa_zoom" en el otro 50%.
En "personaje" elige: "azul_serio", "rojo_enfadado", "verde_sorpresa", "amarillo_feliz".
"""

print("1. Generando guion...")
res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.75))
datos = json.loads(res.text)
escenas = datos["escenas"]
open(historial_path, "a", encoding="utf-8").write(datos.get("tema_general", "Geopolítica") + "\n")

os.makedirs("temp", exist_ok=True)
clips, urls_usadas = [], set()
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

async def crear_audio(texto, ruta):
    await edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+18%", pitch="+2Hz").save(ruta)

def descargar_ilustracion(consulta, ruta_salida):
    try:
        with DDGS() as ddgs:
            for item in ddgs.images(consulta, region="wt-wt", safesearch="moderate", max_results=8):
                url = item.get("image")
                if not url or url in urls_usadas or item.get("width", 600) < 450 or item.get("height", 400) < 300: continue
                try:
                    req = urllib.request.Request(url, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        data = resp.read()
                        if len(data) > 20000:
                            open(ruta_salida, "wb").write(data)
                            with Image.open(ruta_salida) as im: im.verify()
                            urls_usadas.add(url)
                            return True
                except Exception: continue
    except Exception: pass
    return False
def crear_sticker_personaje(tipo_p, ruta_png):
    img = Image.new("RGBA", (420, 420), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    col = {"azul_serio": "#2563EB", "rojo_enfadado": "#DC2626", "verde_sorpresa": "#16A34A", "amarillo_feliz": "#EAB308"}.get(tipo_p, "#2563EB")
    cx, cy, r = 210, 210, 155
    draw.ellipse([cx-r+10, cy-r+12, cx+r+10, cy+r+12], fill=(0, 0, 0, 60))
    draw.ellipse([cx-r, cy-r, cx+r, cy+r], fill=col, outline="#111827", width=10)
    draw.arc([cx-r+25, cy-r+25, cx+r-25, cy+r-25], start=200, end=255, fill="#FFFFFF", width=9)
    draw.ellipse([cx-65, cy-45, cx-10, cy+15], fill="#FFFFFF", outline="#111827", width=8)
    draw.ellipse([cx+25, cy-45, cx+80, cy+15], fill="#FFFFFF", outline="#111827", width=8)
    draw.ellipse([cx-42, cy-20, cx-24, cy-2], fill="#111827")
    draw.ellipse([cx+48, cy-20, cx+66, cy-2], fill="#111827")
    if "enfadado" in tipo_p:
        draw.line([cx-75, cy-58, cx-10, cy-35], fill="#111827", width=10)
        draw.line([cx+90, cy-58, cx+25, cy-35], fill="#111827", width=10)
    elif "sorpresa" in tipo_p: draw.ellipse([cx-5, cy+38, cx+35, cy+78], fill="#111827")
    elif "feliz" in tipo_p: draw.arc([cx-35, cy+20, cx+65, cy+75], start=10, end=170, fill="#111827", width=9)
    img.save(ruta_png, "PNG")

def crear_mapa_tactico(escena, ruta_png):
    fig = plt.figure(figsize=(16.0, 8.2), dpi=120)
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    ax.set_facecolor("#BAE6FD")
    ax.add_feature(cfeature.LAND, facecolor="#FEF3C7", edgecolor="#334155", linewidth=1.0)
    ax.add_feature(cfeature.COASTLINE, edgecolor="#0F172A", linewidth=1.2)
    ax.add_feature(cfeature.BORDERS, edgecolor="#475569", linestyle="--", linewidth=0.9)
    paises_obj = [p.lower() for p in escena.get("paises", [])]
    cols = ["#EF4444", "#2563EB", "#10B981", "#F59E0B"]
    if paises_obj:
        try:
            reader = shpreader.Reader(shpreader.natural_earth(resolution="110m", category="cultural", name="admin_0_countries"))
            for rec in reader.records():
                nom = str(rec.attributes.get("NAME", "")).lower()
                for idx, po in enumerate(paises_obj):
                    if po in nom: ax.add_geometries([rec.geometry], ccrs.PlateCarree(), facecolor=cols[idx % 4], edgecolor="#111827", linewidth=1.5, alpha=0.88, zorder=4)
        except Exception: pass
    lat, lon, z = max(-60.0, min(72.0, float(escena.get("lat", 20.0)))), max(-160.0, min(160.0, float(escena.get("lon", 10.0)))), max(10.0, min(48.0, float(escena.get("zoom", 20.0))))
    ax.set_extent([max(-180, lon - z*1.8), min(180, lon + z*1.8), max(-85, lat - z*0.85), min(85, lat + z*0.85)], crs=ccrs.PlateCarree())
    ax.annotate("", xy=(lon, lat), xytext=(lon - z*0.45, lat + z*0.35), arrowprops=dict(arrowstyle="simple,head_width=1.8,head_length=1.8,tail_width=0.65", facecolor="#EF4444", edgecolor="#111827", linewidth=1.8), transform=ccrs.PlateCarree(), zorder=6)
    ax.plot(lon, lat, marker="o", markersize=18, color="#FACC15", markeredgecolor="#111827", markeredgewidth=3.0, transform=ccrs.PlateCarree(), zorder=7)
    ax.text(lon, lat - (z * 0.16), f" {escena.get('rotulo', 'ZONA')[:24]} ", color="#111827", fontsize=14, fontweight="bold", ha="center", bbox=dict(boxstyle="round,pad=0.4", facecolor="#FFFFFF", edgecolor="#111827", linewidth=2.5), transform=ccrs.PlateCarree(), zorder=8)
    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    plt.savefig(ruta_png, dpi=120)
    plt.close(fig)
def crear_capas_base(i, total, rotulo, texto, cifra, r_bg, r_sub):
    W, H = 1920, 1080
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)
    for x in range(0, W, 60): draw.line([(x, 0), (x, H)], fill="#F1F5F9", width=2)
    for y in range(0, H, 60): draw.line([(0, y), (W, y)], fill="#F1F5F9", width=2)
    draw.rectangle([0, 0, W, 12], fill="#E2E8F0")
    draw.rectangle([0, 0, int(W * ((i + 1) / total)), 12], fill="#EF4444")
    try:
        f_top = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
        f_cif = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except Exception: f_top = f_sub = f_cif = ImageFont.load_default()
    draw.text((70, 32), f"▶  {rotulo[:30]}", fill="#0F172A", font=f_top)
    img.save(r_bg, "PNG")
    sub = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sub)
    if cifra:
        tw = ds.textbbox((0, 0), cifra[:22], font=f_cif)[2]
        bx = W - 120 - tw
        ds.rounded_rectangle([bx+6, 28, W-64, 92], radius=14, fill="#111827")
        ds.rounded_rectangle([bx, 22, W-70, 86], radius=14, fill="#FACC15", outline="#111827", width=5)
        ds.text((bx+24, 34), cifra[:22], fill="#111827", font=f_cif)
    lineas = "\n".join(textwrap.wrap(texto, width=64)[:2])
    ds.rounded_rectangle([136, 908, W-124, 1048], radius=20, fill="#111827")
    ds.rounded_rectangle([130, 900, W-130, 1040], radius=20, fill="#FFFFFF", outline="#111827", width=5)
    ds.multiline_text((165, 922), lineas, fill="#0F172A", font=f_sub, spacing=8)
    sub.save(r_sub, "PNG")

def procesar_escena(i, total, escena):
    r_aud, r_bg, r_vis, r_pers, r_sub = f"temp/a_{i}.mp3", f"temp/bg_{i}.png", f"temp/vis_{i}.png", f"temp/p_{i}.png", f"temp/sub_{i}.png"
    asyncio.run(crear_audio(escena["texto"], r_aud))
    aud = AudioFileClip(r_aud)
    dur = aud.duration
    crear_capas_base(i, total, escena.get("rotulo", "GEOPOLÍTICA"), escena["texto"], escena.get("cifra", ""), r_bg, r_sub)
    capas = [ImageClip(r_bg).set_duration(dur)]
    ok_img = descargar_ilustracion(escena.get("busqueda", "world map vector"), r_vis) if escena.get("tipo") == "ilustracion" else False
    if ok_img:
        time.sleep(0.4)
        im_raw = ImageOps.contain(Image.open(r_vis).convert("RGB"), (1450, 730), method=Image.Resampling.LANCZOS)
        marco = Image.new("RGBA", (im_raw.width + 24, im_raw.height + 24), (0, 0, 0, 0))
        dm = ImageDraw.Draw(marco)
        dm.rectangle([12, 12, im_raw.width + 22, im_raw.height + 22], fill="#CBD5E1")
        dm.rectangle([0, 0, im_raw.width + 10, im_raw.height + 10], fill="#FFFFFF", outline="#111827", width=6)
        marco.paste(im_raw, (5, 5))
        r_fr = f"temp/fr_{i}.png"
        marco.save(r_fr, "PNG")
        capas.append(ImageClip(r_fr).set_duration(dur).set_position("center").resize(lambda t: min(1.04, 0.75 + 1.1 * t) if t < 0.25 else (1.02 + 0.015 * t)))
        crear_sticker_personaje(escena.get("personaje", "azul_serio"), r_pers)
        px = 1440 if i % 2 == 0 else 80
        capas.append(ImageClip(r_pers).set_duration(dur).set_position(lambda t, x=px: (x, max(480, 1080 - int(2200 * t)))))
    else:
        crear_mapa_tactico(escena, r_vis)
        capas.append(ImageClip(r_vis).set_duration(dur).set_position("center").resize(lambda t: 0.88 + 0.06 * t))
    capas.append(ImageClip(r_sub).set_duration(dur))
    return CompositeVideoClip(capas, size=(1920, 1080)).set_audio(aud)

total = len(escenas)
for i, escena in enumerate(escenas):
    print(f"2. Animando escena {i+1}/{total}...")
    clips.append(procesar_escena(i, total, escena))

print("3. Renderizando Full HD 1080p...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_listo.mp4", fps=30, codec="libx264", audio_codec="aac", bitrate="6000k", threads=4, preset="medium", ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
print("LISTO")
