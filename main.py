import asyncio
import difflib
import io
import random
import time
import numpy as np
import scipy.io.wavfile as wav
import sounddevice as sd
import speech_recognition as sr

try:
    from googletrans import Translator
    TRANSLATOR_AVAILABLE = True
except ImportError:
    TRANSLATOR_AVAILABLE = False

BANCO_PALABRAS = {
    "facil": {
        "perro": "dog",
        "gato": "cat",
        "casa": "house",
        "agua": "water",
        "libro": "book",
        "sol": "sun",
    },
    "medio": {
        "ventana": "window",
        "bicicleta": "bicycle",
        "manana": "morning",
        "ciudad": "city",
        "viaje": "trip",
        "puente": "bridge",
        "juego": "game",
        "familia": "family",
        "amigo": "friend",
        "escuela": "school",
        "trabajo": "work",
    },
    "dificil": {
        "biblioteca": "library",
        "mariposa": "butterfly",
        "desarrollo": "development",
        "conocimiento": "knowledge",
        "oportunidad": "opportunity",
        "arquitectura": "architecture",
        "responsabilidad": "responsibility",
        "entusiasmo": "enthusiasm",
        "extraordinario": "extraordinary",
        "increíble": "incredible",
        "desafortunadamente": "unfortunately",
        "incomprensible": "incomprehensible",
        "inconstitucionalidad": "unconstitutionality",
        "anticonstitucionalmente": "unconstitutionally",
        "electroencefalografista": "electroencephalographer",
        "ubicuo": "ubiquitous"
    },

    "imposible": {
        "Lopadotemajoselajogaleokranioleipsanodrimipotrimmatosilfiokarabomelitokatakejimenokijlepikossifofatoperisteralektrionoptekefaliokinklopeleiolagoiosiraiobafetraganopterigón": "Lopadotemachoselachogaleokranioleipsanodrimhypotrimmatosilphiokarabomelitokatakekymenokichlepikossyphophattoperisteralektryonoptekephalliokigklopeleiolagoiosiraiobaphetraganopterygon",
        "Pneumoultramicroscopicsilicovolcanoconiosis": "Pneumonoultramicroscopicsilicovolcanoconiosis",
        "Supercalifragilisticexpialidocious": "Supercalifragilisticexpialidocious",
        "Hippopotomonstrosesquipedaliophobia": "Hippopotomonstrosesquipedaliophobia",
        "Floccinaucinihilipilification": "Floccinaucinihilipilification",
        "titina": "titin", 
    }
}

CONFIG_NIVELES = {
    "1": ("facil", 3.0, 10),
    "2": ("medio", 5, 20),
    "3": ("dificil", 10, 30),
}

BANNER = """
╔══════════════════════════════════════════════╗
║          HABLA CORRECTO — PROTOTIPO          ║
║   Practica tu inglés pronunciando palabras   ║
╚══════════════════════════════════════════════╝
"""


async def traducir_es_a_en(palabra_es: str, respaldo_en: str) -> str:
    if not TRANSLATOR_AVAILABLE:
        return respaldo_en.lower()
    try:
        translator = Translator()
        resultado = translator.translate(palabra_es, src="es", dest="en")
        if asyncio.iscoroutine(resultado):
            resultado = await resultado
        texto = getattr(resultado, "text", "").strip().lower()
        return texto if texto else respaldo_en.lower()
    except Exception:
        return respaldo_en.lower()


def grabar_voz(duracion: float, fs: int = 16000) -> bytes:
    print(f" Grabando {duracion:.1f}s... ¡Habla ahora!")
    audio = sd.rec(int(duracion * fs), samplerate=fs, channels=1, dtype="int16")
    sd.wait()
    print(" Grabación lista.")
    buffer = io.BytesIO()
    wav.write(buffer, fs, audio)
    return buffer.getvalue()


def reconocer_ingles(wav_bytes: bytes) -> tuple[str | None, str]:
    recognizer = sr.Recognizer()
    with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
        audio_data = recognizer.record(source)
    try:
        texto = recognizer.recognize_google(audio_data, language="en-US").lower().strip()
        return texto, "ok"
    except sr.UnknownValueError:
        return None, "no_entendido"
    except sr.RequestError:
        return None, "error_red"


def calcular_similitud(objetivo: str, dicho: str) -> float:
    return difflib.SequenceMatcher(None, objetivo.lower(), dicho.lower()).ratio()


def elegir_dificultad() -> tuple[str, float, int]:
    print("\n Elige tu nivel de dificultad:")
    print("  [1] Fácil   (3.0s, +10 pts base)")
    print("  [2] Medio   (5.0s, +20 pts base)")
    print("  [3] Difícil (10.0s, +30 pts base)")
    while True:
        opcion = input("Selecciona 1, 2 o 3: ").strip()
        if opcion in CONFIG_NIVELES:
            return CONFIG_NIVELES[opcion]
        print(" Opción inválida. Intenta de nuevo.")


def mostrar_resumen_final(puntaje: int, aciertos: int, total: int, racha_max: int, historial: list[dict]) -> None:
    precision = (aciertos / total * 100) if total else 0.0
    print("\n ════════════ FIN DEL JUEGO ════════════ ")
    print(f" Puntaje final:   {puntaje} pts")
    print(f" Aciertos:        {aciertos}/{total} ({precision:.0f}%)")
    print(f" Mejor racha:     {racha_max}")
    if precision >= 80:
        rango = " Maestro de Pronunciación"
    elif precision >= 50:
        rango = " Buen Avance"
    else:
        rango = " Calentando Motores"
    print(f" Medalla:         {rango}")
    print("\n Historial rápido:")
    for item in historial:
        icono = "" if item["ok"] else ""
        print(f"  {icono} {item['es']} → {item['en']} | Dijiste: '{item['dicho']}' ({item['sim']:.0%})")


def jugar() -> None:
    print(BANNER)
    print(" Instrucciones: Verás una palabra en español; di su traducción en inglés al micrófono.")
    print("   Escribe 'salir' en cualquier ronda para terminar antes.\n")

    nivel, duracion, pts_base = elegir_dificultad()
    rondas_totales = 5
    vidas = 3
    puntaje = 0
    racha = 0
    racha_max = 0
    aciertos = 0
    historial = []

    palabras = list(BANCO_PALABRAS[nivel].items())
    random.shuffle(palabras)

    for ronda in range(1, rondas_totales + 1):
        if vidas <= 0:
            print("\n Te quedaste sin vidas.")
            break

        palabra_es, respaldo_en = palabras[(ronda - 1) % len(palabras)]
        objetivo_en = asyncio.run(traducir_es_a_en(palabra_es, respaldo_en))

        print(f"\n--- Ronda {ronda}/{rondas_totales} |  Vidas: {vidas} |  Puntos: {puntaje} |  Racha: {racha} ---")
        print(f"🇪🇸 Palabra: {palabra_es.upper()}")
        comando = input("Presiona ENTER para grabar (o 'pista' / 'salir'): ").strip().lower()

        if comando == "salir":
            print(" Saliendo de la partida...")
            break

        bono_pista = 1.0
        if comando == "pista":
            print(f" Pista: empieza con '{objetivo_en[0].upper()}' y tiene {len(objetivo_en)} letras.")
            bono_pista = 0.5
            input("Presiona ENTER cuando estés listo para grabar...")

        for seg in (3, 2, 1):
            print(f" {seg}...", end=" ", flush=True)
            time.sleep(0.5)
        print()

        t_inicio = time.perf_counter()
        wav_bytes = grabar_voz(duracion)
        t_respuesta = time.perf_counter() - t_inicio

        dicho, estado = reconocer_ingles(wav_bytes)
        if estado != "ok" or not dicho:
            vidas -= 1
            racha = 0
            msg = "No se detectó voz clara." if estado == "no_entendido" else "Error de conexión con el reconocedor."
            print(f" {msg} Traducción esperada: '{objetivo_en}'.")
            historial.append({"es": palabra_es, "en": objetivo_en, "dicho": "-", "sim": 0.0, "ok": False})
            continue

        similitud = calcular_similitud(objetivo_en, dicho)
        es_acierto = similitud >= 0.72 or objetivo_en in dicho.split()

        if es_acierto:
            aciertos += 1
            racha += 1
            racha_max = max(racha_max, racha)
            bono_rapidez = 5 if t_respuesta <= duracion + 0.8 else 0
            bono_racha = (racha - 1) * 5
            ganados = int((pts_base + bono_racha + bono_rapidez) * bono_pista)
            puntaje += ganados
            print(f" ¡Correcto! Dijiste '{dicho}' (esperado: '{objetivo_en}', similitud {similitud:.0%}). +{ganados} pts")
            historial.append({"es": palabra_es, "en": objetivo_en, "dicho": dicho, "sim": similitud, "ok": True})
        else:
            vidas -= 1
            racha = 0
            puntaje = max(0, puntaje - 5)
            print(f" Casi: dijiste '{dicho}', se esperaba '{objetivo_en}' (similitud {similitud:.0%}). -5 pts")
            historial.append({"es": palabra_es, "en": objetivo_en, "dicho": dicho, "sim": similitud, "ok": False})

    mostrar_resumen_final(puntaje, aciertos, len(historial), racha_max, historial)


if __name__ == "__main__":
    jugar()