import os
import re
import json
import asyncio
import textwrap
import urllib.request
import wikipedia
from google import genai
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
wikipedia.set_lang("en")

prompt = """
Actúa como el guionista principal de un canal exitoso de geopolítica en YouTube (estilo Memorias de Pez).
Escribe un guion completo, atrapante y bien estructurado sobre un tema geopolítico actual y fascinante (ej: rutas comerciales estratégicas, recursos clave, conflictos territoriales o potencias emergentes).
El guion debe tener unas 1.350 palabras (aproximadamente 8 a 10 minutos de narración) y estar dividido en 55 a 65 escenas cortas para que el video sea muy dinámico.

Devuelve ÚNICAMENTE un JSON válido (sin texto extra ni bloques markdown) con una lista de objetos. Cada objeto debe tener:
- "texto": 1 o 2 oraciones cortas y directas para narrar (máximo 25 palabras por escena).
- "capitulo": Nombre corto de la sección actual en mayúsculas (ej: "INTRODUCCIÓN", "EL CONTEXTO HISTÓRICO", "CLAVE 1: EL COMERCIO", "CONCLUSIÓN").
- "tema_wiki": Término exacto en inglés de un país, mar, canal, barco, recurso o líder sobre el que trata esa frase (ej: "Strait of Hormuz", "Container ship", "United States Navy", "Crude oil", "Panama Canal").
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
cache_busquedas = {}

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) DocBot/3.0'}

async def crear_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+12%")
    await comunicador.save(ruta)

def descargar_imagen(url, ruta_salida):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
            if len(data) > 20000:
                with open(ruta_salida, "wb") as f:
                    f.write(data)
                with Image.open(ruta_salida) as test_img:
                    test_img.verify()
                return True
    except Exception:
        pass
    return False

def obtener_foto_wikipedia(tema, ruta_salida):
    terminos = [tema, "World map", "Geopolitics"]
    for t in terminos:
        if not t:
            continue
        try:
            if t not in cache_busquedas:
                resultados = wikipedia.search(t, results=3)
                urls_encontradas = []
                for titulo_pag in resultados:
                    try:
                        pagina = wikipedia.page(titulo_pag, auto_suggest=False)
                        for img_url in pagina.images:
                            low = img_url.lower()
                            if any(low.endswith(ext) for ext in [".jpg", ".jpeg", ".png"]):
                                if not any(bad in low for bad in ["icon", "logo", "commons-logo", "wiki", "flag_of_none", "symbol"]):
                                    urls_encontradas.append(img_url)
                    except Exception:
                        continue
                cache_busquedas[t] = urls_encontradas

            for img_url in cache_busquedas[t]:
                if img_url not in imagenes_usadas:
                    if descargar_imagen(img_url, ruta_salida):
                        imagenes_usadas.add(img_url)
                        return True
        except Exception:
            continue
    return False

def disenar_fotograma(ruta_foto, capitulo, texto_narracion, progreso, ruta_final):
    W, H = 1280, 720
    foto_orig = Image.open(ruta_foto).convert("RGB")
    
    fondo = ImageOps.fit(foto_orig, (W, H), method=Image.Resampling.LANCZOS)
    fondo = fondo.filter(ImageFilter.GaussianBlur(radius=22))
    oscurecedor = Image.new("RGBA", (W, H), (10, 15, 28, 155))
    lienzo = Image.alpha_composite(fondo.convert("RGBA"), oscurecedor).convert("RGB")
    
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

    draw.rectangle([0, 0, W, 6], fill="#1E293B")
    draw.rectangle([0, 0, int(W * progreso), 6], fill="#FACC15")

    cap_texto = f"  {capitulo[:35]}  "
    bbox_cap = draw.textbbox((0, 0), cap_texto, font=font_cap)
    ancho_cap = bbox_cap[2] - bbox_cap[0]
    draw.rectangle([30, 18, 30 + ancho_cap + 16, 54], fill="#EAB308")
    draw.text((38, 23), cap_texto, fill="#0F172A", font=font_cap)

    lineas = textwrap.wrap(texto_narracion, width=64)
    texto_sub = "\n".join(lineas[:2])
    draw.rectangle([50, 608, W - 50, 704], fill="#090D16")
    draw.rectangle([50, 608, 58, 704], fill="#EAB308")
    draw.multiline_text((76, 620), texto_sub, fill="#F8FAFC", font=font_sub, spacing=6)

    lienzo.save(ruta_final, quality=92)

ultima_imagen = None
total = len(escenas)

for i, escena in enumerate(escenas):
    tema = escena.get("tema_wiki", "World map")
    print(f"2. Fabricando escena {i+1}/{total}: {tema}")
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_raw = f"temp/raw_{i}.jpg"
    ruta_final = f"temp/frame_{i}.jpg"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    
    exito = obtener_foto_wikipedia(tema, ruta_raw)
    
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
