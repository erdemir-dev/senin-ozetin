# Senin Ozetin

Doküman tabanlı soru bankası üretimi, interaktif sınav çözümü ve performans takip uygulaması (Python / Streamlit / Google Gemini).

## Özellikler

- **PDF → Doğrulanmış JSON Hattı (`pipeline.py`, `schemas.py`):** Yüklenen PDF dokümanlarından `google-genai` SDK ve `response_schema` kullanılarak 5 şıklı (A–E) sorular üretilir. Çıktılar diske kaydedilmeden önce Pydantic v2 şema doğrulamasından geçer (benzersiz şıklar, geçerli doğru cevap anahtarı, zorunlu açıklama).
- **Profil ve Model Yedekleme:** `TSK Mevzuat / Statü Geçiş` ve `Genel Akademik / Sınav` profilleri arasında seçim yapılabilir. Model yoğunluğu veya geçici hatalarda yedek model listesine otomatik geçilir; API anahtarı/yetki hatalarında (`401`/`403`) döngü gereksiz yere devam etmeden durdurulur.
- **Sekmeli Web Arayüzü (`app.py`):**
  - **Sınav Çöz:** Soru bazlı kilitli cevaplama (çift puan sayımını önler), açıklama/kaynak gösterimi ve `yanlislar_havuzu.json` ile tekrar mekanizması.
  - **PDF'den Soru Üret:** PDF yükleme, soru sayısı/profil seçimi, doğrulama sonucu önizleme, JSON indirme ve doğrudan `sorular/` klasörüne kaydetme.
  - **Geçmiş Sonuçlar:** `csv.writer` ile güvenli kaydedilen `sonuclar.csv` tablosu ve puan gelişim grafiği.
- **Toplu İşleme CLI (`toplu_ozetle.py`):** `pdfler/` klasöründeki belgeleri tarayıp eksik `_ozet.md` ve `_soru.json` dosyalarını üretir; mevcut çıktıları atlar.

## Proje Yapısı

```text
senin-ozetin/
├── app.py              # Sekmeli Streamlit web arayüzü
├── pipeline.py         # PDF okuma, Gemini API çağrısı, fallback ve profil yönetimi
├── schemas.py          # Pydantic v2 soru ve şık doğrulama şemaları
├── toplu_ozetle.py     # pdfler/ klasörünü toplu işleyen CLI betiği
├── quiz_yap.py         # Terminal tabanlı soru çözümü ve yanlış havuzu yardımcıları
├── sorular/            # Doğrulanmış örnek soru bankaları (JSON)
├── requirements.txt    # Proje bağımlılıkları
└── .gitignore          # Gizli anahtar, sanal ortam ve yerel veri kuralları
```

## Kurulum

```powershell
git clone [https://github.com/erdemir-dev/senin-ozetin.git](https://github.com/erdemir-dev/senin-ozetin.git)
cd senin-ozetin
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Proje ana klasöründe `.env` dosyası oluşturup Gemini API anahtarını ekle:

```env
GEMINI_API_KEY=your_api_key_here
```

*(`.env`, `pdfler/`, `ozetler/`, `sonuclar.csv` ve `yanlislar_havuzu.json` dosyaları `.gitignore` ile sürüm kontrolü dışında tutulur.)*

## Kullanım

Web arayüzünü başlatmak için:

```powershell
streamlit run app.py
```

`pdfler/` klasöründeki belgeleri toplu özetleyip soru bankasına dönüştürmek için:

```powershell
python toplu_ozetle.py
```

## Yol Haritası

- [x] **v1.0:** Temel Streamlit sınav arayüzü, yanlışlar havuzu ve CSV skor takibi
- [x] **v2.0:** Modüler `PDF → LLM → Pydantic doğrulamalı JSON` hattı, profil seçimi, sekmeli arayüz ve güvenilir hata/CSV yönetimi
- [ ] **v3.0:** RAG tabanlı sayfa ve madde kaynak gösterimi *(şemada `kaynak` alanı hazır)*