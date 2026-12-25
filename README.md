# Senin Ozetin

Doküman tabanlı soru bankası oluşturma, tekrar çözme ve performans takibi için geliştirilen Python / Streamlit uygulaması.

## Mevcut Yapı (v1.0)
- `app.py` — Streamlit web arayüzü (test çözme, yanlış havuzu ve sonuç takibi)
- `quiz_yap.py` — Soru çözme betiği
- `toplu_ozetle.py` — `google-genai` ve `GEMINI_API_KEY` kullanarak PDF işleme betiği
- `sorular/` — Örnek JSON soru bankaları
- `requirements.txt` — Proje bağımlılıkları

> Kişisel sonuç verileri (`sonuclar.csv`, `yanlislar_havuzu.json`), API anahtarları (`.env`) ve yerel dokümanlar (`pdfler/`, `ozetler/`) `.gitignore` ile repo dışında tutulur.

## Kurulum ve Çalıştırma
```bash
pip install -r requirements.txt
streamlit run app.py
```

`toplu_ozetle.py` dosyasını çalıştırmak için ana klasörde `.env` dosyası oluşturup `GEMINI_API_KEY` değerini tanımlaman gerekir.

## Yol Haritası
- **v1.0** — Çalışan uygulamanın temiz Git/GitHub reposu hâline getirilmesi *(tamamlanıyor)*
- **v2.0** — `PDF → LLM → doğrulanmış JSON` soru üretim hattının doğrudan uygulama içine entegrasyonu
- **v3.0** — Doküman parçalama ve madde/sayfa kaynak gösterimli RAG mimarisi