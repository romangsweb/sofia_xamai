#!/usr/bin/env python3
"""
Sofía - Chatbot de soporte SAP Business One para XAMAI
Qdrant + Ollama (llama3.2:3b) via Telegram
"""
import requests
import os
import time
from datetime import datetime

TG_TOKEN   = os.environ.get("TG_TOKEN", "")
QDRANT_URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
COLLECTION = os.environ.get("QDRANT_COLLECTION", "sap_support_qa")
MODEL      = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")

def log(msg):
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{ts}] {msg}", flush=True)

def get_embedding(text):
    try:
        r = requests.post(f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBED_MODEL, "prompt": text}, timeout=30)
        return r.json().get("embedding")
    except:
        return None

MODULO_KEYWORDS = {
    "COMPRAS":                                     ["compra", "proveedor", "factura proveedor", "pedido de compra", "oferta de compra", "importacion", "anexo compras", "ruta adjunto", "acuerdo global"],
    "VENTAS":                                      ["venta", "cliente", "factura venta", "pedido venta", "oferta venta", "cotizacion"],
    "INVENTARIO":                                  ["inventario", "articulo", "almacen", "stock", "existencia", "lista de precios"],
    "PRODUCCIÓN":                                  ["produccion", "producción", "orden de produccion", "manufactura", "costo produccion", "cantidad planificada", "cantidad producida", "fases", "etapas"],
    "FINANZAS":                                    ["contabilidad", "financiero", "estado financiero", "asiento", "costo de bienes", "ganancia bruta"],
    "GESTION DE BANCOS":                           ["banco", "cheque", "cobro", "transferencia", "conciliacion bancaria", "transaccion periodica"],
    "CONTA-E":                                     ["conta-e", "cfdi", "buzon", "validador", "e.firma", "carga manual", "buzón"],
    "FACTURE / PAC SIMPLE":                        ["timbre", "facture", "fatur-e", "pac simple", "timbres", "esquema de pago"],
    "DTW DATA TRANSFER":                           ["dtw", "data transfer", "carga masiva", "plantilla"],
    "RSP":                                         ["rsp", "respaldo", "backup"],
    "DBP o DB PROTECTOR":                          ["db protector", "dbp"],
    "ADMINISTRACION / GESTION":                    ["busqueda formateada", "búsqueda formateada", "parametrizacion", "parametrización"],
}

def detect_modulo(query):
    q = query.lower()
    for modulo, keywords in MODULO_KEYWORDS.items():
        for kw in keywords:
            if kw in q:
                return modulo
    return None

def search_qdrant(query, top_k=3):
    embedding = get_embedding(query)
    if not embedding:
        return []
    modulo = detect_modulo(query)
    try:
        if modulo:
            payload = {
                "vector": embedding,
                "limit": top_k,
                "with_payload": True,
                "filter": {"must": [{"key": "modulo", "match": {"value": modulo}}]}
            }
            r = requests.post(f"{QDRANT_URL}/collections/{COLLECTION}/points/search",
                json=payload, timeout=10)
            filtered = r.json().get("result", [])
            if not filtered:
                payload.pop("filter")
                r = requests.post(f"{QDRANT_URL}/collections/{COLLECTION}/points/search",
                    json=payload, timeout=10)
        else:
            r = requests.post(f"{QDRANT_URL}/collections/{COLLECTION}/points/search",
                json={"vector": embedding, "limit": top_k, "with_payload": True}, timeout=10)
        results = []
        for point in r.json().get("result", []):
            p = point.get("payload", {})
            results.append({
                "pregunta":    p.get("pregunta",    ""),
                "respuesta":   p.get("respuesta",   ""),
                "modulo":      p.get("modulo",      ""),
                "url_video":   p.get("url_video",   ""),
                "tiene_video": p.get("tiene_video", False),
                "score":       point.get("score",   0)
            })
        return results
    except:
        return []

def generate_response(query, results):
    if not results:
        return "No encontré información sobre ese tema en SAP Business One. ¿Puedes darme más detalles?"
    context = ""
    video_url = None
    for i, r in enumerate(results):
        context += f"\nRef {i+1} (Módulo: {r['modulo']}):\n"
        context += f"Pregunta: {r['pregunta']}\nRespuesta: {r['respuesta']}\n"
        if not video_url and r.get("tiene_video") and r.get("url_video"):
            video_url = r["url_video"]
    prompt = f"""Eres Sofía, asistente de soporte SAP Business One de XAMAI.
REGLAS ESTRICTAS:
- Responde SIEMPRE sobre SAP Business One (SAP B1). Nunca sobre SAP ECC, S/4HANA ni SAP Enterprise salvo que el usuario lo pida explícitamente.
- Si la pregunta no menciona el sistema, asume que es SAP Business One.
- Usa SOLO la información del contexto. No inventes pasos ni funciones.
- Responde en español, directo y conciso. Máximo 3 párrafos.
- No menciones referencias internas, números de ref ni procesos de búsqueda.
- Si el contexto no tiene la respuesta exacta, da lo más cercano y di claramente qué no pudiste confirmar.

Contexto:
{context}

Pregunta: {query}"""
    try:
        r = requests.post(f"{OLLAMA_URL}/api/generate",
            json={"model": MODEL, "prompt": prompt, "stream": False}, timeout=60)
        answer = r.json().get("response", "").strip()
        if not answer:
            answer = results[0]["respuesta"]
    except:
        answer = results[0]["respuesta"]
    for frase in ["ref 1", "ref 2", "ref 3", "lo siento, pero no puedo", "referencias anteriores"]:
        if frase in answer.lower():
            answer = results[0]["respuesta"]
            break
    if video_url:
        answer += f"\n\n📹 Video relacionado:\n{video_url}"
    return answer

def send_telegram(chat_id, text):
    if len(text) > 4000:
        text = text[:3997] + "..."
    try:
        requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": text}, timeout=10)
    except:
        pass

def send_typing(chat_id):
    try:
        requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendChatAction",
            json={"chat_id": chat_id, "action": "typing"}, timeout=5)
    except:
        pass

def main():
    log("=" * 50)
    log("Sofía - Soporte SAP Business One | XAMAI")
    log(f"Modelo: {MODEL} | Colección: {COLLECTION}")
    log("=" * 50)

    for attempt in range(5):
        try:
            r = requests.get(f"{QDRANT_URL}/collections/{COLLECTION}", timeout=15)
            pts = r.json().get('result', {}).get('points_count', 0)
            log(f"Qdrant OK: {pts} vectores")
            break
        except:
            log(f"Esperando Qdrant... ({attempt+1}/5)")
            time.sleep(5)
    else:
        log("ERROR: Qdrant no responde")
        return

    log("Escuchando...")
    offset = 0

    while True:
        try:
            r = requests.get(f"https://api.telegram.org/bot{TG_TOKEN}/getUpdates",
                params={"offset": offset, "timeout": 30}, timeout=35)
            for update in r.json().get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message", {})
                if "text" not in msg:
                    continue
                chat_id   = msg["chat"]["id"]
                user_text = msg["text"].strip()
                user_name = msg["from"].get("first_name", "?")
                if user_text == "/start":
                    send_telegram(chat_id, "¡Hola! Soy Sofía, asistente de soporte SAP de XAMAI.\n\nEscribe tu pregunta sobre SAP Business One.\n\nEjemplo: ¿Cómo crear un pedido de compra?")
                    continue
                if user_text == "/help":
                    send_telegram(chat_id, "Escribe tu pregunta sobre SAP y busco en 3,000+ respuestas verificadas.\n\nMódulos: Compras, Ventas, Inventario, Finanzas, Producción, CRM, Reportes")
                    continue
                if len(user_text) < 3:
                    continue
                log(f"[{user_name}] {user_text[:80]}")
                send_typing(chat_id)
                results = search_qdrant(user_text, top_k=3)
                response = generate_response(user_text, results)
                send_telegram(chat_id, response)
                log(f"  OK ({len(response)} chars)")
        except requests.exceptions.Timeout:
            continue
        except Exception as e:
            log(f"Error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    main()
