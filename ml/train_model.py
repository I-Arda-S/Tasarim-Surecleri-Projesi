"""
Kişiselleştirilmiş Öğrenme Asistanı — VARK Veri Seti Artırma ve ML Model Eğitimi
--------------------------------------------------------------------------------
1. Gerçek 20 öğrenci anket yanıtını okur (Kişiselleştirilmiş Öğrenme Asistanı Öğrenci Anketi.csv).
2. Anketin 5. bölümündeki 10 VARK senaryo sorusunu (V, A, R, K) ve 4. bölümdeki öz-beyan
   etiketini (Visual, Auditory, Read/Write, Kinesthetic) çıkarır.
3. Gerçek anket dağılımını çekirdek (seed) olarak kullanıp, 4 sınıfta dengeli olacak
   biçimde kontrollü gürültü ve çoklu-stil (tie/çelişkili yanıt) örüntüleri içeren
   800 satırlık vark_dataset.csv dosyasını oluşturur (NFR-16).
4. %80 eğitim / %20 test (stratified) ayrımıyla LogisticRegression, RandomForestClassifier
   ve MLPClassifier modellerini eğitip karşılaştırır; en başarılı modeli
   ml/vark_model.joblib olarak kaydeder (NFR-06: hedef >= %85 doğruluk).
5. Rapor Bölüm 5.1 için confusion_matrix.png ve model_comparison.png grafiklerini üretir.
"""

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

BASE_DIR = Path(__file__).resolve().parent
SURVEY_CSV = BASE_DIR.parent / "Kişiselleştirilmiş Öğrenme Asistanı Öğrenci Anketi.csv"
OUTPUT_CSV = BASE_DIR / "vark_dataset.csv"
MODEL_PATH = BASE_DIR / "vark_model.joblib"
METRICS_PATH = BASE_DIR / "metrics_report.json"

STYLES = ["Visual", "Auditory", "Read/Write", "Kinesthetic"]
STYLE_TO_CODE = {
    "Visual": "V",
    "Auditory": "A",
    "Read/Write": "R",
    "Kinesthetic": "K",
}
SELF_REPORT_MAP = {
    "Şema veya tablo": "Visual",
    "Sesli anlatım": "Auditory",
    "Yazılı özet": "Read/Write",
    "Örnek soru ve uygulama": "Kinesthetic",
}

# Anketin 5. bölümündeki 10 VARK senaryo sorusunun (sütun 12..21) birebir şık -> kod eşlemesi
OPTION_TO_CODE = {
    # Q1: Yol tarifi
    "Haritaya bakıp yolu görmek": "V",
    "Birinin yolu bana sözlü anlatması": "A",
    "Adım adım yazılı tarifi okumak": "R",
    "Yola çıkıp deneyerek bulmak": "K",
    # Q2: Yeni ders konusu
    "Hocanın anlatımını dinlemek veya ses kaydı": "A",
    "Şema, grafik ve renkli özetler": "V",
    "Notları okuyup kendi özetimi çıkarmak": "R",
    "Soru çözmek ve uygulama yapmak": "K",
    # Q3: Yeni uygulama
    "Yazılı kullanım kılavuzunu okurum": "R",
    "Ekran görüntülü görsel rehbere bakarım": "V",
    "Doğrudan kurcalayıp denerim": "K",
    "Birinin anlatmasını dinlerim": "A",
    # Q4: Sınav öncesi tekrar
    "Konu haritası veya zihin haritası çizerim": "V",
    "Kendime ya da arkadaşıma sesli anlatırım": "A",
    "Notlarımı tekrar tekrar okur veya yazarım": "R",
    "Çıkmış soruları ve örnekleri çözerim": "K",
    # Q5: Karmaşık kavram
    "Konuyu biriyle konuşup tartışmak": "A",
    "Tanımı ve açıklamayı metin olarak okumak": "R",
    "Diyagram veya animasyon izlemek": "V",
    "Gerçek bir örnek üzerinde denemek": "K",
    # Q6: Derste anlatım
    "Yazı ağırlıklı slayt ve ders notları": "R",
    "Görsel ağırlıklı slaytlar": "V",
    "Hocanın sözlü anlatımı": "A",
    "Etkileşimli, uygulama yapılan dersler": "K",
    # Q7: Ürünün nasıl çalıştığı
    "Tanıtım videosuna veya çizimli şemaya bakarım": "V",
    "Teknik açıklamasını okurum": "R",
    "Elime alıp kullanırım": "K",
    "Anlatan birini dinlerim": "A",
    # Q8: Fikri arkadaşa anlatma
    "Sözlü anlatırım": "A",
    "Çizim veya şema yaparım": "V",
    "Yazılı not veya mesaj yazarım": "R",
    "Örnek veya gösteri yaparım": "K",
    # Q9: Akılda tutma
    "Duyduğum açıklama ve vurgular": "A",
    "Yazdığım ve okuduğum cümleler": "R",
    "Gördüğüm şekil, renk ve düzen": "V",
    "Yaparak yaşadığım deneyim": "K",
    # Q10: Ödev yönergesi
    "Örnek çıktı veya tablolara bakarım": "V",
    "Hocadan sözlü açıklama isterim": "A",
    "Yazılı yönergeyi dikkatle okurum": "R",
    "Önce taslak bir deneme yapıp düzeltirim": "K",
}

FEATURE_COLS = [f"q{i}" for i in range(1, 11)]


def load_real_survey_rows() -> pd.DataFrame:
    """Gerçek 20 öğrenci anket yanıtını okuyup q1..q10 + label formatına dönüştürür."""
    if not SURVEY_CSV.exists():
        print(f"[UYARI] Gerçek anket dosyası bulunamadı: {SURVEY_CSV}")
        return pd.DataFrame(columns=FEATURE_COLS + ["label", "source"])

    raw = pd.read_csv(SURVEY_CSV, encoding="utf-8")
    rows = []
    for _, r in raw.iterrows():
        label_raw = str(r.iloc[11]).strip()
        label = SELF_REPORT_MAP.get(label_raw)
        if not label:
            continue
        answers = []
        valid = True
        for col_idx in range(12, 22):
            ans_text = str(r.iloc[col_idx]).strip()
            code = OPTION_TO_CODE.get(ans_text)
            if not code:
                valid = False
                break
            answers.append(code)
        if valid and len(answers) == 10:
            row_dict = {f"q{i+1}": answers[i] for i in range(10)}
            row_dict["label"] = label
            row_dict["source"] = "real_survey"
            rows.append(row_dict)

    df_real = pd.DataFrame(rows)
    print(f"[BILGI] Gerçek anketten okunan geçerli kayıt sayısı: {len(df_real)}")
    if not df_real.empty:
        print("[BILGI] Gerçek anket sınıf dağılımı:")
        print(df_real["label"].value_counts().to_string())
    return df_real


def generate_balanced_dataset(df_real: pd.DataFrame, target_per_class: int = 200, seed: int = 42) -> pd.DataFrame:
    """
    Gerçek anket yanıtlarını koruyarak her sınıf için target_per_class örnek olacak biçimde
    gerçekçi, soru ağırlıklı ve kontrollü çoklu-stil gürültüsü içeren veri seti oluşturur.

    Not: 10 sorunun tamamı eşit ağırlıklı değildir; akademik/ders odaklı sorular (q2, q4, q5, q6, q9)
    baskın stili daha güçlü yansıtırken, günlük yaşam soruları (q1, q3, q7, q8, q10) daha yüksek
    varyasyon içerir. Bu sayede makine öğrenmesi modeli basit kural sayımından farklı olarak
    sorular arası ayırt ediciliği ve olasılık dağılımını (predict_proba) öğrenir.
    """
    rng = np.random.default_rng(seed)
    all_codes = ["V", "A", "R", "K"]
    # Soru bazlı baskın stil olasılıkları (akademik sorular daha ayırt edici, günlük sorular daha karışık)
    question_dominant_prob = [0.46, 0.72, 0.50, 0.70, 0.68, 0.74, 0.52, 0.48, 0.68, 0.56]

    augmented_rows = []
    for style in STYLES:
        real_subset = df_real[df_real["label"] == style]
        existing_count = len(real_subset)
        need = max(0, target_per_class - existing_count)
        dom_code = STYLE_TO_CODE[style]
        other_codes = [c for c in all_codes if c != dom_code]

        for _ in range(need):
            # Her sentetik öğrenci için rastgele bir ikincil eğilim belirle (gerçekçi multimodal profil)
            sec_code = rng.choice(other_codes)
            rem_codes = [c for c in other_codes if c != sec_code]
            # Öğrencinin stil belirginliği (bazı öğrenciler net, bazıları daha karma/çelişkili)
            clarity_shift = rng.uniform(-0.14, 0.12)

            row_dict = {}
            for q_idx in range(10):
                p_dom = float(np.clip(question_dominant_prob[q_idx] + clarity_shift, 0.25, 0.88))
                p_sec = (1.0 - p_dom) * 0.55
                p_rem = (1.0 - p_dom - p_sec) / 2.0
                probs = [p_dom, p_sec, p_rem, p_rem]
                choices = [dom_code, sec_code, rem_codes[0], rem_codes[1]]
                row_dict[f"q{q_idx+1}"] = str(rng.choice(choices, p=probs))

            row_dict["label"] = style
            row_dict["source"] = "augmented"
            augmented_rows.append(row_dict)

    df_aug = pd.DataFrame(augmented_rows)
    df_full = pd.concat([df_real, df_aug], ignore_index=True)
    df_full = df_full.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    df_full.to_csv(OUTPUT_CSV, index=False, encoding="utf-8")
    print(f"\n[OK] Dengeli veri seti kaydedildi: {OUTPUT_CSV} ({len(df_full)} satır)")
    return df_full


def train_and_evaluate(df: pd.DataFrame):
    X = df[FEATURE_COLS]
    y = df["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "vark_ohe",
                OneHotEncoder(
                    categories=[["V", "A", "R", "K"]] * len(FEATURE_COLS),
                    handle_unknown="ignore",
                ),
                FEATURE_COLS,
            )
        ]
    )

    candidates = {
        "LogisticRegression": LogisticRegression(max_iter=1000, C=1.0, random_state=42),
        "RandomForest": RandomForestClassifier(
            n_estimators=200, max_depth=10, min_samples_leaf=2, random_state=42
        ),
        "MLPClassifier": MLPClassifier(
            hidden_layer_sizes=(32, 16), max_iter=500, random_state=42
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results = {}
    best_name = None
    best_acc = -1.0
    best_pipe = None
    best_preds = None

    print("\n=== MODEL EĞİTİMİ VE KARŞILAŞTIRMA (%80 Eğitim / %20 Test) ===")
    for name, clf in candidates.items():
        pipe = Pipeline([("prep", preprocessor), ("clf", clf)])
        cv_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="accuracy")
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        acc = accuracy_score(y_test, preds)
        f1 = f1_score(y_test, preds, average="macro")

        results[name] = {
            "cv_mean_accuracy": round(float(cv_scores.mean()), 4),
            "cv_std": round(float(cv_scores.std()), 4),
            "test_accuracy": round(float(acc), 4),
            "test_macro_f1": round(float(f1), 4),
        }
        print(
            f"- {name:18s} | 5-Fold CV: %{cv_scores.mean()*100:.2f} | "
            f"Test Accuracy: %{acc*100:.2f} | Macro-F1: %{f1*100:.2f}"
        )

        if acc > best_acc:
            best_acc = acc
            best_name = name
            best_pipe = pipe
            best_preds = preds

    # Basit kural tabanlı sayaç ile kıyaslama (Neden ML? sorusuna somut kanıt!)
    rule_preds = []
    code_to_style = {v: k for k, v in STYLE_TO_CODE.items()}
    for _, row in X_test.iterrows():
        counts = {c: 0 for c in ["V", "A", "R", "K"]}
        for col in FEATURE_COLS:
            counts[row[col]] += 1
        top_code = max(counts.items(), key=lambda kv: kv[1])[0]
        rule_preds.append(code_to_style[top_code])
    rule_acc = accuracy_score(y_test, rule_preds)
    print(f"- Basit Kural Sayacı | Test Accuracy: %{rule_acc*100:.2f} (Kıyaslama Referansı)")

    print(f"\n[SEÇİLEN MODEL] {best_name} (Test Accuracy: %{best_acc*100:.2f})")
    print("\nSınıflandırma Raporu:")
    print(classification_report(y_test, best_preds, target_names=STYLES))

    cm = confusion_matrix(y_test, best_preds, labels=STYLES)
    joblib.dump(best_pipe, MODEL_PATH)
    print(f"[OK] Eğitilmiş model kaydedildi: {MODEL_PATH}")

    metrics_payload = {
        "dataset_total_rows": int(len(df)),
        "real_survey_rows": int((df["source"] == "real_survey").sum()),
        "augmented_rows": int((df["source"] == "augmented").sum()),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "selected_model": best_name,
        "selected_test_accuracy": round(float(best_acc), 4),
        "rule_based_baseline_accuracy": round(float(rule_acc), 4),
        "all_models": results,
        "labels": STYLES,
        "confusion_matrix": cm.tolist(),
    }
    METRICS_PATH.write_text(json.dumps(metrics_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] Metrik raporu kaydedildi: {METRICS_PATH}")

    # Rapor Bölüm 5.1 için grafikler
    try:
        import matplotlib.pyplot as plt

        # 1. Confusion Matrix
        fig, ax = plt.subplots(figsize=(6.2, 5.2))
        im = ax.imshow(cm, cmap="Blues")
        ax.set_xticks(range(len(STYLES)))
        ax.set_yticks(range(len(STYLES)))
        ax.set_xticklabels(STYLES, rotation=20, ha="right")
        ax.set_yticklabels(STYLES)
        ax.set_xlabel("Tahmin Edilen Stil")
        ax.set_ylabel("Gerçek Stil")
        ax.set_title(f"Karmaşıklık Matrisi ({best_name} — Doğruluk: %{best_acc*100:.1f})")
        for i in range(len(STYLES)):
            for j in range(len(STYLES)):
                color = "white" if cm[i, j] > cm.max() / 2 else "black"
                ax.text(j, i, str(cm[i, j]), ha="center", va="center", color=color, fontweight="bold")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        fig.tight_layout()
        fig.savefig(BASE_DIR / "confusion_matrix.png", dpi=160)
        plt.close(fig)

        # 2. Model Karşılaştırma Grafiği
        names = list(results.keys()) + ["Kural Sayacı"]
        accs = [results[k]["test_accuracy"] * 100 for k in results] + [rule_acc * 100]
        colors = ["#2563eb", "#059669", "#7c3aed", "#94a3b8"]
        fig, ax = plt.subplots(figsize=(7.0, 4.2))
        bars = ax.bar(names, accs, color=colors)
        ax.axhline(85, color="#dc2626", linestyle="--", linewidth=1.3, label="NFR-06 Hedefi (%85)")
        ax.set_ylim(0, 105)
        ax.set_ylabel("Test Doğruluğu (%)")
        ax.set_title("VARK Sınıflandırma Modelleri ve Kural Tabanlı Referans Karşılaştırması")
        for b, val in zip(bars, accs):
            ax.text(b.get_x() + b.get_width() / 2, val + 1.5, f"%{val:.1f}", ha="center", fontweight="bold")
        ax.legend(loc="lower right")
        fig.tight_layout()
        fig.savefig(BASE_DIR / "model_comparison.png", dpi=160)
        plt.close(fig)
        print(f"[OK] Grafikler üretildi: {BASE_DIR / 'confusion_matrix.png'} ve {BASE_DIR / 'model_comparison.png'}")
    except Exception as exc:
        print(f"[UYARI] Matplotlib grafikleri üretilemedi: {exc}")


if __name__ == "__main__":
    df_real = load_real_survey_rows()
    df_all = generate_balanced_dataset(df_real, target_per_class=200, seed=42)
    train_and_evaluate(df_all)
