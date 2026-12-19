# -*- coding: utf-8 -*-
import os
import time
import base64
import json
import asyncio
import subprocess
import sys
import urllib.request
import uuid
import math
import shutil
import re
import io
import traceback
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import urlparse, quote

# Forzar actualización de edge-tts en el arranque (necesario por tokens de voz de Microsoft)
try:
    print("[Startup] Verificando actualización de edge-tts a >=6.1.12...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "edge-tts>=6.1.12"])
    print("[Startup] Actualización de edge-tts completada exitosamente.")
except Exception as e:
    print(f"[Startup Warning] No se pudo forzar la actualización de edge-tts: {e}")

# Configuración del entorno base y volumen persistente del catálogo (/app/catalogo en Coolify)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARPETA_AUDIOS = os.path.join(BASE_DIR, "TEMP_PROCESAMIENTO")
os.makedirs(CARPETA_AUDIOS, exist_ok=True)
TEMP_DIR = CARPETA_AUDIOS

CATALOGO_DIR = os.environ.get(
    "CATALOGO_DIR",
    "/app/catalogo" if os.name != "nt" else os.path.join(BASE_DIR, "catalogo")
)
CATALOGO_VIDEOS_DIR = os.path.join(CATALOGO_DIR, "videos")
os.makedirs(CATALOGO_DIR, exist_ok=True)
os.makedirs(CATALOGO_VIDEOS_DIR, exist_ok=True)
FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "audescai-tech").strip()

# Carga de variables de entorno desde archivo .env local
def cargar_env():
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_file):
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k not in os.environ:
                        os.environ[k] = v
            print("[Env] Variables de entorno cargadas desde .env")
        except Exception as e:
            print(f"[Env Warning] Error al leer .env: {e}")

cargar_env()

# ==============================================================================
# CONFIGURACIÓN DEL NEGOCIO Y SUPERADMINISTRADOR ÚNICO
# ==============================================================================
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "editor.online.latam@gmail.com").strip().lower()

# Configuración OpenRouter (Modelos Gratuitos para rol 'free')
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").strip()
OPENROUTER_FREE_MODEL = os.environ.get("OPENROUTER_FREE_MODEL", "gemini-3.5-flash-lite").strip()
OPENROUTER_FALLBACK_MODEL = os.environ.get("OPENROUTER_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
OPENROUTER_REFERER = os.environ.get("OPENROUTER_REFERER", "https://audescai.tech").strip()
OPENROUTER_TITLE = os.environ.get("OPENROUTER_TITLE", "AudescAI").strip()
PUBLIC_API_URL = os.environ.get("PUBLIC_API_URL", "https://api.audescai.tech").strip().rstrip("/")

# Clave de OpenAI reservada para el servidor.
# NUNCA debe enviarse al frontend ni guardarse en el navegador del usuario.
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()

# Parámetros del Algoritmo de Rentabilidad (Calibrado con datos reales empíricos: 1.09 min = 78,803 tokens = $0.02 USD)
DEFAULT_TEXT_TOKENS_PER_MIN = int(os.environ.get("DEFAULT_TEXT_TOKENS_PER_MIN", "200"))
DEFAULT_VISION_TOKENS_PER_MIN = int(os.environ.get("DEFAULT_VISION_TOKENS_PER_MIN", "72000"))
TARGET_GROSS_MARGIN_PERCENT = float(os.environ.get("TARGET_GROSS_MARGIN_PERCENT", "50.0"))
API_COST_PER_MILLION_TOKENS = float(os.environ.get("API_COST_PER_MILLION_TOKENS", "0.25"))

# Planes comerciales (fuente única de verdad para backend y UI)
PLAN_FREE_MINUTES = float(os.environ.get("PLAN_FREE_MINUTES", "15.0"))
PLAN_FREE_TOKENS = int(os.environ.get("PLAN_FREE_TOKENS", str(int(15 * 72200))))
PLAN_PRO_MINUTES = int(os.environ.get("PLAN_PRO_MINUTES", "180"))
PLAN_PRO_TOKENS = int(os.environ.get("PLAN_PRO_TOKENS", str(int(180 * 72200))))
PLAN_PRO_PRICE_USD = float(os.environ.get("PLAN_PRO_PRICE_USD", "29"))
PLAN_CUSTOM_MINUTES = int(os.environ.get("PLAN_CUSTOM_MINUTES", "600"))
PLAN_CUSTOM_TOKENS = int(os.environ.get("PLAN_CUSTOM_TOKENS", str(int(600 * 72200))))
PLAN_CUSTOM_PRICE_USD = float(os.environ.get("PLAN_CUSTOM_PRICE_USD", "99"))
PLAN_OVERAGE_PRICE_PER_MIN = float(os.environ.get("PLAN_OVERAGE_PRICE_PER_MIN", "0.19"))

from flask import Flask, request, jsonify, send_file, send_from_directory, Response
from flask_cors import CORS
from openai import OpenAI
import httpx
from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip, AudioClip
import numpy as np
from celery import Celery

# Autoinstalación de dependencias críticas
def install_dep(package):
    try:
        __import__(package.replace("-", "_"))
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])

install_dep("edge-tts")
install_dep("flask-cors")
install_dep("openai")
install_dep("httpx")
install_dep("soundfile")
install_dep("silero-vad")
install_dep("celery")
install_dep("redis")
install_dep("Pillow")
install_dep("firebase-admin")
from PIL import Image, ImageOps

import edge_tts
from silero_vad import load_silero_vad, get_speech_timestamps, read_audio

# Inicialización de Valkey / Redis para comunicación entre contenedores (sin fallback silencioso a localhost en producción)
import redis

IS_CONTAINER_ENV = os.path.exists("/.dockerenv") or any(k.upper().startswith("COOLIFY_") for k in os.environ)

def _limpiar_url_env(val):
    if not val:
        return ""
    cleaned = str(val).strip().strip('"').strip("'").strip()
    for prefix in ("CELERY_BROKER_URL=", "CELERY_RESULT_BACKEND=", "REDIS_URL=", "VALKEY_URL=", "BROKER_URL="):
        if cleaned.upper().startswith(prefix):
            cleaned = cleaned[len(prefix):].strip().strip('"').strip("'").strip()
    return cleaned

def inspeccionar_env_redis():
    """Devuelve lista segura (solo nombres y longitudes, sin secretos) de variables relevantes vistas por el proceso."""
    relevant = []
    for raw_k, raw_v in sorted(os.environ.items()):
        ku = raw_k.upper()
        if any(tok in ku for tok in ("CELERY", "REDIS", "VALKEY", "BROKER", "COOLIFY", "CONTAINER_CMD", "PUBLIC_API")):
            val_len = len(str(raw_v).strip()) if raw_v is not None else 0
            relevant.append(f"{repr(raw_k)}(len={val_len})")
    return relevant

def resolver_urls_celery():
    """
    Resuelve broker_url y result_backend_url leyendo CELERY_BROKER_URL (y variantes) tolerando espacios invisibles
    en nombres/valores. Si CELERY_RESULT_BACKEND no está definida, usa automáticamente CELERY_BROKER_URL.
    En producción/Docker NUNCA cae silenciosamente a localhost:6379.
    """
    normalized_env = {}
    for raw_k, raw_v in os.environ.items():
        clean_k = re.sub(r'[\s\u200b\ufeff\xa0]+', '', raw_k).upper()
        cleaned_v = _limpiar_url_env(raw_v)
        if cleaned_v and clean_k not in normalized_env:
            normalized_env[clean_k] = cleaned_v

    resolved_broker = (
        normalized_env.get("CELERY_BROKER_URL")
        or normalized_env.get("REDIS_URL")
        or normalized_env.get("VALKEY_URL")
        or normalized_env.get("BROKER_URL")
        or normalized_env.get("CELERY_RESULT_BACKEND")
        or ""
    )

    resolved_backend = normalized_env.get("CELERY_RESULT_BACKEND") or resolved_broker

    if resolved_broker:
        # Exportar ambas variables normalizadas para que Celery/Kombu nunca caiga a localhost internamente
        os.environ["CELERY_BROKER_URL"] = resolved_broker
        os.environ["CELERY_RESULT_BACKEND"] = resolved_backend
        return resolved_broker, resolved_backend, True

    if not IS_CONTAINER_ENV:
        local_default = "redis://127.0.0.1:6379/0"
        return local_default, local_default, True

    # En contenedor (Coolify/Docker) sin CELERY_BROKER_URL: NO hacer fallback silencioso a localhost:6379
    return "", "", False

def enmascarar_broker_url(url):
    if not url:
        return "<NO_CONFIGURADO>"
    try:
        parsed = urlparse(url)
        host = parsed.hostname or "unknown"
        port = f":{parsed.port}" if parsed.port else ""
        path = parsed.path or ""
        return f"{parsed.scheme}://{host}{port}{path}"
    except Exception:
        return "redis://<masked>"

broker_url, result_backend_url, BROKER_CONFIGURED = resolver_urls_celery()

print("=" * 72, flush=True)
print(f"[Startup Env Check] Entorno contenedor/Coolify: {IS_CONTAINER_ENV}", flush=True)
print(f"[Startup Env Check] Variables relevantes detectadas: {inspeccionar_env_redis()}", flush=True)
print(f"[Startup Env Check] CELERY_BROKER_URL configurada: {BROKER_CONFIGURED} -> {enmascarar_broker_url(broker_url)}", flush=True)
print(f"[Startup Env Check] CELERY_RESULT_BACKEND efectiva: {enmascarar_broker_url(result_backend_url)}", flush=True)
if IS_CONTAINER_ENV and not BROKER_CONFIGURED:
    print(
        "[Startup CRITICAL] CELERY_BROKER_URL NO fue inyectada en Runtime a este contenedor. "
        "Revisa en Coolify > Environment Variables que esté activada en Runtime / Production y haz Redeploy.",
        flush=True
    )
print("=" * 72, flush=True)

_initial_redis_target = broker_url if broker_url else "redis://broker-no-configurado-en-coolify:6379/0"
redis_client = redis.Redis.from_url(
    _initial_redis_target,
    socket_connect_timeout=8,
    socket_timeout=15,
    health_check_interval=25,
    retry_on_timeout=True
)

def recargar_claves_desde_redis():
    """Carga claves de API globales desde Redis si están disponibles."""
    global OPENAI_API_KEY, OPENROUTER_API_KEY, OPENROUTER_FREE_MODEL
    try:
        ck_openai = redis_client.get("config:openai_api_key")
        if ck_openai:
            val_clean = ck_openai.decode('utf-8').strip()
            if "test-key" in val_clean:
                try: redis_client.delete("config:openai_api_key")
                except: pass
                OPENAI_API_KEY = ""
            else:
                OPENAI_API_KEY = val_clean
        ck_or = redis_client.get("config:openrouter_api_key")
        if ck_or:
            OPENROUTER_API_KEY = ck_or.decode('utf-8').strip()
        ck_model = redis_client.get("config:openrouter_free_model")
        if ck_model:
            OPENROUTER_FREE_MODEL = ck_model.decode('utf-8').strip()
    except Exception as e:
        print(f"[Redis Config Warning] No se pudieron leer claves globales de Redis: {e}")

# Intento inicial al cargar módulo
try:
    recargar_claves_desde_redis()
except Exception:
    pass

# ==============================================================================
# POOL DE CLAVES GRATUITAS (ROTACIÓN Y AUTO-FAILOVER)
# ==============================================================================
def obtener_pool_claves_gratuitas():
    """Recupera el pool de claves gratuitas desde Redis o inicializa con clave por defecto."""
    try:
        raw = redis_client.get("config:free_keys_pool")
        if raw:
            keys = json.loads(raw.decode('utf-8'))
            if isinstance(keys, list) and len(keys) > 0:
                return keys
    except Exception as e:
        print(f"[Free Keys Pool Warning] No se pudo leer pool de Redis: {e}")

    # Fallback si el pool está vacío pero existe OPENROUTER_API_KEY
    if OPENROUTER_API_KEY:
        default_key = {
            "id": "gemini-default",
            "name": "Google AI Studio Principal (Env)",
            "api_key": OPENROUTER_API_KEY,
            "base_url": OPENROUTER_BASE_URL,
            "model": OPENROUTER_FREE_MODEL,
            "status": "active",
            "uses_count": 0,
            "last_error": None,
            "created_at": int(time.time())
        }
        guardar_pool_claves_gratuitas([default_key])
        return [default_key]
    return []

def guardar_pool_claves_gratuitas(pool):
    """Persiste el pool de claves gratuitas en Redis."""
    try:
        redis_client.set("config:free_keys_pool", json.dumps(pool, ensure_ascii=False), ex=86400 * 365)
    except Exception as e:
        print(f"[Free Keys Pool Error] No se pudo persistir pool en Redis: {e}")

def resolver_config_clave(api_key, name="", model=None, base_url=None):
    """
    Resuelve la configuración de conexión IA respetando explícitamente el modelo y base_url configurados.
    Elimina deducciones automáticas por prefijo para modelos obsoletos.
    """
    raw_key = (api_key or "").strip()
    explicit_model = (model or "").strip()
    explicit_url = (base_url or "").strip()

    # Si se especificó explícitamente modelo gemini-3.5-flash-lite (o variante gemini), fijar estrictamente su endpoint
    if explicit_model == "gemini-3.5-flash-lite" or "gemini" in explicit_model.lower():
        return "https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-3.5-flash-lite"

    # Si viene con modelo y base_url específicos y no es gemini, respetarlos directamente
    if explicit_model and explicit_url:
        return explicit_url, explicit_model

    # Conserva únicamente la detección de OpenAI directa (sk-... que no sea sk-or-) para Premium / Superadmin
    if raw_key.startswith("sk-") and not raw_key.startswith("sk-or-"):
        return "https://api.openai.com/v1", "gpt-4o-mini"

    # Fallback estricto por defecto: Google AI Studio gemini-3.5-flash-lite
    return OPENROUTER_BASE_URL, OPENROUTER_FREE_MODEL


def crear_cliente_ia_para_clave(key_obj):
    """Crea una instancia de cliente OpenAI configurada para una clave específica del pool."""
    raw_key = (key_obj.get("api_key") or "").strip()
    name = (key_obj.get("name") or "").strip()
    k_model = (key_obj.get("model") or "").strip()
    k_url = (key_obj.get("base_url") or "").strip()

    base_url, model_name = resolver_config_clave(raw_key, name, model=k_model, base_url=k_url)

    headers = {}
    if "openrouter" in base_url or raw_key.startswith("sk-or-"):
        headers = {
            "HTTP-Referer": OPENROUTER_REFERER,
            "X-Title": OPENROUTER_TITLE
        }

    http_client = httpx.Client(trust_env=False, timeout=60.0)
    client = OpenAI(
        base_url=base_url,
        api_key=raw_key,
        default_headers=headers if headers else None,
        http_client=http_client
    )
    return client, model_name

# Auxiliares de lectura y guardado de status en Redis
def guardar_fase1_status(proyecto_id, status, error_message=None):
    try:
        data = {"status": status, "error": error_message}
        redis_client.set(f"fase1_status:{proyecto_id}", json.dumps(data), ex=86400)  # Expira en 24h
    except Exception as e:
        print(f"[Redis Error] No se pudo escribir status para {proyecto_id}: {e}")

def obtener_fase1_status(proyecto_id):
    try:
        val = redis_client.get(f"fase1_status:{proyecto_id}")
        if val:
            data = json.loads(val.decode('utf-8'))
            return data.get("status", "idle"), data.get("error")
    except Exception as e:
        print(f"[Redis Error] No se pudo leer status para {proyecto_id}: {e}")
    return "idle", None

# ==============================================================================
# SEGURIDAD Y RESTRICCIÓN ESTRICTA DE SUPERADMINISTRADOR
# ==============================================================================
def require_admin(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method == "OPTIONS":
            return f(*args, **kwargs)
        caller_email = (
            request.headers.get("X-User-Email") or 
            request.headers.get("X-Admin-Email") or
            request.args.get("admin_email") or
            (request.is_json and (request.json or {}).get("admin_email"))
        )
        if not caller_email or str(caller_email).strip().lower() != ADMIN_EMAIL:
            return jsonify({
                "status": "error",
                "error": "Acceso denegado (403 Forbidden)",
                "message": f"Se requieren privilegios del Superadministrador único ({ADMIN_EMAIL})."
            }), 403
        return f(*args, **kwargs)
    return decorated_function

def assert_no_unauthorized_admin(target_email, requested_role):
    """Restricción estricta: Bloquea cualquier intento de asignar rol 'admin' a otro usuario."""
    if requested_role == "admin" and (not target_email or str(target_email).strip().lower() != ADMIN_EMAIL):
        raise PermissionError(f"Prohibido: Solo {ADMIN_EMAIL} puede poseer el rol de Superadministrador.")

# ==============================================================================
# ALGORITMO DE CÁLCULO DE RENTABILIDAD (MINUTOS VS TOKENS)
# ==============================================================================
def calcular_rentabilidad(minutos, costo_por_millon=API_COST_PER_MILLION_TOKENS, vision_por_min=DEFAULT_VISION_TOKENS_PER_MIN, texto_por_min=DEFAULT_TEXT_TOKENS_PER_MIN, margen_objetivo=TARGET_GROSS_MARGIN_PERCENT):
    """
    Calcula tokens, costo directo de API y precio mínimo para alcanzar el
    margen bruto objetivo. El margen se calcula sobre el precio de venta:
        margen = (precio - costo) / precio
    Un margen del 50% equivale a que el costo de API sea como máximo el 50%
    del precio cobrado (precio = costo / 0.50 = costo x 2).
    """
    tokens_por_min = vision_por_min + texto_por_min
    tokens_totales = int(minutos * tokens_por_min)
    costo_api = (tokens_totales / 1000000.0) * costo_por_millon

    factor_costo_max = (100.0 - margen_objetivo) / 100.0
    precio_min_sugerido = (costo_api / factor_costo_max) if factor_costo_max > 0 else costo_api
    precio_max_sugerido = precio_min_sugerido * 1.50
    margen_calculado = ((precio_min_sugerido - costo_api) / precio_min_sugerido) * 100.0 if precio_min_sugerido > 0 else 0
    ganancia_bruta = precio_min_sugerido - costo_api

    return {
        "minutos": minutos,
        "tokens_por_min": tokens_por_min,
        "tokens_totales": tokens_totales,
        "costo_api_usd": round(costo_api, 2),
        "costo_por_minuto_usd": round(costo_api / minutos, 4) if minutos else 0,
        "precio_min_sugerido_usd": round(precio_min_sugerido, 2),
        "precio_max_sugerido_usd": round(precio_max_sugerido, 2),
        "precio_por_minuto_usd": round(precio_min_sugerido / minutos, 4) if minutos else 0,
        "ganancia_bruta_usd": round(ganancia_bruta, 2),
        "margen_bruto_porcentaje": round(margen_calculado, 1),
        "markup_sobre_costo_porcentaje": round((ganancia_bruta / costo_api) * 100.0, 1) if costo_api > 0 else 0
    }

# Reglas profesionales de RAG
REGLAS_PROFESIONALES = """
1. IDIOMA: Escribe exclusivamente en español de España (castellano peninsular). Evita palabras en inglés o anglicismos.
2. PERSONAJES: NUNCA digas 'hombre' o 'mujer' a secas. Di 'el hombre' o 'la mujer' y dales una caracteristica fisica.
3. PRECISIÓN DE GÉNERO (CRÍTICO): Observa DETENIDAMENTE antes de decidir. ¡CUIDADO! Hay un hombre con CABELLO LARGO. NO asumas que el cabello largo significa "mujer". Fíjate en la estructura física, el rostro y la barra para no confundirlos. Si están en mala posición o lejos, usa 'una persona'.
4. OBJETIVIDAD: Describe acciones, no sentimientos. Usa presente simple.
5. FLUJO: Describe de izquierda a derecha si hay varios elementos.
6. BREVE Y FLUIDO: Usa presente simple y ve directo a la acción principal.
7. IDENTIDAD FÍSICA: NUNCA uses la palabra 'figura'. ALTERNA: nombra el rasgo físico completo 1 de cada 3 veces.
8. NO REPETIR FRASES: Prohibido repetir estructuras del historial reciente.
9. PROHIBIDO: No menciones que alguien habla o gesticula (Describe la posición de manos o rostro).
10. CAMBIOS DE ESCENA: MIRA EL HISTORIAL. Si sigues en el mismo lugar que en el historial anterior, ESTÁ ESTRICTAMENTE PROHIBIDO repetir el lugar o momento del día; describe DIRECTO la acción. SOLO si el entorno actual es CLARAMENTE NUEVO y DIFERENTE, empieza tu frase indicando el LUGAR.
11. OMISIÓN DE SUJETO REPETIDO (IMPORTANTE): Si el personaje de tu oración es exactamente el mismo que actuó en la línea inmediatamente anterior del HISTORIAL, ESTÁ PROHIBIDO volver a nombrarlo ("El hombre...", "La mujer..."). Omite el sujeto e inicia tu frase DIRECTO CON LA ACCIÓN (ej: "Se inclina", "Camina hacia la puerta"). PERO si apareció otro personaje entre medias, debes volver a presentarlo con la descripción física habitual.
"""

EJEMPLOS_ESTILO = """
Continuación: 'El hombre de anteojos asiente en silencio.'
Cambio de Escena: 'NOCHE, CALLE. La mujer de abrigo gris camina apresurada.'
Inicio: 'DÍA, OFICINA. El hombre teclea en su computadora.'
Sujeto Repetido (Elipsis, asumiendo que el historial es del mismo hombre): 'Se inclina sobre la mesa and cruza los brazos.'
Mal: 'Un tipo esta triste.'
"""

app = Flask(__name__)
CORS(app)

# Configuración de Celery compatible con Valkey 9 (broker y result_backend unificados a CELERY_BROKER_URL)
_effective_broker = broker_url if broker_url else "redis://broker-no-configurado-en-coolify:6379/0"
_effective_backend = result_backend_url if result_backend_url else _effective_broker

celery_app = Celery(
    'tu_script',
    broker=_effective_broker,
    backend=_effective_backend
)
celery_app.conf.update(
    broker_url=_effective_broker,
    result_backend=_effective_backend,
    task_ignore_result=True,
    task_track_started=False,
    task_time_limit=1800,  # 30 minutos de límite
    broker_connection_retry=True,
    broker_connection_retry_on_startup=True,
    broker_connection_max_retries=5,
    redis_retry_on_timeout=True,
    broker_transport_options={
        'socket_timeout': 15,
        'socket_connect_timeout': 10,
        'health_check_interval': 25,
        'retry_on_timeout': True,
    },
    result_backend_transport_options={
        'socket_timeout': 15,
        'socket_connect_timeout': 10,
        'health_check_interval': 25,
        'retry_on_timeout': True,
    },
    redis_backend_health_check_interval=25,
)

@app.route('/api/health', methods=['GET'])
def api_health():
    """Diagnóstico rápido de conectividad y variables de entorno entre SERVIDOR_WEB_TECH y Valkey/Celery."""
    import celery as _cel
    import kombu as _kom
    valkey_ok = False
    valkey_err = None
    if not BROKER_CONFIGURED:
        valkey_err = (
            "CELERY_BROKER_URL no está presente en os.environ en Runtime dentro de este contenedor. "
            f"Variables vistas: {inspeccionar_env_redis()}"
        )
    else:
        try:
            valkey_ok = bool(redis_client.ping())
        except Exception as e_ping:
            valkey_err = f"{type(e_ping).__name__}: {str(e_ping)}"
    return jsonify({
        "status": "ok" if valkey_ok else "degraded",
        "valkey_connected": valkey_ok,
        "valkey_error": valkey_err,
        "broker_configured": BROKER_CONFIGURED,
        "broker": enmascarar_broker_url(broker_url),
        "result_backend": enmascarar_broker_url(result_backend_url),
        "in_container": IS_CONTAINER_ENV,
        "detected_relevant_env": inspeccionar_env_redis(),
        "all_env_keys": sorted(list(os.environ.keys())),
        "public_api_url": PUBLIC_API_URL,
        "firebase_admin_sdk_ready": bool(globals().get("_FIREBASE_ADMIN_HAS_CREDS", False)),
        "versions": {
            "celery": getattr(_cel, "__version__", "unknown"),
            "kombu": getattr(_kom, "__version__", "unknown"),
            "redis_py": getattr(redis, "__version__", "unknown")
        }
    }), (200 if valkey_ok else 503)

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

# Función para descargar un archivo de internet con User-Agent y soporte de streaming
def descargar_video(url, dest_path):
    print(f"[Info] Descargando video desde {url} hacia {dest_path}")
    # OPTIMIZACIÓN LOCAL VPS (/app/catalogo/videos, /app/catalogo o TEMP_DIR): reutilizar sin tráfico de red
    if "/videos/" in url or "/api/catalogo/media/" in url:
        marker = "/videos/" if "/videos/" in url else "/api/catalogo/media/"
        local_filename = os.path.basename(url.split(marker)[-1].split("?")[0])
        for candidate_dir in (CATALOGO_VIDEOS_DIR, CATALOGO_DIR, TEMP_DIR):
            local_candidate = os.path.join(candidate_dir, local_filename)
            if os.path.exists(local_candidate) and os.path.getsize(local_candidate) > 0:
                if os.path.abspath(local_candidate) != os.path.abspath(dest_path):
                    shutil.copy2(local_candidate, dest_path)
                print(f"[Info] Archivo obtenido directamente de almacenamiento local {candidate_dir} ({os.path.getsize(dest_path)} bytes).")
                return

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    )
    with urllib.request.urlopen(req, timeout=300) as resp, open(dest_path, "wb") as f_out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            f_out.write(chunk)
    print(f"[Info] Descarga completada: {os.path.getsize(dest_path)} bytes.")

# --- EXTRACCIÓN DE FOTOGRAMA ROBUSTA Y ADAPTATIVA (SOPORTE VERTICAL / HORIZONTAL) ---
def extraer_frame_robusto(video_path, t, output_path, max_dim=1024):
    """
    Extrae un fotograma optimizado en el segundo t con rotación corregida (-autorotate)
    y tamaño adaptativo (máximo max_dim px), asegurando modo RGB sin fallos en videos verticales u horizontales.
    """
    # 1. Extracción directa con FFmpeg (rápida, corrige orientación de celulares automáticamente)
    try:
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{max(0.0, float(t)):.3f}",
            "-i", video_path,
            "-frames:v", "1",
            "-vf", f"scale='min({max_dim},iw)':-2",
            "-q:v", "3",
            output_path
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        if res.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 500:
            return True
    except Exception as e_ff:
        print(f"[Frame FFmpeg Warning] {e_ff}")

    # 2. Respaldo MoviePy + PIL (resuelve canales RGBA a RGB y redimensiona)
    try:
        with VideoFileClip(video_path) as clip:
            dur = float(clip.duration or 1.0)
            safe_t = max(0.0, min(float(t), dur - 0.05))
            raw_frame = clip.get_frame(safe_t)
            im = Image.fromarray(raw_frame)
            if im.mode in ("RGBA", "P", "LA"):
                im = im.convert("RGB")
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            im.save(output_path, "JPEG", quality=82, optimize=True)
            return True
    except Exception as e_mv:
        print(f"[Frame MoviePy Warning] {e_mv}")

    # 3. Fallback dummy si el video no tiene fotograma legible en esa posición
    try:
        img_dummy = Image.new("RGB", (640, 360), color=(25, 25, 25))
        img_dummy.save(output_path, "JPEG", quality=80)
        return True
    except Exception:
        return False

# --- 1. DETECCIÓN DE HUECOS (VAD) CON TOLERANCIA TOTAL A VIDEOS SIN AUDIO / VERTICALES ---
def obtener_huecos_silencio(video_path, min_gap=2.2, max_intervalo=6.0):
    print(f"[Info] Analizando silencios y estructura de: {os.path.basename(video_path)}")
    duracion_total = 0.0
    try:
        with VideoFileClip(video_path) as v_clip:
            duracion_total = float(v_clip.duration or 0.0)
    except Exception as e_dur:
        print(f"[Warning] No se pudo leer duración con MoviePy: {e_dur}")
        try:
            cmd_probe = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path]
            res_p = subprocess.run(cmd_probe, capture_output=True, text=True, timeout=5)
            if res_p.returncode == 0 and res_p.stdout.strip():
                duracion_total = float(res_p.stdout.strip())
        except Exception:
            pass

    if duracion_total <= 0:
        duracion_total = 5.0

    audio_temp = os.path.join(TEMP_DIR, f"temp_vad_{uuid.uuid4().hex}.wav")
    audio_extraido = False

    # 1. Intentar extracción directa con FFmpeg (más tolerante a códecs de celulares que MoviePy)
    try:
        cmd_ff = ["ffmpeg", "-y", "-i", video_path, "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", audio_temp]
        res_ff = subprocess.run(cmd_ff, capture_output=True, text=True, timeout=120)
        if res_ff.returncode == 0 and os.path.exists(audio_temp) and os.path.getsize(audio_temp) > 1000:
            audio_extraido = True
    except Exception as e_ff:
        print(f"[VAD FFmpeg Warning]: {e_ff}")

    # 2. Respaldo con MoviePy si FFmpeg no completó
    if not audio_extraido:
        try:
            with VideoFileClip(video_path) as video:
                if video.audio is not None:
                    video.audio.write_audiofile(audio_temp, fps=16000, nbytes=2, codec='pcm_s16le', verbose=False, logger=None)
                    if os.path.exists(audio_temp) and os.path.getsize(audio_temp) > 1000:
                        audio_extraido = True
        except Exception as e_mv:
            print(f"[VAD MoviePy Warning]: {e_mv}")

    silencios = []

    # 3. Si hay pista de audio, aplicar Silero VAD
    if audio_extraido:
        try:
            vad_model = load_silero_vad()
            wav = read_audio(audio_temp, sampling_rate=16000)
            speech_ts = get_speech_timestamps(wav, vad_model, sampling_rate=16000)
            
            cursor = 0.0
            for ts in speech_ts:
                inicio_voz = ts['start'] / 16000
                if inicio_voz - cursor >= min_gap:
                    silencios.append((cursor, inicio_voz))
                cursor = ts['end'] / 16000
                
            if duracion_total - cursor >= min_gap:
                silencios.append((cursor, duracion_total))
        except Exception as e_vad:
            print(f"[Silero VAD Error]: {e_vad}")
        finally:
            try:
                if os.path.exists(audio_temp): os.remove(audio_temp)
            except:
                pass

    # 4. Si el video es mudo, o no tiene audio, o no hubo huecos >= min_gap:
    # Generar intervalos automáticos basados en la duración para garantizar audiodescripción completa
    if not silencios:
        print("[VAD Info] Video sin pista de voz detectable o mudo. Generando intervalos visuales automáticos.")
        paso = min(max_intervalo, max(3.0, duracion_total / max(1, math.ceil(duracion_total / 5.0))))
        curr = 0.0
        while curr < duracion_total:
            sig = min(curr + paso, duracion_total)
            silencios.append((curr, sig))
            curr = sig

    huecos_subdivididos = []
    for inicio, fin in silencios:
        duracion = fin - inicio
        if duracion > max_intervalo * 1.3:
            cursor_trozo = inicio
            while fin - cursor_trozo > max_intervalo * 1.3:
                huecos_subdivididos.append((round(cursor_trozo, 2), round(cursor_trozo + max_intervalo, 2)))
                cursor_trozo += max_intervalo
            huecos_subdivididos.append((round(cursor_trozo, 2), round(fin, 2)))
        else:
            huecos_subdivididos.append((round(inicio, 2), round(fin, 2)))

    if not huecos_subdivididos:
        huecos_subdivididos.append((0.0, round(duracion_total, 2)))

    return huecos_subdivididos

# --- 2. ANÁLISIS CON OPENAI / OPENROUTER ---
def analizar_con_openai(openai_client, video_path, inicio, fin, indice_escena, historial, model_name="gpt-4o-mini", ocr_enabled=True, modo="audiodescripcion"):
    duracion_max = fin - inicio
    print(f"   [Info] Analizando escena {indice_escena} ({model_name}, modo={modo}): {inicio:.1f}s a {fin:.1f}s")
    
    frame_path = os.path.join(TEMP_DIR, f"frame_desc_{uuid.uuid4().hex}.jpg")
    t_frame = max(0.05, inicio + 0.5)
    
    # Extraer fotograma robusto adaptativo (máx 1024px, autorotate, RGB asegurado)
    frame_ok = extraer_frame_robusto(video_path, t_frame, frame_path, max_dim=1024)
    base64_image = encode_image(frame_path) if (frame_ok and os.path.exists(frame_path)) else None

    palabras = max(15, int(duracion_max * 2.2))
    
    if modo == "texto_a_voz":
        prompt_sistema = """Eres un transcriptor estricto y literal de texto en pantalla para convertir letreros, títulos, subtítulos y carteles de video a voz (OCR visual de video a voz).
Tu ÚNICA labor es transcribir exactamente el TEXTO visible que esté escrito en la imagen, y NADA MÁS QUE EL TEXTO (sin descripciones, sin explicaciones, sin añadir nada que no esté escrito).
REGLAS ESTRICTAS:
1. Si hay texto escrito visible en la imagen (subtítulos, carteles, títulos, letreros, mensajes de chat, avisos o créditos), transcribe ÚNICAMENTE el texto exacto tal cual está escrito.
2. PROHIBIDO agregar introducciones como 'En pantalla se lee', 'Dice el texto', 'Un cartel indica', 'Se observa un cartel', ni nada parecido. SOLO escribe el texto puro.
3. Si NO hay ningún texto visible o legible en la imagen, responde ÚNICAMENTE la palabra: 'SILENCIO'.
4. PROHIBIDO describir acciones de personajes, ropa, iluminación, paisajes, caras o escenas. Tu función es CERO audiodescripción, ÚNICAMENTE extraer el TEXTO para ser locutado."""
        prompt_usuario = f"""Examina minuciosamente la imagen adjunta. Transcribe ÚNICAMENTE el texto legible que esté escrito en pantalla. Si no hay ningún texto escrito, responde exclusivamente: SILENCIO"""
    else:
        instruccion_escena = (
            "OBLIGATORIO: Al ser la primera escena del video, DEBES empezar tu descripción indicando el LUGAR (y DÍA/NOCHE solo si es inconfundible), seguido de la acción (ej: 'CALLE. El hombre...', o 'NOCHE, EXTERIOR.')." 
            if indice_escena == 0 else 
            "PROHIBIDO NOMBRAR EL LUGAR O CLIMA si estás en el mismo entorno del HISTORIAL. Ve directo a la acción. SOLO si el LUGAR cambia drásticamente respecto al historial, menciónalo al principio."
        )
        historial_str = " | ".join(historial[-3:]) if historial else "Ninguno"
        
        prompt_sistema = f"""Eres un audiodescriptor profesional experto en sintesis.
MANUAL DE REGLAS:
{REGLAS_PROFESIONALES}
CONTEXTO DE ESCENA: {instruccion_escena}"""
        prompt_usuario = f"""EJEMPLOS:
{EJEMPLOS_ESTILO}
HISTORIAL RECIENTE: {historial_str}
Genera UNA SOLA oracion corta (max {palabras} palabras) sobre la imagen. Aplica las reglas. IMPORTANTE: ¡NO repitas el lugar ni la hora si el historial dice que ya estamos ahí! Termina con punto."""
    p_sistema_utf8 = prompt_sistema.encode('utf-8').decode('utf-8')
    p_usuario_utf8 = prompt_usuario.encode('utf-8').decode('utf-8')

    max_retries = 5
    base_delay = 2.0
    resultado = "Acción en pantalla."
    tokens_spent = 0
    
    user_content = [
        {"type": "text", "text": p_usuario_utf8}
    ]
    if base64_image:
        user_content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}})

    for attempt in range(max_retries):
        try:
            response = openai_client.chat.completions.create(
                model=model_name,
                max_tokens=75,
                temperature=0.3,
                messages=[
                    {"role": "system", "content": p_sistema_utf8},
                    {"role": "user", "content": user_content}
                ]
            )
            resultado = response.choices[0].message.content.strip()
            if hasattr(response, 'usage') and response.usage:
                tokens_spent = getattr(response.usage, 'total_tokens', 0)
            if not tokens_spent:
                tokens_spent = len(p_sistema_utf8.split()) + len(p_usuario_utf8.split()) + len(resultado.split()) + 600
            break
        except Exception as e:
            error_str = str(e).lower()
            transient_signals = ['rate_limit', '429', '503', 'unavailable', 'high demand', 'too many requests', 'resource_exhausted', 'overloaded']
            if any(sig in error_str for sig in transient_signals):
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    print(f"   [Wait] Error temporal ({error_str[:60]}). Backoff {delay:.1f} seg... (Intento {attempt + 1}/{max_retries})")
                    time.sleep(delay)
                    continue
                else:
                    print(f"   [Failover Trigger] Error 429/503 persistente tras {max_retries} intentos en clave de {model_name}.")
                    raise RuntimeError(f"API RateLimit/Quota agotada (429/503 persistente en {model_name}): {e}")

            print(f"   [Error] Error IA ({model_name}): {e}")
            if any(k in error_str for k in ["authentication", "invalid_api_key", "401", "incorrect api key"]):
                raise RuntimeError(f"Clave de API inválida o no autorizada para {model_name} (401). Ingresa tu clave real en el Panel Admin.")
            if any(k in error_str for k in ["insufficient_quota", "quota", "billing"]):
                raise RuntimeError(f"Saldo insuficiente o cuota agotada en tu cuenta de OpenAI/OpenRouter (429). Revisa tu saldo.")
            # Fallback si el modelo falla por formato de imagen o payload
            if base64_image and any(k in error_str for k in ["vision", "image", "unsupported", "payload", "400", "413", "422"]):
                try:
                    print("   [Fallback] Reintentando con texto como fallback...")
                    fb_response = openai_client.chat.completions.create(
                        model=model_name,
                        max_tokens=50,
                        messages=[
                            {"role": "system", "content": p_sistema_utf8},
                            {"role": "user", "content": p_usuario_utf8}
                        ]
                    )
                    resultado = fb_response.choices[0].message.content.strip()
                    tokens_spent = 200
                    break
                except Exception as fb_err:
                    print(f"   [Fallback Error]: {fb_err}")
            break

    try:
        if os.path.exists(frame_path):
            os.remove(frame_path)
    except:
        pass

    if modo == "texto_a_voz":
        clean_res = resultado.strip().strip('"').strip("'").strip(".").strip().upper()
        if clean_res in ["SILENCIO", "NINGUNO", "NO HAY TEXTO", "NO HAY TEXTO VISIBLE", "SIN TEXTO", "NO TEXT", "NO", "NADA"]:
            print(f"   [Fase 1 OCR] Escena {indice_escena}: Sin texto en pantalla. Silencio. (Tokens: {tokens_spent})")
            return "", tokens_spent

    return resultado, tokens_spent

# --- UTILERÍA DE CACHÉ DE AUDIO TTS ---
def obtener_ruta_cache_tts(texto, voz, rate="+0%"):
    import hashlib
    filename = f"tts_{hashlib.md5((texto + voz + rate).encode('utf-8')).hexdigest()}.mp3"
    return os.path.join(CARPETA_AUDIOS, filename)

# --- OPTIMIZACIÓN DE AUDIO PARA COMPATIBILIDAD NATIVA (FIREFOX) ---
def optimizar_mp3_firefox(path_audio):
    temp_ffmpeg = path_audio + ".temp.mp3"
    try:
        cmd_ffmpeg = ["ffmpeg", "-y", "-i", path_audio, "-codec:a", "libmp3lame", "-ar", "44100", temp_ffmpeg]
        res_ffmpeg = subprocess.run(cmd_ffmpeg, capture_output=True, text=True, timeout=8)
        if res_ffmpeg.returncode == 0 and os.path.exists(temp_ffmpeg) and os.path.getsize(temp_ffmpeg) > 0:
            os.replace(temp_ffmpeg, path_audio)
    except Exception as e_ffmpeg:
        print(f"[FFmpeg Warning] No se pudo ejecutar optimización de audio: {e_ffmpeg}")
    finally:
        if os.path.exists(temp_ffmpeg):
            try: os.remove(temp_ffmpeg)
            except: pass

# --- GENERACIÓN DE AUDIO (EDGE TTS) ---
def generar_tts_robusto(texto, voz, path_salida, rate="+0%"):
    if rate:
        rate = str(rate).strip()
    if not rate or rate in ["0%", "0", " 0%"]:
        rate = "+0%"
    elif not (rate.startswith("+") or rate.startswith("-")):
        rate = f"+{rate}"

    if os.path.exists(path_salida) and os.path.getsize(path_salida) > 0:
        optimizar_mp3_firefox(path_salida)
        return True, ""

    os.makedirs(os.path.dirname(path_salida), exist_ok=True)

    async def amain():
        communicate = edge_tts.Communicate(texto, voz, rate=rate)
        await communicate.save(path_salida)

    errores = []

    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(amain())
        loop.close()
        if os.path.exists(path_salida) and os.path.getsize(path_salida) > 0:
            optimizar_mp3_firefox(path_salida)
            return True, ""
    except Exception as e:
        err_msg = f"new_event_loop: {type(e).__name__}: {str(e)}"
        errores.append(err_msg)

    try:
        asyncio.run(amain())
        if os.path.exists(path_salida) and os.path.getsize(path_salida) > 0:
            optimizar_mp3_firefox(path_salida)
            return True, ""
    except Exception as e:
        err_msg = f"asyncio.run: {type(e).__name__}: {str(e)}"
        errores.append(err_msg)

    try:
        cli_rate_arg = f"--rate={rate}" if rate and rate != "+0%" else ""
        cmd = [sys.executable, "-m", "edge_tts", "--text", texto, "--voice", voz, "--write-media", path_salida]
        if cli_rate_arg:
            cmd.append(cli_rate_arg)
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if res.returncode == 0 and os.path.exists(path_salida) and os.path.getsize(path_salida) > 0:
            optimizar_mp3_firefox(path_salida)
            return True, ""
        else:
            err_msg = f"CLI (returncode={res.returncode}): stdout={res.stdout.strip()}, stderr={res.stderr.strip()}"
            errores.append(err_msg)
    except Exception as e:
        err_msg = f"CLI_exception: {type(e).__name__}: {str(e)}"
        errores.append(err_msg)

    return False, " | ".join(errores)

def generar_audio_pro(texto, i, voz_id, proyecto_id=None, rate="+0%"):
    proj_prefix = f"{proyecto_id}_" if proyecto_id else ""
    path_audio = os.path.join(TEMP_DIR, f"ad_{proj_prefix}{i}_{uuid.uuid4().hex}.mp3")
    voice = voz_id if voz_id else "es-MX-JorgeNeural" 
    
    ruta_cache = obtener_ruta_cache_tts(texto, voice, rate)
    if os.path.exists(ruta_cache) and os.path.getsize(ruta_cache) > 0:
        try:
            import shutil
            shutil.copyfile(ruta_cache, path_audio)
            return path_audio
        except Exception as e:
            print(f"[Warning] No se pudo copiar desde caché: {e}")

    exito, _ = generar_tts_robusto(texto, voice, path_audio, rate)
    if exito:
        try:
            import shutil
            shutil.copyfile(path_audio, ruta_cache)
        except:
            pass
        return path_audio
    else:
        print(f"[Error] Error en TTS Edge al generar audio pro.")
        return None

# ==============================================================================
# TAREA CELERY: PROCESAMIENTO CON CONTROL DE CONSUMO Y MODELOS OPENROUTER/OPENAI
# ==============================================================================
@celery_app.task(name='tu_script.procesar_video_task', ignore_result=True)
def procesar_video_task(video_url, api_key, proyecto_id, *args, **kwargs):
    user_email = kwargs.get("user_email") or (args[0] if len(args) > 0 else None)
    uid = kwargs.get("uid") or (args[1] if len(args) > 1 else None)
    role = kwargs.get("role") or (args[2] if len(args) > 2 else "free")
    user_tokens_used = kwargs.get("user_tokens_used") or (args[3] if len(args) > 3 else 0)
    user_tokens_total = kwargs.get("user_tokens_total") or (args[4] if len(args) > 4 else PLAN_FREE_TOKENS)
    selected_voice = kwargs.get("voice") or "es-MX-JorgeNeural"
    modo = kwargs.get("modo") or "audiodescripcion"
    ocr_enabled = kwargs.get("ocr_enabled") if "ocr_enabled" in kwargs else (modo == "texto_a_voz")
    print(f"[Celery] Iniciando Fase 1: proyecto={proyecto_id}, user={user_email}, role={role}")
    guardar_fase1_status(proyecto_id, "processing")
    video_path = os.path.join(TEMP_DIR, f"{proyecto_id}_original.mp4")

    try:
        # Descargar video
        descargar_video(video_url, video_path)

        # 1. Resolver rol estricto
        if user_email and user_email.strip().lower() == ADMIN_EMAIL:
            role = "admin"
        elif role == "admin":
            role = "free"

        # 2. Control de Duración y Minutos Consumidos
        with VideoFileClip(video_path) as v_clip:
            duracion_segundos = v_clip.duration
        duracion_minutos = round(duracion_segundos / 60.0, 2)
        tokens_estimados = int(duracion_minutos * (DEFAULT_VISION_TOKENS_PER_MIN + DEFAULT_TEXT_TOKENS_PER_MIN))

        # Recuperar estado actualizado de minutos y tokens desde Redis / kwargs (respetando extensiones del Admin: 5m, 10m, 15m, 30m, 1h, 2h...)
        cur_tokens_used = max(0, int(user_tokens_used or 0))
        cur_tokens_total = int(user_tokens_total or 0)
        cur_minutes_used = float(kwargs.get("minutes_used") or 0.0)
        default_role_min = PLAN_FREE_MINUTES if role == "free" else (180.0 if role == "premium" else 999999.0)
        kw_min_total = kwargs.get("minutes_total")
        cur_minutes_total = float(kw_min_total) if (kw_min_total is not None and float(kw_min_total) > 0) else default_role_min
        assigned_free_key_name = ""
        assigned_free_key_id = ""
        last_used_key_name = "Ninguna"

        if uid:
            try:
                raw_u = redis_client.get(f"user_data:{uid}")
                if raw_u:
                    u_cached = json.loads(raw_u.decode('utf-8'))
                    cur_tokens_used = int(u_cached.get("tokens_used", cur_tokens_used) or 0)
                    cur_tokens_total = int(u_cached.get("tokens_total", cur_tokens_total) or 0)
                    cur_minutes_used = float(u_cached.get("minutes_used", cur_minutes_used) or 0.0)
                    cur_minutes_total = float(u_cached.get("minutes_total", cur_minutes_total) or cur_minutes_total)
                    assigned_free_key_name = (u_cached.get("assigned_free_key_name") or "").strip()
                    assigned_free_key_id = (u_cached.get("assigned_free_key_id") or "").strip()
                    last_used_key_name = u_cached.get("last_used_key_name", "Ninguna")
            except Exception as e_red:
                print(f"[Redis Cache Warning]: {e_red}")

        # Control de cuota y tope de procesamiento para usuarios Free (15 min = 900s por defecto, o lo asignado por Admin)
        max_free_duration_sec = None
        if role == "free":
            minutos_disponibles = round(cur_minutes_total - cur_minutes_used, 2)
            if minutos_disponibles <= 0.05:
                err_msg = (
                    f"Límite de minutos de video agotado. Has utilizado {cur_minutes_used:.1f} de {cur_minutes_total:.1f} minutos "
                    f"permitidos en tu cuenta gratuita. Para continuar audiodescribiendo más videos, adquiere un plan Pro."
                )
                print(f"[Bloqueo Minutos] {err_msg}")
                guardar_fase1_status(proyecto_id, "quota_exceeded", err_msg)
                return {"status": "quota_exceeded", "message": err_msg}

            max_free_duration_sec = round(minutos_disponibles * 60.0, 2)
            if duracion_segundos > max_free_duration_sec:
                print(
                    f"[Plan Free Trim] Video original de {duracion_segundos:.1f}s excede los {max_free_duration_sec:.1f}s "
                    f"disponibles ({minutos_disponibles:.1f} min). Se procesarán únicamente los primeros {minutos_disponibles:.1f} min."
                )
                duracion_segundos = max_free_duration_sec
                duracion_minutos = round(duracion_segundos / 60.0, 2)
                tokens_estimados = int(duracion_minutos * (DEFAULT_VISION_TOKENS_PER_MIN + DEFAULT_TEXT_TOKENS_PER_MIN))

        # El plan Pro necesita una API key asignada por el administrador (Colaborador usa pool del servidor o OpenAI sin bloqueo)
        if role == "premium" and not api_key:
            err_msg = "Tu plan Pro aún no tiene una API key asignada por el administrador."
            guardar_fase1_status(proyecto_id, "error", err_msg)
            return {"status": "error", "message": err_msg}

        # Recargar claves globales dinámicamente
        recargar_claves_desde_redis()
        http_client = httpx.Client(trust_env=False, timeout=60.0)

        # 3. Preparación del Cliente de IA (Pool con Rotación y Failover para Free y Colaborador sin key dedicada; Key dedicada para Pro/Admin)
        free_keys_pool = []
        active_free_keys = []
        current_free_key_idx = 0
        use_pool_for_task = (role == "free") or (role in ("colaborador", "admin") and (not api_key or not str(api_key).startswith("sk-")) and not OPENAI_API_KEY) or (role == "colaborador" and (not api_key or not str(api_key).startswith("sk-")))

        if use_pool_for_task:
            free_keys_pool = obtener_pool_claves_gratuitas()
            # Ordenar claves: si el usuario tiene una clave asignada específica, ponerla de primera si está activa
            active_free_keys = [k for k in free_keys_pool if k.get("status") == "active"]
            if assigned_free_key_name or assigned_free_key_id:
                assigned_matches = [
                    k for k in active_free_keys 
                    if k.get("name") == assigned_free_key_name or k.get("id") == assigned_free_key_id
                ]
                if assigned_matches:
                    active_free_keys = assigned_matches + [k for k in active_free_keys if k not in assigned_matches]

            if not active_free_keys and not OPENAI_API_KEY:
                err_msg = (
                    "Todas las API keys gratuitas del servidor están suspendidas o agotaron su cuota. "
                    "El administrador debe agregar o reactivar claves en el Panel Admin."
                )
                guardar_fase1_status(proyecto_id, "error", err_msg)
                return {"status": "error", "message": err_msg}

        # 4. Detección de silencios Silero VAD (con filtro estricto de seguridad SOLO para Plan Free; Colaborador no tiene recorte)
        huecos = obtener_huecos_silencio(video_path)
        if role == "free":
            limite_seg = max_free_duration_sec if (max_free_duration_sec and max_free_duration_sec > 0) else (PLAN_FREE_MINUTES * 60.0)
            huecos_filtrados = []
            for ini_h, fin_h in huecos:
                if ini_h >= limite_seg:
                    continue
                fin_recortado = min(fin_h, round(limite_seg, 2))
                if fin_recortado - ini_h >= 0.5:
                    huecos_filtrados.append((ini_h, fin_recortado))
            huecos = huecos_filtrados
        historial_ad = []
        bloques_guion = []
        tokens_reales_acumulados = 0

        for i, (inicio, fin) in enumerate(huecos):
            texto = ""
            tokens_escena = 0

            if use_pool_for_task:
                # Intentar procesar la escena usando el pool de claves con failover automático
                scene_success = False
                while not scene_success and current_free_key_idx < len(active_free_keys):
                    curr_key = active_free_keys[current_free_key_idx]
                    try:
                        ai_client, model_name = crear_cliente_ia_para_clave(curr_key)
                        texto, tokens_escena = analizar_con_openai(
                            ai_client, video_path, inicio, fin, i, historial_ad, model_name=model_name, modo=modo
                        )
                        scene_success = True
                        last_used_key_name = curr_key.get("name", "Clave Gratuita")
                        curr_key["uses_count"] = curr_key.get("uses_count", 0) + 1
                    except Exception as e_ia:
                        err_str = str(e_ia)
                        print(f"[Failover Warning] Escena {i}: Clave '{curr_key.get('name')}' falló: {err_str}")
                        # Marcar clave como suspendida con el motivo del fallo
                        curr_key["status"] = "suspended"
                        curr_key["last_error"] = f"{err_str[:150]} ({datetime.utcnow().strftime('%Y-%m-%d %H:%M')})"
                        # Sincronizar en el pool general y guardar en Redis
                        for pk in free_keys_pool:
                            if pk.get("id") == curr_key.get("id"):
                                pk["status"] = "suspended"
                                pk["last_error"] = curr_key["last_error"]
                        guardar_pool_claves_gratuitas(free_keys_pool)

                        # Avanzar a la siguiente clave activa
                        current_free_key_idx += 1
                        if current_free_key_idx < len(active_free_keys):
                            print(f"[Failover] Rotando a siguiente clave: '{active_free_keys[current_free_key_idx].get('name')}'")
                        else:
                            print("[Failover] Se agotaron las claves activas en el pool.")

                # Si fallaron todas las del pool pero existe OPENAI_API_KEY en servidor, usarla como salvaguarda
                if not scene_success:
                    if OPENAI_API_KEY:
                        print("[Failover Universal] Utilizando OpenAI Server Key como salvamento final.")
                        fb_client = OpenAI(api_key=OPENAI_API_KEY, http_client=http_client)
                        texto, tokens_escena = analizar_con_openai(
                            fb_client, video_path, inicio, fin, i, historial_ad, model_name="gpt-4o-mini", modo=modo
                        )
                        last_used_key_name = "OpenAI Servidor (Salvamento)"
                        scene_success = True
                    else:
                        raise RuntimeError(
                            "Todas las API keys gratuitas del pool fallaron o agotaron su cuota (Error 429/401). "
                            "El administrador debe agregar o reactivar claves en el Panel Admin."
                        )
            else:
                # Rol Premium o Superadmin
                effective_key = api_key or OPENAI_API_KEY
                if not effective_key:
                    raise RuntimeError("No se encontró una API key válida configurada para procesar el video.")

                if effective_key.startswith("sk-or-"):
                    ai_client = OpenAI(
                        base_url=OPENROUTER_BASE_URL,
                        api_key=effective_key,
                        default_headers={"HTTP-Referer": OPENROUTER_REFERER, "X-Title": OPENROUTER_TITLE},
                        http_client=http_client
                    )
                    model_to_use = "openai/gpt-4o-mini"
                else:
                    ai_client = OpenAI(api_key=effective_key, http_client=http_client)
                    model_to_use = "gpt-4o-mini"

                texto, tokens_escena = analizar_con_openai(
                    ai_client, video_path, inicio, fin, i, historial_ad, model_name=model_to_use, ocr_enabled=ocr_enabled, modo=modo
                )
                last_used_key_name = "OpenAI Cuenta Pro" if role == "premium" else "OpenAI Superadmin"

            tokens_reales_acumulados += tokens_escena
            if modo == "texto_a_voz" and not texto:
                # En modo exclusivo Texto a Voz, las escenas sin texto no crean pista de audio
                continue
            historial_ad.append(texto)
            if len(historial_ad) > 6:
                historial_ad.pop(0)

            # Pre-generar TTS con verificación y ajuste de duración para que nunca desborde el intervalo
            voz_default = selected_voice or "es-MX-JorgeNeural"
            if texto:
                espacio_disponible = max(1.0, fin - inicio)
                estimado_seg = len(texto.strip()) / 14.5
                rate_ajustado = "+0%"

                # Si el texto estimado es más largo que el espacio disponible, acelerar dicción
                if estimado_seg > espacio_disponible:
                    boost = min(45, max(10, int(((estimado_seg / espacio_disponible) - 1.0) * 100 + 10)))
                    rate_ajustado = f"+{boost}%"

                ruta_cache = obtener_ruta_cache_tts(texto, voz_default, rate_ajustado)
                generar_tts_robusto(texto, voz_default, ruta_cache, rate=rate_ajustado)
                try:
                    clip_audio = AudioFileClip(ruta_cache)
                    duracion_audio = clip_audio.duration
                    clip_audio.close()
                except Exception:
                    duracion_audio = len(texto) / 15.0

                # Verificación estricta: Si aún con el rate inicial supera el espacio disponible, aumentar velocidad
                if duracion_audio > espacio_disponible * 1.05:
                    boost_extra = min(50, int(((duracion_audio / espacio_disponible) - 1.0) * 100 + 15))
                    rate_ajustado = f"+{boost_extra}%"
                    ruta_cache_rapida = obtener_ruta_cache_tts(texto, voz_default, rate_ajustado)
                    generar_tts_robusto(texto, voz_default, ruta_cache_rapida, rate=rate_ajustado)
                    try:
                        clip_audio2 = AudioFileClip(ruta_cache_rapida)
                        duracion_audio = clip_audio2.duration
                        clip_audio2.close()
                    except Exception:
                        pass

                fin_limite = inicio + duracion_audio + 0.3
                if fin_limite < fin:
                    fin = float(f"{fin_limite:.2f}")

            bloques_guion.append({
                "id": i + 1,
                "start": inicio,
                "end": fin,
                "text": texto,
                "voice": voz_default,
                "audio_url": None
            })

            # Notificar progreso incremental en Redis para visualización en tiempo real en el editor
            progreso_stream = {
                "status": "processing",
                "current_scene": i + 1,
                "total_scenes": len(huecos),
                "percent": int(((i + 1) / max(1, len(huecos))) * 100),
                "bloques": list(bloques_guion),
                "last_added": bloques_guion[-1],
                "last_used_key_name": last_used_key_name
            }
            try:
                redis_client.set(f"fase1_progreso:{proyecto_id}", json.dumps(progreso_stream, ensure_ascii=False), ex=86400)
            except Exception:
                pass

        # 5. Acumular minutos y tokens de video (incluso si luego se borra el proyecto)
        nuevo_tokens_used = cur_tokens_used + tokens_reales_acumulados
        nuevo_minutes_used = round(cur_minutes_used + duracion_minutos, 2)

        if use_pool_for_task and free_keys_pool:
            guardar_pool_claves_gratuitas(free_keys_pool)

        if uid:
            try:
                raw_u = redis_client.get(f"user_data:{uid}")
                u_cached = json.loads(raw_u.decode('utf-8')) if raw_u else {}
                u_cached.update({
                    "uid": uid,
                    "email": user_email or u_cached.get("email", ""),
                    "role": role,
                    "tokens_used": nuevo_tokens_used,
                    "tokens_total": cur_tokens_total,
                    "minutes_used": nuevo_minutes_used,
                    "minutes_total": cur_minutes_total,
                    "last_used_key_name": last_used_key_name,
                    "last_usage_at": int(time.time())
                })
                redis_client.set(f"user_data:{uid}", json.dumps(u_cached), ex=86400 * 30)
                print(f"[Minutos/Tokens] Consumo actualizado para {user_email} ({role}): {nuevo_minutes_used:.2f} min consumidos (+{duracion_minutos:.2f} min), key usada: {last_used_key_name}")
            except Exception as e_tok:
                print(f"[Redis Warning] {e_tok}")

        # Guardar resultado en Redis
        tokens_restantes = max(0, cur_tokens_total - nuevo_tokens_used)
        minutos_restantes = max(0.0, round(cur_minutes_total - nuevo_minutes_used, 2))

        res_payload = {
            "bloques": bloques_guion,
            "tokens_consumed": tokens_reales_acumulados,
            "tokens_used_total": nuevo_tokens_used,
            "tokens_total": cur_tokens_total,
            "tokens_remaining": tokens_restantes,
            "minutes_used": nuevo_minutes_used,
            "minutes_total": cur_minutes_total,
            "minutes_remaining": minutos_restantes,
            "duration_minutes": duracion_minutos,
            "last_used_key_name": last_used_key_name,
            "role": role
        }
        try:
            redis_client.set(f"fase1_resultado:{proyecto_id}", json.dumps(res_payload, ensure_ascii=False), ex=86400)
            # Guardar fase1_progreso completado
            progreso_final = {
                "status": "idle",
                "current_scene": len(bloques_guion),
                "total_scenes": len(bloques_guion),
                "percent": 100,
                "bloques": bloques_guion,
                "tokens_consumed": tokens_reales_acumulados,
                "minutes_used": nuevo_minutes_used,
                "last_used_key_name": last_used_key_name
            }
            redis_client.set(f"fase1_progreso:{proyecto_id}", json.dumps(progreso_final, ensure_ascii=False), ex=86400)
        except Exception as e_red:
            print(f"[Redis Error]: {e_red}")

        guardar_fase1_status(proyecto_id, "idle")
        print(f"[Celery] Tarea Fase 1 completada con éxito para {proyecto_id} ({len(bloques_guion)} bloques, key: {last_used_key_name})")
        return {
            "status": "success",
            "bloques_count": len(bloques_guion),
            "tokens_consumed": tokens_reales_acumulados,
            "minutes_used": nuevo_minutes_used,
            "last_used_key_name": last_used_key_name
        }

    except Exception as e:
        import traceback
        err_msg = str(e)
        traceback.print_exc()
        guardar_fase1_status(proyecto_id, "error", err_msg)
        print(f"[Celery Error] Falló Fase 1 para {proyecto_id}: {err_msg}")
        return {"status": "error", "message": err_msg}
# ==============================================================================
# ENDPOINTS REST: PANEL ADMINISTRADOR Y CONTROL DE NEGOCIO
# ==============================================================================

@app.route('/admin')
def ruta_admin_html():
    """Sirve la vista /admin exclusiva de administración."""
    admin_path = os.path.join(BASE_DIR, "admin.html")
    if os.path.exists(admin_path):
        return send_file(admin_path)
    return jsonify({"status": "error", "message": "admin.html no encontrado"}), 404

@app.route('/api/admin/calculate-profitability', methods=['POST'])
@require_admin
def api_admin_calcular():
    """Algoritmo de cálculo de rentabilidad para margen del 70%."""
    data = request.json or {}
    minutos = float(data.get("minutos", 100))
    costo_por_millon = float(data.get("costo_por_millon", API_COST_PER_MILLION_TOKENS))
    vision_por_min = int(data.get("vision_por_min", DEFAULT_VISION_TOKENS_PER_MIN))
    texto_por_min = int(data.get("texto_por_min", DEFAULT_TEXT_TOKENS_PER_MIN))
    margen_objetivo = float(data.get("margen_objetivo", TARGET_GROSS_MARGIN_PERCENT))

    resultado = calcular_rentabilidad(minutos, costo_por_millon, vision_por_min, texto_por_min, margen_objetivo)
    return jsonify({"status": "success", "data": resultado}), 200

@app.route('/api/admin/user/update', methods=['POST'])
@require_admin
def api_admin_update_user():
    """Actualiza rol, tokens, minutos y api_key de un usuario con validación estricta de seguridad."""
    data = request.json or {}
    uid = data.get("uid")
    target_email = data.get("target_email", "").strip()
    new_role = data.get("role", "free")
    tokens_total = data.get("tokens_total")
    minutes_total = data.get("minutes_total")
    minutes_used = data.get("minutes_used")
    assigned_free_key_name = data.get("assigned_free_key_name", "")
    assigned_free_key_id = data.get("assigned_free_key_id", "")
    api_key = data.get("api_key", "")

    if not uid or not target_email:
        return jsonify({"status": "error", "message": "Faltan parámetros obligatorios (uid, target_email)"}), 400

    # Restricción estricta: Bloquear asignación de 'admin' a cualquier otro correo
    try:
        assert_no_unauthorized_admin(target_email, new_role)
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 403

    effective_role = "admin" if target_email.lower() == ADMIN_EMAIL else new_role
    previous_role = data.get("previous_role")
    if tokens_total is not None:
        effective_total = int(tokens_total)
    elif effective_role in ("admin", "colaborador"):
        effective_total = 999999999
    elif effective_role == "premium":
        effective_total = PLAN_PRO_TOKENS
    else:
        effective_total = PLAN_FREE_TOKENS

    raw_min_total = float(minutes_total) if minutes_total is not None else (
        999999.0 if effective_role in ("admin", "colaborador") else (180.0 if effective_role == "premium" else PLAN_FREE_MINUTES)
    )
    effective_min_total = 999999.0 if effective_role in ("admin", "colaborador") else max(5.0, raw_min_total)

    try:
        raw_u = redis_client.get(f"user_data:{uid}")
        u_data = json.loads(raw_u.decode('utf-8')) if raw_u else {}
        if effective_role == "colaborador" and not previous_role:
            prev_cand = u_data.get("role")
            if prev_cand and prev_cand not in ("colaborador", "admin"):
                previous_role = prev_cand
        u_data.update({
            "uid": uid,
            "email": target_email,
            "role": effective_role,
            "previous_role": previous_role if previous_role else u_data.get("previous_role", "free"),
            "tokens_total": effective_total,
            "minutes_total": effective_min_total,
            "assigned_free_key_name": assigned_free_key_name if assigned_free_key_name is not None else u_data.get("assigned_free_key_name", ""),
            "assigned_free_key_id": assigned_free_key_id if assigned_free_key_id is not None else u_data.get("assigned_free_key_id", ""),
            "api_key": api_key if api_key else u_data.get("api_key", ""),
            "tokens_used": u_data.get("tokens_used", 0),
            "minutes_used": float(minutes_used) if minutes_used is not None else float(u_data.get("minutes_used", 0.0)),
            "last_reset_at": u_data.get("last_reset_at", int(time.time()))
        })
        redis_client.set(f"user_data:{uid}", json.dumps(u_data), ex=86400 * 30)
    except Exception as e:
        print(f"[Redis Warning] {e}")

    return jsonify({
        "status": "success",
        "message": f"Usuario {target_email} actualizado con rol {effective_role}, cuota de {effective_min_total:.1f} min ({effective_total:,} tokens)."
    }), 200

@app.route('/api/admin/user/reset-tokens', methods=['POST'])
@require_admin
def api_admin_reset_tokens():
    """Reinicia a 0 los tokens y minutos consumidos de un usuario para un nuevo ciclo de facturación."""
    data = request.json or {}
    uid = data.get("uid")
    if not uid:
        return jsonify({"status": "error", "message": "Falta parámetro uid"}), 400

    try:
        raw_u = redis_client.get(f"user_data:{uid}")
        if raw_u:
            u_data = json.loads(raw_u.decode('utf-8'))
            u_data["tokens_used"] = 0
            u_data["minutes_used"] = 0.0
            u_data["last_reset_at"] = int(time.time())
            redis_client.set(f"user_data:{uid}", json.dumps(u_data), ex=86400 * 30)
    except Exception as e:
        print(f"[Redis Warning] {e}")

    return jsonify({"status": "success", "message": "Contador de minutos y tokens reiniciado a 0 exitosamente."}), 200

def construir_planes_publicos():
    """Devuelve los planes con su equivalencia real en minutos y margen."""
    pro = calcular_rentabilidad(PLAN_PRO_MINUTES)
    custom = calcular_rentabilidad(PLAN_CUSTOM_MINUTES)

    def margen_real(precio, costo):
        return round(((precio - costo) / precio) * 100.0, 1) if precio > 0 else 0

    return {
        "free": {
            "nombre": "Gratis",
            "precio_usd": 0,
            "tokens": PLAN_FREE_TOKENS,
            "minutos_estimados": round(PLAN_FREE_TOKENS / float(DEFAULT_VISION_TOKENS_PER_MIN + DEFAULT_TEXT_TOKENS_PER_MIN), 2),
            "modelo": OPENROUTER_FREE_MODEL,
            "usa_api_key_openai": False
        },
        "pro": {
            "nombre": "Pro",
            "precio_usd": PLAN_PRO_PRICE_USD,
            "tokens": PLAN_PRO_TOKENS,
            "minutos": PLAN_PRO_MINUTES,
            "costo_api_usd": pro["costo_api_usd"],
            "ganancia_bruta_usd": round(PLAN_PRO_PRICE_USD - pro["costo_api_usd"], 2),
            "margen_bruto_porcentaje": margen_real(PLAN_PRO_PRICE_USD, pro["costo_api_usd"]),
            "precio_minimo_50_margen_usd": pro["precio_min_sugerido_usd"],
            "precio_por_minuto_usd": round(PLAN_PRO_PRICE_USD / PLAN_PRO_MINUTES, 4),
            "costo_por_minuto_usd": pro["costo_por_minuto_usd"],
            "minutos_extra_precio_usd": PLAN_OVERAGE_PRICE_PER_MIN
        },
        "custom": {
            "nombre": "Empresarial",
            "precio_desde_usd": PLAN_CUSTOM_PRICE_USD,
            "tokens": PLAN_CUSTOM_TOKENS,
            "minutos": PLAN_CUSTOM_MINUTES,
            "costo_api_usd": custom["costo_api_usd"],
            "ganancia_bruta_usd": round(PLAN_CUSTOM_PRICE_USD - custom["costo_api_usd"], 2),
            "margen_bruto_porcentaje": margen_real(PLAN_CUSTOM_PRICE_USD, custom["costo_api_usd"])
        },
        "supuestos": {
            "vision_tokens_por_min": DEFAULT_VISION_TOKENS_PER_MIN,
            "texto_tokens_por_min": DEFAULT_TEXT_TOKENS_PER_MIN,
            "tokens_por_min": DEFAULT_VISION_TOKENS_PER_MIN + DEFAULT_TEXT_TOKENS_PER_MIN,
            "costo_por_millon_tokens_usd": API_COST_PER_MILLION_TOKENS,
            "margen_objetivo_porcentaje": TARGET_GROSS_MARGIN_PERCENT
        }
    }



# ==============================================================================
# ENDPOINTS REST: POOL DE CLAVES GRATUITAS Y GESTIÓN
# ==============================================================================
@app.route('/api/admin/free-keys', methods=['GET'])
@require_admin
def api_admin_get_free_keys():
    pool = obtener_pool_claves_gratuitas()
    return jsonify({
        "status": "success",
        "keys": pool
    }), 200

@app.route('/api/admin/free-keys', methods=['POST'])
@require_admin
def api_admin_post_free_keys():
    data = request.json or {}
    action = data.get("action", "add")
    pool = obtener_pool_claves_gratuitas()

    if action == "sync":
        new_keys = data.get("keys", [])
        if isinstance(new_keys, list):
            for k in new_keys:
                k_mod = (k.get("model") or "").strip()
                if not k_mod or k_mod == "gemini-3.5-flash-lite" or "gemini" in k_mod.lower():
                    k["model"] = "gemini-3.5-flash-lite"
                    k["base_url"] = "https://generativelanguage.googleapis.com/v1beta/openai/"
            pool = new_keys
            guardar_pool_claves_gratuitas(pool)
            return jsonify({"status": "success", "message": f"{len(pool)} claves sincronizadas con éxito.", "keys": pool}), 200

    elif action == "add":
        name = (data.get("name") or "").strip()
        key = (data.get("api_key") or "").strip()
        model = (data.get("model") or "gemini-3.5-flash-lite").strip()
        base_url = (data.get("base_url") or "https://generativelanguage.googleapis.com/v1beta/openai/").strip()

        if not name or not key:
            return jsonify({"status": "error", "message": "El nombre y la Clave de API son obligatorios."}), 400

        # Para cualquier clave registrada con modelo gemini-3.5-flash-lite, fija estrictamente su base_url y model
        if model == "gemini-3.5-flash-lite" or "gemini" in model.lower():
            base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
            model = "gemini-3.5-flash-lite"

        new_entry = {
            "id": uuid.uuid4().hex[:8],
            "name": name,
            "api_key": key,
            "model": model,
            "base_url": base_url,
            "status": "active",
            "uses_count": 0,
            "last_error": None,
            "created_at": int(time.time())
        }
        pool.append(new_entry)
        guardar_pool_claves_gratuitas(pool)
        return jsonify({"status": "success", "message": f"Clave '{name}' añadida con éxito ({model}).", "key": new_entry, "keys": pool}), 201

    elif action == "toggle_status":
        key_id = data.get("id")
        target_status = data.get("status")
        found = False
        for k in pool:
            if k.get("id") == key_id or k.get("name") == key_id:
                k["status"] = target_status or ("suspended" if k.get("status") == "active" else "active")
                if k["status"] == "active":
                    k["last_error"] = None
                found = True
                break
        if found:
            guardar_pool_claves_gratuitas(pool)
            return jsonify({"status": "success", "message": "Estado de la clave actualizado.", "keys": pool}), 200
        return jsonify({"status": "error", "message": "Clave no encontrada."}), 404

    elif action == "delete":
        key_id = data.get("id")
        pool = [k for k in pool if k.get("id") != key_id and k.get("name") != key_id]
        guardar_pool_claves_gratuitas(pool)
        return jsonify({"status": "success", "message": "Clave eliminada del pool.", "keys": pool}), 200

    elif action == "test":
        key_val = (data.get("api_key") or "").strip()
        key_id = data.get("id")
        key_name = (data.get("name") or "").strip()
        model = (data.get("model") or "").strip()
        base_url = (data.get("base_url") or "").strip()

        if not key_val and key_id:
            for k in pool:
                if k.get("id") == key_id or k.get("name") == key_id:
                    key_val = k.get("api_key", "")
                    key_name = k.get("name", "")
                    model = k.get("model", model)
                    base_url = k.get("base_url", base_url)
                    break

        if not key_val:
            return jsonify({"status": "error", "message": "No se proporcionó API key para probar."}), 400

        resolved_url, resolved_model = resolver_config_clave(key_val, key_name, model=model, base_url=base_url)

        headers = {}
        if "openrouter" in resolved_url or key_val.startswith("sk-or-"):
            headers = {"HTTP-Referer": OPENROUTER_REFERER, "X-Title": OPENROUTER_TITLE}

        try:
            t_client = OpenAI(
                base_url=resolved_url,
                api_key=key_val,
                default_headers=headers if headers else None,
                http_client=httpx.Client(trust_env=False, timeout=15.0)
            )
            resp = t_client.chat.completions.create(
                model=resolved_model,
                max_tokens=10,
                messages=[{"role": "user", "content": "Hola, prueba rapida de conexion."}]
            )
            res_text = resp.choices[0].message.content.strip() if resp.choices else "OK"
            return jsonify({"status": "success", "message": f"Conexión exitosa con el modelo {resolved_model}: {res_text[:60]}", "model": resolved_model}), 200
        except Exception as te:
            return jsonify({"status": "error", "message": f"Fallo al conectar con la API ({resolved_model}): {str(te)}"}), 400

    return jsonify({"status": "error", "message": f"Acción desconocida: {action}"}), 400

@app.route('/api/admin/keys', methods=['GET', 'POST'])
@require_admin
def api_admin_keys():
    """Permite al Superadministrador consultar y actualizar las API keys del servidor dinámicamente."""
    global OPENAI_API_KEY, OPENROUTER_API_KEY, OPENROUTER_FREE_MODEL

    if request.method == 'POST':
        data = request.json or {}
        new_openai = (data.get("openai_api_key") or "").strip()
        new_or = (data.get("openrouter_api_key") or "").strip()
        new_model = (data.get("free_model") or "").strip()

        if "openai_api_key" in data:
            new_openai = (data.get("openai_api_key") or "").strip()
            if new_openai and "test-key" not in new_openai:
                OPENAI_API_KEY = new_openai
                try:
                    redis_client.set("config:openai_api_key", new_openai)
                except Exception as e:
                    print(f"[Redis Warning] {e}")
            else:
                OPENAI_API_KEY = ""
                try:
                    redis_client.delete("config:openai_api_key")
                except Exception as e:
                    print(f"[Redis Warning] {e}")

        if new_or:
            OPENROUTER_API_KEY = new_or
            try:
                redis_client.set("config:openrouter_api_key", new_or)
            except Exception as e:
                print(f"[Redis Warning] {e}")

        if new_model:
            OPENROUTER_FREE_MODEL = new_model
            try:
                redis_client.set("config:openrouter_free_model", new_model)
            except Exception as e:
                print(f"[Redis Warning] {e}")

        return jsonify({
            "status": "success",
            "message": "Claves de IA guardadas y activadas con éxito en el servidor.",
            "has_openai_key": bool(OPENAI_API_KEY),
            "has_openrouter_key": bool(OPENROUTER_API_KEY),
            "free_model": OPENROUTER_FREE_MODEL
        }), 200

    # GET
    recargar_claves_desde_redis()
    openai_preview = f"sk-...{OPENAI_API_KEY[-4:]}" if len(OPENAI_API_KEY) > 8 else ("Configurada" if OPENAI_API_KEY else "")
    or_preview = f"sk-or-...{OPENROUTER_API_KEY[-4:]}" if len(OPENROUTER_API_KEY) > 8 else ("Configurada" if OPENROUTER_API_KEY else "")

    return jsonify({
        "status": "success",
        "has_openai_key": bool(OPENAI_API_KEY),
        "openai_preview": openai_preview,
        "has_openrouter_key": bool(OPENROUTER_API_KEY),
        "openrouter_preview": or_preview,
        "free_model": OPENROUTER_FREE_MODEL
    }), 200

@app.route('/api/plans', methods=['GET'])
def api_planes_publicos():
    """Planes públicos con tokens, minutos y margen. Sin datos sensibles."""
    return jsonify({"status": "success", "planes": construir_planes_publicos()}), 200

@app.route('/api/admin/config', methods=['GET'])
def api_admin_config():
    """Configuración pública y parámetros de la plataforma."""
    return jsonify({
        "status": "success",
        "admin_email": ADMIN_EMAIL,
        "free_model": OPENROUTER_FREE_MODEL,
        "fallback_model": OPENROUTER_FALLBACK_MODEL,
        "tokens_per_min": {
            "text": DEFAULT_TEXT_TOKENS_PER_MIN,
            "vision": DEFAULT_VISION_TOKENS_PER_MIN
        },
        "target_margin": TARGET_GROSS_MARGIN_PERCENT,
        "api_cost_per_million": API_COST_PER_MILLION_TOKENS,
        "planes": construir_planes_publicos()
    }), 200

# ==============================================================================
# ENDPOINTS REST: PROCESAMIENTO MULTIMEDIA Y PIPELINE
# ==============================================================================

def obtener_api_key_servidor(uid, role):
    """
    Resuelve la API key en el servidor con respaldo en Redis.
    - Superadmin: OPENAI_API_KEY del servidor (o de Redis config:openai_api_key).
    - Free: OPENROUTER_API_KEY del servidor (o de Redis config:openrouter_api_key).
    - Pro: Clave individual del usuario; si no tiene, usa la OPENAI_API_KEY del servidor.
    """
    global OPENAI_API_KEY, OPENROUTER_API_KEY
    recargar_claves_desde_redis()

    if role == "free":
        if OPENROUTER_API_KEY:
            return OPENROUTER_API_KEY
        if uid:
            try:
                raw_u = redis_client.get(f"user_data:{uid}")
                if raw_u:
                    u_data = json.loads(raw_u.decode("utf-8"))
                    key = (u_data.get("api_key") or "").strip()
                    if key and key.startswith("sk-or-"):
                        return key
            except Exception:
                pass
        return ""

    if role == "admin":
        if OPENAI_API_KEY:
            return OPENAI_API_KEY
        if uid:
            try:
                raw_u = redis_client.get(f"user_data:{uid}")
                if raw_u:
                    u_data = json.loads(raw_u.decode("utf-8"))
                    key = (u_data.get("api_key") or "").strip()
                    if key:
                        return key
            except Exception:
                pass
        return ""

    if role == "colaborador":
        if uid:
            try:
                raw_u = redis_client.get(f"user_data:{uid}")
                if raw_u:
                    u_data = json.loads(raw_u.decode("utf-8"))
                    key = (u_data.get("api_key") or "").strip()
                    if key:
                        return key
            except Exception:
                pass
        if OPENAI_API_KEY:
            return OPENAI_API_KEY
        if OPENROUTER_API_KEY:
            return OPENROUTER_API_KEY
        return ""

    # Rol Pro (premium)
    if uid:
        try:
            raw_u = redis_client.get(f"user_data:{uid}")
            if raw_u:
                u_data = json.loads(raw_u.decode("utf-8"))
                key = (u_data.get("api_key") or "").strip()
                if key:
                    return key
        except Exception as e:
            print(f"[API Key Warning] No se pudo leer la clave de {uid}: {e}")

    if OPENAI_API_KEY:
        return OPENAI_API_KEY

    return ""

@app.route('/procesar-fase1', methods=['POST'])
def api_fase1():
    try:
        data = request.json or {}
        minutes_used = float(data.get("minutes_used", 0.0))
        minutes_total = float(data.get("minutes_total", PLAN_FREE_MINUTES))
        video_url = data.get("video_url")
        proyecto_id = data.get("proyecto_id")
        uid = data.get("uid")
        user_email = data.get("user_email")
        role = data.get("role", "free")
        tokens_used = int(data.get("tokens_used", 0))
        tokens_total = int(data.get("tokens_total", PLAN_FREE_TOKENS))

        if not video_url or not proyecto_id:
            return jsonify({"status": "error", "message": "Faltan parámetros obligatorios: video_url, proyecto_id"}), 400

        # Garantizar rol de superadministrador si coincide el correo
        if user_email and user_email.strip().lower() == ADMIN_EMAIL:
            role = "admin"
        elif role == "admin":
            role = "free"

        # Resolver clave del servidor, permitiendo clave del administrador si viene en la petición
        client_key = (data.get("api_key") or "").strip()
        api_key = ""
        if role == "admin":
            if client_key and client_key.startswith("sk-"):
                api_key = client_key
                # Sincronizar de inmediato en Redis y memoria del servidor
                try:
                    redis_client.set("config:openai_api_key", client_key)
                    global OPENAI_API_KEY
                    OPENAI_API_KEY = client_key
                    print("[API Key] Clave de Superadmin sincronizada en Redis.")
                except Exception as e_red:
                    print(f"[Redis Warning] {e_red}")
            else:
                api_key = obtener_api_key_servidor(uid, role)
        else:
            api_key = obtener_api_key_servidor(uid, role)
            if not api_key and client_key and client_key.startswith("sk-"):
                api_key = client_key

        if role == "premium" and not api_key:
            msg = ("Tu plan Pro aún no tiene una API key asignada. "
                   "El administrador debe asignarla desde el panel de administración antes de procesar videos.")
            guardar_fase1_status(proyecto_id, "error", msg)
            return jsonify({"status": "error", "message": msg}), 400

        if role == "admin" and not api_key:
            free_pool_chk = [k for k in obtener_pool_claves_gratuitas() if k.get("status") == "active"]
            if free_pool_chk:
                api_key = "admin_pool"
            else:
                msg = "El servidor no tiene configurada la OPENAI_API_KEY ni claves en el pool. Como Superadmin, puedes ingresarla desde el Panel de Administrador (Configuración IA)."
                guardar_fase1_status(proyecto_id, "error", msg)
                return jsonify({"status": "error", "message": msg}), 400

        if role == "colaborador":
            if not api_key:
                api_key = "colaborador_pool"
            cur_min_u = minutes_used
            cur_min_t = 999999.0
        elif role == "free":
            if not api_key:
                api_key = "free_user"
            # Verificar si ya alcanzó su límite de minutos
            cur_min_u = minutes_used
            cur_min_t = minutes_total if minutes_total > 0 else PLAN_FREE_MINUTES
            if uid:
                try:
                    raw_u = redis_client.get(f"user_data:{uid}")
                    if raw_u:
                        u_chk = json.loads(raw_u.decode('utf-8'))
                        cur_min_u = float(u_chk.get("minutes_used", cur_min_u) or 0.0)
                        cur_min_t = float(u_chk.get("minutes_total", cur_min_t) or PLAN_FREE_MINUTES)
                except Exception:
                    pass
            if cur_min_u >= cur_min_t:
                msg = f"Has alcanzado tu límite de {cur_min_t:.1f} minutos de video permitidos en la versión gratuita. Actualiza a Pro para audiodescribir más videos."
                guardar_fase1_status(proyecto_id, "quota_exceeded", msg)
                return jsonify({"status": "quota_exceeded", "message": msg}), 400
        else:
            cur_min_u = minutes_used
            cur_min_t = minutes_total

        print(f"[Info] Encolando Fase 1: proyecto={proyecto_id}, email={user_email}, role={role}")
        guardar_fase1_status(proyecto_id, "processing")

        # Validar que CELERY_BROKER_URL esté inyectada en Runtime (sin caer a localhost:6379 en producción)
        if not BROKER_CONFIGURED:
            env_seen = ", ".join(inspeccionar_env_redis()) or "ninguna"
            msg_cfg = (
                "CELERY_BROKER_URL no llegó al contenedor SERVIDOR_WEB_TECH en tiempo de ejecución (Runtime). "
                f"Variables Redis/Celery/Coolify detectadas: [{env_seen}]. "
                "En Coolify > SERVIDOR_WEB_TECH > Environment Variables asegúrate de guardarla en Production (no Preview), "
                "con 'Available at Runtime' activado, y pulsa Redeploy."
            )
            print(f"[Error Crítico Config] {msg_cfg}", flush=True)
            guardar_fase1_status(proyecto_id, "error", msg_cfg)
            raise RuntimeError(msg_cfg)

        # Encolar tarea en Celery (Valkey/Redis) sin cerrar celery_app ni tocar el result backend
        enqueued = False
        last_celery_err = None
        selected_voice = data.get("voice", "es-MX-JorgeNeural")
        modo = data.get("modo", "audiodescripcion")
        ocr_enabled = bool(data.get("ocr_enabled", modo == "texto_a_voz"))

        for attempt in range(2):
            try:
                procesar_video_task.apply_async(
                    args=[video_url, api_key, proyecto_id, user_email, uid, role, tokens_used, tokens_total],
                    kwargs={
                        "voice": selected_voice,
                        "ocr_enabled": ocr_enabled,
                        "modo": modo,
                        "minutes_used": cur_min_u,
                        "minutes_total": cur_min_t
                    },
                    ignore_result=True
                )
                enqueued = True
                break
            except Exception as e_cel:
                last_celery_err = f"{type(e_cel).__name__}: {str(e_cel)}"
                print(f"[Celery Enqueue Error] Intento {attempt + 1} hacia {enmascarar_broker_url(broker_url)}: {last_celery_err}", flush=True)
                time.sleep(0.5)

        if not enqueued:
            safe_err = (last_celery_err or "Error desconocido")
            for u_cand in (broker_url, result_backend_url):
                if u_cand and "://" in u_cand and "@" in u_cand:
                    secret_part = u_cand.split("://", 1)[1].split("@", 1)[0]
                    if secret_part:
                        safe_err = safe_err.replace(secret_part, "***")
            guardar_fase1_status(proyecto_id, "error", f"Fallo al encolar en Celery: {safe_err}")
            raise RuntimeError(
                f"No se pudo encolar la tarea en Celery ({enmascarar_broker_url(broker_url)}): {safe_err}"
            )

        return jsonify({
            "status": "processing",
            "message": "El análisis ha comenzado de fondo.",
            "role": role,
            "proyecto_id": proyecto_id
        }), 202

    except Exception as e:
        import traceback
        err_msg = f"{type(e).__name__}: {str(e)}"
        print(f"[Error en /procesar-fase1] {err_msg}")
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error interno en el servidor: {err_msg}"}), 500

@app.route('/fase1-progreso', methods=['GET'])
def api_fase1_progreso():
    """Retorna el progreso en tiempo real de la Fase 1 con los bloques generados hasta el momento."""
    proyecto_id = request.args.get("proyecto_id")
    if not proyecto_id:
        return jsonify({"status": "error", "message": "Falta proyecto_id"}), 400

    try:
        raw = redis_client.get(f"fase1_progreso:{proyecto_id}")
        if raw:
            return jsonify(json.loads(raw.decode('utf-8'))), 200

        # Si aún no hay progreso en Redis, checar fase1_status
        raw_st = redis_client.get(f"fase1_status:{proyecto_id}")
        if raw_st:
            st = json.loads(raw_st.decode('utf-8'))
            return jsonify({
                "status": st.get("status", "processing"),
                "current_scene": 0,
                "total_scenes": 0,
                "percent": 0,
                "bloques": []
            }), 200

        return jsonify({"status": "processing", "current_scene": 0, "total_scenes": 0, "percent": 0, "bloques": []}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/fase1-status', methods=['GET'])
def api_fase1_status():
    proyecto_id = request.args.get("proyecto_id")
    if not proyecto_id:
        return jsonify({"status": "error", "message": "Falta el parámetro proyecto_id"}), 400
    
    status, error_msg = obtener_fase1_status(proyecto_id)
    return jsonify({"status": status, "error": error_msg}), 200

@app.route('/fase1-resultado', methods=['GET'])
def api_fase1_resultado():
    proyecto_id = request.args.get("proyecto_id")
    if not proyecto_id:
        return jsonify({"status": "error", "message": "Falta el parámetro proyecto_id"}), 400

    try:
        val = redis_client.get(f"fase1_resultado:{proyecto_id}")
        if not val:
            return jsonify({"status": "error", "message": "Resultado no disponible o aún en proceso."}), 404
        data = json.loads(val.decode('utf-8'))
        return jsonify(data), 200
    except Exception as e:
        return jsonify({"status": "error", "message": f"Error al leer resultado de Redis: {str(e)}"}), 500

@app.route('/fase1-start', methods=['POST'])
def api_fase1_start():
    data = request.json or {}
    proyecto_id = data.get("proyecto_id")
    if proyecto_id:
        guardar_fase1_status(proyecto_id, "processing")
    return jsonify({"status": "processing"}), 202

@app.route('/api/tts', methods=['GET'])
def api_tts():
    texto = request.args.get("text", "").strip()
    voz = request.args.get("voice", "es-MX-JorgeNeural").strip()
    rate = request.args.get("rate", "+0%").strip()
    if not rate or rate in ["0%", "0", " 0%"]:
        rate = "+0%"
    elif not (rate.startswith("+") or rate.startswith("-")):
        rate = f"+{rate}" 

    if not texto:
        return "Texto no proporcionado", 400

    ruta_cache = obtener_ruta_cache_tts(texto, voz, rate)
    if os.path.exists(ruta_cache) and os.path.getsize(ruta_cache) > 0:
        optimizar_mp3_firefox(ruta_cache)
        return send_file(ruta_cache, mimetype="audio/mpeg")

    path_audio = os.path.join(TEMP_DIR, f"tts_{uuid.uuid4().hex}.mp3")
    exito, errores = generar_tts_robusto(texto, voz, path_audio, rate)
    if not exito:
        return f"Error al generar síntesis de voz edge-tts: {errores}", 500
            
    return send_file(path_audio, mimetype="audio/mpeg")

@app.route('/renderizar-audio-fase2', methods=['POST'])
def api_renderizar_audio_fase2():
    """
    Renderiza una pista MP3 que contiene únicamente la audiodescripción y sus silencios
    sincronizados con la edición actual del editor.
    """
    data = request.json or {}
    video_url = str(data.get("video_url") or "").strip()
    proyecto_id = str(data.get("proyecto_id") or "").strip()
    bloques_editados = data.get("bloques") if isinstance(data.get("bloques"), list) else []
    try:
        ad_volume = max(0.0, min(2.0, float(data.get("ad_volume", 1.0))))
    except (TypeError, ValueError):
        ad_volume = 1.0

    if not video_url or not proyecto_id:
        return jsonify({"status": "error", "message": "Faltan parámetros obligatorios: video_url, proyecto_id"}), 400

    safe_pid = _sanitizar_project_id(proyecto_id)
    export_id = uuid.uuid4().hex
    video_path = os.path.join(TEMP_DIR, f"{safe_pid}_{export_id}_audio_source.mp4")
    ruta_wav = os.path.join(TEMP_DIR, f"{safe_pid}_{export_id}_audio.wav")
    ruta_mezcla_mp3 = os.path.join(TEMP_DIR, f"{safe_pid}_{export_id}_audiodescripcion.mp3")
    rutas_archivos_ad = []
    pistas_ad = []
    video_original = None
    pista_base_silencio = None
    audio_final = None
    response = None

    try:
        descargar_video(video_url, video_path)

        video_original = VideoFileClip(video_path)
        duracion_total = float(video_original.duration or 0)

        bloques_validos = [
            bloque for bloque in bloques_editados
            if isinstance(bloque, dict) and str(bloque.get("text") or "").strip()
        ]
        if not bloques_validos:
            return jsonify({"status": "error", "message": "No hay bloques de audiodescripción para renderizar."}), 400

        for i, bloque in enumerate(bloques_validos):
            texto = str(bloque.get("text") or "").strip()
            inicio_clip = max(0.0, float(bloque.get("start", 0) or 0))
            voz_id = str(bloque.get("voice") or "es-MX-JorgeNeural")
            rate = str(bloque.get("rate") or "+0%").strip()

            path_audio = generar_audio_pro(texto, i, voz_id, proyecto_id=safe_pid, rate=rate)
            if not path_audio or not os.path.exists(path_audio):
                continue

            rutas_archivos_ad.append(path_audio)
            ad_clip = AudioFileClip(path_audio)
            if ad_volume != 1.0:
                ad_clip = ad_clip.volumex(ad_volume)
            ad_clip = ad_clip.set_start(inicio_clip)
            pistas_ad.append(ad_clip)

        if not pistas_ad:
            return jsonify({"status": "error", "message": "No hay pistas de audiodescripción para renderizar."}), 400
        if duracion_total <= 0:
            duracion_total = max(float(b.get("end", 0) or 0) for b in bloques_validos)
        if duracion_total <= 0:
            return jsonify({"status": "error", "message": "No se pudo determinar la duración de la audiodescripción."}), 400

        def generar_silencio_digital(t):
            if isinstance(t, np.ndarray):
                return np.zeros((len(t), 2))
            return np.zeros(2)

        pista_base_silencio = AudioClip(generar_silencio_digital, duration=duracion_total)
        pista_base_silencio.fps = 44100
        audio_final = CompositeAudioClip([pista_base_silencio] + pistas_ad)
        audio_final.duration = duracion_total
        audio_final.fps = 44100
        audio_final.write_audiofile(ruta_wav, fps=44100, codec="pcm_s16le", verbose=False, logger=None)

        resultado_ffmpeg = subprocess.run(
            [
                "ffmpeg", "-y", "-i", ruta_wav,
                "-vn", "-acodec", "libmp3lame", "-b:a", "128k", "-ar", "44100",
                ruta_mezcla_mp3
            ],
            capture_output=True,
            text=True,
            timeout=600
        )
        if resultado_ffmpeg.returncode != 0 or not os.path.exists(ruta_mezcla_mp3) or os.path.getsize(ruta_mezcla_mp3) < 500:
            raise RuntimeError(f"No se pudo codificar el MP3 de audiodescripción: {resultado_ffmpeg.stderr[-300:]}")

        response = send_file(
            ruta_mezcla_mp3,
            as_attachment=True,
            download_name=f"audiodescripcion_{safe_pid}.mp3",
            mimetype="audio/mpeg"
        )
        def limpiar_mp3_exportado():
            if os.path.exists(ruta_mezcla_mp3):
                try:
                    os.remove(ruta_mezcla_mp3)
                except OSError as cleanup_error:
                    print(f"[Render Audio Warning] No se pudo limpiar {ruta_mezcla_mp3}: {cleanup_error}", flush=True)

        response.call_on_close(limpiar_mp3_exportado)
        return response

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al renderizar audio: {str(e)}"}), 500
    finally:
        for clip in [audio_final, pista_base_silencio] + pistas_ad:
            if clip is not None:
                try:
                    clip.close()
                except Exception as close_error:
                    print(f"[Render Audio Warning] No se pudo cerrar pista temporal: {close_error}", flush=True)
        if video_original is not None:
            try:
                video_original.close()
            except Exception as close_error:
                print(f"[Render Audio Warning] No se pudo cerrar el video temporal: {close_error}", flush=True)
        for path in [video_path, ruta_wav] + rutas_archivos_ad:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError as cleanup_error:
                    print(f"[Render Audio Warning] No se pudo limpiar {path}: {cleanup_error}", flush=True)
        if os.path.exists(ruta_mezcla_mp3) and response is None:
            try:
                os.remove(ruta_mezcla_mp3)
            except OSError as cleanup_error:
                print(f"[Render Audio Warning] No se pudo limpiar {ruta_mezcla_mp3}: {cleanup_error}", flush=True)

@app.route('/renderizar-fase2', methods=['POST'])
def api_fase2():
    data = request.json or {}
    video_url = data.get("video_url")
    proyecto_id = data.get("proyecto_id")
    bloques_editados = data.get("bloques")
    try:
        ad_volume = max(0.0, min(2.0, float(data.get("ad_volume", 1.0))))
    except (TypeError, ValueError):
        ad_volume = 1.0

    if not video_url or not proyecto_id or not bloques_editados:
        return jsonify({"status": "error", "message": "Faltan parámetros obligatorios: video_url, proyecto_id, bloques"}), 400

    video_path = os.path.join(TEMP_DIR, f"{proyecto_id}_original.mp4")
    
    try:
        if not os.path.exists(video_path):
            descargar_video(video_url, video_path)

        video_original = VideoFileClip(video_path)
        audio_original = video_original.audio
        pistas_ad = []
        rutas_archivos_ad = []
        ruta_mezcla_mp3 = os.path.join(TEMP_DIR, f"{proyecto_id}_mezcla_ad_final.mp3")

        for i, bloque in enumerate(bloques_editados):
            texto = bloque.get("text", "").strip()
            inicio_clip = float(bloque.get("start", 0))
            voz_id = bloque.get("voice", "es-MX-JorgeNeural")
            rate = bloque.get("rate", "+0%").strip()

            if not texto:
                continue

            path_audio = generar_audio_pro(texto, i, voz_id, proyecto_id=proyecto_id, rate=rate)
            if not path_audio:
                continue

            rutas_archivos_ad.append(path_audio)
            ad_clip = AudioFileClip(path_audio)
            ad_clip = ad_clip.set_start(inicio_clip)
            pistas_ad.append(ad_clip)

        if not pistas_ad:
            audio_final = audio_original
        else:
            audio_tracks = []
            if audio_original is not None:
                audio_tracks.append(audio_original)
            audio_tracks.extend([a.volumex(ad_volume) for a in pistas_ad])
            
            if audio_tracks:
                audio_final = CompositeAudioClip(audio_tracks)
                audio_final.duration = video_original.duration
            else:
                audio_final = None

        video_final = video_original.set_audio(audio_final) if audio_final else video_original
        output_path = os.path.join(TEMP_DIR, f"{proyecto_id}_AD_PRO.mp4")

        try:
            video_final.write_videofile(
                output_path,
                codec="h264_nvenc",
                audio_codec="aac",
                preset="fast",
                verbose=False,
                logger=None
            )
        except Exception as e_gpu:
            print(f"[Warning] GPU NVENC falló ({e_gpu}). Usando CPU (libx264)...")
            video_final.write_videofile(
                output_path,
                codec="libx264",
                audio_codec="aac",
                preset="fast",
                verbose=False,
                logger=None
            )

        try:
            audio_final.write_audiofile(ruta_mezcla_mp3, verbose=False, logger=None)
        except Exception as e_audio:
            print(f"[Warning] No se pudo exportar la mezcla mp3: {e_audio}")

        video_original.close()
        for a in pistas_ad:
            try:
                a.close()
            except:
                pass

        for path_a in rutas_archivos_ad:
            try:
                if os.path.exists(path_a):
                    os.remove(path_a)
            except Exception as e_del:
                print(f"[Warning] No se pudo eliminar audio temporal {path_a}: {e_del}")

        return jsonify({
            "status": "success",
            "proyecto_id": proyecto_id,
            "bloques_procesados": len(pistas_ad)
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/descargar-audio', methods=['GET'])
def descargar_audio():
    proyecto_id = request.args.get("proyecto_id")
    if not proyecto_id:
        return jsonify({"status": "error", "message": "Falta el parámetro proyecto_id"}), 400

    ruta_mp3 = os.path.join(TEMP_DIR, f"{proyecto_id}_mezcla_ad_final.mp3")
    if not os.path.exists(ruta_mp3):
        return jsonify({"status": "error", "message": "No hay mezcla de audio disponible para este proyecto. Renderiza primero."}), 404
    return send_file(ruta_mp3, as_attachment=True, download_name="audiodescripcion_final.mp3", mimetype="audio/mpeg")

def optimizar_video_web(input_path, max_duracion_seg=None):
    """
    Optimización web automática con FFmpeg:
    - Recorte opcional (-t max_duracion_seg, ej. 900s = 15 min para Plan Free) para no gastar CPU ni disco en metraje excedente
    - Escala adaptativa: máx 1280px de ancho (720p HD), respetando relación de aspecto y orientación
    - Compresión H.264 ultra rápida (preset ultrafast, CRF 26, maxrate 2500k)
    - Audio AAC 128k estéreo
    - Bandera +faststart (mueve el átomo moov al inicio para reproducción inmediata sin buffering)
    - Elimina el video original pesado para ahorrar espacio en disco
    """
    temp_opt = input_path + ".web_opt.mp4"
    try:
        cmd = [
            "ffmpeg", "-y",
            "-i", input_path,
        ]
        if max_duracion_seg is not None and float(max_duracion_seg) > 0:
            cmd.extend(["-t", str(int(math.ceil(float(max_duracion_seg))))])
        cmd.extend([
            "-vf", "scale='min(1280,iw)':-2",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "26",
            "-maxrate", "2500k",
            "-bufsize", "4000k",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "44100",
            "-movflags", "+faststart",
            temp_opt
        ])
        trim_info = f" (recortando a primeros {int(math.ceil(float(max_duracion_seg)))}s)" if (max_duracion_seg and float(max_duracion_seg) > 0) else ""
        print(f"[Optimizador Video] Iniciando compresión web de {input_path}{trim_info}...")
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if res.returncode == 0 and os.path.exists(temp_opt) and os.path.getsize(temp_opt) > 1000:
            orig_size = os.path.getsize(input_path)
            new_size = os.path.getsize(temp_opt)
            # Eliminar el archivo original pesado (el usuario no requiere conservarlo)
            try:
                os.remove(input_path)
            except Exception as e_del:
                print(f"[Optimizador Video Warning] No se pudo borrar video original: {e_del}")
            # Reemplazar con la versión optimizada
            os.replace(temp_opt, input_path)
            print(f"[Optimizador Video] Video optimizado con éxito: de {orig_size / (1024*1024):.1f}MB a {new_size / (1024*1024):.1f}MB ({((1 - new_size/orig_size)*100):.1f}% reducción)")
            return True
        else:
            print(f"[Optimizador Video Error] FFmpeg falló (código {res.returncode}): {res.stderr[-300:]}")
            if os.path.exists(temp_opt):
                try: os.remove(temp_opt)
                except: pass
            return False
    except Exception as e:
        print(f"[Optimizador Video Excepción]: {e}")
        if os.path.exists(temp_opt):
            try: os.remove(temp_opt)
            except: pass
        return False

@app.route('/api/upload-video', methods=['POST', 'OPTIONS'])
def api_upload_video():
    """
    Subida robusta de videos por fragmentos (Chunked Upload).
    Permite subir videos de CUALQUIER tamaño y duración (15 min, 1 hora, 500MB, 1GB+) sin límites de servicios externos.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        file_obj = request.files.get('file')
        if not file_obj:
            return jsonify({"status": "error", "message": "No se recibió archivo de video"}), 400

        upload_id = request.form.get('upload_id')
        if not upload_id:
            upload_id = 'vid_' + str(int(time.time())) + '_' + uuid.uuid4().hex[:8]

        # Sanitizar upload_id para seguridad
        upload_id = re.sub(r'[^a-zA-Z0-9_\-]', '', upload_id)

        chunk_index = int(request.form.get('chunk_index', 0))
        total_chunks = int(request.form.get('total_chunks', 1))
        orig_filename = request.form.get('filename', 'video.mp4')
        _, ext = os.path.splitext(orig_filename)
        ext = ext.lower() if ext else '.mp4'
        if not ext.startswith('.'):
            ext = '.' + ext

        os.makedirs(CATALOGO_VIDEOS_DIR, exist_ok=True)
        part_file = os.path.join(CATALOGO_VIDEOS_DIR, f"{upload_id}.part")
        final_filename = f"{upload_id}{ext}"
        final_file = os.path.join(CATALOGO_VIDEOS_DIR, final_filename)

        # Si es el primer fragmento, crear/truncar archivo temporal; si es subsiguiente, agregar (append)
        mode = "wb" if chunk_index == 0 else "ab"
        with open(part_file, mode) as f:
            file_obj.save(f)

        # Si se completaron todos los fragmentos, ensamblar y optimizar archivo final
        if chunk_index >= total_chunks - 1:
            if os.path.exists(final_file):
                try: os.remove(final_file)
                except Exception: pass
            os.rename(part_file, final_file)

            # Resolver recorte máximo de duración para usuarios Free (900s = 15 min por defecto, o cuota restante asignada por Admin)
            upload_role = (request.form.get('role') or '').strip().lower()
            upload_uid = (request.form.get('uid') or '').strip()
            raw_max_dur = request.form.get('max_duration_sec')
            max_dur_seg = None

            if upload_role == 'free':
                free_limit_min = PLAN_FREE_MINUTES
                free_used_min = 0.0
                has_redis_user = False
                if upload_uid:
                    try:
                        raw_u = redis_client.get(f"user_data:{upload_uid}")
                        if raw_u:
                            u_d = json.loads(raw_u.decode('utf-8'))
                            free_limit_min = float(u_d.get("minutes_total", free_limit_min) or PLAN_FREE_MINUTES)
                            free_used_min = float(u_d.get("minutes_used", 0.0) or 0.0)
                            has_redis_user = True
                    except Exception:
                        pass
                server_avail_sec = max(60, int(math.ceil(max(0.0, free_limit_min - free_used_min) * 60.0)))
                if raw_max_dur:
                    try:
                        client_req_sec = max(60, min(12 * 3600, int(math.ceil(float(raw_max_dur)))))
                        max_dur_seg = server_avail_sec if has_redis_user else client_req_sec
                    except (TypeError, ValueError):
                        max_dur_seg = server_avail_sec
                else:
                    max_dur_seg = server_avail_sec

            # Optimización web automática: reduce videos pesados, recorta excedente en Free (-t 900), aplica FastStart y elimina el original
            optimizar_video_web(final_file, max_duracion_seg=max_dur_seg)

            final_size = os.path.getsize(final_file)
            video_url = f"{PUBLIC_API_URL}/videos/{final_filename}"
            print(f"[Upload Video] Video final ensamblado y optimizado: {final_filename} ({final_size} bytes)")

            return jsonify({
                "status": "success",
                "completed": True,
                "secure_url": video_url,
                "video_url": video_url,
                "filename": final_filename,
                "size": final_size
            }), 200

        return jsonify({
            "status": "success",
            "completed": False,
            "chunk_index": chunk_index,
            "total_chunks": total_chunks,
            "upload_id": upload_id
        }), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al procesar fragmento de video: {str(e)}"}), 500

@app.route('/videos/<path:filename>', methods=['GET', 'HEAD', 'OPTIONS'])
def serve_video_stream(filename):
    """
    Transmisión de video con soporte nativo de HTTP 206 Partial Content (Byte-Range requests).
    Permite reproducción inmediata, streaming y salto instantáneo a cualquier segundo en el editor.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, HEAD, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    safe_name = os.path.basename(filename)
    source_dir = TEMP_DIR
    for candidate_dir in (CATALOGO_VIDEOS_DIR, CATALOGO_DIR, TEMP_DIR):
        if os.path.exists(os.path.join(candidate_dir, safe_name)):
            source_dir = candidate_dir
            break
    resp = send_from_directory(source_dir, safe_name, conditional=True)
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Expose-Headers'] = 'Content-Range, Content-Length, Accept-Ranges'
    resp.headers['Accept-Ranges'] = 'bytes'
    return resp


# ==============================================================================
# FLUJO DE PUBLICACIÓN AL CATÁLOGO (SOLO AUDIO MP3 96K + PORTADA WEBP EN /app/catalogo)
# ==============================================================================
import firebase_admin
from firebase_admin import credentials as fb_credentials, auth as fb_auth, firestore as fb_firestore
from google.oauth2 import id_token as google_id_token, service_account as google_service_account
from google.auth.transport import requests as google_auth_requests

_FIREBASE_ADMIN_HAS_CREDS = False
_FIREBASE_DB_CLIENT = None
_FIREBASE_SA_CREDS = None
_FIREBASE_PRIVILEGED_APP = None
_GOOGLE_AUTH_REQ = google_auth_requests.Request()

_FIRESTORE_OAUTH_SCOPES = [
    "https://www.googleapis.com/auth/datastore",
    "https://www.googleapis.com/auth/cloud-platform",
]

class ServiceAccountNotConfiguredError(RuntimeError):
    """Se lanza cuando una operación privilegiada requiere Firebase Admin SDK / Service Account y no está configurada."""
    pass

def _parsear_service_account_raw(raw_str):
    """Convierte JSON crudo, JSON entrecomillado o Base64 de una Service Account en dict válido con saltos de línea normalizados."""
    if not raw_str:
        return None
    s = str(raw_str).strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        s = s[1:-1].strip()
    if not s.startswith("{"):
        s = base64.b64decode(s).decode("utf-8").strip()
    sa_dict = json.loads(s)
    if not isinstance(sa_dict, dict) or sa_dict.get("type") != "service_account" or not sa_dict.get("private_key"):
        raise ValueError("El contenido JSON no corresponde a una Service Account válida de Firebase / Google Cloud.")
    # Normalizar saltos de línea escapados (muy frecuente al pegar variables de una sola línea en Coolify)
    if "\\n" in sa_dict["private_key"]:
        sa_dict["private_key"] = sa_dict["private_key"].replace("\\n", "\n")
    return sa_dict

def _descubrir_service_account_dict():
    """
    Busca las credenciales de la Service Account de Firebase en:
    1. Variables de entorno (tolerando espacios invisibles en Coolify):
       FIREBASE_SERVICE_ACCOUNT_JSON, FIREBASE_SERVICE_ACCOUNT, FIREBASE_ADMIN_CREDENTIALS,
       GOOGLE_APPLICATION_CREDENTIALS_JSON, SERVICE_ACCOUNT_JSON
    2. Ruta de archivo en GOOGLE_APPLICATION_CREDENTIALS
    3. Volumen persistente /app/catalogo/serviceAccountKey.json o BASE_DIR/serviceAccountKey.json
    4. Valkey / Redis (clave config:firebase_service_account_json)
    """
    normalized_env = {}
    for raw_k, raw_v in os.environ.items():
        clean_k = re.sub(r'[\s\u200b\ufeff\xa0]+', '', raw_k).upper()
        if raw_v and str(raw_v).strip() and clean_k not in normalized_env:
            normalized_env[clean_k] = str(raw_v).strip()

    for env_key in (
        "FIREBASE_SERVICE_ACCOUNT_JSON",
        "FIREBASE_SERVICE_ACCOUNT",
        "FIREBASE_ADMIN_CREDENTIALS",
        "GOOGLE_APPLICATION_CREDENTIALS_JSON",
        "SERVICE_ACCOUNT_JSON",
    ):
        candidate = normalized_env.get(env_key)
        if candidate:
            try:
                return _parsear_service_account_raw(candidate), f"env:{env_key}"
            except Exception as e_env:
                print(f"[Firebase Admin Warning] No se pudo parsear {env_key}: {e_env}", flush=True)

    gac_path = normalized_env.get("GOOGLE_APPLICATION_CREDENTIALS") or ""
    file_candidates = [
        (gac_path, "env:GOOGLE_APPLICATION_CREDENTIALS"),
        (os.path.join(CATALOGO_DIR, "serviceAccountKey.json"), "volume:serviceAccountKey.json"),
        (os.path.join(BASE_DIR, "serviceAccountKey.json"), "local:serviceAccountKey.json"),
    ]
    for f_path, label in file_candidates:
        if f_path and os.path.exists(f_path) and os.path.getsize(f_path) > 50:
            try:
                with open(f_path, "r", encoding="utf-8") as f_in:
                    return _parsear_service_account_raw(f_in.read()), label
            except Exception as e_f:
                print(f"[Firebase Admin Warning] Error leyendo {label} ({f_path}): {e_f}", flush=True)

    try:
        raw_redis = redis_client.get("config:firebase_service_account_json")
        if raw_redis:
            return _parsear_service_account_raw(raw_redis.decode("utf-8")), "redis:config:firebase_service_account_json"
    except Exception as e_rd:
        print(f"[Firebase Admin Warning] No se pudo consultar Redis para Service Account: {e_rd}", flush=True)

    return None, ""

def _inicializar_firebase_admin(force_reload=False):
    """
    Inicializa Firebase Admin SDK y las credenciales OAuth2 de la Service Account para audescai-tech.
    Permite recarga en caliente (force_reload=True) si la Service Account se añade en volumen o Redis.
    """
    global _FIREBASE_ADMIN_HAS_CREDS, _FIREBASE_DB_CLIENT, _FIREBASE_SA_CREDS, _FIREBASE_PRIVILEGED_APP
    if _FIREBASE_ADMIN_HAS_CREDS and _FIREBASE_DB_CLIENT is not None and not force_reload:
        return True

    sa_dict, sa_source = _descubrir_service_account_dict()
    try:
        if sa_dict:
            project_id_eff = sa_dict.get("project_id") or FIREBASE_PROJECT_ID
            _FIREBASE_SA_CREDS = google_service_account.Credentials.from_service_account_info(
                sa_dict,
                scopes=_FIRESTORE_OAUTH_SCOPES
            )
            cred = fb_credentials.Certificate(sa_dict)
            if not firebase_admin._apps:
                _FIREBASE_PRIVILEGED_APP = firebase_admin.initialize_app(cred, {"projectId": project_id_eff})
            else:
                if "privileged_admin" in firebase_admin._apps:
                    try:
                        firebase_admin.delete_app(firebase_admin.get_app("privileged_admin"))
                    except Exception:
                        pass
                _FIREBASE_PRIVILEGED_APP = firebase_admin.initialize_app(
                    cred,
                    {"projectId": project_id_eff},
                    name="privileged_admin"
                )
            _FIREBASE_DB_CLIENT = fb_firestore.client(app=_FIREBASE_PRIVILEGED_APP)
            _FIREBASE_ADMIN_HAS_CREDS = True
            print(f"[Firebase Admin] Inicializado con Service Account ({sa_source}) para '{project_id_eff}'.", flush=True)
            return True

        if not firebase_admin._apps:
            firebase_admin.initialize_app(options={"projectId": FIREBASE_PROJECT_ID})
        _FIREBASE_ADMIN_HAS_CREDS = False
        if not force_reload:
            print(
                f"[Firebase Admin] Inicializado sin Service Account para '{FIREBASE_PROJECT_ID}'. "
                "Configura FIREBASE_SERVICE_ACCOUNT_JSON en Coolify para escritura privilegiada en Firestore.",
                flush=True
            )
        return False
    except Exception as e_fb:
        print(f"[Firebase Admin Warning] Error al inicializar firebase_admin: {e_fb}", flush=True)
        return False

_inicializar_firebase_admin()

def _obtener_service_account_access_token():
    """Obtiene un Access Token OAuth2 válido de la Service Account para llamadas REST privilegiadas a Firestore."""
    global _FIREBASE_SA_CREDS
    if not _FIREBASE_ADMIN_HAS_CREDS or _FIREBASE_SA_CREDS is None:
        _inicializar_firebase_admin(force_reload=True)
    if _FIREBASE_SA_CREDS is None:
        return ""
    if not _FIREBASE_SA_CREDS.valid or not _FIREBASE_SA_CREDS.token:
        _FIREBASE_SA_CREDS.refresh(_GOOGLE_AUTH_REQ)
    return _FIREBASE_SA_CREDS.token or ""

def _asegurar_credenciales_admin_sdk():
    """Garantiza que Firebase Admin SDK o el token OAuth2 de la Service Account estén activos."""
    if not _FIREBASE_ADMIN_HAS_CREDS or (_FIREBASE_DB_CLIENT is None and _FIREBASE_SA_CREDS is None):
        _inicializar_firebase_admin(force_reload=True)
    if not _FIREBASE_ADMIN_HAS_CREDS:
        print(
            "[Firebase Admin CRITICAL] Falta configurar FIREBASE_SERVICE_ACCOUNT_JSON en SERVIDOR_WEB_TECH (Coolify) "
            "o guardar /app/catalogo/serviceAccountKey.json para escribir en catalogo_peliculas con privilegios de Admin SDK.",
            flush=True
        )
        raise ServiceAccountNotConfiguredError(
            "El servicio de recepción de películas está terminando de configurarse. Por favor inténtalo de nuevo en unos minutos."
        )

def verificar_token_firebase_request():
    """
    Extrae y verifica criptográficamente el Firebase ID Token del header Authorization: Bearer <token>.
    Retorna dict con uid, email, email_verified, raw_token o lanza ValueError/PermissionError.
    """
    auth_header = (request.headers.get("Authorization") or "").strip()
    token = ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif request.headers.get("X-Firebase-Token"):
        token = request.headers.get("X-Firebase-Token").strip()
    elif request.is_json and isinstance(request.json, dict) and request.json.get("id_token"):
        token = str(request.json.get("id_token")).strip()
    elif request.form and request.form.get("id_token"):
        token = str(request.form.get("id_token")).strip()

    if not token:
        raise PermissionError("Falta token de autenticación Firebase (Authorization: Bearer <idToken>).")

    decoded = None
    try:
        decoded = fb_auth.verify_id_token(token)
    except Exception:
        decoded = google_id_token.verify_firebase_token(token, _GOOGLE_AUTH_REQ, audience=FIREBASE_PROJECT_ID)

    if not decoded:
        raise PermissionError("Token de Firebase inválido o expirado.")

    uid = decoded.get("uid") or decoded.get("user_id") or decoded.get("sub")
    email = (decoded.get("email") or "").strip().lower()
    email_verified = bool(decoded.get("email_verified", False))
    if not uid:
        raise PermissionError("El token de Firebase no contiene un UID válido.")

    return {
        "uid": uid,
        "email": email,
        "email_verified": email_verified,
        "raw_token": token
    }

def _py_to_firestore_val(val):
    if val == "__SERVER_TIMESTAMP__":
        return {"timestampValue": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")}
    if val is None:
        return {"nullValue": None}
    if isinstance(val, bool):
        return {"booleanValue": val}
    if isinstance(val, int):
        return {"integerValue": str(val)}
    if isinstance(val, float):
        return {"doubleValue": val}
    if isinstance(val, str):
        return {"stringValue": val}
    if isinstance(val, list):
        return {"arrayValue": {"values": [_py_to_firestore_val(x) for x in val]}}
    if isinstance(val, dict):
        return {"mapValue": {"fields": {str(k): _py_to_firestore_val(v) for k, v in val.items()}}}
    return {"stringValue": str(val)}

def _firestore_val_to_py(fval):
    if not isinstance(fval, dict):
        return None
    if "stringValue" in fval:
        return fval["stringValue"]
    if "booleanValue" in fval:
        return bool(fval["booleanValue"])
    if "integerValue" in fval:
        try:
            return int(fval["integerValue"])
        except Exception:
            return 0
    if "doubleValue" in fval:
        try:
            return float(fval["doubleValue"])
        except Exception:
            return 0.0
    if "timestampValue" in fval:
        return fval["timestampValue"]
    if "nullValue" in fval:
        return None
    if "arrayValue" in fval:
        vals = fval.get("arrayValue", {}).get("values", [])
        return [_firestore_val_to_py(v) for v in vals]
    if "mapValue" in fval:
        flds = fval.get("mapValue", {}).get("fields", {})
        return {k: _firestore_val_to_py(v) for k, v in flds.items()}
    return None

def _firestore_rest_patch(doc_path, data_dict, access_or_id_token):
    """Ejecuta PATCH parcial (merge) contra Firestore REST v1 usando un OAuth2 Access Token o Bearer token."""
    doc_path = doc_path.strip("/")
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{doc_path}"
    params = [("updateMask.fieldPaths", k) for k in data_dict.keys()]
    body = {"fields": {k: _py_to_firestore_val(v) for k, v in data_dict.items()}}
    headers = {"Authorization": f"Bearer {access_or_id_token}", "Content-Type": "application/json"}

    with httpx.Client(trust_env=False, timeout=20.0) as client:
        resp = client.patch(url, params=params, json=body, headers=headers)
        if resp.status_code >= 400:
            raise RuntimeError(f"Firestore REST error ({resp.status_code}) en {doc_path}: {resp.text[:300]}")
    return True

def _firestore_rest_document_name(doc_path):
    return f"projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{doc_path.strip('/')}"

def _firestore_rest_get_raw_doc(doc_path, bearer_token):
    doc_path = doc_path.strip("/")
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{doc_path}"
    headers = {"Authorization": f"Bearer {bearer_token}"}
    with httpx.Client(trust_env=False, timeout=20.0) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise RuntimeError(f"Firestore GET error ({resp.status_code}) en {doc_path}: {resp.text[:300]}")
        return resp.json()

def _firestore_rest_list_raw_collection(collection_path, bearer_token):
    collection_path = collection_path.strip("/")
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{collection_path}"
    headers = {"Authorization": f"Bearer {bearer_token}"}
    params = {"pageSize": 300}
    documents = []

    with httpx.Client(trust_env=False, timeout=30.0) as client:
        while True:
            resp = client.get(url, params=params, headers=headers)
            if resp.status_code == 404:
                return documents
            if resp.status_code >= 400:
                raise RuntimeError(f"Firestore LIST error ({resp.status_code}) en {collection_path}: {resp.text[:300]}")
            payload = resp.json()
            documents.extend(payload.get("documents", []))
            next_page_token = payload.get("nextPageToken")
            if not next_page_token:
                return documents
            params["pageToken"] = next_page_token

def _firestore_rest_commit(writes, bearer_token):
    if not writes:
        return True
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents:commit"
    headers = {"Authorization": f"Bearer {bearer_token}", "Content-Type": "application/json"}
    with httpx.Client(trust_env=False, timeout=60.0) as client:
        resp = client.post(url, json={"writes": writes}, headers=headers)
        if resp.status_code >= 400:
            raise RuntimeError(f"Firestore COMMIT error ({resp.status_code}): {resp.text[:400]}")
    return True

def firestore_admin_upsert_doc(doc_path, data_dict):
    """
    Crea o actualiza (merge) un documento en Firestore EXCLUSIVAMENTE con privilegios de servidor:
    1. Instancia autenticada de Firebase Admin SDK (_FIREBASE_DB_CLIENT).
    2. Respaldo REST v1 usando un Access Token OAuth2 de la Service Account (NUNCA usa el idToken del usuario/colaborador).
    """
    doc_path = doc_path.strip("/")
    _asegurar_credenciales_admin_sdk()

    if _FIREBASE_DB_CLIENT is not None:
        try:
            sdk_data = {}
            for k, v in data_dict.items():
                sdk_data[k] = fb_firestore.SERVER_TIMESTAMP if v == "__SERVER_TIMESTAMP__" else v
            _FIREBASE_DB_CLIENT.document(doc_path).set(sdk_data, merge=True)
            return True
        except Exception as e_sdk:
            print(f"[Firebase Admin SDK Warning] Falló escritura gRPC en {doc_path}, intentando OAuth2 Service Account REST: {e_sdk}", flush=True)

    sa_oauth_token = _obtener_service_account_access_token()
    if not sa_oauth_token:
        raise ServiceAccountNotConfiguredError(
            "El servicio de recepción de películas requiere credenciales de servidor activas."
        )
    return _firestore_rest_patch(doc_path, data_dict, sa_oauth_token)

def firestore_upsert_doc(doc_path, data_dict, bearer_token=None):
    """
    Crea o actualiza parcialmente (merge) un documento en Firestore (audescai-tech).
    Prioriza Firebase Admin SDK / OAuth2 de Service Account; si no está configurada, usa bearer_token (solo válido para Superadmin o recursos propios).
    """
    doc_path = doc_path.strip("/")
    if not _FIREBASE_ADMIN_HAS_CREDS:
        _inicializar_firebase_admin(force_reload=True)

    if _FIREBASE_ADMIN_HAS_CREDS:
        return firestore_admin_upsert_doc(doc_path, data_dict)

    if not bearer_token:
        raise RuntimeError("Se requiere Service Account en servidor o Bearer token válido para escribir en Firestore.")

    return _firestore_rest_patch(doc_path, data_dict, bearer_token)

def firestore_get_doc(doc_path, bearer_token=None):
    """Lee un documento de Firestore devolviendo dict Python o None si no existe."""
    doc_path = doc_path.strip("/")
    if not _FIREBASE_ADMIN_HAS_CREDS:
        _inicializar_firebase_admin(force_reload=True)

    if _FIREBASE_ADMIN_HAS_CREDS and _FIREBASE_DB_CLIENT is not None:
        try:
            snap = _FIREBASE_DB_CLIENT.document(doc_path).get()
            return snap.to_dict() if snap.exists else None
        except Exception as e_sdk_get:
            print(f"[Firebase Admin SDK GET Warning] {doc_path}: {e_sdk_get}", flush=True)

    effective_token = (_obtener_service_account_access_token() if _FIREBASE_ADMIN_HAS_CREDS else "") or bearer_token
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{doc_path}"
    headers = {"Authorization": f"Bearer {effective_token}"} if effective_token else {}
    with httpx.Client(trust_env=False, timeout=15.0) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise RuntimeError(f"Firestore GET error ({resp.status_code}) en {doc_path}: {resp.text[:250]}")
        doc_json = resp.json()
        fields = doc_json.get("fields", {})
        return {k: _firestore_val_to_py(v) for k, v in fields.items()}

def firestore_list_collection(collection_path, bearer_token=None):
    """Lista los documentos de una colección o subcolección en Firestore."""
    collection_path = collection_path.strip("/")
    if not _FIREBASE_ADMIN_HAS_CREDS:
        _inicializar_firebase_admin(force_reload=True)

    if _FIREBASE_ADMIN_HAS_CREDS and _FIREBASE_DB_CLIENT is not None:
        try:
            snaps = _FIREBASE_DB_CLIENT.collection(collection_path).stream()
            out = []
            for s in snaps:
                d = s.to_dict() or {}
                d.setdefault("id", s.id)
                out.append(d)
            return out
        except Exception as e_sdk_ls:
            print(f"[Firebase Admin SDK LIST Warning] {collection_path}: {e_sdk_ls}", flush=True)

    effective_token = (_obtener_service_account_access_token() if _FIREBASE_ADMIN_HAS_CREDS else "") or bearer_token
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{collection_path}?pageSize=300"
    headers = {"Authorization": f"Bearer {effective_token}"} if effective_token else {}
    with httpx.Client(trust_env=False, timeout=20.0) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code == 404:
            return []
        if resp.status_code >= 400:
            raise RuntimeError(f"Firestore LIST error ({resp.status_code}) en {collection_path}: {resp.text[:250]}")
        docs = resp.json().get("documents", [])
        out = []
        for d in docs:
            doc_id = d.get("name", "").rsplit("/", 1)[-1]
            parsed = {k: _firestore_val_to_py(v) for k, v in d.get("fields", {}).items()}
            parsed.setdefault("id", doc_id)
            out.append(parsed)
        return out

def firestore_delete_doc(doc_path, bearer_token=None):
    """Elimina un documento en Firestore."""
    doc_path = doc_path.strip("/")
    if not _FIREBASE_ADMIN_HAS_CREDS:
        _inicializar_firebase_admin(force_reload=True)

    if _FIREBASE_ADMIN_HAS_CREDS and _FIREBASE_DB_CLIENT is not None:
        try:
            _FIREBASE_DB_CLIENT.document(doc_path).delete()
            return True
        except Exception as e_sdk_del:
            print(f"[Firebase Admin SDK DELETE Warning] {doc_path}: {e_sdk_del}", flush=True)

    effective_token = (_obtener_service_account_access_token() if _FIREBASE_ADMIN_HAS_CREDS else "") or bearer_token
    if not effective_token:
        raise RuntimeError("Se requiere Service Account o Bearer token válido para eliminar en Firestore.")
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/{doc_path}"
    headers = {"Authorization": f"Bearer {effective_token}"}
    with httpx.Client(trust_env=False, timeout=15.0) as client:
        resp = client.delete(url, headers=headers)
        if resp.status_code not in (200, 204, 404):
            raise RuntimeError(f"Firestore DELETE error ({resp.status_code}) en {doc_path}: {resp.text[:250]}")
    return True

@app.route('/api/admin/firebase-service-account', methods=['GET', 'POST', 'OPTIONS'])
def api_admin_firebase_service_account():
    """
    Permite al Administrador verificar el estado o cargar la Service Account JSON de Firebase
    persistida en el servidor y en Redis para activar Firebase Admin SDK en caliente sin redeploy.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para realizar esta acción."}), 403

        if request.method == 'GET':
            _inicializar_firebase_admin(force_reload=False)
            return jsonify({
                "status": "success",
                "configured": bool(_FIREBASE_ADMIN_HAS_CREDS),
                "project_id": FIREBASE_PROJECT_ID
            }), 200

        raw_input = ""
        if request.files and request.files.get("file"):
            raw_input = request.files["file"].read().decode("utf-8")
        elif request.is_json and isinstance(request.json, dict):
            val = request.json.get("service_account_json") or request.json
            raw_input = json.dumps(val) if isinstance(val, dict) else str(val)
        elif request.form and request.form.get("service_account_json"):
            raw_input = request.form.get("service_account_json")

        sa_dict = _parsear_service_account_raw(raw_input)
        clean_json = json.dumps(sa_dict, ensure_ascii=False)

        # Persistir en volumen y en Valkey/Redis para persistencia entre redeploys y contenedores
        sa_vol_path = os.path.join(CATALOGO_DIR, "serviceAccountKey.json")
        os.makedirs(CATALOGO_DIR, exist_ok=True)
        with open(sa_vol_path, "w", encoding="utf-8") as f_sa:
            f_sa.write(clean_json)
        try:
            os.chmod(sa_vol_path, 0o600)
        except Exception:
            pass
        try:
            redis_client.set("config:firebase_service_account_json", clean_json)
        except Exception as e_rd:
            print(f"[Firebase Admin] Aviso guardando Service Account en Redis: {e_rd}", flush=True)

        ok = _inicializar_firebase_admin(force_reload=True)
        return jsonify({
            "status": "success" if ok else "error",
            "configured": bool(ok),
            "client_email": sa_dict.get("client_email", ""),
            "message": "Credenciales de servidor activadas correctamente." if ok else "No se pudo inicializar la credencial."
        }), (200 if ok else 500)
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        return jsonify({"status": "error", "message": f"Credencial no válida: {str(e)}"}), 400

def _sanitizar_project_id(project_id):
    clean = re.sub(r'[^a-zA-Z0-9_\-]', '', str(project_id or ''))
    if not clean:
        raise ValueError("project_id inválido.")
    return clean

def detectar_duracion_segundos(media_path):
    """Detecta con precisión la duración en segundos de cualquier archivo .mp3, .wav o .mp4."""
    if not media_path or not os.path.exists(media_path):
        return 0.0
    try:
        cmd_probe = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            media_path
        ]
        res_p = subprocess.run(cmd_probe, capture_output=True, text=True, timeout=12)
        if res_p.returncode == 0 and res_p.stdout.strip():
            val = float(res_p.stdout.strip())
            if val > 0 and math.isfinite(val):
                return round(val, 2)
    except Exception:
        pass
    try:
        _, ext = os.path.splitext(media_path.lower())
        if ext in (".mp4", ".mkv", ".mov", ".webm"):
            with VideoFileClip(media_path) as vc:
                return round(float(vc.duration or 0.0), 2)
        else:
            with AudioFileClip(media_path) as ac:
                return round(float(ac.duration or 0.0), 2)
    except Exception:
        return 0.0

def formatear_duracion_humana_catalogo(segundos):
    """Formatea segundos a texto legible para el catálogo público (ej. '1 h 42 min', '12 min', '45 s')."""
    try:
        seg = float(segundos or 0.0)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(seg) or seg <= 0:
        return ""
    total = int(round(seg))
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    if h > 0:
        return f"{h} h {m} min" if m > 0 else f"{h} h"
    if m > 0:
        if m < 10 and s > 0:
            return f"{m} min {s:02d} s"
        return f"{m} min"
    return f"{max(1, s)} s"

def obtener_rol_efectivo_usuario(uid, email, bearer_token=None):
    """Obtiene el rol verificado del usuario desde Firestore (con respaldo en Redis)."""
    if email and str(email).strip().lower() == ADMIN_EMAIL:
        return "admin"
    if uid:
        try:
            u_doc = firestore_get_doc(f"usuarios/{uid}", bearer_token=bearer_token)
            if u_doc and u_doc.get("role"):
                r = str(u_doc.get("role")).strip().lower()
                if r != "admin":
                    return r
        except Exception:
            pass
        try:
            raw_u = redis_client.get(f"user_data:{uid}")
            if raw_u:
                u_cached = json.loads(raw_u.decode("utf-8"))
                r = str(u_cached.get("role") or "free").strip().lower()
                if r != "admin":
                    return r
        except Exception:
            pass
    return "free"

def _resolver_video_local_proyecto(safe_pid, video_url):
    """Busca si el video del proyecto ya existe en /app/catalogo/videos, /app/catalogo o TEMP_DIR."""
    candidates = []
    if video_url:
        for marker in ("/videos/", "/api/catalogo/media/"):
            if marker in video_url:
                fname = os.path.basename(video_url.split(marker)[-1].split("?")[0])
                if fname:
                    candidates.extend([
                        os.path.join(CATALOGO_VIDEOS_DIR, fname),
                        os.path.join(CATALOGO_DIR, fname),
                        os.path.join(TEMP_DIR, fname),
                    ])
    candidates.extend([
        os.path.join(CATALOGO_VIDEOS_DIR, f"{safe_pid}_original.mp4"),
        os.path.join(TEMP_DIR, f"{safe_pid}_original.mp4"),
    ])
    for c in candidates:
        if c and os.path.exists(c) and os.path.getsize(c) > 1000:
            return c
    return ""

def convertir_audio_a_mp3_catalogo(src_path, dest_mp3_path, bitrate="128k"):
    """Convierte cualquier pista (.wav, .mp3, .mp4) a MP3 limpio en /app/catalogo."""
    os.makedirs(os.path.dirname(dest_mp3_path), exist_ok=True)
    temp_mp3 = dest_mp3_path + ".tmp.mp3"
    cmd = [
        "ffmpeg", "-y",
        "-i", src_path,
        "-vn",
        "-acodec", "libmp3lame",
        "-b:a", bitrate,
        "-ar", "44100",
        temp_mp3
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if res.returncode != 0 or not os.path.exists(temp_mp3) or os.path.getsize(temp_mp3) < 400:
        raise RuntimeError(f"FFmpeg falló al convertir audio a MP3: {res.stderr[-300:]}")
    os.replace(temp_mp3, dest_mp3_path)
    return detectar_duracion_segundos(dest_mp3_path)

def generar_mp4_catalogo(project_id, video_url, bloques, ad_volume, dest_mp4_path):
    """
    Genera el video .MP4 completo con la pista de audiodescripción integrada
    en /app/catalogo/{project_id}.mp4 optimizado con +faststart para streaming inmediato.
    """
    safe_pid = _sanitizar_project_id(project_id)
    os.makedirs(os.path.dirname(dest_mp4_path), exist_ok=True)

    local_existing = _resolver_video_local_proyecto(safe_pid, video_url)
    if local_existing:
        video_path = local_existing
    else:
        if not video_url:
            raise RuntimeError("No se encontró video_url del proyecto para generar el MP4 del catálogo.")
        video_path = os.path.join(CATALOGO_VIDEOS_DIR, f"{safe_pid}_original.mp4")
        descargar_video(video_url, video_path)

    bloques_validos = [b for b in (bloques or []) if str(b.get("text") or "").strip()]
    if not bloques_validos:
        # Si el video ya viene audiodescrito o sin bloques adicionales, copiar y asegurar faststart
        temp_copy = dest_mp4_path + ".tmp.mp4"
        shutil.copy2(video_path, temp_copy)
        optimizar_video_web(temp_copy, max_duracion_seg=None)
        os.replace(temp_copy, dest_mp4_path)
        return detectar_duracion_segundos(dest_mp4_path)

    temp_wav = os.path.join(TEMP_DIR, f"cat_vidmix_{safe_pid}_{uuid.uuid4().hex}.wav")
    temp_mp4 = dest_mp4_path + ".tmp.mp4"
    rutas_archivos_ad = []
    pistas_ad = []
    video_original = None

    try:
        ad_vol = max(0.0, min(2.0, float(ad_volume if ad_volume is not None else 1.0)))
    except (TypeError, ValueError):
        ad_vol = 1.0

    try:
        video_original = VideoFileClip(video_path)
        audio_original = video_original.audio
        duracion_total = float(video_original.duration or 0.0)

        bloques_ordenados = sorted(bloques_validos, key=lambda x: float(x.get("start", 0) or 0))
        for i, bloque in enumerate(bloques_ordenados):
            texto = str(bloque.get("text") or "").strip()
            if not texto:
                continue
            inicio_clip = max(0.0, float(bloque.get("start", 0) or 0.0))
            voz_id = str(bloque.get("voice") or "es-MX-JorgeNeural").strip()
            rate = str(bloque.get("rate") or "+0%").strip()

            path_audio = generar_audio_pro(texto, i, voz_id, proyecto_id=safe_pid, rate=rate)
            if not path_audio or not os.path.exists(path_audio):
                continue

            rutas_archivos_ad.append(path_audio)
            ad_clip = AudioFileClip(path_audio)
            if ad_vol != 1.0:
                ad_clip = ad_clip.volumex(ad_vol)
            ad_clip = ad_clip.set_start(inicio_clip)
            pistas_ad.append(ad_clip)

        if duracion_total <= 0:
            duracion_total = max([float(b.get("end", 0) or 0) for b in bloques_ordenados] + [10.0])

        audio_tracks = []
        if audio_original is not None:
            audio_tracks.append(audio_original)
        else:
            def _silencio(t):
                if isinstance(t, np.ndarray):
                    return np.zeros((len(t), 2))
                return np.zeros(2)
            base_sil = AudioClip(_silencio, duration=duracion_total)
            base_sil.fps = 44100
            audio_tracks.append(base_sil)

        audio_tracks.extend(pistas_ad)
        audio_compuesto = CompositeAudioClip(audio_tracks)
        audio_compuesto.duration = duracion_total
        audio_compuesto.fps = 44100
        audio_compuesto.write_audiofile(temp_wav, fps=44100, codec="pcm_s16le", verbose=False, logger=None)

        # Cerrar clip antes de muxing con FFmpeg
        video_original.close()
        video_original = None

        # Intento 1: Muxing ultrarrápido (-c:v copy) si el video ya es H.264 720p optimizado
        cmd_fast = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", temp_wav,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "44100",
            "-movflags", "+faststart",
            "-shortest",
            temp_mp4
        ]
        res_fast = subprocess.run(cmd_fast, capture_output=True, text=True, timeout=600)
        if res_fast.returncode != 0 or not os.path.exists(temp_mp4) or os.path.getsize(temp_mp4) < 1000:
            cmd_enc = [
                "ffmpeg", "-y",
                "-i", video_path,
                "-i", temp_wav,
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-vf", "scale='min(1280,iw)':-2",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "25",
                "-maxrate", "2500k",
                "-bufsize", "4000k",
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "44100",
                "-movflags", "+faststart",
                "-shortest",
                temp_mp4
            ]
            res_enc = subprocess.run(cmd_enc, capture_output=True, text=True, timeout=900)
            if res_enc.returncode != 0 or not os.path.exists(temp_mp4) or os.path.getsize(temp_mp4) < 1000:
                raise RuntimeError(f"FFmpeg falló al ensamblar MP4 del catálogo: {res_enc.stderr[-300:]}")

        os.replace(temp_mp4, dest_mp4_path)
        return detectar_duracion_segundos(dest_mp4_path) or duracion_total
    finally:
        if video_original is not None:
            try:
                video_original.close()
            except Exception:
                pass
        for clip in pistas_ad:
            try:
                clip.close()
            except Exception:
                pass
        for p_tmp in [temp_wav, temp_mp4] + rutas_archivos_ad:
            if p_tmp and os.path.exists(p_tmp):
                try:
                    os.remove(p_tmp)
                except Exception:
                    pass

def _ruta_meta_catalogo(project_id):
    return os.path.join(CATALOGO_DIR, f"meta_{_sanitizar_project_id(project_id)}.json")

def _leer_meta_catalogo(project_id):
    p = _ruta_meta_catalogo(project_id)
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def _guardar_meta_catalogo(project_id, data):
    os.makedirs(CATALOGO_DIR, exist_ok=True)
    p = _ruta_meta_catalogo(project_id)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def optimizar_portada_a_webp(dest_webp_path, raw_bytes=None, image_str=None, fallback_video_path=None):
    """
    Convierte y optimiza una imagen de portada a formato WebP ligero (~100-200 KB, máx 1280px).
    Si no se proporciona imagen, intenta extraer un fotograma nítido a mitad del video.
    """
    os.makedirs(os.path.dirname(dest_webp_path), exist_ok=True)
    img_bytes = raw_bytes

    if not img_bytes and image_str:
        s = str(image_str).strip()
        if s.startswith("data:image/") and "," in s:
            try:
                img_bytes = base64.b64decode(s.split(",", 1)[1])
            except Exception:
                img_bytes = None
        elif s.startswith("http://") or s.startswith("https://"):
            try:
                with httpx.Client(trust_env=False, timeout=20.0, follow_redirects=True) as client:
                    r = client.get(s)
                    if r.status_code == 200 and len(r.content) > 500:
                        img_bytes = r.content
            except Exception as e_dl:
                print(f"[Portada WebP] No se pudo descargar imagen remota: {e_dl}", flush=True)
        elif os.path.exists(s):
            with open(s, "rb") as f_in:
                img_bytes = f_in.read()

    if not img_bytes and fallback_video_path and os.path.exists(fallback_video_path):
        temp_frame = os.path.join(TEMP_DIR, f"cover_frame_{uuid.uuid4().hex}.jpg")
        try:
            dur = 10.0
            try:
                with VideoFileClip(fallback_video_path) as vc:
                    dur = float(vc.duration or 10.0)
            except Exception:
                pass
            if extraer_frame_robusto(fallback_video_path, max(0.5, dur * 0.45), temp_frame, max_dim=1280):
                with open(temp_frame, "rb") as f_fr:
                    img_bytes = f_fr.read()
        finally:
            if os.path.exists(temp_frame):
                try:
                    os.remove(temp_frame)
                except Exception:
                    pass

    if not img_bytes:
        # Generar póster vertical elegante oscuro por defecto si no hubo imagen ni fotograma
        im = Image.new("RGB", (800, 1200), color=(14, 14, 18))
    else:
        im = Image.open(io.BytesIO(img_bytes))
        try:
            im = ImageOps.exif_transpose(im)
        except Exception:
            pass
        if im.mode not in ("RGB",):
            im = im.convert("RGB")
        im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)

    # Ajustar calidad WebP dinámicamente para apuntar a ~100-200 KB
    best_buf = None
    for q in (84, 76, 68, 58, 48):
        buf = io.BytesIO()
        im.save(buf, format="WEBP", quality=q, method=6)
        best_buf = buf.getvalue()
        if len(best_buf) <= 210 * 1024:
            break

    temp_webp = dest_webp_path + ".tmp.webp"
    with open(temp_webp, "wb") as f_out:
        f_out.write(best_buf)
    os.replace(temp_webp, dest_webp_path)
    return True

def generar_mp3_ligero_catalogo(project_id, video_url, bloques, ad_volume, dest_mp3_path):
    """
    Genera el audio completo con audiodescripción (audio original de la película al 100% +
    voces IA sincronizadas con ad_volume) y lo convierte exclusivamente a MP3 ligero de 96 kbps
    usando FFmpeg (-vn -acodec libmp3lame -b:a 96k). Nunca guarda video en /app/catalogo.
    """
    safe_pid = _sanitizar_project_id(project_id)
    os.makedirs(os.path.dirname(dest_mp3_path), exist_ok=True)
    local_existing = _resolver_video_local_proyecto(safe_pid, video_url)
    video_path = local_existing if local_existing else os.path.join(CATALOGO_VIDEOS_DIR, f"{safe_pid}_original.mp4")

    if not os.path.exists(video_path):
        if not video_url:
            raise RuntimeError("No se encontró video_url del proyecto para extraer y mezclar el audio.")
        descargar_video(video_url, video_path)

    temp_wav = os.path.join(TEMP_DIR, f"cat_mix_{safe_pid}_{uuid.uuid4().hex}.wav")
    temp_mp3 = dest_mp3_path + ".tmp.mp3"
    rutas_archivos_ad = []
    pistas_ad = []
    video_original = None

    try:
        ad_vol = max(0.0, min(2.0, float(ad_volume if ad_volume is not None else 1.0)))
    except (TypeError, ValueError):
        ad_vol = 1.0

    try:
        video_original = VideoFileClip(video_path)
        audio_original = video_original.audio
        duracion_total = float(video_original.duration or 0.0)

        bloques_ordenados = sorted(bloques or [], key=lambda x: float(x.get("start", 0) or 0))
        for i, bloque in enumerate(bloques_ordenados):
            texto = str(bloque.get("text") or "").strip()
            if not texto:
                continue
            inicio_clip = max(0.0, float(bloque.get("start", 0) or 0.0))
            voz_id = str(bloque.get("voice") or "es-MX-JorgeNeural").strip()
            rate = str(bloque.get("rate") or "+0%").strip()

            path_audio = generar_audio_pro(texto, i, voz_id, proyecto_id=safe_pid, rate=rate)
            if not path_audio or not os.path.exists(path_audio):
                continue

            rutas_archivos_ad.append(path_audio)
            ad_clip = AudioFileClip(path_audio)
            if ad_vol != 1.0:
                ad_clip = ad_clip.volumex(ad_vol)
            ad_clip = ad_clip.set_start(inicio_clip)
            pistas_ad.append(ad_clip)

        if duracion_total <= 0:
            duracion_total = max([float(b.get("end", 0) or 0) for b in bloques_ordenados] + [10.0])

        audio_tracks = []
        if audio_original is not None:
            audio_tracks.append(audio_original)
        else:
            def _silencio(t):
                if isinstance(t, np.ndarray):
                    return np.zeros((len(t), 2))
                return np.zeros(2)
            base_sil = AudioClip(_silencio, duration=duracion_total)
            base_sil.fps = 44100
            audio_tracks.append(base_sil)

        audio_tracks.extend(pistas_ad)
        audio_compuesto = CompositeAudioClip(audio_tracks)
        audio_compuesto.duration = duracion_total
        audio_compuesto.fps = 44100

        # Exportar WAV temporal rápido para codificación limpia con FFmpeg libmp3lame a 96k
        audio_compuesto.write_audiofile(temp_wav, fps=44100, codec="pcm_s16le", verbose=False, logger=None)

        cmd_ffmpeg = [
            "ffmpeg", "-y",
            "-i", temp_wav,
            "-vn",
            "-acodec", "libmp3lame",
            "-b:a", "96k",
            "-ar", "44100",
            temp_mp3
        ]
        res = subprocess.run(cmd_ffmpeg, capture_output=True, text=True, timeout=600)
        if res.returncode != 0 or not os.path.exists(temp_mp3) or os.path.getsize(temp_mp3) < 500:
            raise RuntimeError(f"FFmpeg falló al convertir a MP3 96k: {res.stderr[-300:]}")

        os.replace(temp_mp3, dest_mp3_path)
        return duracion_total
    finally:
        if video_original is not None:
            try:
                video_original.close()
            except Exception:
                pass
        for clip in pistas_ad:
            try:
                clip.close()
            except Exception:
                pass
        for p_tmp in [temp_wav, temp_mp3] + rutas_archivos_ad:
            if p_tmp and os.path.exists(p_tmp):
                try:
                    os.remove(p_tmp)
                except Exception:
                    pass

@app.route('/api/proyectos/<project_id>/solicitar-publicacion', methods=['POST', 'OPTIONS'])
def api_solicitar_publicacion(project_id):
    """
    1. Endpoint de envío al Administrador para revisión de catálogo (EXCLUSIVO Colaboradores y Superadmin).
    Guarda el formulario completo del video (título, género, sinopsis accesible, portada WebP, audio opcional
    .mp3/.wav y duración autodetectada) en /app/catalogo, en el proyecto del creador y en catalogo_peliculas/{project_id}.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        safe_pid = _sanitizar_project_id(project_id)
        auth_info = verificar_token_firebase_request()
        caller_uid = auth_info["uid"]
        caller_email = auth_info["email"]
        is_super = (caller_email == ADMIN_EMAIL)

        if not auth_info["email_verified"] and not is_super:
            return jsonify({
                "status": "error",
                "message": "Debes verificar tu correo electrónico antes de enviar tu película a revisión."
            }), 403

        rol_caller = obtener_rol_efectivo_usuario(caller_uid, caller_email, bearer_token=auth_info["raw_token"])
        if not is_super and rol_caller != "colaborador":
            return jsonify({
                "status": "error",
                "message": "Solo los colaboradores autorizados pueden enviar películas a revisión para el catálogo."
            }), 403

        portada_bytes = None
        portada_url_directa = ""
        audio_upload_file = None
        audio_url_directa = ""
        acepta_derechos = False
        owner_uid_param = ""

        if request.content_type and "multipart/form-data" in request.content_type.lower():
            form = request.form
            titulo = (form.get("titulo") or "").strip()
            sinopsis = (form.get("sinopsis") or "").strip()
            genero = (form.get("genero") or "Cortometraje").strip()
            duracion = (form.get("duracion") or "").strip()
            video_url = (form.get("video_url") or "").strip()
            thumbnail_fallback = (form.get("thumbnail_url") or "").strip()
            portada_url_directa = (form.get("portada_url") or "").strip()
            audio_url_directa = (form.get("audio_url") or "").strip()
            owner_uid_param = (form.get("owner_uid") or "").strip()
            acepta_derechos = str(form.get("acepta_derechos") or "").lower() in ("true", "1", "yes", "on", "si")
            raw_ad_vol = form.get("ad_volume", "1.0")
            raw_bloques = form.get("bloques_json") or form.get("bloques") or ""
            bloques = json.loads(raw_bloques) if raw_bloques else []

            portada_file = request.files.get("portada")
            if portada_file and portada_file.filename:
                portada_bytes = portada_file.read()
            portada_str = None if portada_bytes else (portada_url_directa or thumbnail_fallback)

            audio_upload_file = request.files.get("audio_file") or request.files.get("media_file")
        else:
            body = request.json or {}
            titulo = str(body.get("titulo") or "").strip()
            sinopsis = str(body.get("sinopsis") or "").strip()
            genero = str(body.get("genero") or "Cortometraje").strip()
            duracion = str(body.get("duracion") or "").strip()
            video_url = str(body.get("video_url") or "").strip()
            portada_url_directa = str(body.get("portada_url") or "").strip()
            audio_url_directa = str(body.get("audio_url") or "").strip()
            owner_uid_param = str(body.get("owner_uid") or "").strip()
            acepta_derechos = bool(body.get("acepta_derechos", False))
            raw_ad_vol = body.get("ad_volume", 1.0)
            bloques = body.get("bloques") if isinstance(body.get("bloques"), list) else []
            portada_str = portada_url_directa or body.get("portada") or body.get("thumbnail_url") or ""

        if not titulo or not genero or not sinopsis:
            return jsonify({
                "status": "error",
                "message": "El título, el género y la sinopsis accesible son obligatorios."
            }), 400

        if not is_super and not acepta_derechos:
            return jsonify({
                "status": "error",
                "message": "Debes confirmar que eres autor independiente o cuentas con los derechos de la obra para enviarla a revisión."
            }), 400

        # Validar estrictamente que el Colaborador sea el dueño del proyecto <project_id>
        if not is_super and owner_uid_param and owner_uid_param != caller_uid:
            return jsonify({
                "status": "error",
                "message": "No tienes permiso para enviar a revisión un proyecto de otra cuenta."
            }), 403

        target_uid = (owner_uid_param if (is_super and owner_uid_param) else caller_uid)
        target_email = caller_email
        if target_uid != caller_uid:
            owner_doc = firestore_get_doc(f"usuarios/{target_uid}", bearer_token=auth_info["raw_token"]) or {}
            target_email = str(owner_doc.get("email") or target_uid).strip().lower()

        try:
            ad_volume = max(0.0, min(2.0, float(raw_ad_vol)))
        except (TypeError, ValueError):
            ad_volume = 1.0

        proj_doc_path = f"usuarios/{target_uid}/proyectos/{safe_pid}"
        existing_proj = firestore_get_doc(proj_doc_path, bearer_token=auth_info["raw_token"])
        if not existing_proj:
            return jsonify({"status": "error", "message": "El proyecto indicado no existe o no pertenece a tu cuenta."}), 404

        proj_owner_field = str(existing_proj.get("uid") or existing_proj.get("owner_uid") or "").strip()
        if not is_super and (
            existing_proj.get("administrador_controla") is True or
            existing_proj.get("estado_publicacion") == "en_revision"
        ):
            return jsonify({
                "status": "error",
                "message": "Este proyecto ya está bajo control del administrador y no admite nuevos cambios del colaborador."
            }), 403
        if not is_super and proj_owner_field and proj_owner_field != caller_uid:
            return jsonify({
                "status": "error",
                "message": "No tienes permiso para enviar a revisión un proyecto que no te pertenece."
            }), 403

        if not video_url:
            video_url = str(existing_proj.get("video_url") or "").strip()
        if not portada_bytes and not portada_str:
            portada_str = str(existing_proj.get("portada_publicacion_url") or existing_proj.get("thumbnailUrl") or "").strip()
        if not bloques:
            bloques = firestore_list_collection(f"{proj_doc_path}/bloques", bearer_token=auth_info["raw_token"])
        bloques = [
            bloque for bloque in bloques
            if isinstance(bloque, dict) and str(bloque.get("text") or "").strip()
        ]
        if not bloques:
            return jsonify({
                "status": "error",
                "message": "El proyecto no contiene bloques de audiodescripción para enviar a revisión."
            }), 400

        # Si el colaborador adjuntó un archivo de audio (.mp3 / .wav), validarlo y guardarlo en /app/catalogo
        custom_audio_local_path = ""
        custom_audio_public_url = ""
        duracion_seg = 0.0

        if audio_upload_file and audio_upload_file.filename:
            _, a_ext = os.path.splitext(audio_upload_file.filename.lower())
            if a_ext == ".mp4" and not is_super:
                return jsonify({
                    "status": "error",
                    "message": "La subida directa de archivos .MP4 al catálogo está permitida únicamente al Administrador."
                }), 403
            if a_ext not in (".mp3", ".wav", ".mp4"):
                return jsonify({
                    "status": "error",
                    "message": "Formato no válido. Usa .MP3 o .WAV (y .MP4 solo para Administrador)."
                }), 400
            raw_tmp = os.path.join(TEMP_DIR, f"sub_media_{safe_pid}_{uuid.uuid4().hex}{a_ext}")
            audio_upload_file.save(raw_tmp)
            try:
                custom_mp3_name = f"{safe_pid}_custom_ad.mp3"
                custom_audio_local_path = os.path.join(CATALOGO_DIR, custom_mp3_name)
                duracion_seg = convertir_audio_a_mp3_catalogo(raw_tmp, custom_audio_local_path, bitrate="128k")
                custom_audio_public_url = f"{PUBLIC_API_URL}/api/catalogo/media/{custom_mp3_name}?t={int(time.time())}"
            finally:
                if os.path.exists(raw_tmp):
                    try:
                        os.remove(raw_tmp)
                    except Exception:
                        pass
        elif audio_url_directa:
            if audio_url_directa.lower().split("?")[0].endswith(".mp4") and not is_super:
                return jsonify({
                    "status": "error",
                    "message": "Las URLs .MP4 directas están permitidas únicamente al Administrador."
                }), 403
            custom_audio_public_url = audio_url_directa

        # Autodetectar duración real del video o bloques si aún no se calculó
        local_video_candidate = _resolver_video_local_proyecto(safe_pid, video_url)
        if not video_url and not local_video_candidate:
            return jsonify({
                "status": "error",
                "message": "No se encontró el video original del proyecto para enviar a revisión."
            }), 400
        if duracion_seg <= 0 and local_video_candidate:
            duracion_seg = detectar_duracion_segundos(local_video_candidate)
        if duracion_seg <= 0 and bloques:
            duracion_seg = max([float(b.get("end", 0) or 0) for b in bloques] + [0.0])

        duracion_auto = formatear_duracion_humana_catalogo(duracion_seg)
        if duracion_auto:
            duracion = duracion_auto

        # Guardar vista previa optimizada de la portada en /app/catalogo/{project_id}_preview.webp
        preview_webp_name = f"{safe_pid}_preview.webp"
        preview_webp_path = os.path.join(CATALOGO_DIR, preview_webp_name)
        portada_preview_url = ""
        try:
            if portada_bytes or portada_str or local_video_candidate:
                optimizar_portada_a_webp(
                    preview_webp_path,
                    raw_bytes=portada_bytes,
                    image_str=portada_str,
                    fallback_video_path=local_video_candidate if local_video_candidate else None
                )
                portada_preview_url = f"{PUBLIC_API_URL}/api/catalogo/media/{preview_webp_name}?t={int(time.time())}"
        except Exception as e_cov:
            print(f"[Solicitar Publicación Warning] No se pudo pre-generar portada preview: {e_cov}", flush=True)

        # Invalidar cualquier preview de audio anterior si el colaborador reenvió cambios
        old_prev_mp3 = os.path.join(CATALOGO_DIR, f"{safe_pid}_preview.mp3")
        if os.path.exists(old_prev_mp3):
            try:
                os.remove(old_prev_mp3)
            except Exception:
                pass

        meta_snapshot = {
            "proyecto_id": safe_pid,
            "uid_creador": target_uid,
            "email_creador": target_email,
            "administrador_controla": True,
            "titulo": titulo,
            "sinopsis": sinopsis,
            "genero": genero,
            "duracion": duracion,
            "duracion_segundos": duracion_seg,
            "video_url": video_url,
            "video_source_url": video_url,
            "custom_audio_local_path": custom_audio_local_path,
            "custom_audio_url": custom_audio_public_url,
            "ad_volume": ad_volume,
            "bloques": bloques,
            "bloques_count": len([b for b in bloques if isinstance(b, dict) and str(b.get("text") or "").strip()]),
            "tipo_medio": "video",
            "portada_preview_path": preview_webp_path if os.path.exists(preview_webp_path) else "",
            "portada_fallback_str": portada_url_directa or (portada_str if (portada_str and not str(portada_str).startswith("data:")) else ""),
            "acepta_derechos_autor": True,
            "estado": "en_revision",
            "submitted_at": int(time.time())
        }
        _guardar_meta_catalogo(safe_pid, meta_snapshot)

        # 1. Actualizar estado_publicacion='en_revision' y datos del formulario en el proyecto del colaborador
        proyecto_revision_fields = {
            "estado_publicacion": "en_revision",
            "administrador_controla": True,
            "titulo_publicacion": titulo,
            "sinopsis_publicacion": sinopsis,
            "genero_publicacion": genero,
            "duracion_publicacion": str(duracion),
            "duracion_segundos": duracion_seg,
            "portada_publicacion_url": portada_url_directa or portada_preview_url,
            "audio_publicacion_url": custom_audio_public_url,
            "acepta_derechos_autor": True,
            "fecha_solicitud_publicacion": "__SERVER_TIMESTAMP__"
        }
        if _FIREBASE_ADMIN_HAS_CREDS:
            firestore_admin_upsert_doc(proj_doc_path, proyecto_revision_fields)
        else:
            firestore_upsert_doc(proj_doc_path, proyecto_revision_fields, bearer_token=auth_info["raw_token"])

        # 2. Crear o actualizar catalogo_peliculas/{project_id} con Firebase Admin SDK / Service Account OAuth2
        #    (NUNCA se usa el idToken del Colaborador contra catalogo_peliculas; si el servidor aún no tiene Service Account,
        #     queda persistido en /app/catalogo/meta_{safe_pid}.json y Redis para el panel del Administrador)
        catalogo_doc = {
            "proyecto_id": safe_pid,
            "publicada": False,
            "estado": "en_revision",
            "uid_creador": target_uid,
            "administrador_controla": True,
            "email_creador": target_email,
            "titulo": titulo,
            "sinopsis": sinopsis,
            "genero": genero,
            "duracion": str(duracion),
            "duracion_segundos": duracion_seg,
            "anio": datetime.now(timezone.utc).year,
            "bloques_count": len([b for b in (bloques or []) if str(b.get("text") or "").strip()]),
            "tipo_medio": "video",
            "ad_volume": ad_volume,
            "video_source_url": video_url,
            "custom_audio_url": custom_audio_public_url,
            "portada_preview_url": portada_preview_url,
            "portada_directa_url": portada_url_directa,
            "acepta_derechos_autor": True,
            "fecha_solicitud": "__SERVER_TIMESTAMP__",
            "updatedAt": "__SERVER_TIMESTAMP__"
        }

        if not _FIREBASE_ADMIN_HAS_CREDS:
            _inicializar_firebase_admin(force_reload=True)

        if _FIREBASE_ADMIN_HAS_CREDS:
            firestore_admin_upsert_doc(f"catalogo_peliculas/{safe_pid}", catalogo_doc)
        elif is_super:
            firestore_upsert_doc(f"catalogo_peliculas/{safe_pid}", catalogo_doc, bearer_token=auth_info["raw_token"])
        else:
            try:
                redis_client.hset("catalogo:pending_meta", safe_pid, json.dumps(catalogo_doc, ensure_ascii=False))
            except Exception:
                pass
            print(f"[Catálogo Revisión] Solicitud '{safe_pid}' guardada en cola persistente local para sincronización del Administrador.", flush=True)

        return jsonify({
            "status": "success",
            "message": "Película enviada a revisión correctamente. Pronto será evaluada para su publicación en CineParaCiegos.",
            "proyecto_id": safe_pid,
            "estado_publicacion": "en_revision",
            "duracion": duracion,
            "duracion_segundos": duracion_seg,
            "video_preservado": bool(video_url or local_video_candidate),
            "bloques_ad_guardados": len([b for b in bloques if isinstance(b, dict) and str(b.get("text") or "").strip()]),
            "portada_preview_url": portada_preview_url
        }), 200

    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except ServiceAccountNotConfiguredError as sa_err:
        return jsonify({"status": "error", "message": str(sa_err)}), 503
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": "No se pudo enviar la película a revisión en este momento. Inténtalo de nuevo."}), 500


def _resolver_insumos_proyecto_catalogo(safe_pid, admin_token, override_uid_creador=""):
    """Recupera metadatos, video_url, bloques, audio personalizado y portada desde /app/catalogo o Firestore."""
    meta = _leer_meta_catalogo(safe_pid)
    cat_doc = firestore_get_doc(f"catalogo_peliculas/{safe_pid}", bearer_token=admin_token) or {}

    uid_creador = override_uid_creador or cat_doc.get("uid_creador") or meta.get("uid_creador") or ""
    email_creador = cat_doc.get("email_creador") or meta.get("email_creador") or ""
    titulo = meta.get("titulo") or cat_doc.get("titulo") or ""
    sinopsis = meta.get("sinopsis") or cat_doc.get("sinopsis") or ""
    genero = meta.get("genero") or cat_doc.get("genero") or "Cortometraje"
    duracion = meta.get("duracion") or cat_doc.get("duracion") or ""
    video_url = meta.get("video_url") or cat_doc.get("video_source_url") or ""
    custom_audio_local = meta.get("custom_audio_local_path") or ""
    custom_audio_url = meta.get("custom_audio_url") or cat_doc.get("custom_audio_url") or ""
    ad_volume = meta.get("ad_volume", cat_doc.get("ad_volume", 1.0))
    bloques = []
    portada_fallback = meta.get("portada_fallback_str") or cat_doc.get("portada_directa_url") or cat_doc.get("portada_url") or ""

    # Siempre priorizar los bloques más recientes de Firestore por si el Administrador acaba de editarlos en editor.html
    if uid_creador:
        proj_path = f"usuarios/{uid_creador}/proyectos/{safe_pid}"
        proj_doc = firestore_get_doc(proj_path, bearer_token=admin_token) or {}
        if not titulo:
            titulo = str(proj_doc.get("titulo_publicacion") or proj_doc.get("name") or "Sin título").strip()
        if not sinopsis:
            sinopsis = str(proj_doc.get("sinopsis_publicacion") or "").strip()
        if not genero:
            genero = str(proj_doc.get("genero_publicacion") or "Cortometraje").strip()
        if not video_url:
            video_url = str(proj_doc.get("video_url") or "").strip()
        if not portada_fallback:
            portada_fallback = str(proj_doc.get("portada_publicacion_url") or proj_doc.get("thumbnailUrl") or "").strip()
        if not email_creador:
            u_doc = firestore_get_doc(f"usuarios/{uid_creador}", bearer_token=admin_token) or {}
            email_creador = str(u_doc.get("email") or "").strip()
        fresh_bloques = firestore_list_collection(f"{proj_path}/bloques", bearer_token=admin_token)
        if fresh_bloques:
            bloques = fresh_bloques

    if not bloques:
        bloques = meta.get("bloques") or []
    if not titulo:
        titulo = "Sin título"

    return {
        "uid_creador": uid_creador,
        "email_creador": email_creador,
        "titulo": titulo,
        "sinopsis": sinopsis,
        "genero": genero,
        "duracion": duracion,
        "video_url": video_url,
        "custom_audio_local": custom_audio_local,
        "custom_audio_url": custom_audio_url,
        "ad_volume": ad_volume,
        "bloques": bloques,
        "portada_fallback": portada_fallback
    }


@app.route('/api/admin/catalogo/<project_id>/generar-preview', methods=['POST', 'OPTIONS'])
def api_admin_generar_preview_catalogo(project_id):
    """Genera un MP3 96k de vista previa con los bloques actuales para que el Superadmin escuche la mezcla."""
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para realizar esta acción."}), 403

        safe_pid = _sanitizar_project_id(project_id)
        preview_mp3_name = f"{safe_pid}_preview.mp3"
        preview_mp3_path = os.path.join(CATALOGO_DIR, preview_mp3_name)

        insumos = _resolver_insumos_proyecto_catalogo(safe_pid, auth_info["raw_token"])
        if insumos["custom_audio_local"] and os.path.exists(insumos["custom_audio_local"]):
            shutil.copy2(insumos["custom_audio_local"], preview_mp3_path)
        else:
            generar_mp3_ligero_catalogo(
                safe_pid,
                insumos["video_url"],
                insumos["bloques"],
                insumos["ad_volume"],
                preview_mp3_path
            )

        return jsonify({
            "status": "success",
            "preview_audio_url": f"{PUBLIC_API_URL}/api/catalogo/media/{preview_mp3_name}?t={int(time.time())}"
        }), 200
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al generar vista previa: {str(e)}"}), 500


@app.route('/api/admin/catalogo/<project_id>/aprobar', methods=['POST', 'OPTIONS'])
def api_admin_aprobar_catalogo(project_id):
    """
    2. Endpoint exclusivo del Superadministrador para publicar/actualizar una obra en CineParaCiegos.com.
    Permite al Administrador elegir si desea publicar SOLO EL AUDIO (.MP3) o EL VIDEO COMPLETO (.MP4)
    para los proyectos enviados por Colaboradores (o propios), además de guardar el formulario completo
    y autodetectar la duración real en /app/catalogo.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({
                "status": "error",
                "message": "No tienes permisos para publicar directamente en el catálogo."
            }), 403

        safe_pid = _sanitizar_project_id(project_id)

        portada_bytes = None
        portada_url_input = ""
        media_upload_file = None
        media_url_input = ""
        owner_uid_input = ""
        formato_publicacion = "audio"  # "audio" (.mp3) o "video" (.mp4)

        if request.content_type and "multipart/form-data" in request.content_type.lower():
            form = request.form
            owner_uid_input = (form.get("owner_uid") or form.get("uid_creador") or "").strip()
            insumos = _resolver_insumos_proyecto_catalogo(safe_pid, auth_info["raw_token"], override_uid_creador=owner_uid_input)
            titulo = (form.get("titulo") or insumos["titulo"]).strip()
            sinopsis = (form.get("sinopsis") or insumos["sinopsis"]).strip()
            genero = (form.get("genero") or insumos["genero"]).strip()
            duracion = (form.get("duracion") or "").strip()
            formato_publicacion = (form.get("formato_publicacion") or "audio").strip().lower()
            portada_url_input = (form.get("portada_url") or "").strip()
            media_url_input = (form.get("media_url") or form.get("audio_url") or "").strip()
            p_file = request.files.get("portada")
            if p_file and p_file.filename:
                portada_bytes = p_file.read()
            media_upload_file = request.files.get("media_file") or request.files.get("audio_file")
        else:
            body = (request.json if request.is_json else {}) or {}
            owner_uid_input = str(body.get("owner_uid") or body.get("uid_creador") or "").strip()
            insumos = _resolver_insumos_proyecto_catalogo(safe_pid, auth_info["raw_token"], override_uid_creador=owner_uid_input)
            titulo = str(body.get("titulo") or insumos["titulo"]).strip()
            sinopsis = str(body.get("sinopsis") or insumos["sinopsis"]).strip()
            genero = str(body.get("genero") or insumos["genero"]).strip()
            duracion = str(body.get("duracion") or "").strip()
            formato_publicacion = str(body.get("formato_publicacion") or "audio").strip().lower()
            portada_url_input = str(body.get("portada_url") or "").strip()
            media_url_input = str(body.get("media_url") or body.get("audio_url") or "").strip()

        if insumos["uid_creador"] and not firestore_get_doc(
            f"usuarios/{insumos['uid_creador']}/proyectos/{safe_pid}",
            bearer_token=auth_info["raw_token"]
        ):
            return jsonify({"status": "error", "message": "El colaborador eliminó este proyecto; ya no se puede aprobar ni publicar."}), 404

        if not titulo or not sinopsis:
            return jsonify({"status": "error", "message": "El título y la sinopsis accesible son obligatorios."}), 400

        os.makedirs(CATALOGO_DIR, exist_ok=True)
        final_mp3_path = os.path.join(CATALOGO_DIR, f"{safe_pid}.mp3")
        final_mp4_path = os.path.join(CATALOGO_DIR, f"{safe_pid}.mp4")
        video_orig_cat_path = os.path.join(CATALOGO_DIR, f"{safe_pid}_video_orig.mp4")
        ad_only_cat_path = os.path.join(CATALOGO_DIR, f"{safe_pid}_ad_track.mp3")
        final_webp_path = os.path.join(CATALOGO_DIR, f"{safe_pid}.webp")
        preview_webp_path = os.path.join(CATALOGO_DIR, f"{safe_pid}_preview.webp")

        ts_now = int(time.time())
        tipo_medio = "video" if formato_publicacion == "video" else "audio"
        audio_url_final = ""
        video_url_final = ""
        ad_track_url_final = ""
        tiene_ad_separada = False
        duracion_seg_real = 0.0

        # A. Si el Administrador subió un archivo propio (.mp3, .wav o .mp4) en el formulario
        if media_upload_file and media_upload_file.filename:
            _, m_ext = os.path.splitext(media_upload_file.filename.lower())
            if m_ext not in (".mp3", ".wav", ".mp4"):
                return jsonify({"status": "error", "message": "Formato no soportado. Usa .MP3, .WAV o .MP4."}), 400
            tmp_in = os.path.join(TEMP_DIR, f"adm_cat_{safe_pid}_{uuid.uuid4().hex}{m_ext}")
            media_upload_file.save(tmp_in)
            try:
                if m_ext == ".mp4":
                    optimizar_video_web(tmp_in, max_duracion_seg=None)
                    os.replace(tmp_in, final_mp4_path)
                    tipo_medio = "video"
                    video_url_final = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}.mp4?v={ts_now}"
                    try:
                        convertir_audio_a_mp3_catalogo(final_mp4_path, final_mp3_path, bitrate="96k")
                        audio_url_final = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}.mp3?v={ts_now}"
                    except Exception:
                        pass
                    duracion_seg_real = detectar_duracion_segundos(final_mp4_path)
                else:
                    duracion_seg_real = convertir_audio_a_mp3_catalogo(tmp_in, final_mp3_path, bitrate="128k")
                    tipo_medio = "audio"
                    audio_url_final = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}.mp3?v={ts_now}"
            finally:
                if os.path.exists(tmp_in):
                    try:
                        os.remove(tmp_in)
                    except Exception:
                        pass

        # B. Si el Administrador pegó una URL directa de archivo multimedia
        elif media_url_input:
            clean_m_url = media_url_input.split("?")[0].lower()
            if clean_m_url.endswith(".mp4"):
                tipo_medio = "video"
                video_url_final = media_url_input
                local_m = _resolver_video_local_proyecto(safe_pid, media_url_input)
                if local_m:
                    duracion_seg_real = detectar_duracion_segundos(local_m)
            else:
                tipo_medio = "audio"
                audio_url_final = media_url_input
                if "/api/catalogo/media/" in media_url_input:
                    fn = os.path.basename(media_url_input.split("/api/catalogo/media/")[-1].split("?")[0])
                    cand = os.path.join(CATALOGO_DIR, fn)
                    if os.path.exists(cand):
                        duracion_seg_real = detectar_duracion_segundos(cand)

        # C. Exportación automática desde el proyecto de AudescAI:
        #    - Si elige VIDEO: entrega AMBOS archivos separados (video original + pista de audiodescripción sincronizada)
        #      para que en cineparaciegos.com la audiodescripción venga ACTIVADA por defecto y cualquier usuario pueda activarla o desactivarla.
        #    - Si elige SOLO AUDIO: mezcla (audio original del video + pista MP3 de audiodescripción) en un solo MP3 con portada.
        else:
            if tipo_medio == "video":
                duracion_seg_real = preparar_video_original_y_pista_ad_catalogo(
                    safe_pid,
                    insumos["video_url"],
                    insumos["bloques"],
                    insumos["ad_volume"],
                    video_orig_cat_path,
                    ad_only_cat_path
                )
                video_url_final = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}_video_orig.mp4?v={ts_now}"
                ad_track_url_final = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}_ad_track.mp3?v={ts_now}"
                tiene_ad_separada = True
                # En modo video el reproductor usa el audio original del MP4 y una pista AD independiente.
                if os.path.exists(final_mp3_path):
                    os.remove(final_mp3_path)
            else:
                # SOLO AUDIO MP3 CON PORTADA = (Audio original del video + Pista de audiodescripción mezclados)
                duracion_seg_real = generar_mp3_ligero_catalogo(
                    safe_pid,
                    insumos["video_url"],
                    insumos["bloques"],
                    insumos["ad_volume"],
                    final_mp3_path
                )
                if duracion_seg_real <= 0:
                    duracion_seg_real = detectar_duracion_segundos(final_mp3_path)
                audio_url_final = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}.mp3?v={ts_now}"
                # Limpiar archivos de video públicos previos si antes estuvo publicado como video
                for old_v in (final_mp4_path, video_orig_cat_path, ad_only_cat_path):
                    if os.path.exists(old_v):
                        try:
                            os.remove(old_v)
                        except Exception:
                            pass

        # Duración autodetectada obligatoria para mostrar en CineParaCiegos.com
        dur_auto_txt = formatear_duracion_humana_catalogo(duracion_seg_real)
        if dur_auto_txt:
            duracion = dur_auto_txt
        elif not duracion:
            duracion = insumos["duracion"] or "Audio AD"

        # 2. Generar portada /app/catalogo/{project_id}.webp (~100-200 KB)
        local_video_for_cover = (
            video_orig_cat_path if os.path.exists(video_orig_cat_path)
            else (final_mp4_path if os.path.exists(final_mp4_path) else _resolver_video_local_proyecto(safe_pid, insumos["video_url"]))
        )
        if portada_bytes or portada_url_input:
            optimizar_portada_a_webp(
                final_webp_path,
                raw_bytes=portada_bytes,
                image_str=portada_url_input,
                fallback_video_path=local_video_for_cover if local_video_for_cover else None
            )
        elif os.path.exists(preview_webp_path) and os.path.getsize(preview_webp_path) > 300:
            optimizar_portada_a_webp(final_webp_path, image_str=preview_webp_path)
        else:
            optimizar_portada_a_webp(
                final_webp_path,
                image_str=insumos["portada_fallback"],
                fallback_video_path=local_video_for_cover if local_video_for_cover else None
            )

        portada_url = f"{PUBLIC_API_URL}/api/catalogo/media/{safe_pid}.webp?v={ts_now}"

        # 3. Actualizar catalogo_peliculas/{project_id} en Firestore
        uid_creador_eff = insumos["uid_creador"] or auth_info["uid"]
        email_creador_eff = insumos["email_creador"] or auth_info["email"]

        update_catalogo = {
            "proyecto_id": safe_pid,
            "publicada": True,
            "estado": "publicada",
            "administrador_controla": False,
            "tipo_medio": tipo_medio,
            "uid_creador": uid_creador_eff,
            "email_creador": email_creador_eff,
            "titulo": titulo,
            "sinopsis": sinopsis,
            "genero": genero,
            "duracion": duracion,
            "duracion_segundos": duracion_seg_real,
            "anio": datetime.now(timezone.utc).year,
            "audio_url": audio_url_final,
            "video_url": video_url_final,
            "ad_track_url": ad_track_url_final,
            "tiene_ad_separada": tiene_ad_separada,
            "portada_url": portada_url,
            "mp3_size_bytes": os.path.getsize(final_mp3_path) if os.path.exists(final_mp3_path) else 0,
            "mp4_size_bytes": (
                os.path.getsize(video_orig_cat_path) if os.path.exists(video_orig_cat_path)
                else (os.path.getsize(final_mp4_path) if os.path.exists(final_mp4_path) else 0)
            ),
            "webp_size_bytes": os.path.getsize(final_webp_path) if os.path.exists(final_webp_path) else 0,
            "fecha_publicacion": "__SERVER_TIMESTAMP__",
            "updatedAt": "__SERVER_TIMESTAMP__"
        }

        # 4. Actualizar estado_publicacion y formulario guardado en el proyecto original del creador
        if uid_creador_eff:
            firestore_upsert_doc(
                f"usuarios/{uid_creador_eff}/proyectos/{safe_pid}",
                {
                    "estado_publicacion": "publicada",
                    "administrador_controla": False,
                    "tipo_medio_publicado": tipo_medio,
                    "titulo_publicacion": titulo,
                    "sinopsis_publicacion": sinopsis,
                    "genero_publicacion": genero,
                    "duracion_publicacion": duracion,
                    "duracion_segundos": duracion_seg_real,
                    "audio_catalogo_url": audio_url_final,
                    "video_catalogo_url": video_url_final,
                    "portada_catalogo_url": portada_url,
                    "fecha_publicacion": "__SERVER_TIMESTAMP__"
                },
                bearer_token=auth_info["raw_token"]
            )

        firestore_upsert_doc(
            f"catalogo_peliculas/{safe_pid}",
            update_catalogo,
            bearer_token=auth_info["raw_token"]
        )

        meta = _leer_meta_catalogo(safe_pid)
        meta.update({
            "proyecto_id": safe_pid,
            "uid_creador": uid_creador_eff,
            "email_creador": email_creador_eff,
            "administrador_controla": False,
            "titulo": titulo,
            "sinopsis": sinopsis,
            "genero": genero,
            "duracion": duracion,
            "duracion_segundos": duracion_seg_real,
            "estado": "publicada",
            "tipo_medio": tipo_medio,
            "audio_url": audio_url_final,
            "video_url": video_url_final,
            "ad_track_url": ad_track_url_final,
            "tiene_ad_separada": tiene_ad_separada,
            "portada_url": portada_url,
            "published_at": ts_now
        })
        _guardar_meta_catalogo(safe_pid, meta)
        try:
            redis_client.hdel("catalogo:pending_meta", safe_pid)
        except Exception:
            pass

        return jsonify({
            "status": "success",
            "message": f"'{titulo}' se publicó correctamente en CineParaCiegos ({duracion}).",
            "proyecto_id": safe_pid,
            "tipo_medio": tipo_medio,
            "duracion": duracion,
            "duracion_segundos": duracion_seg_real,
            "anio": datetime.now(timezone.utc).year,
            "audio_url": audio_url_final,
            "video_url": video_url_final,
            "ad_track_url": ad_track_url_final,
            "tiene_ad_separada": tiene_ad_separada,
            "portada_url": portada_url
        }), 200

    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al aprobar y publicar: {str(e)}"}), 500


@app.route('/api/admin/catalogo/<project_id>/quitar', methods=['POST', 'OPTIONS'])
def api_admin_quitar_catalogo(project_id):
    """
    Retira una obra del catálogo público sin borrar el proyecto original del colaborador.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para realizar esta acción."}), 403

        safe_pid = _sanitizar_project_id(project_id)
        body = (request.json if request.is_json else {}) or {}
        eliminar_definitivo = bool(body.get("eliminar_definitivo", False))
        if eliminar_definitivo:
            return jsonify({
                "status": "error",
                "message": "El proyecto solo puede eliminarse desde el dashboard de su colaborador."
            }), 400
        insumos = _resolver_insumos_proyecto_catalogo(safe_pid, auth_info["raw_token"])

        firestore_upsert_doc(
            f"catalogo_peliculas/{safe_pid}",
            {
                "publicada": False,
                "estado": "retirada",
                "administrador_controla": False,
                "updatedAt": "__SERVER_TIMESTAMP__"
            },
            bearer_token=auth_info["raw_token"]
        )

        if insumos["uid_creador"]:
            try:
                firestore_upsert_doc(
                    f"usuarios/{insumos['uid_creador']}/proyectos/{safe_pid}",
                    {"estado_publicacion": "retirada", "administrador_controla": False},
                    bearer_token=auth_info["raw_token"]
                )
            except Exception as e_up_user:
                traceback.print_exc()
                return jsonify({"status": "error", "message": f"Se retiró del catálogo, pero no se pudo liberar el proyecto del colaborador: {e_up_user}"}), 500

        meta = _leer_meta_catalogo(safe_pid)
        if meta:
            meta["estado"] = "retirada"
            meta["administrador_controla"] = False
            _guardar_meta_catalogo(safe_pid, meta)
        try:
            redis_client.hdel("catalogo:pending_meta", safe_pid)
        except Exception as redis_error:
            print(f"[Retirar Catálogo Warning] No se pudo limpiar Redis para {safe_pid}: {redis_error}", flush=True)

        return jsonify({
            "status": "success",
            "message": "Obra retirada del catálogo público de CineParaCiegos.com.",
            "proyecto_id": safe_pid
        }), 200
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al quitar del catálogo: {str(e)}"}), 500


@app.route('/api/admin/catalogo/<project_id>/rechazar', methods=['POST', 'OPTIONS'])
def api_admin_rechazar_catalogo(project_id):
    """Permite al Superadmin rechazar una solicitud en la Cola de publicación."""
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para realizar esta acción."}), 403

        safe_pid = _sanitizar_project_id(project_id)
        body = (request.json if request.is_json else {}) or {}
        motivo = str(body.get("motivo") or "No cumple los criterios de publicación.").strip()
        insumos = _resolver_insumos_proyecto_catalogo(safe_pid, auth_info["raw_token"])
        if insumos["uid_creador"] and not firestore_get_doc(
            f"usuarios/{insumos['uid_creador']}/proyectos/{safe_pid}",
            bearer_token=auth_info["raw_token"]
        ):
            return jsonify({"status": "error", "message": "El colaborador eliminó este proyecto; ya no se puede rechazar."}), 404

        for suffix in ("_preview.mp3", "_preview.webp"):
            p_prev = os.path.join(CATALOGO_DIR, f"{safe_pid}{suffix}")
            if os.path.exists(p_prev):
                try:
                    os.remove(p_prev)
                except Exception:
                    pass

        if insumos["uid_creador"]:
            firestore_upsert_doc(
                f"usuarios/{insumos['uid_creador']}/proyectos/{safe_pid}",
                {
                    "estado_publicacion": "rechazada",
                    "administrador_controla": False,
                    "motivo_rechazo": motivo
                },
                bearer_token=auth_info["raw_token"]
            )

        firestore_upsert_doc(
            f"catalogo_peliculas/{safe_pid}",
            {
                "publicada": False,
                "estado": "rechazada",
                "administrador_controla": False,
                "motivo_rechazo": motivo,
                "fecha_revision": "__SERVER_TIMESTAMP__",
                "updatedAt": "__SERVER_TIMESTAMP__"
            },
            bearer_token=auth_info["raw_token"]
        )

        meta = _leer_meta_catalogo(safe_pid)
        if meta:
            meta["estado"] = "rechazada"
            meta["administrador_controla"] = False
            meta["motivo_rechazo"] = motivo
            _guardar_meta_catalogo(safe_pid, meta)
        try:
            redis_client.hdel("catalogo:pending_meta", safe_pid)
        except Exception as redis_error:
            print(f"[Rechazar Catálogo Warning] No se pudo limpiar Redis para {safe_pid}: {redis_error}", flush=True)

        return jsonify({
            "status": "success",
            "message": "Solicitud rechazada.",
            "proyecto_id": safe_pid
        }), 200

    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al rechazar solicitud: {str(e)}"}), 500


@app.route('/api/admin/catalogo/<project_id>/transferir', methods=['POST', 'OPTIONS'])
def api_admin_transferir_catalogo(project_id):
    """Transfiere el proyecto al colaborador o lo recupera sin eliminar su registro administrativo."""
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para transferir proyectos."}), 403

        safe_pid = _sanitizar_project_id(project_id)
        body = (request.json if request.is_json else {}) or {}
        action = str(body.get("action") or "share").strip().lower()
        if action not in ("share", "recover"):
            return jsonify({"status": "error", "message": "La acción de transferencia no es válida."}), 400

        catalog_path = f"catalogo_peliculas/{safe_pid}"
        catalog_doc = firestore_get_doc(catalog_path, bearer_token=auth_info["raw_token"])
        catalog_exists = catalog_doc is not None
        catalog_doc = catalog_doc or {}

        meta = _leer_meta_catalogo(safe_pid)
        if not isinstance(meta, dict):
            meta = {}
        pending_meta = {}
        try:
            pending_raw = redis_client.hget("catalogo:pending_meta", safe_pid)
            if pending_raw:
                pending_meta = json.loads(pending_raw)
                if not isinstance(pending_meta, dict):
                    pending_meta = {}
        except Exception as redis_error:
            print(f"[Transferencia Catálogo Warning] No se pudo leer Redis para {safe_pid}: {redis_error}", flush=True)

        project_meta = dict(meta)
        project_meta.update(pending_meta)
        project_meta.update(catalog_doc)
        is_shared = bool(project_meta.get("admin_compartido"))

        if action == "recover":
            if is_shared:
                source_uid = str(project_meta.get("admin_compartido_uid") or "").strip()
                recipient_uid = str(
                    project_meta.get("admin_compartido_por_uid") or auth_info["uid"]
                ).strip()
                recipient_email = str(
                    project_meta.get("admin_compartido_por_email") or auth_info["email"]
                ).strip()
            elif project_meta.get("administrador_controla") is True:
                source_uid = str(project_meta.get("uid_creador") or "").strip()
                recipient_uid = str(auth_info["uid"]).strip()
                recipient_email = str(auth_info["email"]).strip()
            else:
                return jsonify({"status": "error", "message": "El proyecto no está compartido ni bajo control del administrador."}), 409
            if not source_uid or "/" in source_uid or not recipient_uid or "/" in recipient_uid:
                return jsonify({"status": "error", "message": "No se pudo identificar al propietario actual o al administrador del proyecto compartido."}), 400
        else:
            if is_shared:
                return jsonify({"status": "error", "message": "El proyecto ya está compartido; usa Recuperar para devolverlo al administrador."}), 409
            recipient_uid = str(body.get("recipient_uid") or "").strip()
            if not recipient_uid or "/" in recipient_uid:
                return jsonify({"status": "error", "message": "Debes seleccionar el colaborador que recibirá el proyecto."}), 400

            recipient_profile = firestore_get_doc(
                f"usuarios/{recipient_uid}",
                bearer_token=auth_info["raw_token"]
            )
            if not recipient_profile or recipient_profile.get("role") != "colaborador":
                return jsonify({"status": "error", "message": "El destinatario ya no es un colaborador activo."}), 400
            recipient_email = str(recipient_profile.get("email") or "").strip()
            if not recipient_email:
                return jsonify({"status": "error", "message": "El colaborador destinatario no tiene un correo válido."}), 400
            source_uid = str(
                catalog_doc.get("uid_creador")
                or pending_meta.get("uid_creador")
                or meta.get("uid_creador")
                or body.get("current_owner_uid")
                or auth_info["uid"]
            ).strip()
            if not source_uid or "/" in source_uid:
                return jsonify({"status": "error", "message": "No se pudo identificar al propietario actual del proyecto."}), 400

        if source_uid == recipient_uid:
            return jsonify({"status": "error", "message": "El colaborador seleccionado ya es propietario del proyecto."}), 400

        source_path = f"usuarios/{source_uid}/proyectos/{safe_pid}"
        destination_path = f"usuarios/{recipient_uid}/proyectos/{safe_pid}"
        source_project = _firestore_rest_get_raw_doc(source_path, auth_info["raw_token"])
        if not source_project:
            return jsonify({"status": "error", "message": "El proyecto ya no existe bajo la cuenta de su propietario actual."}), 404
        if _firestore_rest_get_raw_doc(destination_path, auth_info["raw_token"]):
            return jsonify({"status": "error", "message": "El colaborador destinatario ya tiene un proyecto con ese ID; no se modificó ningún dato."}), 409

        subcollections = {}
        for collection_name in ("bloques", "copias_seguridad"):
            source_collection_path = f"{source_path}/{collection_name}"
            destination_collection_path = f"{destination_path}/{collection_name}"
            source_documents = _firestore_rest_list_raw_collection(source_collection_path, auth_info["raw_token"])
            destination_documents = _firestore_rest_list_raw_collection(destination_collection_path, auth_info["raw_token"])
            if destination_documents:
                return jsonify({"status": "error", "message": "El destino contiene datos asociados a ese ID; no se modificó ningún dato."}), 409
            subcollections[collection_name] = source_documents

        subdocument_count = sum(len(documents) for documents in subcollections.values())
        if subdocument_count > 498:
            return jsonify({
                "status": "error",
                "message": "El proyecto contiene demasiados documentos asociados para transferirlo de forma segura en una única operación."
            }), 413

        was_published = bool(project_meta.get("publicada"))
        next_state = "publicada" if was_published else ("compartido" if action == "share" else "recuperado")
        destination_project_fields = dict(source_project.get("fields") or {})
        for field_name in ("uid", "owner_uid", "uid_creador"):
            if field_name in destination_project_fields:
                destination_project_fields[field_name] = {"stringValue": recipient_uid}
        for field_name in ("email", "owner_email", "email_creador"):
            if field_name in destination_project_fields:
                destination_project_fields[field_name] = {"stringValue": recipient_email}
        destination_project_fields["administrador_controla"] = {"booleanValue": False}
        destination_project_fields["estado_publicacion"] = {"stringValue": next_state}

        destination_writes = [{
            "update": {
                "name": _firestore_rest_document_name(destination_path),
                "fields": destination_project_fields
            },
            "currentDocument": {"exists": False}
        }]
        source_document_paths = [source_path]
        source_document_versions = {source_path: source_project.get("updateTime")}
        for collection_name, documents in subcollections.items():
            for document in documents:
                document_name = str(document.get("name") or "")
                if not document_name:
                    raise RuntimeError(f"Firestore no devolvió el nombre de un documento de {collection_name}.")
                document_id = document_name.rsplit("/", 1)[-1]
                source_document_path = f"{source_path}/{collection_name}/{document_id}"
                source_document_paths.append(source_document_path)
                source_document_versions[source_document_path] = document.get("updateTime")
                destination_writes.append({
                    "update": {
                        "name": _firestore_rest_document_name(f"{destination_path}/{collection_name}/{document_id}"),
                        "fields": dict(document.get("fields") or {})
                    },
                    "currentDocument": {"exists": False}
                })

        _firestore_rest_commit(destination_writes, auth_info["raw_token"])

        catalog_update_data = {
            "proyecto_id": safe_pid,
            "publicada": was_published,
            "estado": next_state,
            "uid_creador": recipient_uid,
            "email_creador": recipient_email,
            "administrador_controla": False,
            "admin_compartido": action == "share",
            "admin_compartido_uid": recipient_uid if action == "share" else "",
            "admin_compartido_email": recipient_email if action == "share" else "",
            "admin_compartido_por_uid": auth_info["uid"] if action == "share" else "",
            "admin_compartido_por_email": auth_info["email"] if action == "share" else "",
            "updatedAt": "__SERVER_TIMESTAMP__"
        }
        if not catalog_exists:
            for field_name in (
                "titulo", "sinopsis", "genero", "duracion", "duracion_segundos",
                "anio", "bloques_count", "tipo_medio", "ad_volume",
                "custom_audio_url", "portada_preview_url", "portada_directa_url",
                "acepta_derechos_autor", "submitted_at"
            ):
                if project_meta.get(field_name) is not None:
                    catalog_update_data[field_name] = project_meta[field_name]
            catalog_update_data["tipo_medio"] = catalog_update_data.get("tipo_medio") or "video"
            catalog_update_data["video_source_url"] = (
                project_meta.get("video_source_url")
                or project_meta.get("video_url")
                or _firestore_val_to_py((source_project.get("fields") or {}).get("video_url"))
                or ""
            )
            if not catalog_update_data.get("titulo"):
                catalog_update_data["titulo"] = _firestore_val_to_py(
                    (source_project.get("fields") or {}).get("name")
                ) or "Sin título"

        catalog_path = f"catalogo_peliculas/{safe_pid}"
        catalog_owner_update = {
            "update": {
                "name": _firestore_rest_document_name(catalog_path),
                "fields": {
                    field_name: _py_to_firestore_val(value)
                    for field_name, value in catalog_update_data.items()
                }
            },
            "updateMask": {"fieldPaths": list(catalog_update_data.keys())},
            "currentDocument": {"exists": catalog_exists}
        }
        source_delete_writes = []
        for path in source_document_paths:
            update_time = source_document_versions.get(path)
            precondition = {"updateTime": update_time} if update_time else {"exists": True}
            source_delete_writes.append({
                "delete": _firestore_rest_document_name(path),
                "currentDocument": precondition
            })
        source_delete_writes.append(catalog_owner_update)

        try:
            _firestore_rest_commit(source_delete_writes, auth_info["raw_token"])
        except Exception as transfer_error:
            rollback_writes = [
                {"delete": _firestore_rest_document_name(f"{destination_path}/{collection_name}/{document.get('name', '').rsplit('/', 1)[-1]}"),
                 "currentDocument": {"exists": True}}
                for collection_name, documents in subcollections.items()
                for document in documents
            ]
            rollback_writes.append({
                "delete": _firestore_rest_document_name(destination_path),
                "currentDocument": {"exists": True}
            })
            try:
                _firestore_rest_commit(rollback_writes, auth_info["raw_token"])
            except Exception as rollback_error:
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": (
                        f"No se completó la transferencia y el proyecto original se conserva, "
                        f"pero no se pudo limpiar la copia de destino: {rollback_error}"
                    )
                }), 500
            raise RuntimeError(f"No se completó la transferencia; se conservó el proyecto original. {transfer_error}")

        meta.update({
            "proyecto_id": safe_pid,
            "uid_creador": recipient_uid,
            "email_creador": recipient_email,
            "estado": next_state,
            "publicada": was_published,
            "administrador_controla": False,
            "admin_compartido": action == "share",
            "admin_compartido_uid": recipient_uid if action == "share" else "",
            "admin_compartido_email": recipient_email if action == "share" else "",
            "admin_compartido_por_uid": auth_info["uid"] if action == "share" else "",
            "admin_compartido_por_email": auth_info["email"] if action == "share" else ""
        })
        warning = ""
        try:
            _guardar_meta_catalogo(safe_pid, meta)
        except Exception as meta_error:
            warning = "No se pudo actualizar la copia local de metadatos; Firestore conserva al nuevo propietario."
            print(f"[Transferencia Catálogo Warning] {safe_pid}: {meta_error}", flush=True)

        try:
            pending_raw = redis_client.hget("catalogo:pending_meta", safe_pid)
            if pending_raw:
                pending_meta = json.loads(pending_raw)
                if isinstance(pending_meta, dict):
                    pending_meta.update({
                        "uid_creador": recipient_uid,
                        "email_creador": recipient_email,
                        "estado": next_state,
                        "publicada": was_published,
                        "administrador_controla": False,
                        "admin_compartido": action == "share",
                        "admin_compartido_uid": recipient_uid if action == "share" else "",
                        "admin_compartido_email": recipient_email if action == "share" else "",
                        "admin_compartido_por_uid": auth_info["uid"] if action == "share" else "",
                        "admin_compartido_por_email": auth_info["email"] if action == "share" else ""
                    })
                    redis_client.hset(
                        "catalogo:pending_meta",
                        safe_pid,
                        json.dumps(pending_meta, ensure_ascii=False)
                    )
        except Exception as redis_error:
            print(f"[Transferencia Catálogo Warning] No se pudo actualizar Redis para {safe_pid}: {redis_error}", flush=True)

        response_data = {
            "status": "success",
            "message": (
                f"Proyecto compartido con {recipient_email}; seguirá visible en el panel del administrador."
                if action == "share"
                else "Proyecto recuperado en el panel del administrador con los últimos cambios."
            )
        }
        if warning:
            response_data["warning"] = warning
        return jsonify(response_data), 200

    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"Error al transferir el proyecto: {str(e)}"}), 500


@app.route('/api/admin/catalogo/upload-directo-chunk', methods=['POST', 'OPTIONS'])
def api_admin_upload_directo_chunk():
    """
    Subida directa por fragmentos (8 MB) al volumen persistente /app/catalogo en el VPS
    para el panel de subida del Superadministrador en cineparaciegos.com (sin Firebase Storage).
    Soporta .mp3, .wav (se convierte a .mp3), .mp4 (optimizado web +faststart) e imágenes de portada (.webp/.jpg/.png).
    Autodetecta la duración real del audio o video en el servidor.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para subir archivos directamente al catálogo."}), 403

        file_obj = request.files.get("file")
        if not file_obj:
            return jsonify({"status": "error", "message": "No se recibió archivo."}), 400

        upload_id = _sanitizar_project_id(request.form.get("upload_id") or f"cpc_{int(time.time())}_{uuid.uuid4().hex[:6]}")
        chunk_index = int(request.form.get("chunk_index", 0))
        total_chunks = int(request.form.get("total_chunks", 1))
        orig_filename = request.form.get("filename") or file_obj.filename or "media.mp3"
        kind = (request.form.get("kind") or "media").strip().lower()  # "portada" o "media"

        _, ext = os.path.splitext(orig_filename.lower())
        if kind == "portada":
            if ext not in (".webp", ".jpg", ".jpeg", ".png", ".avif"):
                ext = ".webp"
        else:
            if ext not in (".mp3", ".wav", ".mp4"):
                return jsonify({"status": "error", "message": "Formato multimedia no permitido. Usa .MP3, .WAV o .MP4."}), 400

        os.makedirs(CATALOGO_DIR, exist_ok=True)
        part_path = os.path.join(CATALOGO_DIR, f"{upload_id}_{kind}.part")
        mode = "wb" if chunk_index == 0 else "ab"
        with open(part_path, mode) as f_out:
            file_obj.save(f_out)

        if chunk_index < total_chunks - 1:
            return jsonify({
                "status": "success",
                "completed": False,
                "chunk_index": chunk_index,
                "total_chunks": total_chunks,
                "upload_id": upload_id
            }), 200

        ts_now = int(time.time())
        if kind == "portada":
            final_webp_name = f"{upload_id}.webp"
            final_webp_path = os.path.join(CATALOGO_DIR, final_webp_name)
            try:
                optimizar_portada_a_webp(final_webp_path, image_str=part_path)
            finally:
                if os.path.exists(part_path):
                    try:
                        os.remove(part_path)
                    except Exception:
                        pass
            return jsonify({
                "status": "success",
                "completed": True,
                "upload_id": upload_id,
                "portada_url": f"{PUBLIC_API_URL}/api/catalogo/media/{final_webp_name}?v={ts_now}"
            }), 200

        # kind == "media" (.mp3, .wav o .mp4)
        raw_assembled = os.path.join(CATALOGO_DIR, f"{upload_id}_raw{ext}")
        if os.path.exists(raw_assembled):
            try:
                os.remove(raw_assembled)
            except Exception:
                pass
        os.replace(part_path, raw_assembled)

        tipo_medio = "audio"
        audio_url = ""
        video_url = ""
        auto_cover_url = ""
        dur_seg = 0.0

        if ext == ".mp4":
            tipo_medio = "video"
            final_mp4_name = f"{upload_id}.mp4"
            final_mp4_path = os.path.join(CATALOGO_DIR, final_mp4_name)
            optimizar_video_web(raw_assembled, max_duracion_seg=None)
            os.replace(raw_assembled, final_mp4_path)
            dur_seg = detectar_duracion_segundos(final_mp4_path)
            video_url = f"{PUBLIC_API_URL}/api/catalogo/media/{final_mp4_name}?v={ts_now}"

            auto_cover_name = f"{upload_id}_autocover.webp"
            auto_cover_path = os.path.join(CATALOGO_DIR, auto_cover_name)
            try:
                optimizar_portada_a_webp(auto_cover_path, fallback_video_path=final_mp4_path)
                auto_cover_url = f"{PUBLIC_API_URL}/api/catalogo/media/{auto_cover_name}?v={ts_now}"
            except Exception:
                pass

        elif ext == ".wav":
            final_mp3_name = f"{upload_id}.mp3"
            final_mp3_path = os.path.join(CATALOGO_DIR, final_mp3_name)
            try:
                dur_seg = convertir_audio_a_mp3_catalogo(raw_assembled, final_mp3_path, bitrate="128k")
            finally:
                if os.path.exists(raw_assembled):
                    try:
                        os.remove(raw_assembled)
                    except Exception:
                        pass
            audio_url = f"{PUBLIC_API_URL}/api/catalogo/media/{final_mp3_name}?v={ts_now}"

        else:  # .mp3
            final_mp3_name = f"{upload_id}.mp3"
            final_mp3_path = os.path.join(CATALOGO_DIR, final_mp3_name)
            os.replace(raw_assembled, final_mp3_path)
            dur_seg = detectar_duracion_segundos(final_mp3_path)
            audio_url = f"{PUBLIC_API_URL}/api/catalogo/media/{final_mp3_name}?v={ts_now}"

        dur_texto = formatear_duracion_humana_catalogo(dur_seg) or "Audio AD"
        return jsonify({
            "status": "success",
            "completed": True,
            "upload_id": upload_id,
            "tipo_medio": tipo_medio,
            "audio_url": audio_url,
            "video_url": video_url,
            "auto_cover_url": auto_cover_url,
            "duracion_segundos": dur_seg,
            "duracion": dur_texto
        }), 200

    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": "No se pudo procesar el archivo multimedia. Inténtalo nuevamente."}), 500


@app.route('/api/catalogo/media/<path:filename>', methods=['GET', 'HEAD', 'OPTIONS'])
def serve_catalogo_media(filename):
    """
    3. Endpoint ligero para servir videos MP4, audios MP3/WAV y portadas WebP desde /app/catalogo
    con soporte nativo de HTTP 206 Partial Content (Byte-Range requests) para streaming fluido.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, HEAD, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    safe_name = os.path.basename(filename)
    _, ext = os.path.splitext(safe_name.lower())
    if ext not in ('.mp3', '.wav', '.mp4', '.webp'):
        return jsonify({"status": "error", "message": "Tipo de medio no permitido."}), 403

    target_dir = None
    for cand_dir in (CATALOGO_DIR, CATALOGO_VIDEOS_DIR):
        if os.path.exists(os.path.join(cand_dir, safe_name)):
            target_dir = cand_dir
            break

    if not target_dir:
        return jsonify({"status": "error", "message": "Archivo no encontrado en el catálogo."}), 404

    resp = send_from_directory(target_dir, safe_name, conditional=True)
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Expose-Headers'] = 'Content-Range, Content-Length, Accept-Ranges'
    resp.headers['Accept-Ranges'] = 'bytes'
    if '_preview.' not in safe_name:
        resp.headers['Cache-Control'] = 'public, max-age=86400'
    else:
        resp.headers['Cache-Control'] = 'no-cache'
    return resp


# ==============================================================================
# EXPORTACIÓN DIRECTA DE VIDEO .MP4 AUDIODESCRITO (VIDEO + AUDIO ORIGINAL + AD EN UNA SOLA PISTA)
# ==============================================================================
@app.route('/exportar-video-mp4', methods=['POST', 'OPTIONS'])
def api_exportar_video_mp4():
    """
    Exporta y descarga un archivo .MP4 único que combina:
    - Imagen del video original
    - Audio original del video + pista de audiodescripción IA mezclados en UNA SOLA pista de audio AAC
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    data = request.json or {}
    video_url = (data.get("video_url") or "").strip()
    proyecto_id = (data.get("proyecto_id") or "").strip()
    bloques_editados = data.get("bloques") if isinstance(data.get("bloques"), list) else []
    try:
        ad_volume = max(0.0, min(2.0, float(data.get("ad_volume", 1.0))))
    except (TypeError, ValueError):
        ad_volume = 1.0

    if not video_url or not proyecto_id:
        return jsonify({"status": "error", "message": "Faltan datos del proyecto para exportar el video MP4."}), 400

    safe_pid = _sanitizar_project_id(proyecto_id)
    export_mp4_path = os.path.join(TEMP_DIR, f"{safe_pid}_audiodescrito_export.mp4")

    try:
        generar_mp4_catalogo(
            safe_pid,
            video_url,
            bloques_editados,
            ad_volume,
            export_mp4_path
        )
        if not os.path.exists(export_mp4_path) or os.path.getsize(export_mp4_path) < 1000:
            return jsonify({"status": "error", "message": "No se pudo ensamblar el video MP4 audiodescrito."}), 500

        return send_file(
            export_mp4_path,
            as_attachment=True,
            download_name=f"video_audiodescrito_{safe_pid}.mp4",
            mimetype="video/mp4"
        )
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": f"No se pudo exportar el video MP4: {str(e)}"}), 500


def preparar_video_original_y_pista_ad_catalogo(project_id, video_url, bloques, ad_volume, dest_video_orig_path, dest_ad_track_path):
    """
    Prepara los DOS archivos separados para el reproductor de video de CineParaCiegos.com:
    1. dest_video_orig_path: Video .MP4 original (con su audio original intacto, sin audiodescripción quemada).
    2. dest_ad_track_path: Pista .MP3 sincronizada exclusivamente con las voces de audiodescripción y silencios exactos.
    De este modo, en CineParaCiegos.com la audiodescripción viene ACTIVADA por defecto para personas ciegas,
    y cualquier espectador puede desactivarla o activarla en tiempo real desde el reproductor.
    """
    safe_pid = _sanitizar_project_id(project_id)
    os.makedirs(os.path.dirname(dest_video_orig_path), exist_ok=True)
    os.makedirs(os.path.dirname(dest_ad_track_path), exist_ok=True)

    local_existing = _resolver_video_local_proyecto(safe_pid, video_url)
    if local_existing:
        src_video_path = local_existing
    else:
        if not video_url:
            raise RuntimeError("No se encontró el archivo de video del proyecto.")
        src_video_path = os.path.join(CATALOGO_VIDEOS_DIR, f"{safe_pid}_original.mp4")
        descargar_video(video_url, src_video_path)

    # 1. Copiar video original limpio (con +faststart garantizado si no venía del catálogo optimizado)
    if os.path.abspath(src_video_path) != os.path.abspath(dest_video_orig_path):
        tmp_v = dest_video_orig_path + ".tmp.mp4"
        shutil.copy2(src_video_path, tmp_v)
        if not src_video_path.startswith(os.path.abspath(CATALOGO_VIDEOS_DIR)):
            optimizar_video_web(tmp_v, max_duracion_seg=None)
        os.replace(tmp_v, dest_video_orig_path)

    duracion_total = detectar_duracion_segundos(dest_video_orig_path)

    # 2. Generar pista sincronizada exclusiva de audiodescripción (silencio base + bloques IA en sus segundos exactos)
    temp_wav = os.path.join(TEMP_DIR, f"ad_only_{safe_pid}_{uuid.uuid4().hex}.wav")
    temp_mp3 = dest_ad_track_path + ".tmp.mp3"
    rutas_archivos_ad = []
    pistas_ad = []

    try:
        ad_vol = max(0.0, min(2.0, float(ad_volume if ad_volume is not None else 1.0)))
    except (TypeError, ValueError):
        ad_vol = 1.0

    try:
        bloques_ordenados = sorted(bloques or [], key=lambda x: float(x.get("start", 0) or 0))
        for i, bloque in enumerate(bloques_ordenados):
            texto = str(bloque.get("text") or "").strip()
            if not texto:
                continue
            inicio_clip = max(0.0, float(bloque.get("start", 0) or 0.0))
            voz_id = str(bloque.get("voice") or "es-MX-JorgeNeural").strip()
            rate = str(bloque.get("rate") or "+0%").strip()

            path_audio = generar_audio_pro(texto, i, voz_id, proyecto_id=safe_pid, rate=rate)
            if not path_audio or not os.path.exists(path_audio):
                continue

            rutas_archivos_ad.append(path_audio)
            ad_clip = AudioFileClip(path_audio)
            if ad_vol != 1.0:
                ad_clip = ad_clip.volumex(ad_vol)
            ad_clip = ad_clip.set_start(inicio_clip)
            pistas_ad.append(ad_clip)

        if duracion_total <= 0:
            duracion_total = max([float(b.get("end", 0) or 0) for b in bloques_ordenados] + [10.0])

        def _silencio_base(t):
            if isinstance(t, np.ndarray):
                return np.zeros((len(t), 2))
            return np.zeros(2)

        pista_silencio = AudioClip(_silencio_base, duration=duracion_total)
        pista_silencio.fps = 44100

        pista_ad_compuesta = CompositeAudioClip([pista_silencio] + pistas_ad)
        pista_ad_compuesta.duration = duracion_total
        pista_ad_compuesta.fps = 44100
        pista_ad_compuesta.write_audiofile(temp_wav, fps=44100, codec="pcm_s16le", verbose=False, logger=None)

        cmd_ff = [
            "ffmpeg", "-y",
            "-i", temp_wav,
            "-vn",
            "-acodec", "libmp3lame",
            "-b:a", "96k",
            "-ar", "44100",
            temp_mp3
        ]
        res = subprocess.run(cmd_ff, capture_output=True, text=True, timeout=600)
        if res.returncode != 0 or not os.path.exists(temp_mp3) or os.path.getsize(temp_mp3) < 300:
            raise RuntimeError(f"FFmpeg falló al codificar pista AD sincronizada: {res.stderr[-250:]}")

        os.replace(temp_mp3, dest_ad_track_path)
        return duracion_total
    finally:
        for clip in pistas_ad:
            try:
                clip.close()
            except Exception:
                pass
        for p_tmp in [temp_wav, temp_mp3] + rutas_archivos_ad:
            if p_tmp and os.path.exists(p_tmp):
                try:
                    os.remove(p_tmp)
                except Exception:
                    pass


@app.route('/api/admin/catalogo/cola', methods=['GET', 'OPTIONS'])
def api_admin_listar_cola_catalogo():
    """
    Une las solicitudes de metadatos locales, Redis y Firestore para mostrarlas en Admin y Dashboard.
    """
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para consultar esta sección."}), 403

        items_map = {}

        def agregar_item(project_id, data):
            if not isinstance(data, dict):
                return
            try:
                pid = _sanitizar_project_id(project_id or data.get("proyecto_id") or data.get("id"))
            except ValueError:
                return
            previous_item = items_map.get(pid, {})
            try:
                previous_submission = int(previous_item.get("submitted_at") or 0)
            except (TypeError, ValueError):
                previous_submission = 0
            try:
                incoming_submission = int(data.get("submitted_at") or 0)
            except (TypeError, ValueError):
                incoming_submission = 0

            item = dict(previous_item)
            item.update(data)
            if previous_submission > 0 and previous_submission >= incoming_submission:
                for field_name in ("estado", "publicada", "uid_creador", "email_creador", "administrador_controla"):
                    if field_name in previous_item:
                        item[field_name] = previous_item[field_name]
            item["id"] = pid
            item["proyecto_id"] = pid
            item["video_source_url"] = item.get("video_source_url") or item.get("video_url") or ""
            item["video_url"] = item.get("video_url") or item["video_source_url"]
            item["custom_audio_url"] = item.get("custom_audio_url") or item.get("audio_publicacion_url") or ""
            item["portada_url"] = (
                item.get("portada_url")
                or item.get("portada_preview_url")
                or item.get("portada_fallback_str")
                or item.get("portada_directa_url")
                or ""
            )
            item["bloques_count"] = item.get("bloques_count")
            if item["bloques_count"] is None:
                bloques_item = item.get("bloques") or []
                item["bloques_count"] = len([
                    bloque for bloque in bloques_item
                    if isinstance(bloque, dict) and str(bloque.get("text") or "").strip()
                ])
            item["estado"] = item.get("estado") or ("publicada" if item.get("publicada") else "en_revision")
            item["publicada"] = bool(item.get("publicada")) or item["estado"] == "publicada"
            item["tipo_medio"] = item.get("tipo_medio") or "video"
            items_map[pid] = item

        if os.path.exists(CATALOGO_DIR):
            for fn in os.listdir(CATALOGO_DIR):
                if fn.startswith("meta_") and fn.endswith(".json"):
                    full_p = os.path.join(CATALOGO_DIR, fn)
                    try:
                        with open(full_p, "r", encoding="utf-8") as f_m:
                            m_data = json.load(f_m)
                        if isinstance(m_data, dict):
                            pid = m_data.get("proyecto_id") or fn[5:-5]
                            agregar_item(pid, m_data)
                        else:
                            print(f"[Cola Catálogo Warning] Metadatos inválidos en {full_p}.", flush=True)
                    except (OSError, ValueError) as meta_error:
                        print(f"[Cola Catálogo Warning] No se pudo leer {full_p}: {meta_error}", flush=True)

        try:
            for raw_pid, raw_json in redis_client.hgetall("catalogo:pending_meta").items():
                try:
                    pid = raw_pid.decode("utf-8") if isinstance(raw_pid, bytes) else str(raw_pid)
                    payload = raw_json.decode("utf-8") if isinstance(raw_json, bytes) else str(raw_json)
                    agregar_item(pid, json.loads(payload))
                except (UnicodeDecodeError, ValueError) as redis_item_error:
                    print(f"[Cola Catálogo Warning] Metadatos Redis inválidos: {redis_item_error}", flush=True)
        except Exception as redis_error:
            print(f"[Cola Catálogo Warning] No se pudo leer la cola Redis: {redis_error}", flush=True)

        try:
            for firestore_item in firestore_list_collection(
                "catalogo_peliculas",
                bearer_token=auth_info["raw_token"]
            ):
                agregar_item(firestore_item.get("proyecto_id") or firestore_item.get("id"), firestore_item)
        except Exception as firestore_error:
            print(f"[Cola Catálogo Warning] No se pudo leer Firestore: {firestore_error}", flush=True)
            if not items_map:
                raise

        def submitted_at(item):
            try:
                return int(item.get("submitted_at") or 0)
            except (TypeError, ValueError):
                return 0

        ordered_items = sorted(items_map.values(), key=submitted_at, reverse=True)
        items = []
        for item in ordered_items:
            if item.get("estado") == "rechazada":
                continue
            creator_uid = str(item.get("uid_creador") or "").strip()
            if creator_uid and not item["publicada"] and not firestore_get_doc(
                f"usuarios/{creator_uid}/proyectos/{item['proyecto_id']}",
                bearer_token=auth_info["raw_token"]
            ):
                continue
            portada_directa = item.get("portada_directa_url") or item.get("portada_fallback_str") or ""
            if not str(portada_directa).startswith(("http://", "https://")):
                portada_directa = ""
            try:
                bloques_count = int(item.get("bloques_count") or 0)
            except (TypeError, ValueError):
                bloques_count = 0
            items.append({
                "id": item["id"],
                "proyecto_id": item["proyecto_id"],
                "publicada": item["publicada"],
                "estado": item["estado"],
                "uid_creador": item.get("uid_creador") or "",
                "administrador_controla": bool(item.get("administrador_controla")),
                "admin_compartido": bool(item.get("admin_compartido")),
                "admin_compartido_uid": item.get("admin_compartido_uid") or "",
                "email_creador": item.get("email_creador") or "",
                "titulo": item.get("titulo") or "Sin título",
                "sinopsis": item.get("sinopsis") or "",
                "genero": item.get("genero") or "Cortometraje",
                "duracion": item.get("duracion") or "",
                "duracion_segundos": item.get("duracion_segundos") or 0,
                "tipo_medio": item["tipo_medio"],
                "audio_url": item.get("audio_url") or "",
                "video_url": item["video_url"],
                "video_source_url": item["video_source_url"],
                "ad_track_url": item.get("ad_track_url") or "",
                "tiene_ad_separada": bool(item.get("tiene_ad_separada")),
                "portada_url": item["portada_url"],
                "portada_preview_url": item.get("portada_preview_url") or "",
                "portada_directa_url": portada_directa,
                "custom_audio_url": item["custom_audio_url"],
                "bloques_count": bloques_count,
                "video_preservado": bool(item["video_source_url"]),
                "bloques_ad_guardados": bloques_count,
                "submitted_at": item.get("submitted_at") or 0,
                "anio": item.get("anio") or datetime.now(timezone.utc).year
            })
        return jsonify({"status": "success", "items": items}), 200
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ==============================================================================
# CATÁLOGO DE PERFILES INDEPENDIENTES (COLABORADORES Y EQUIPO EN CINEPARACIEGOS.COM)
# ==============================================================================
def _ruta_perfiles_catalogo():
    return os.path.join(CATALOGO_DIR, "perfiles_cineparaciegos.json")

def _leer_perfiles_catalogo():
    p = _ruta_perfiles_catalogo()
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def _guardar_perfiles_catalogo(lista):
    os.makedirs(CATALOGO_DIR, exist_ok=True)
    p = _ruta_perfiles_catalogo()
    tmp_p = p + ".tmp"
    with open(tmp_p, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=2)
    os.replace(tmp_p, p)

def _optimizar_foto_perfil_webp(dest_webp_path, raw_bytes=None, foto_url=None):
    """Recorta al centro en proporción cuadrada 1:1 (400x400) para lucir nítida en máscara circular."""
    img_bytes = raw_bytes
    if not img_bytes and foto_url:
        s = str(foto_url).strip()
        if s.startswith("http://") or s.startswith("https://"):
            with httpx.Client(trust_env=False, timeout=15.0, follow_redirects=True) as client:
                r = client.get(s)
                if r.status_code == 200 and len(r.content) > 300:
                    img_bytes = r.content
    if not img_bytes:
        return False

    im = Image.open(io.BytesIO(img_bytes))
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    if im.mode != "RGB":
        im = im.convert("RGB")
    im_sq = ImageOps.fit(im, (400, 400), method=Image.Resampling.LANCZOS)
    os.makedirs(os.path.dirname(dest_webp_path), exist_ok=True)
    tmp_w = dest_webp_path + ".tmp.webp"
    im_sq.save(tmp_w, format="WEBP", quality=84, method=6)
    os.replace(tmp_w, dest_webp_path)
    return True

@app.route('/api/catalogo/perfiles', methods=['GET', 'OPTIONS'])
def api_listar_perfiles_catalogo():
    """Lista públicamente los perfiles independientes de colaboradores e integrantes del proyecto."""
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp
    return jsonify({"status": "success", "perfiles": _leer_perfiles_catalogo()}), 200

@app.route('/api/admin/catalogo/perfiles', methods=['POST', 'OPTIONS'])
def api_admin_crear_perfil_catalogo():
    """Permite al Administrador agregar un perfil independiente (Foto circular + Nombre + Título + Descripción breve)."""
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para agregar perfiles."}), 403

        foto_bytes = None
        foto_url_input = ""
        if request.content_type and "multipart/form-data" in request.content_type.lower():
            form = request.form
            nombre = (form.get("nombre") or "").strip()
            titulo = (form.get("titulo") or "").strip()
            descripcion = (form.get("descripcion") or "").strip()
            foto_url_input = (form.get("foto_url") or "").strip()
            f_obj = request.files.get("foto")
            if f_obj and f_obj.filename:
                foto_bytes = f_obj.read()
        else:
            body = (request.json if request.is_json else {}) or {}
            nombre = str(body.get("nombre") or "").strip()
            titulo = str(body.get("titulo") or "").strip()
            descripcion = str(body.get("descripcion") or "").strip()
            foto_url_input = str(body.get("foto_url") or "").strip()

        if not nombre or not titulo or not descripcion:
            return jsonify({"status": "error", "message": "Completa Nombre, Título y Descripción breve."}), 400

        perfil_id = f"pf_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        foto_final_url = ""
        if foto_bytes or foto_url_input:
            webp_name = f"perfil_{perfil_id}.webp"
            webp_path = os.path.join(CATALOGO_DIR, webp_name)
            try:
                if _optimizar_foto_perfil_webp(webp_path, raw_bytes=foto_bytes, foto_url=foto_url_input):
                    foto_final_url = f"{PUBLIC_API_URL}/api/catalogo/media/{webp_name}?v={int(time.time())}"
                elif foto_url_input:
                    foto_final_url = foto_url_input
            except Exception as e_img:
                print(f"[Perfil Foto Warning] {e_img}", flush=True)
                if foto_url_input:
                    foto_final_url = foto_url_input

        nuevo_perfil = {
            "id": perfil_id,
            "nombre": nombre,
            "titulo": titulo,
            "descripcion": descripcion,
            "foto_url": foto_final_url,
            "created_at": int(time.time())
        }
        perfiles = _leer_perfiles_catalogo()
        perfiles.append(nuevo_perfil)
        _guardar_perfiles_catalogo(perfiles)

        return jsonify({
            "status": "success",
            "message": f"Perfil de {nombre} agregado correctamente.",
            "perfil": nuevo_perfil
        }), 200
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": "No se pudo guardar el perfil."}), 500

@app.route('/api/admin/catalogo/perfiles/<perfil_id>', methods=['DELETE', 'POST', 'OPTIONS'])
def api_admin_eliminar_perfil_catalogo(perfil_id):
    """Permite al Administrador eliminar un perfil independiente del catálogo."""
    if request.method == 'OPTIONS':
        resp = Response()
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'DELETE, POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = '*'
        return resp

    try:
        auth_info = verificar_token_firebase_request()
        if auth_info["email"] != ADMIN_EMAIL:
            return jsonify({"status": "error", "message": "No tienes permisos para eliminar perfiles."}), 403

        safe_id = _sanitizar_project_id(perfil_id)
        perfiles = _leer_perfiles_catalogo()
        nuevos = [p for p in perfiles if p.get("id") != safe_id]
        _guardar_perfiles_catalogo(nuevos)

        webp_path = os.path.join(CATALOGO_DIR, f"perfil_{safe_id}.webp")
        if os.path.exists(webp_path):
            try:
                os.remove(webp_path)
            except Exception:
                pass

        return jsonify({"status": "success", "message": "Perfil eliminado correctamente.", "id": safe_id}), 200
    except PermissionError as pe:
        return jsonify({"status": "error", "message": str(pe)}), 401
    except Exception as e:
        return jsonify({"status": "error", "message": "No se pudo eliminar el perfil."}), 500

if __name__ == '__main__':
    port = int(os.environ.get("FLASK_PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)