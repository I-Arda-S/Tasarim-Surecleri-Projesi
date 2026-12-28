## Çalıştırmak İçin
1.  *pip install -r backend requirements.txt* ile kütüphane kurmalı

2.  Ana klasörde *.env* isimli bir dosya oluşturup içinde *GEMINI_API_KEY=...* ile API anahtarı yazılmalı

3. Sırasıyla aşağıdakileri uygulanmalı:
   - *python ml/train_model.py*
   - *python tests/run_tests.py*
   - *python backend/app.py*
   - *localhost:5000*'de açılacak
