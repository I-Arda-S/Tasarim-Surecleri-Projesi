"""
Kişiselleştirilmiş Öğrenme Asistanı — Yerel Flask REST API Sunucusu (localhost:5000)
-------------------------------------------------------------------------------------
Uç Noktalar (API_SOZLESMESI.md / Rapor Tablo 4.1):
- GET  /              -> frontend/index.html (SPA Arayüzü)
- GET  /api/health    -> Sunucu, ML modeli ve API anahtarı durum kontrolü
- POST /api/predict   -> 10 VARK yanıtından Scikit-learn modeliyle birincil/ikincil stil tahmini (< 1 sn)
- POST /api/generate  -> Seçilen konu ve stile göre Gemini API (google-genai) ile içerik & 3 soruluk test (<= 8 sn)
"""

import json
import os
import time
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from prompts import (
    SYSTEM_INSTRUCTION,
    VALID_STYLES,
    build_fallback_bundle,
    build_vark_prompt,
    sanitize_user_input,
    validate_and_sanitize_bundle,
)

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
MODEL_PATH = PROJECT_ROOT / "ml" / "vark_model.joblib"

# .env dosyasını hem bu klasörden hem de ana git reposundan yüklemeyi dene (NFR-21)
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT.parent / "Tasarim-Surecleri-Projesi" / ".env")

app = Flask(__name__, static_folder=str(FRONTEND_DIR))
CORS(app)

FEATURE_COLS = [f"q{i}" for i in range(1, 11)]
VALID_ANSWERS = {"V", "A", "R", "K"}

# ML modelini uygulama başlangıcında belleğe yükle (NFR-07: < 1 sn yanıt için)
ml_model = None
if MODEL_PATH.exists():
    ml_model = joblib.load(MODEL_PATH)
    print(f"[OK] ML modeli belleğe yüklendi: {MODEL_PATH}")
else:
    print(f"[UYARI] {MODEL_PATH} bulunamadı. Önce 'python ml/train_model.py' çalıştırın.")

# Gemini API istemcisi (Current google-genai SDK >= 3.8.0, Interactions API)
# NFR-08 (<= 8 sn) hedefi için düşük gecikmeli gemini-3.5-flash-lite + minimal thinking kullanılır
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "minimal")
GEMINI_TIMEOUT_SEC = float(os.getenv("GEMINI_TIMEOUT_SEC", "20.0"))


def get_gemini_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()


def call_gemini_json(topic: str, style: str, max_retries: int = 2) -> Dict:
    """
    Google Gemini API'yi (google-genai Interactions API) kullanarak JSON üretir.
    Geçersiz JSON/Mermaid şeması durumunda 1 kez otomatik yeniden dener (FR-22).
    """
    api_key = get_gemini_api_key()
    if not api_key or api_key == "buraya_api_anahtarinizi_yazin":
        return build_fallback_bundle(
            topic, style, reason="Sunucuda geçerli GEMINI_API_KEY tanımlı olmadığı için yedek anlatım kullanıldı."
        )

    try:
        from google import genai
    except ImportError:
        return build_fallback_bundle(
            topic, style, reason="google-genai kütüphanesi kurulu olmadığı için yedek anlatım kullanıldı."
        )

    client = genai.Client(api_key=api_key)
    prompt = build_vark_prompt(topic, style)
    last_error = ""

    for attempt in range(max_retries):
        t_try = time.perf_counter()
        try:
            interaction = client.interactions.create(
                model=GEMINI_MODEL,
                system_instruction=SYSTEM_INSTRUCTION,
                input=prompt,
                store=False,  # KVKK / gizlilik uyumu: etkileşim uzak sunucuda saklanmaz
                timeout=GEMINI_TIMEOUT_SEC,
                generation_config={
                    "thinking_level": GEMINI_THINKING_LEVEL,
                },
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                },
            )
            raw_text = (interaction.output_text or "").strip()
            parsed = json.loads(raw_text)
            ok, clean_bundle, err_msg = validate_and_sanitize_bundle(parsed, topic, style)
            if ok:
                elapsed = round((time.perf_counter() - t_try) * 1000, 1)
                print(f"[OK] Gemini ({GEMINI_MODEL}, {style}) deneme {attempt + 1}: {elapsed} ms")
                clean_bundle["fallback_used"] = False
                clean_bundle["model_used"] = GEMINI_MODEL
                clean_bundle["attempts"] = attempt + 1
                return clean_bundle
            last_error = f"Şema doğrulama hatası: {err_msg}"
            print(f"[UYARI] Gemini deneme {attempt + 1} ({style}): {last_error}")
        except Exception as exc:
            elapsed = round((time.perf_counter() - t_try) * 1000, 1)
            last_error = type(exc).__name__
            print(f"[UYARI] Gemini deneme {attempt + 1} ({style}, {elapsed} ms): {last_error}")

    return build_fallback_bundle(
        topic,
        style,
        reason="Harici YZ servisi geçerli yanıt üretemedi. Yedek anlatım sunuldu.",
    )


def predict_with_fallback(answers: List[str]) -> Dict:
    """Eğitilmiş Scikit-learn Pipeline varsa predict_proba kullanır; yoksa güvenli yedek hesaplar."""
    if ml_model is not None:
        df_in = pd.DataFrame([answers], columns=FEATURE_COLS)
        probs_arr = ml_model.predict_proba(df_in)[0]
        classes = list(ml_model.classes_)
        prob_map = {str(cls): round(float(p), 4) for cls, p in zip(classes, probs_arr)}
        ranked = sorted(prob_map.items(), key=lambda kv: kv[1], reverse=True)
        return {
            "primary_style": ranked[0][0],
            "secondary_style": ranked[1][0],
            "probabilities": prob_map,
            "model_source": "scikit-learn",
        }

    # Model dosyası henüz eğitilmemişse geçici yedek
    code_to_style = {"V": "Visual", "A": "Auditory", "R": "Read/Write", "K": "Kinesthetic"}
    counts = {s: 0.0 for s in VALID_STYLES}
    for a in answers:
        counts[code_to_style[a]] += 1.0
    total = sum(counts.values()) or 1.0
    prob_map = {k: round(v / total, 4) for k, v in counts.items()}
    ranked = sorted(prob_map.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "primary_style": ranked[0][0],
        "secondary_style": ranked[1][0],
        "probabilities": prob_map,
        "model_source": "fallback_counter",
    }


@app.route("/", methods=["GET"])
def serve_index():
    return send_from_directory(str(FRONTEND_DIR), "index.html")


@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({
        "status": "ok",
        "ml_model_loaded": ml_model is not None,
        "gemini_key_configured": bool(get_gemini_api_key()),
        "gemini_model": GEMINI_MODEL,
    })


@app.route("/api/predict", methods=["POST"])
def api_predict():
    t0 = time.perf_counter()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Geçerli bir JSON nesnesi gönderilmelidir."}), 400
    answers = payload.get("answers")

    if not isinstance(answers, list) or len(answers) != 10:
        return jsonify({"error": "10 adet geçerli VARK yanıtı (V, A, R, K) gönderilmelidir."}), 400

    normalized = [str(a).strip().upper() for a in answers]
    if any(a not in VALID_ANSWERS for a in normalized):
        return jsonify({"error": "Yanıtlar yalnızca V, A, R veya K değerlerinden oluşmalıdır."}), 400

    result = predict_with_fallback(normalized)
    result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return jsonify(result), 200


@app.route("/api/generate", methods=["POST"])
def api_generate():
    t0 = time.perf_counter()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Geçerli bir JSON nesnesi gönderilmelidir."}), 400

    if not isinstance(payload.get("topic"), str) or not isinstance(payload.get("nickname", "Öğrenci"), str):
        return jsonify({"error": "Konu ve rumuz metin olmalıdır."}), 400

    nickname = sanitize_user_input(payload.get("nickname", "Öğrenci"), max_len=60)
    topic = sanitize_user_input(payload.get("topic", ""), max_len=120)
    style = str(payload.get("style", "")).strip()

    if not topic:
        return jsonify({"error": "Geçerli bir ders konusu girilmelidir."}), 400
    if style not in VALID_STYLES:
        return jsonify({"error": f"Geçersiz stil. Desteklenen stiller: {sorted(VALID_STYLES)}"}), 400

    bundle = call_gemini_json(topic=topic, style=style, max_retries=2)
    bundle["nickname"] = nickname
    bundle["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return jsonify(bundle), 200


if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", "5000"))
    print(f"[BAŞLATILIYOR] Kişiselleştirilmiş Öğrenme Asistanı -> http://localhost:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
