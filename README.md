## Ekip Görev Dağılımı ve Yapılacaklar (Tasarım & Uygulama)

- **Çisem Yeşilay (`ml/` & `tests/`):**
  - Anket yanıtları + dengeli veri artırma ile `ml/vark_dataset.csv` veri setinin hazırlanması
  - `ml/train_model.py` ile Scikit-learn sınıflandırma modelinin eğitilmesi (`%80 eğitim / %20 test`)
  - Doğruluk/Kayıp/Confusion Matrix grafiklerinin üretilmesi ve Postman API birim testleri (`5.1` & `5.3`)
- **Nazanin Safari (`backend/` & Rapor `4.4`):**
  - Rapor `4.4.1` & `4.4.2` — UML Class Diagram
  - backend/app.py` Flask/FastAPI sunucusunun kurulması (`/api/predict` ve `/api/generate`)
  - `.env` üzerinden harici LLM API bağlantısı, Input/Output Sanitization ve JSON şema doğrulama/yedekleme
- **Yiğit Güneş (`backend/prompts` & Rapor `4.4` / `6`):**
  - Rapor `4.4.2` — UML Use Case Diagram
  - 4 VARK stiline (`Visual`, `Auditory`, `Read/Write`, `Kinesthetic`) ve 3 soruluk teste özel yapılandırılmış LLM prompt şablonları
  - Fonksiyonel sistem testleri ve Final raporunun birleştirilmesi (`6. Sonuç ve Öneriler`)
- **Çağan Kırgıl (`frontend/` & Rapor `4.1.1–4.1.2`):**
  - Rapor `4.1.1` & `4.1.2` — Arayüz tasarımları (mockup ekran görüntüleri)
  - `frontend/index.html` üzerinde 4 VARK görünümünün (`Mermaid.js`, `Web Speech API` Başlat/Duraklat/Durdur, Ders Notu/Sözlük/Özet Kartı, Etkileşimli Vaka) tamamlanması
  - Final sunumu
- **İsmail Arda Sarıhan (Entegrasyon & `tests/`):**
  - Rapor `4.1.3` Sistem Tasarım Şeması, API Sözleşmesi ve `4.5` Test Tasarımı
  - `frontend/` ↔ `backend/` ↔ `sessionStorage` (`NFR-18`) uçtan uca entegrasyonu
  - Performans testlerinin (`< 1 sn` tahmin, `≤ 8 sn` içerik üretimi, eşzamanlı istek testi) koşturulup Rapor `5.3`'e eklenmesi

JSON şemaları için: [API_SOZLESMESI.md](API_SOZLESMESI.md),

Modeli eğitirken 10 sorunun girdisini nasıl kodlandıysa (örneğin "V", "A", "R", "K" harflerini V=0, A=1, R=2, K=3 veya OneHotEncoder / Pipeline ile), modele aynı sırada ve aynı kodlamayla verilmeli. (dönüşümü doğrudan Scikit-learn Pipeline içine koyulursa veya V=0, A=1, R=2, K=3 standardında anlaşılırsa sıfır hata çıkar.) diye not düştü yz