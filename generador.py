import os
import json
import time
import asyncio
import textwrap
import urllib.request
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
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

historial_path = "historial_temas.txt"
temas_previos = ""
if os.path.exists(historial_path):
    with open(historial_path, "r", encoding="utf-8") as f:
        temas_previos = f.read().strip()

prompt = f"""
Actúa como el director creativo y guionista del canal de YouTube "Memorias de Pez".
Escribe un guion completo, entretenido y de ritmo ágil sobre un tema fascinante de geopolítica actual.
NO repitas estos temas: [{temas_previos}].
El guion debe tener unas 950 palabras (6 a 8 minutos) dividido exactamente en 40 escenas distintas.

Devuelve un JSON válido con esta estructura exacta:
{{
  "tema_general": "Título atractivo del video",
  "escenas": [
    {{
      "texto": "1 o 2 oraciones cortas para narrar (máximo 22 palabras).",
      "modo": "ilustracion",
      "busqueda_visual": "cargo ship container cartoon vector white background",
      "paises_mapa": ["Canada", "United States of America"],
      "lat": 65.0,
      "lon": -95.0,
      "zoom": 22.0,
      "etiqueta": "TITULAR CORTO EN MAYUSCULAS",
      "dato_destacado": "DATO CLAVE"
    }}
  ]
}}
Usa "modo": "ilustracion" en el 70% de escenas (variando "busqueda_visual" en inglés en CADA escena) y "modo": "mapa" en el 30% restante.
"""

print("1. Generando guion estructurado con Gemini...")
respuesta = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.7
    )
)
datos_guion = json.loads(respuesta.text)

tema_actual = datos_guion.get("tema_general", "Geopolítica Mundial")
escenas = datos_guion["escenas"]

with open(historial_path, "a", encoding="utf-8") as f:
    f.write(tema_actual + "\n")

os.makedirs("temp", exist_ok=True)
clips = []
urls_usadas = set()

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36'}

async def crear_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+15%", pitch="+1Hz")
    await comunicador.save(ruta)

def buscar_y_descargar_ilustracion(consulta, ruta_salida):
    try:
        with DDGS() as ddgs:
            resultados = ddgs.images(consulta, region="wt-wt", safesearch="moderate", max_results=8)
            for item in resultados:
                img_url = item.get("image")
                ancho = item.get("width", 0)
                alto = item.get("height", 0)
                if not img_url or img_url in urls_usadas:
                    continue
                if ancho and alto and (ancho < 500 or alto < 350):
                    continue
                try:
                    req = urllib.request.Request(img_url, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = resp.read()
                        if len(data) > 25000:
                            with open(ruta_salida, "wb") as f:
                                f.write(data)
                            with Image.open(ruta_salida) as test:
                                test.verify()
                            urls_usadas.add(img_url)
                            return True
                except Exception:
                    continue
    except Exception as e:
        print(f"Aviso en búsqueda visual: {e}")
    return False

def generar_mapa_hd(escena, ruta_salida):
    fig = plt.figure(figsize=(11.2, 5.06), dpi=150)
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    ax.set_facecolor("#BAE6FD")
    ax.add_feature(cfeature.LAND, facecolor="#FEF3C7", edgecolor="#334155", linewidth=0.9)
    ax.add_feature(cfeature.COASTLINE, edgecolor="#0F172A", linewidth=1.1)
    ax.add_feature(cfeature.BORDERS, edgecolor="#475569", linestyle="--", linewidth=0.8)

    paises_objetivo = [p.lower() for p in escena.get("paises_mapa", [])]
    colores_paises = ["#EF4444", "#2563EB", "#10B981", "#F59E0B"]
    
    if paises_objetivo:
        try:
            shp_path = shpreader.natural_earth(resolution="110m", category="cultural", name="admin_0_countries")
            reader = shpreader.Reader(shp_path)
            for record in reader.records():
                nombre = str(record.attributes.get("NAME", "")).lower()
                nombre_largo = str(record.attributes.get("NAME_LONG", "")).lower()
                for idx, p_obj in enumerate(paises_objetivo):
                    if p_obj in nombre or p_obj in nombre_largo:
                        color_fill = colores_paises[idx % len(colores_paises)]
                        ax.add_geometries(
                            [record.geometry], ccrs.PlateCarree(),
                            facecolor=color_fill, edgecolor="#111827", linewidth=1.4, alpha=0.85, zorder=4
                        )
        except Exception:
            pass

    lat = max(-60.0, min(72.0, float(escena.get("lat", 20.0))))
    lon = max(-160.0, min(160.0, float(escena.get("lon", 10.0))))
    z = max(10.0, min(50.0, float(escena.get("zoom", 24.0))))
    ax.set_extent([max(-180, lon - z*1.65), min(180, lon + z*1.65), max(-85, lat - z*0.75), min(85, lat + z*0.75)], crs=ccrs.PlateCarree())

    ax.annotate(
        "", xy=(lon, lat), xytext=(lon - z*0.4, lat + z*0.3),
        arrowprops=dict(arrowstyle="simple,head_width=1.5,head_length=1.5,tail_width=0.55", facecolor="#EF4444", edgecolor="#111827", linewidth=1.5),
        transform=ccrs.PlateCarree(), zorder=6
    )
    ax.plot(lon, lat, marker="o", markersize=14, color="#FACC15", markeredgecolor="#111827", markeredgewidth=2.5, transform=ccrs.PlateCarree(), zorder=7)
    
    etiqueta = escena.get("etiqueta", "ZONA CLAVE")[:26]
    ax.text(
        lon, lat - (z * 0.15), f" {etiqueta} ",
        color="#111827", fontsize=11, fontweight="bold", ha="center",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFFFF", edgecolor="#111827", linewidth=2),
        transform=ccrs.PlateCarree(), zorder=8
    )

    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
    plt.savefig(ruta_salida, dpi=150)
    plt.close(fig)

def componer_fotograma_1080p(ruta_visual, escena, indice, total, ruta_final):
    W, H = 1920, 1080
    lienzo = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(lienzo)
    
    for x in range(0, W, 60):
        draw.line([(x, 0), (x, H)], fill="#F1F5F9", width=1)
    for y in range(0, H, 60):
        draw.line([(0, y), (W, y)], fill="#F1F5F9", width=1)

    try:
        font_header = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
        font_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
    except Exception:
        font_header = ImageFont.load_default()
        font_badge = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    img_raw = Image.open(ruta_visual).convert("RGB")
    marco_w, marco_h = 1660, 750
    img_ajustada = ImageOps.contain(img_raw, (marco_w, marco_h), method=Image.Resampling.LANCZOS)
    
    x_img = (W - img_ajustada.width) // 2
    y_img = 115 + (marco_h - img_ajustada.height) // 2

    draw.rectangle([x_img + 10, y_img + 10, x_img + img_ajustada.width + 10, y_img + img_ajustada.height + 10], fill="#CBD5E1")
    draw.rectangle([x_img - 4, y_img - 4, x_img + img_ajustada.width + 4, y_img + img_ajustada.height + 4], fill="#FFFFFF", outline="#111827", width=5)
    lienzo.paste(img_ajustada, (x_img, y_img))

    draw.rectangle([0, 0, W, 10], fill="#E2E8F0")
    draw.rectangle([0, 0, int(W * ((indice + 1) / total)), 10], fill="#EF4444")

    etiqueta = escena.get("etiqueta", "ANÁLISIS GEOPOLÍTICO")[:28]
    draw.text((80, 38), f"●  {etiqueta}", fill="#0F172A", font=font_header)

    dato = escena.get("dato_destacado", "")[:24]
    if dato:
        bbox = draw.textbbox((0, 0), dato, font=font_badge)
        tw = bbox[2] - bbox[0]
        bx0 = W - 80 - tw - 40
        draw.rounded_rectangle([bx0 + 4, 32, W - 76, 86], radius=12, fill="#111827")
        draw.rounded_rectangle([bx0, 28, W - 80, 82], radius=12, fill="#FACC15", outline="#111827", width=4)
        draw.text((bx0 + 20, 38), dato, fill="#111827", font=font_badge)

    lineas = textwrap.wrap(escena["texto"], width=68)
    texto_sub = "\n".join(lineas[:2])
    draw.rounded_rectangle([126, 906, W - 114, 1046], radius=18, fill="#111827")
    draw.rounded_rectangle([120, 900, W - 120, 1040], radius=18, fill="#FFFFFF", outline="#111827", width=5)
    draw.multiline_text((155, 922), texto_sub, fill="#0F172A", font=font_sub, spacing=8)

    lienzo.save(ruta_final, format="PNG")

total = len(escenas)
for i, escena in enumerate(escenas):
    modo = escena.get("modo", "ilustracion")
    busqueda = escena.get("busqueda_visual", "geopolitics world map illustration")
    print(f"2. Produciendo escena 1080p {i+1}/{total} [{modo}]: {busqueda}")
    
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_raw = f"temp/raw_{i}.png"
    ruta_final = f"temp/frame_{i}.png"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    
    exito_visual = False
    if modo == "ilustracion":
        exito_visual = buscar_y_descargar_ilustracion(busqueda, ruta_raw)
        time.sleep(0.8)
        
    if not exito_visual:
        generar_mapa_hd(escena, ruta_raw)
        
    componer_fotograma_1080p(ruta_raw, escena, i, total, ruta_final)
    
