import os
import re
import json
import asyncio
import textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from google import genai
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = """
Actúa como el guionista y director visual del canal de geopolítica Memorias de Pez.
Escribe un guion completo, atrapante y bien estructurado sobre un tema geopolítico actual y fascinante (ej: el control del Mar Rojo y Yemen, el estrecho de Ormuz, el Ártico, Taiwán o el Canal de Panamá).
El guion debe tener unas 1.300 palabras dividido en 50 a 60 escenas dinámicas.

Devuelve ÚNICAMENTE un JSON válido (sin bloques markdown) con una lista de objetos. Cada objeto debe tener:
- "texto": 1 o 2 oraciones cortas para narrar (máximo 24 palabras).
- "capitulo": Sección en mayúsculas (ej: "INTRODUCCIÓN", "EL PUNTO ESTRATÉGICO", "CLAVE 1: EL COMERCIO", "CONCLUSIÓN").
- "lat": Latitud numérica exacta del lugar protagonista de esa frase (ej: 15.36 para Yemen, 26.56 para Ormuz, 23.69 para Taiwán).
- "lon": Longitud numérica exacta del lugar protagonista (ej: 44.19 para Yemen, 56.25 para Ormuz, 120.96 para Taiwán).
- "zoom": Nivel de acercamiento numérico entre 8 (muy cerca, región/estrecho) y 45 (vista continental).
- "etiqueta_mapa": Nombre corto en mayúsculas para señalar en el mapa (ej: "EST. DE BAB EL-MANDEB", "MAR ROJO", "YEMEN").
- "dato_clave": Un dato corto de impacto para mostrar en tarjeta (ej: "12% DEL COMERCIO MUNDIAL", "RUTA DE PETRÓLEO", "ZONA DE CONFLICTO").
"""

print("1. Generando guion y coordenadas geopolíticas...")
respuesta = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)
texto_limpio = re.sub(r"^```json|```$", "", respuesta.text.strip()).strip()
escenas = json.loads(texto_limpio)

os.makedirs("temp", exist_ok=True)
clips = []

async def crear_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+12%")
    await comunicador.save(ruta)

def generar_mapa_geopolitico(lat, lon, zoom, etiqueta, dato_clave, ruta_salida):
    fig = plt.figure(figsize=(11.8, 5.2), dpi=100)
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    
    # Estilo oscuro moderno tipo mapa táctico/geopolítico
    ax.set_facecolor("#0B192C")
    ax.add_feature(cfeature.LAND, facecolor="#1E293B", edgecolor="#475569", linewidth=0.8)
    ax.add_feature(cfeature.OCEAN, facecolor="#0B192C")
    ax.add_feature(cfeature.COASTLINE, edgecolor="#94A3B8", linewidth=0.9)
    ax.add_feature(cfeature.BORDERS, edgecolor="#64748B", linestyle=":", linewidth=0.8)
    ax.gridlines(color="#1E3A5F", linestyle="--", linewidth=0.5, alpha=0.6)

    # Calcular encuadre con límites seguros
    lat = max(-65.0, min(75.0, float(lat)))
    lon = max(-160.0, min(160.0, float(lon)))
    z = max(6.0, min(55.0, float(zoom)))
    
    lon_min = max(-180.0, lon - z * 1.6)
    lon_max = min(180.0, lon + z * 1.6)
    lat_min = max(-85.0, lat - z * 0.75)
    lat_max = min(85.0, lat + z * 0.75)
    ax.set_extent([lon_min, lon_max, lat_min, lat_max], crs=ccrs.PlateCarree())

    # Marcador radar rojo/amarillo en el punto estratégico
    ax.plot(lon, lat, marker="o", markersize=26, color="#EF4444", alpha=0.35, transform=ccrs.PlateCarree(), zorder=5)
    ax.plot(lon, lat, marker="o", markersize=11, color="#FACC15", markeredgecolor="#DC2626", markeredgewidth=2.5, transform=ccrs.PlateCarree(), zorder=6)

    # Etiqueta señalando el punto en el mapa
    ax.text(
        lon, lat + (z * 0.14), f" {etiqueta[:26]} ",
        color="#0F172A", fontsize=11, fontweight="bold", ha="center",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FACC15", edgecolor="#DC2626", linewidth=1.5),
        transform=ccrs.PlateCarree(), zorder=7
    )

    # Tarjeta informativa en la esquina inferior del mapa
    if dato_clave:
        ax.text(
            0.02, 0.06, f"DATO CLAVE: {dato_clave[:38]}",
            transform=ax.transAxes, color="#F8FAFC", fontsize=10, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#DC2626", edgecolor="#FACC15", linewidth=1.2),
            zorder=8
        )

    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    plt.savefig(ruta_salida, dpi=100)
    plt.close(fig)

def componer_fotograma(ruta_mapa, capitulo, texto_narracion, progreso, ruta_final):
    W, H = 1280, 720
    mapa_img = Image.open(ruta_mapa).convert("RGB")
    
    # Fondo oscuro texturizado
    lienzo = Image.new("RGB", (W, H), "#090D16")
    draw = ImageDraw.Draw(lienzo)
    
    # Pegar mapa dentro del marco dorado
    x_img = (W - mapa_img.width) // 2
    y_img = 68
    draw.rectangle([x_img - 3, y_img - 3, x_img + mapa_img.width + 3, y_img + mapa_img.height + 3], outline="#FACC15", width=3)
    lienzo.paste(mapa_img, (x_img, y_img))
    
    try:
        font_cap = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 27)
    except Exception:
        font_cap = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    # Barra de progreso superior
    draw.rectangle([0, 0, W, 6], fill="#1E293B")
    draw.rectangle([0, 0, int(W * progreso), 6], fill="#FACC15")

    # Etiqueta de capítulo
    cap_texto = f"  {capitulo[:35]}  "
    bbox_cap = draw.textbbox((0, 0), cap_texto, font=font_cap)
    ancho_cap = bbox_cap[2] - bbox_cap[0]
    draw.rectangle([30, 18, 30 + ancho_cap + 16, 54], fill="#EAB308")
    draw.text((38, 23), cap_texto, fill="#0F172A", font=font_cap)

    # Subtítulos abajo
    lineas = textwrap.wrap(texto_narracion, width=64)
    texto_sub = "\n".join(lineas[:2])
    draw.rectangle([50, 608, W - 50, 704], fill="#0F172A")
    draw.rectangle([50, 608, 58, 704], fill="#EAB308")
    draw.multiline_text((76, 620), texto_sub, fill="#F8FAFC", font=font_sub, spacing=6)

    lienzo.save(ruta_final, quality=92)

total = len(escenas)
for i, escena in enumerate(escenas):
    print(f"2. Renderizando mapa y voz {i+1}/{total}...")
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_mapa = f"temp/mapa_{i}.png"
    ruta_final = f"temp/frame_{i}.jpg"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    
    generar_mapa_geopolitico(
        escena.get("lat", 20.0),
        escena.get("lon", 10.0),
        escena.get("zoom", 25.0),
        escena.get("etiqueta_mapa", "ZONA ESTRATÉGICA"),
        escena.get("dato_clave", ""),
        ruta_mapa
    )
    
    progreso = (i + 1) / total
    componer_fotograma(
        ruta_mapa,
        escena.get("capitulo", "ANÁLISIS GEOPOLÍTICO"),
        escena["texto"],
        progreso,
        ruta_final
    )
    
    audio_clip = AudioFileClip(ruta_audio)
    duracion = audio_clip.duration
    
    if i % 2 == 0:
        clip_img = ImageClip(ruta_final).set_duration(duracion).resize(lambda t: 1.0 + 0.03 * t)
    else:
        clip_img = ImageClip(ruta_final).set_duration(duracion).resize(lambda t: 1.10 - 0.02 * t)
        
    clips.append(clip_img.set_audio(audio_clip))

print("3. Ensamblando video final...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile(
    "video_listo.mp4",
    fps=24,
    codec="libx264",
    audio_codec="aac",
    threads=4,
    preset="fast"
)
print("¡Video terminado con éxito!")
