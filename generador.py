import os
import re
import json
import math
import asyncio
import textwrap
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from google import genai
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

# Leer historial para no repetir temas
historial_path = "historial_temas.txt"
temas_previos = ""
if os.path.exists(historial_path):
    with open(historial_path, "r", encoding="utf-8") as f:
        temas_previos = f.read().strip()

prompt = f"""
Actúa como el guionista y director de animación del canal de YouTube "Memorias de Pez".
Escribe un guion dinámico, divertido, claro y con ritmo rápido sobre un tema fascinante de geopolítica actual.
NO repitas estos temas anteriores: [{temas_previos}].
El guion debe tener unas 1.350 palabras (8 a 10 minutos) dividido en 55 a 65 escenas muy dinámicas.

Devuelve ÚNICAMENTE un JSON válido (sin bloques markdown) con un objeto que tenga:
- "tema_general": Título corto del tema elegido (ej: "La crisis del Mar Rojo").
- "escenas": Lista de objetos, donde cada objeto tiene:
  - "texto": 1 o 2 oraciones cortas con el tono cercano y ágil de Memorias de Pez (máximo 24 palabras).
  - "tipo_visual": Elige uno según lo que pase en la frase: "mapa", "personajes", "economia", "militar".
  - "lat": Latitud numérica del lugar (ej: 15.36).
  - "lon": Longitud numérica del lugar (ej: 44.19).
  - "zoom": Acercamiento entre 10 (cerca) y 45 (continente).
  - "etiqueta": Texto corto en mayúsculas para el cartel (máximo 22 caracteres).
  - "dato_numero": Dato visual corto o cifra clave (ej: "-40% TRÁFICO", "30.000 MILLONES $", "BLOQUEO TOTAL").
"""

print("1. Escribiendo guion estilo Memorias de Pez...")
respuesta = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)
texto_limpio = re.sub(r"^```json|```$", "", respuesta.text.strip()).strip()
datos_guion = json.loads(texto_limpio)

tema_actual = datos_guion.get("tema_general", "Geopolítica Mundial")
escenas = datos_guion["escenas"]

with open(historial_path, "a", encoding="utf-8") as f:
    f.write(tema_actual + "\n")

os.makedirs("temp", exist_ok=True)
clips = []

async def crear_audio(texto, ruta):
    # Voz rápida y energética estilo divulgación en YouTube
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+16%", pitch="+2Hz")
    await comunicador.save(ruta)

def dibujar_personaje_comic(draw, cx, cy, color_cuerpo="#3B82F6", expresion="serio", mirando="derecha"):
    # Cabeza redonda estilo cómic / countryball con borde negro grueso
    r = 65
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color_cuerpo, outline="#111827", width=5)
    # Brillo superior
    draw.arc([cx - r + 12, cy - r + 12, cx + r - 12, cy + r - 12], start=200, end=260, fill="#FFFFFF", width=4)
    
    dx = 14 if mirando == "derecha" else -14
    # Ojos expresivos blancos con borde negro
    draw.ellipse([cx - 28 + dx, cy - 22, cx - 4 + dx, cy + 6], fill="#FFFFFF", outline="#111827", width=4)
    draw.ellipse([cx + 4 + dx, cy - 22, cx + 28 + dx, cy + 6], fill="#FFFFFF", outline="#111827", width=4)
    # Pupilas
    draw.ellipse([cx - 19 + dx, cy - 11, cx - 11 + dx, cy - 3], fill="#111827")
    draw.ellipse([cx + 13 + dx, cy - 11, cx + 21 + dx, cy - 3], fill="#111827")
    
    if expresion == "enfadado":
        draw.line([cx - 32 + dx, cy - 28, cx - 4 + dx, cy - 16], fill="#111827", width=5)
        draw.line([cx + 32 + dx, cy - 28, cx + 4 + dx, cy - 16], fill="#111827", width=5)
    elif expresion == "sorpresa":
        draw.ellipse([cx - 10 + dx, cy + 16, cx + 10 + dx, cy + 36], fill="#111827")

def dibujar_escena_whiteboard(escena, indice, total, ruta_salida):
    W, H = 1280, 720
    tipo = escena.get("tipo_visual", "mapa")
    etiqueta = escena.get("etiqueta", "CLAVE GEOPOLÍTICA")[:24]
    dato = escena.get("dato_numero", "")[:24]
    texto = escena["texto"]

    # 1. Base de pizarra blanca
    lienzo = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(lienzo)

    try:
        font_titulo = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        font_dato = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
    except Exception:
        font_titulo = ImageFont.load_default()
        font_dato = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    if tipo == "mapa":
        # Mapa estilo cómic / ilustración clara sobre pizarra blanca
        fig = plt.figure(figsize=(11.6, 5.1), dpi=100)
        ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
        ax.set_facecolor("#BAE6FD")  # Mar celeste vivo
        ax.add_feature(cfeature.LAND, facecolor="#FDE68A", edgecolor="#1E293B", linewidth=1.3)  # Tierra amarillo crema
        ax.add_feature(cfeature.COASTLINE, edgecolor="#0F172A", linewidth=1.4)
        ax.add_feature(cfeature.BORDERS, edgecolor="#334155", linestyle="--", linewidth=1.1)

        lat = max(-60.0, min(72.0, float(escena.get("lat", 20.0))))
        lon = max(-160.0, min(160.0, float(escena.get("lon", 15.0))))
        z = max(8.0, min(48.0, float(escena.get("zoom", 22.0))))
        ax.set_extent([max(-180, lon - z*1.6), min(180, lon + z*1.6), max(-85, lat - z*0.75), min(85, lat + z*0.75)], crs=ccrs.PlateCarree())

        # Flecha táctica y marcador rojo estilo cómic
        ax.annotate(
            "", xy=(lon, lat), xytext=(lon - z*0.45, lat + z*0.35),
            arrowprops=dict(arrowstyle="simple,head_width=1.4,head_length=1.4,tail_width=0.5", facecolor="#EF4444", edgecolor="#111827", linewidth=1.5),
            transform=ccrs.PlateCarree(), zorder=6
        )
        ax.plot(lon, lat, marker="o", markersize=16, color="#EF4444", markeredgecolor="#111827", markeredgewidth=2.5, transform=ccrs.PlateCarree(), zorder=7)
        ax.text(
            lon, lat - (z * 0.16), f" {etiqueta} ",
            color="#111827", fontsize=12, fontweight="bold", ha="center",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFFFF", edgecolor="#111827", linewidth=2),
            transform=ccrs.PlateCarree(), zorder=8
        )

        plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
        mapa_tmp = f"temp/m_raw_{indice}.png"
        plt.savefig(mapa_tmp, dpi=100)
        plt.close(fig)

        mapa_img = Image.open(mapa_tmp).convert("RGB")
        draw.rectangle([56, 72, 1224, 590], outline="#111827", width=5)
        lienzo.paste(mapa_img, (60, 76))

    elif tipo == "personajes":
        # Escena de enfrentamiento o negociación entre dos potencias en la pizarra
        dibujar_personaje_comic(draw, 360, 320, color_cuerpo="#2563EB", expresion="serio", mirando="derecha")
        dibujar_personaje_comic(draw, 920, 320, color_cuerpo="#DC2626", expresion="enfadado", mirando="izquierda")
        
        # Rayo / choque central estilo cómic
        draw.polygon([(620, 220), (665, 305), (630, 305), (660, 410), (595, 315), (630, 315)], fill="#FACC15", outline="#111827")
        
        # Cartel superior central
        draw.rounded_rectangle([390, 110, 890, 175], radius=15, fill="#FEF08A", outline="#111827", width=4)
        draw.text((430, 125), etiqueta, fill="#111827", font=font_titulo)

    elif tipo == "economia":
        # Gráfico de barras ascendente/descendente dibujado en pizarra
        draw.line([240, 500, 1040, 500], fill="#111827", width=6)
        draw.line([240, 150, 240, 500], fill="#111827", width=6)
        alturas = [120, 190, 260, 330] if "-" not in dato else [330, 260, 180, 110]
        colores = ["#93C5FD", "#60A5FA", "#3B82F6", "#EF4444"]
        for idx, alt in enumerate(alturas):
            x0 = 310 + idx * 170
            draw.rectangle([x0, 500 - alt, x0 + 100, 500], fill=colores[idx], outline="#111827", width=4)
        
        draw.rounded_rectangle([350, 105, 930, 185], radius=15, fill="#DCFCE7", outline="#111827", width=4)
        draw.text((385, 122), dato if dato else etiqueta, fill="#14532D", font=font_dato)

    else:  # "militar"
        # Esquema táctico con diana, flechas y tarjeta de alerta
        cx, cy = 640, 330
        for r, col in [(165, "#FEE2E2"), (115, "#FCA5A5"), (65, "#EF4444")]:
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline="#111827", width=4)
        draw.line([cx - 195, cy, cx + 195, cy], fill="#111827", width=4)
        draw.line([cx, cy - 195, cx, cy + 195], fill="#111827", width=4)
        
        draw.rounded_rectangle([380, 95, 900, 160], radius=12, fill="#EF4444", outline="#111827", width=4)
        draw.text((425, 110), etiqueta, fill="#FFFFFF", font=font_titulo)

    # Encabezado limpio estilo pizarra con marcador
    draw.rectangle([60, 18, 60 + int(1160 * ((indice + 1) / total)), 28], fill="#EF4444")
    draw.text((60, 34), f"MEMORIAS GEOPOLÍTICAS  •  {etiqueta}", fill="#111827", font=font_sub)

    # Subtítulos en la parte inferior sobre cinta blanca con borde negro (estilo cómic)
    lineas = textwrap.wrap(texto, width=64)
    texto_sub = "\n".join(lineas[:2])
    draw.rounded_rectangle([60, 602, 1220, 702], radius=14, fill="#FFFFFF", outline="#111827", width=4)
    draw.multiline_text((85, 616), texto_sub, fill="#111827", font=font_sub, spacing=6)

    lienzo.save(ruta_salida, quality=92)

total = len(escenas)
for i, escena in enumerate(escenas):
    print(f"2. Dibujando escena whiteboard {i+1}/{total}...")
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_frame = f"temp/wb_{i}.jpg"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    dibujar_escena_whiteboard(escena, i, total, ruta_frame)
    
    audio_clip = AudioFileClip(ruta_audio)
    duracion = audio_clip.duration
