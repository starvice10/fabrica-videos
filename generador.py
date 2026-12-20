import os
import re
import json
import random
import asyncio
import textwrap
import urllib.request
import urllib.parse
from google import genai
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = """
Actúa como el guionista principal de un canal exitoso de geopolítica en YouTube (estilo Memorias de Pez).
Escribe un guion completo, atrapante y bien estructurado sobre un tema geopolítico actual y fascinante (ej: rutas comerciales estratégicas, recursos clave, conflictos territoriales o potencias emergentes).
El guion debe tener unas 1.350 palabras (aproximadamente 8 a 10 minutos de narración) y estar dividido en 55 a 65 escenas cortas para que el video sea muy dinámico.

Devuelve ÚNICAMENTE un JSON válido (sin texto extra ni bloques markdown) con una lista de objetos. Cada objeto debe tener:
- "texto": 1 o 2 oraciones cortas y directas para narrar (máximo 25 palabras por escena).
- "capitulo": Nombre corto de la sección actual en mayúsculas (ej: "INTRODUCCIÓN", "EL CONTEXTO HISTÓRICO", "CLAVE 1: EL COMERCIO", "CONCLUSIÓN").
- "busqueda_wiki": Título exacto de un artículo de Wikipedia en inglés que tenga mapas o fotos del tema (ej: "Strait of Hormuz", "Panama Canal", "Arctic Ocean", "Suez Canal", "Aircraft carrier").
- "busqueda_commons": 2 palabras clave en inglés para buscar un mapa o foto específica (ej: "Hormuz map", "container ship", "oil tanker", "world map").
"""

print("1. Generando guion estructurado con Gemini...")
respuesta = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)
texto_limpio = re.sub(r"^```json|```$", "", respuesta.text.strip()).strip()
escenas = json.loads(texto_limpio)

os.makedirs("temp", exist_ok=True)
clips = []
imagenes_usadas = set()

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) GeopoliticsDocBot/2.0'}

async def crear_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+12%")
    await comunicador.save(ruta)

def descargar_url(url, ruta_salida):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = resp.read()
        if len(data) > 15000:  # Evitar iconos minúsculos o archivos rotos
            with open(ruta_salida, "wb") as f:
                f.write(data)
            return True
    return False

def obtener_imagen_real(busqueda_wiki, busqueda_commons, ruta_salida):
    # Intento 1: Imagen principal del artículo de Wikipedia en inglés
    if busqueda_wiki:
        try:
            q = urllib.parse.quote(busqueda_wiki)
            url_wiki = "https://wikipedia.org" + f"?action=query&titles={q}&prop=pageimages&format=json&pithumbsize=1280"
            req = urllib.request.Request(url_wiki, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                pages = data.get("query", {}).get("pages", {})
                for pid in pages:
                    img_url = pages[pid].get("thumbnail", {}).get("source")
                    if img_url and img_url not in imagenes_usadas:
                        if descargar_url(img_url, ruta_salida):
                            imagenes_usadas.add(img_url)
                            return True
        except Exception:
            pass

    # Intento 2: Búsqueda directa en Wikimedia Commons (mapas, diagramas y fotos)
    for termino in [busqueda_commons, busqueda_wiki, "world geopolitical map"]:
        if not termino:
            continue
        try:
            q = urllib.parse.quote(termino)
            url_commons = "https://wikimedia.org" + f"?action=query&generator=search&gsrsearch=filetype:bitmap+{q}&gsrnamespace=6&gsrlimit=8&prop=imageinfo&iiprop=url&iiurlwidth=1280&format=json"
            req = urllib.request.Request(url_commons, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                pages = data.get("query", {}).get("pages", {})
                for pid in pages:
                    info = pages[pid].get("imageinfo", [{}])[0]
                    img_url = info.get("thumburl") or info.get("url")
                    if img_url and img_url not in imagenes_usadas:
                        if any(ext in img_url.lower() for ext in [".jpg", ".jpeg", ".png"]):
                            if descargar_url(img_url, ruta_salida):
                                imagenes_usadas.add(img_url)
                                return True
        except Exception:
            pass

    return False

def disenar_fotograma(ruta_foto, capitulo, texto_narracion, progreso, ruta_final):
    W, H = 1280, 720
    foto_orig = Image.open(ruta_foto).convert("RGB")
    
    # Fondo difuminado oscuro para eliminar bordes vacíos
    fondo = ImageOps.fit(foto_orig, (W, H), method=Image.Resampling.LANCZOS)
    fondo = fondo.filter(ImageFilter.GaussianBlur(radius=22))
    oscurecedor = Image.new("RGBA", (W, H), (10, 15, 28, 155))
    lienzo = Image.alpha_composite(fondo.convert("RGBA"), oscurecedor).convert("RGB")
    
    # Imagen principal centrada con marco sutil
    foto_central = ImageOps.contain(foto_orig, (1180, 520), method=Image.Resampling.LANCZOS)
    x_img = (W - foto_central.width) // 2
    y_img = 68 + (520 - foto_central.height) // 2
    
    draw = ImageDraw.Draw(lienzo)
    draw.rectangle([x_img - 3, y_img - 3, x_img + foto_central.width + 3, y_img + foto_central.height + 3], outline="#FACC15", width=2)
    lienzo.paste(foto_central, (x_img, y_img))
    
    try:
        font_cap = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 27)
    except Exception:
        font_cap = ImageFont.load_default()
        font_sub = ImageFont.load_default()

    # Barra de progreso superior amarilla
    draw.rectangle([0, 0, W, 6], fill="#1E293B")
    draw.rectangle([0, 0, int(W * progreso), 6], fill="#FACC15")

    # Etiqueta de capítulo arriba a la izquierda
    cap_texto = f"  {capitulo[:35]}  "
    bbox_cap = draw.textbbox((0, 0), cap_texto, font=font_cap)
    ancho_cap = bbox_cap[2] - bbox_cap[0]
    draw.rectangle([30, 18, 30 + ancho_cap + 16, 54], fill="#EAB308")
    draw.text((38, 23), cap_texto, fill="#0F172A", font=font_cap)

    # Subtítulos limpios en la parte inferior
    lineas = textwrap.wrap(texto_narracion, width=64)
    texto_sub = "\n".join(lineas[:2])
    draw.rectangle([50, 608, W - 50, 704], fill="#090D16")
    draw.rectangle([50, 608, 58, 704], fill="#EAB308")
    draw.multiline_text((76, 620), texto_sub, fill="#F8FAFC", font=font_sub, spacing=6)

    lienzo.save(ruta_final, quality=92)

ultima_imagen = None
total = len(escenas)

for i, escena in enumerate(escenas):
    print(f"2. Fabricando escena {i+1}/{total}: {escena.get('busqueda_wiki', '')}")
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_raw = f"temp/raw_{i}.jpg"
    ruta_final = f"temp/frame_{i}.jpg"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    
    exito = obtener_imagen_real(
        escena.get("busqueda_wiki", ""),
        escena.get("busqueda_commons", ""),
        ruta_raw
    )
    
    if exito:
        ultima_imagen = ruta_raw
    elif ultima_imagen and os.path.exists(ultima_imagen):
        Image.open(ultima_imagen).save(ruta_raw)
    else:
        Image.new("RGB", (1280, 720), "#1E293B").save(ruta_raw)

    progreso = (i + 1) / total
    disenar_fotograma(
        ruta_raw,
        escena.get("capitulo", "ANÁLISIS GEOPOLÍTICO"),
        escena["texto"],
        progreso,
        ruta_final
    )
    
    audio_clip = AudioFileClip(ruta_audio)
    duracion = audio_clip.duration
    
    # Movimiento de cámara alternado (zoom in / zoom out)
    if i % 2 == 0:
        clip_img = ImageClip(ruta_final).set_duration(duracion).resize(lambda t: 1.0 + 0.03 * t)
    else:
        clip_img = ImageClip(ruta_final).set_duration(duracion).resize(lambda t: 1.12 - 0.025 * t)
        
    clips.append(clip_img.set_audio(audio_clip))

print("3. Renderizando video final en alta definición...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile(
    "video_listo.mp4",
    fps=24,
    codec="libx264",
    audio_codec="aac",
    threads=4,
    preset="fast"
)
print("¡Proceso completado!")
