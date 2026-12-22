import os, glob, json, random, asyncio
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import cartopy.io.shapereader as shpreader
from google import genai
from google.genai import types
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps
from moviepy.editor import VideoClip, AudioFileClip, CompositeAudioClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
historial = "historial_temas.txt"
previos = open(historial, "r", encoding="utf-8").read().strip() if os.path.exists(historial) else ""

prompt = f"""
Actúa como el guionista de "Memorias de Pez". Escribe un guion educativo, entretenido y ágil sobre geopolítica o economía mundial.
NO repitas: [{previos}]. Debe durar unos 8 minutos al narrarlo (aproximadamente 1.250 palabras) dividido en 48 escenas.
Al final (escena 48), incluye una invitación natural a revisar el enlace de la descripción para profundizar en el tema.
Devuelve JSON válido:
{{"tema": "Título", "escenas": [{{"texto": "2 oraciones cortas (máx 25 palabras).", "titular": "EL DESPERTAR ECONÓMICO", "subtitular": "CLAVE ESTRATÉGICA", "color": "#006400", "modo": "stickers", "tema_visual": "money", "paises": ["China", "United States of America"], "lat": 35.0, "lon": 105.0, "zoom": 25.0, "dato": "+40% COMERCIO"}}]}}
En "modo" alterna "stickers" (70% de escenas) y "mapa" (30% de escenas).
En "tema_visual" elige según la frase: "ship", "tank", "money", "politician", "hands", "ball".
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
todos_stickers = []
for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.PNG", "*.JPG"):
    todos_stickers.extend(glob.glob(f"pegatinas/{ext}"))
    todos_stickers.extend(glob.glob(f"stickers/{ext}"))
    todos_stickers.extend(glob.glob(ext))
todos_stickers = [f for f in todos_stickers if not f.startswith("temp/")]

def elegir_sticker_inteligente(palabra_clave, excluir=None):
    if not todos_stickers: return None
    mapa_palabras = {
        "ship": ["ship", "cargo", "buque"],
        "tank": ["tank", "fig", "tanque"],
        "money": ["money", "bags", "dinero"],
        "politician": ["politician", "thinking", "ilustración", "político"],
        "hands": ["manos", "hands", "dando", "candado"],
        "ball": ["spherical", "character", "unnamed"]
    }
    claves = mapa_palabras.get(palabra_clave, [])
    candidatos = [s for s in todos_stickers if s != excluir and any(c in s.lower() for c in claves)]
    if not candidatos:
        candidatos = [s for s in todos_stickers if s != excluir]
    return random.choice(candidatos) if candidatos else todos_stickers[0]

def preparar_sticker(ruta_img, w_max=740, h_max=560):
    im = Image.open(ruta_img).convert("RGBA")
    im = ImageOps.contain(im, (w_max, h_max), method=Image.Resampling.LANCZOS)
    arr = np.array(im)
    blanco = (arr[:, :, 0] > 235) & (arr[:, :, 1] > 235) & (arr[:, :, 2] > 235)
    arr[blanco, 3] = 0
    return Image.fromarray(arr)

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
def generar_mapa_comic(escena, ruta_png):
    fig = plt.figure(figsize=(14.0, 6.2), dpi=110)
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    ax.set_facecolor("#BAE6FD")
    ax.add_feature(cfeature.LAND, facecolor="#FEF08A", edgecolor="#111827", linewidth=1.2)
    ax.add_feature(cfeature.COASTLINE, edgecolor="#111827", linewidth=1.3)
    ax.add_feature(cfeature.BORDERS, edgecolor="#334155", linestyle="--", linewidth=1.0)
    paises = [p.lower() for p in escena.get("paises", [])]
    cols = ["#EF4444", "#2563EB", "#16A34A", "#F59E0B"]
    if paises:
        try:
            reader = shpreader.Reader(shpreader.natural_earth(resolution="110m", category="cultural", name="admin_0_countries"))
            for rec in reader.records():
                nom = str(rec.attributes.get("NAME", "")).lower()
                for idx, po in enumerate(paises):
                    if po in nom: ax.add_geometries([rec.geometry], ccrs.PlateCarree(), facecolor=cols[idx % 4], edgecolor="#111827", linewidth=1.6, alpha=0.88, zorder=4)
        except Exception: pass
    lat, lon, z = max(-60.0, min(72.0, float(escena.get("lat", 20.0)))), max(-160.0, min(160.0, float(escena.get("lon", 10.0)))), max(12.0, min(48.0, float(escena.get("zoom", 24.0))))
    ax.set_extent([max(-180, lon - z*1.7), min(180, lon + z*1.7), max(-85, lat - z*0.78), min(85, lat + z*0.78)], crs=ccrs.PlateCarree())
    ax.plot(lon, lat, marker="o", markersize=18, color="#EF4444", markeredgecolor="#111827", markeredgewidth=3, transform=ccrs.PlateCarree(), zorder=7)
    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    plt.savefig(ruta_png, dpi=110)
    plt.close(fig)

ruta_mano = "temp/mano.png"
crear_mano(ruta_mano)
mano_rgba = Image.open(ruta_mano).convert("RGBA")

def armar_escena(i, total, escena):
    r_aud = f"temp/a_{i}.mp3"
    asyncio.run(crear_audio(escena["texto"], r_aud))
    aud = AudioFileClip(r_aud)
    dur = aud.duration

    W, H = 1920, 1080
    lienzo = Image.new("RGB", (W, H), "#FFFFFF")
    d = ImageDraw.Draw(lienzo)
    try:
        f_tit = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 70)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
    except Exception: f_tit = f_sub = ImageFont.load_default()

    tit = escena.get("titular", "CLAVE GEOPOLÍTICA").upper()[:30]
    sub = escena.get("subtitular", "").upper()[:34]
    col = escena.get("color", "#006400")
    dato = escena.get("dato", "").upper()[:26]

    bbox = d.textbbox((0, 0), tit, font=f_tit)
    tx = (W - (bbox[2] - bbox[0])) // 2
    d.text((tx, 38), tit, fill=col, font=f_tit)
    if sub:
        sbbox = d.textbbox((0, 0), sub, font=f_sub)
        d.text(((W - (sbbox[2] - sbbox[0])) // 2, 122), sub, fill="#111827", font=f_sub)

    if escena.get("modo") == "mapa" or not todos_stickers:
        r_map = f"temp/m_{i}.png"
        generar_mapa_comic(escena, r_map)
        im_m = Image.open(r_map).convert("RGB")
        d.rectangle([186, 186, 1734, 874], outline="#111827", width=6)
        lienzo.paste(im_m, (190, 190))
    else:
        s1_path = elegir_sticker_inteligente(escena.get("tema_visual", "politician"))
        s2_path = elegir_sticker_inteligente(random.choice(["ship", "tank", "money", "ball", "hands"]), excluir=s1_path)
        st1 = preparar_sticker(s1_path)
        st2 = preparar_sticker(s2_path)
        lienzo.paste(st1, (160 + (740 - st1.width)//2, 200 + (560 - st1.height)//2), st1)
        lienzo.paste(st2, (1020 + (740 - st2.width)//2, 200 + (560 - st2.height)//2), st2)

    texto_pie = "👉 REVISA EL ENLACE EN LA DESCRIPCIÓN PARA APRENDER MÁS 👈" if i == total - 1 else dato
    if texto_pie:
        d.rounded_rectangle([320, 910, 1600, 995], radius=18, fill="#FEF08A", outline="#111827", width=5)
        pbbox = d.textbbox((0, 0), texto_pie, font=f_sub)
        d.text(((W - (pbbox[2] - pbbox[0])) // 2, 930), texto_pie, fill="#111827", font=f_sub)

    final_np = np.array(lienzo)
    t_anim = min(1.4, dur * 0.45)

    def frame_fn(t):
        if t >= t_anim: return final_np
        frame = np.full((H, W, 3), 255, dtype=np.uint8)
        p = t / max(0.01, t_anim)
        if p < 0.35:
            lim_x = int(tx + (bbox[2] - bbox[0]) * (p / 0.35))
            frame[30:180, :lim_x] = final_np[30:180, :lim_x]
            hx, hy = lim_x - 10, 95 + int(12 * np.sin(t * 35))
        elif p < 0.70:
            frame[30:180, :] = final_np[30:180, :]
            lim_y = int(185 + 695 * ((p - 0.35) / 0.35))
            frame[185:lim_y, 150:960] = final_np[185:lim_y, 150:960]
            hx, hy = 520 + int(160 * np.sin(t * 28)), lim_y - 10
        else:
            frame[30:180, :] = final_np[30:180, :]
            frame[185:885, 150:960] = final_np[185:885, 150:960]
            lim_y = int(185 + 820 * ((p - 0.70) / 0.30))
            frame[185:lim_y, 960:1800] = final_np[185:lim_y, 960:1800]
            frame[895:1010, :int(W * ((p - 0.70) / 0.30))] = final_np[895:1010, :int(W * ((p - 0.70) / 0.30))]
            hx, hy = 1360 + int(160 * np.cos(t * 28)), min(920, lim_y - 10)
        pil_f = Image.fromarray(frame)
        if 0 <= hx < W and 0 <= hy < H: pil_f.paste(mano_rgba, (int(hx), int(hy)), mano_rgba)
        return np.array(pil_f)

    return VideoClip(frame_fn, duration=dur).set_audio(aud)

for idx, esc in enumerate(escenas):
    print(f"2. Combinando pegatinas y mapas {idx+1}/{len(escenas)}...")
    clips.append(armar_escena(idx, len(escenas), esc))

print("3. Exportando video 1080p...")
video_final = concatenate_videoclips(clips, method="compose")
if os.path.exists("musica.mp3"):
    bgm = AudioFileClip("musica.mp3").volumex(0.10).audio_loop(duration=video_final.duration)
    video_final = video_final.set_audio(CompositeAudioClip([video_final.audio, bgm]))

video_final.write_videofile("video_listo.mp4", fps=24, codec="libx264", audio_codec="aac", bitrate="6000k", threads=4, preset="fast", ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
print("LISTO")
