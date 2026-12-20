import os
import json
import asyncio
import urllib.request
import urllib.parse
import google.generativeai as genai
import edge_tts
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

genai.configure(api_key=os.environ["GEMINI_API_KEY"])
model = genai.GenerativeModel("gemini-3.5-flash-lite")

prompt = """
Actúa como el guionista del canal Memorias de Pez. Crea un guion educativo sobre un tema fascinante y actual de geopolítica mundial.
Debe durar unos 8 a 10 minutos al leerlo (aproximadamente 1300 palabras).
Devuelve ÚNICAMENTE un JSON válido (sin comillas de código markdown) con una lista de objetos. Cada objeto debe tener:
- "texto": Un párrafo corto para narrar (máximo 2 o 3 oraciones).
- "imagen": Descripción en inglés de una ilustración estilo cómic vectorial minimalista sobre fondo blanco puro que represente ese párrafo (sin texto dentro de la imagen).
Ejemplo: [{"texto": "Hoy vamos a entender por qué este estrecho es clave.", "imagen": "minimalist vector comic illustration on pure white background, a world map highlighting a narrow sea strait with cargo ships, clean black lines, flat colors"}]
"""

print("Generando guion...")
respuesta = model.generate_content(prompt)
texto_limpio = respuesta.text.replace("```json", "").replace("```", "").strip()
escenas = json.loads(texto_limpio)

os.makedirs("temp", exist_ok=True)
clips = []

async def crear_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+10%")
    await comunicador.save(ruta)

for i, escena in enumerate(escenas):
    print(f"Procesando escena {i+1} de {len(escenas)}...")
    ruta_audio = f"temp/audio_{i}.mp3"
    ruta_img = f"temp/img_{i}.jpg"
    
    asyncio.run(crear_audio(escena["texto"], ruta_audio))
    
    descripcion = escena["imagen"] + ", minimalist vector art, white background, clean lines"
    prompt_codificado = urllib.parse.quote(descripcion)
    url_img = "https://pollinations.ai" + prompt_codificado + "?width=1280&height=720&nologo=true"
    
    req = urllib.request.Request(url_img, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as resp, open(ruta_img, 'wb') as out_file:
        out_file.write(resp.read())
    
    audio_clip = AudioFileClip(ruta_audio)
    duracion = audio_clip.duration
    img_clip = (ImageClip(ruta_img)
                .set_duration(duracion)
                .resize(lambda t: 1 + 0.03 * t)
                .set_audio(audio_clip))
    clips.append(img_clip)

print("Ensamblando video final...")
video_final = concatenate_videoclips(clips, method="compose")
video_final.write_videofile("video_listo.mp4", fps=24, codec="libx264", audio_codec="aac")
print("¡Video terminado con éxito!")
