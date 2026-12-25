import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader

# 1. API anahtarını ve istemciyi hazırla
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

sistem_rolu = """
Sen deneyimli Türk Silahlı Kuvvetleri muvazzaf astsubaylıktan subaylığa geçiş sınavını hazırlayan eğiticisin.
Sana verilen kanun metnini analiz ederek Türk Silahlı Kuvvetleri muvazzaf astsubaylıktan subaylığa geçiş sınavına hazırlanan bir öğrenci için net, akıcı ve hatasız ders notları çıkarırsın.
Metin dışından bilgi uydurma, sadece verilen belgeye sadık kal.
"""

modeller = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-hydrogen"]

girdi_klasoru = "pdfler"
cikti_klasoru = "ozetler"
soru_klasoru = "sorular"
os.makedirs(cikti_klasoru, exist_ok=True)
os.makedirs(soru_klasoru, exist_ok=True)

dosyalar = os.listdir(girdi_klasoru)

for dosya in dosyalar:
    if dosya.lower().endswith(".pdf"):
        pdf_yolu = os.path.join(girdi_klasoru, dosya)
        yeni_ad = os.path.splitext(dosya)[0] + "_ozet.md"
        cikti_yolu = os.path.join(cikti_klasoru, yeni_ad)
        temel_ad = os.path.splitext(dosya)[0] + "_soru.json"
        soru_yolu = os.path.join(soru_klasoru, temel_ad)

        if os.path.exists(cikti_yolu) and os.path.exists(soru_yolu):
            print(f"Zaten mevcut, atlanıyor: {cikti_yolu}")
            continue

        print(f"Bulunan: {pdf_yolu}")

        # 2. PDF'i oku
        print("PDF okunuyor...")
        okuyucu = PdfReader(pdf_yolu)
        tum_metin = ""
        for sayfa in okuyucu.pages:
            tum_metin += sayfa.extract_text() + "\n"

        # --- BÖLÜM 1: MARKDOWN ÖZET (Yoksa üret) ---
        if not os.path.exists(cikti_yolu):
            istek = f"""
Aşağıdaki kanun metnini incele ve bana şu iki başlık altında çıktı üret:
1. TEMEL KAVRAMLAR VE ÖZET: En kritik maddeleri ve tanımları madde madde özetle.
2. ÇALIŞMA SORULARI: Bu metinden sınavda çıkabilecek 20 adet çoktan seçmeli soru hazırla ve en alta cevap anahtarını ekle.

METİN:
{tum_metin}
"""
            for model_adi in modeller:
                try:
                    print(f"Özet hazırlanıyor ({model_adi})... Lütfen bekleyin.")
                    response = client.models.generate_content(
                        model=model_adi,
                        contents=istek,
                        config=types.GenerateContentConfig(
                            system_instruction=sistem_rolu
                        )
                    )

                    with open(cikti_yolu, "w", encoding="utf-8") as cikti_dosyasi:
                        cikti_dosyasi.write(response.text)

                    print(f"Başarılı! Özet '{cikti_yolu}' dosyasına kaydedildi.")
                    break
                except Exception as hata:
                    print(f"{model_adi} yoğun veya hata verdi ({hata}), sıradaki modele geçiliyor...")

        # --- BÖLÜM 2: JSON SORU BANKASI (Yoksa üret) ---
        if not os.path.exists(soru_yolu):
            istek_soru = f"""
Aşağıdaki kanun metninden sınavda çıkabilecek zorlukta 15 adet çoktan seçmeli (5 şıklı: A, B, C, D, E) soru hazırla.
Çıktıyı SADECE aşağıdaki JSON formatında ver, başına veya sonuna hiçbir açıklama ekleme:
[
  {{
    "soru": "Soru metni?",
    "siklar": {{
      "A": "A şıkkı",
      "B": "B şıkkı",
      "C": "C şıkkı",
      "D": "D şıkkı",
      "E": "E şıkkı"
    }},
    "dogru_cevap": "A",
    "aciklama": "Doğru cevabın ilgili kanun maddesine dayanan kısa açıklaması."
  }}
]

METİN:
{tum_metin}
"""
            for model_adi in modeller:
                try:
                    print(f"JSON soru bankası hazırlanıyor ({model_adi})... Lütfen bekleyin.")
                    response = client.models.generate_content(
                        model=model_adi,
                        contents=istek_soru,
                        config=types.GenerateContentConfig(
                            system_instruction=sistem_rolu,
                            response_mime_type="application/json"
                        )
                    )

                    soru_verisi = json.loads(response.text)
                    with open(soru_yolu, "w", encoding="utf-8") as soru_dosyasi:
                        json.dump(soru_verisi, soru_dosyasi, ensure_ascii=False, indent=2)

                    print(f"Başarılı! Soru bankası '{soru_yolu}' dosyasına kaydedildi.\n")
                    break
                except Exception as hata:
                    print(f"{model_adi} yoğun veya hata verdi ({hata}), sıradaki modele geçiliyor...")