# ML Modülü (`ml/`)

Bu klasörde VARK öğrenme stili sınıflandırma modelinin veri seti, eğitim kodu ve çıktı dosyaları yer alır:
- `vark_dataset.csv`: 10 VARK senaryo sorusu (`q1..q10`) ve hedef stil etiketlerini (`Visual`, `Auditory`, `Read/Write`, `Kinesthetic`) içeren veri seti.
- `train_model.py`: `%80 eğitim / %20 test` ayrımıyla `Scikit-learn` modelini eğiten, `predict_proba` destekli modeli `vark_model.joblib` olarak kaydeden ve doğruluk / karmaşıklık matrisi (Confusion Matrix) grafiklerini üreten betik.
