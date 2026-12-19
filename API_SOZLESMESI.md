# REST API ve JSON Veri Sözleşmesi (Rapor `Tablo 4.1`)

Ön yüz (`frontend/`) ve arka uç (`backend/`) modüllerinin birleştirme aşamasında sorunsuz konuşabilmesi için tüm ekip aşağıdaki JSON alan adlarını temel alır (`http://localhost:5000`):

---

## 1. `POST /api/predict` — VARK Öğrenme Stili Tahmini (`NFR-07: < 1 sn`)

**İstek (Request JSON):**
```json
{
  "answers": ["V", "K", "A", "V", "R", "V", "K", "V", "R", "K"]
}
```
*(10 adet `"V" | "A" | "R" | "K"` değeri)*

**Yanıt (Response JSON — `HTTP 200`):**
```json
{
  "primary_style": "Visual",
  "secondary_style": "Kinesthetic",
  "probabilities": {
    "Visual": 0.54,
    "Kinesthetic": 0.26,
    "Read/Write": 0.12,
    "Auditory": 0.08
  }
}
```

**Hata Yanıtı (`HTTP 400` — Eksik veya geçersiz girdi):**
```json
{
  "error": "10 adet geçerli VARK yanıtı (V, A, R, K) gönderilmelidir."
}
```

---

## 2. `POST /api/generate` — Stile Özel Ders İçeriği ve 3 Soruluk Test (`NFR-08: ≤ 8 sn`)

**İstek (Request JSON):**
```json
{
  "nickname": "ogrenci_01",
  "topic": "Veri Yapıları - İkili Arama Ağacı (BST)",
  "style": "Visual"
}
```
*(`style` alanı: `"Visual"`, `"Auditory"`, `"Read/Write"` veya `"Kinesthetic"`)*

**Yanıt (Response JSON — `HTTP 200`):**
```json
{
  "style": "Visual",
  "topic": "Veri Yapıları - İkili Arama Ağacı (BST)",
  "content": {
    "title": "İkili Arama Ağacı (BST) — Görsel Anlatım",
    "summary": "Kısa giriş açıklaması...",
    "mermaid_code": "graph TD\n  A[50 - Kök] --> B[30 - Sol]\n  A --> C[70 - Sağ]",
    "comparison_table": {
      "headers": ["İşlem", "Ortalama", "En Kötü Durum"],
      "rows": [
        ["Arama", "O(log n)", "O(n)"],
        ["Ekleme", "O(log n)", "O(n)"]
      ]
    },
    "auditory_script": "Sesli anlatım metni (Auditory modunda doldurulur)...",
    "lecture_notes": ["Madde 1...", "Madde 2..."],
    "glossary": [
      {"term": "Kök (Root)", "definition": "Ağacın başlangıç düğümü."}
    ],
    "summary_cards": [
      {"heading": "Temel Kural", "body": "Sol < Kök < Sağ"}
    ],
    "interactive_case": {
      "scenario": "Adım adım örnek vaka açıklaması...",
      "fill_in_blank": {
        "prompt": "40 sayısı 30 düğümünün ____ çocuğuna eklenir.",
        "answer": "sağ"
      },
      "code_simulation": "Opsiyonel kod/uygulama adımı..."
    }
  },
  "quiz": [
    {
      "question": "1. Değerlendirme sorusu metni?",
      "options": ["Seçenek A", "Seçenek B", "Seçenek C", "Seçenek D"],
      "correct_index": 0
    },
    {
      "question": "2. Değerlendirme sorusu metni?",
      "options": ["Seçenek A", "Seçenek B", "Seçenek C", "Seçenek D"],
      "correct_index": 1
    },
    {
      "question": "3. Değerlendirme sorusu metni?",
      "options": ["Seçenek A", "Seçenek B", "Seçenek C", "Seçenek D"],
      "correct_index": 2
    }
  ]
}
```
