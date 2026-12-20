import os
import json
import asyncio
import textwrap
import urllib.request
import urllib.parse
from google import genai
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = """
Actúa como el guionista del canal Memorias de Pez. Crea un guion educativo sobre un tema fascinante y actual de geopolítica mundial.
Debe durar unos 8 a 10 minutos al leerlo (aproximadamente 1300 palabras).
Devuelve ÚNICAMENTE un JSON válido (sin comillas de código markdown) con una lista de objetos. Cada objeto debe tener:
- "texto": Un párrafo corto para narrar (máximo 2 o 3 oraciones).
- "titulo": Una frase muy corta de máximo 4 palabras en mayúsculas para poner en la pizarra (ej: "EL ESTRECHO DE ORMUZ").
- "busqueda": 1 o 2 palabras clave en inglés para buscar un mapa o foto histórica en Wikipedia (ej: "Strait of Hormuz map").
"""

print("Generando guion...")
respuesta = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)
texto_limpio = respuesta.text.replace("```json", "").replace("```", "").strip()
escenas = json.loads(texto_limpio)

os.makedirs("temp", exist_ok=True)
clips = []

async def crear_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+10%")
    await comunicador.save(ruta)

def buscar_imagen_wiki(consulta, ruta_salida):
    try:
        q = urllib.parse.quote(consulta)
        url_api = f"https://wikimedia.org|drawing+{q}&gsrnamespace=6&gsrlimit=3&prop=imageinfo&iiprop=url&iiurlwidth=1280&format=json"
        req = urllib.request.Request(url_api, headers={'User-Agent': 'VideoBot/1.0'})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})
            for page_id in pages:
                info = pages[page_id].get("imageinfo", [{}])[0]
                img_url = info.get("thumburl") or info.get("url")
                if img_url and not img_url.lower().endswith(".svg"):
                    req_img = urllib.request.Request(img_url, headers={'User-Agent': 'VideoBot/1.0'})
                    with urllib.request.urlopen(req_img, timeout=15) as r_img, open(ruta_salida, "wb") as f:
                        f.write(r_img.read())
                    return True
    except Exception:
        pass
    return False

def crear_pizarra_visual(titulo, texto_narracion, ruta_salida, tiene_foto):
    lienzo = Image.new("RGB", (1280, 720), "#F8F9FA")
    draw = ImageDraw.Draw(lienzo)
    
    # Marco estilo pizarra
    draw.rectangle([20, 20, 1260, 700], outline="#1E293B", width=6)
    draw.rectangle([20, 20, 1260, 110], fill="#0F172A")
    
    try:
        font_titulo = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        font_cuerpo = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except Exception:
        font_titulo = ImageFont.load_default()
        font_cuerpo = ImageFont.load_default()

    draw.text((50, 42), titulo[:38], fill="#FACC15", font=font_titulo)

    if tiene_foto and os.path.exists(ruta_salida):
        try:
            foto = Image.open(ruta_salida).convert("RGB")
            foto.thumbnail((620, 520))
            pos_y = 140 + (520 - foto.height) // 2
            lienzo.paste(foto, (50, pos_y))
            
            # Texto resumen a la derecha de la imagen
            lineas = textwrap.wrap(texto_narracion, width=28)
            y_texto = 170
            for linea in lineas[:10]:
                draw.text((710, y_texto), linea, fill="#1E293B", font=font_cuerpo)
                y_texto += 44
        except Exception:
            tiene_foto = False

    if not tiene_foto:
        lineas = textwrap.wrap(texto_narracion, width=52)
        y_texto = 200
        for linea in lineas[:9]:
            draw.text((90, y_texto), linea, fill="#1E293B", font=font_cuerpo)
            y_texto += 50

    lienzo.save(ruta_salida)

for i, escena in enumerate(escenas):
    print(f"Procesando escena {i+1} de {len(escenas)}...")
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_img = f"temp/img_{i}.jpg"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    
    encontrada = buscar_imagen_wiki(escena.get("busqueda", ""), ruta_img)
    crear_pizarra_visual(
        escena.get("titulo", "GEOPOLÍTICA"),
        escena["texto"],
        ruta_img,
        encontrada
    )
    
    audio_clip = AudioFileClip(ruta_audio)
    duracion = audio_clip.duration
    img_clip = (ImageClip(ruta_img)
                .set_duration(duracion)
                .resize(lambda t: 1 + 0.02 * t)
                .set_audio(audio_clip))
    clips.append(img_clip)

print("Ensamblando video final...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_listo.mp4", fps=24, codec="libx264", audio_codec="aac")
print("¡Video terminado con éxito!")
