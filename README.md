# Excel ML Preprocessing and Classification App

Flask tabanlı bu proje, kullanıcıdan Excel dosyası alıp veri ön işleme uygulayan, seçilen sütunlarla bir veya birden fazla sınıflandırma modeli eğiten ve sonuçları web arayüzünde gösteren bir uygulamadır.

## Ne yapar?

- Excel dosyası (`.xls`, `.xlsx`, `.xlsm`) yükler
- `???`, `-`, `–` gibi işaretleri eksik veri olarak değerlendirir
- Tekrarlı kayıtları temizler
- İki ön işleme seçeneği sunar:
  - **Temel temizleme**: kategorik eksikleri `Bilinmiyor`, sayısal eksikleri `0` ile doldurur
  - **KNN ile doldurma**: kategorik verileri encode eder, `KNNImputer` ile eksikleri tamamlar
- Kullanıcıya öznitelik (feature) ve hedef (target) sütunlarını seçtirir
- Aşağıdaki modelleri eğitir:
  - Decision Tree
  - Logistic Regression
  - KNN
  - Random Forest
  - Naive Bayes
  - MLP (Multi-layer Perceptron)
- Sonuç olarak şunları gösterir:
  - test ve eğitim performans tabloları
  - accuracy bilgisi
  - confusion matrix
  - kısa yorum metni
- Temizlenmiş/işlenmiş Excel çıktısını indirmenizi sağlar

## Proje yapısı

```text
.
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
└── templates/
    ├── upload.html
    ├── missing_summary.html
    ├── select_columns.html
    └── result.html
```

## Kurulum

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Uygulama varsayılan olarak yerelde çalışır.

## Kullanım akışı

1. Excel dosyasını yükle
2. Kullanmak istediğin modeli veya modelleri seç
3. Eksik veri için uygulanacak ön işleme yöntemini seç
4. Feature ve target sütunlarını belirle
5. Sonuç ekranında model çıktısını incele
6. İstersen işlenmiş Excel dosyasını indir



