import os
import json
import random
import time 
from datetime import datetime

def testi_calistir(soru_listesi, tekrar_mi=False):
    dogru = 0
    yanlis_listesi = []

    for no, s in enumerate(soru_listesi, start=1):
        etiket = "[TEKRAR] " if tekrar_mi else ""
        print(f"\n{etiket}Soru {no}: {s['soru']}")
        for sik_harfi, sik_metni in s['siklar'].items():
            print(f"{sik_harfi}. {sik_metni}")

        cevap = ""
        while cevap == "":
            cevap = input("Cevabınızı girin (A/B/C/D/E): ").strip().upper()
            if cevap not in s['siklar']:
                print("⚠️ Geçersiz seçenek! Lütfen geçerli bir şık harfi girin.")
                cevap = ""

        if cevap == s['dogru_cevap']:
            print("✅ Doğru!")
            dogru += 1
        else:
            print(f"❌ Yanlış! Doğru cevap: {s['dogru_cevap']}")
            yanlis_listesi.append(s)

        print(f"📖 Açıklama: {s['aciklama']}")

    return dogru, yanlis_listesi
def yanlislari_kaydet(yeni_yanlislar):
    dosya = "yanlislar_havuzu.json"
    mevcut = []
    if os.path.exists(dosya):
        with open(dosya, "r", encoding="utf-8") as f:
            mevcut = json.load(f)

    mevcut_sorular = {s["soru"] for s in mevcut}
    eklenen = 0
    for s in yeni_yanlislar:
        if s["soru"] not in mevcut_sorular:
            mevcut.append(s)
            mevcut_sorular.add(s["soru"])
            eklenen += 1

    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(mevcut, f, ensure_ascii=False, indent=2)

    if eklenen > 0:
        print(f"📌 {eklenen} yeni yanlış soru 'yanlislar_havuzu.json' dosyasına eklendi.")
def istatistikleri_goster():
    if not os.path.exists("sonuclar.csv"):
        print("📊 Henüz istatistik kaydı yok.")
        return

    with open("sonuclar.csv", "r", encoding="utf-8") as f:
        satirlar = f.readlines()

    toplam_sinav = 0
    toplam_dogru = toplam_yanlis = 0
    puanlar = []
    for satir in satirlar:
        temiz_satir = satir.strip()
        if not temiz_satir or temiz_satir.startswith("Tarih"):
            continue
        toplam_sinav += 1

        _, _, _, dogru, yanlis, puan, _ = temiz_satir.split(",")
        toplam_dogru += int(dogru)
        toplam_yanlis += int(yanlis)
        puanlar.append(float(puan))
    if not puanlar:
        print("📊 Henüz istatistik kaydı yok.")
        return
    ortalama_puan = sum(puanlar) / len(puanlar)     
    print(f"\n📊 İstatistikler:")
    print(f"En Yüksek Puan: {max(puanlar):.2f}")
    print(f"Toplam Sınav: {toplam_sinav}")
    print(f"Toplam Doğru: {toplam_dogru}")
    print(f"Toplam Yanlış: {toplam_yanlis}")
    print(f"Ortalama Puan: {ortalama_puan:.2f}")
    
def main():
    print("📚 Sınav Uygulamasına Hoş Geldiniz!")
    print("Lütfen bir sınav modu seçin:\n")
    soru_klasoru = "sorular"
    dosyalar = [f for f in os.listdir(soru_klasoru) if f.endswith(".json")]

    print("0. KARMA DENEME SINAVI (Tüm Kanunlardan)")
    for i, dosya in enumerate(dosyalar, start=1):
        print(f"{i}. {dosya}")
    
    print("88. İSTATİSTİKLERİ GÖSTER")
    print("99. YANLIŞLAR HAVUZU (Geçmiş Hatalarından Sınav)")
    print("q. ÇIKIŞ")

    while True:
        
        secim_giris = input("Lütfen bir seçim yapın (numara ile): ").strip()
        if(secim_giris.lower() == "q"):
            print("Çıkış yapılıyor...")
            return   
        if secim_giris.isdigit():
            secim = int(secim_giris)
            if secim==88:
                print("Seçilen mod: İSTATİSTİKLERİ GÖSTER")
                istatistikleri_goster()
                continue
            if secim in range(0, len(dosyalar) + 1) or secim== 99:
                break
        print("⚠️ Geçersiz seçim! Lütfen geçerli bir numara girin.")
        
    sorular = []



    if secim == 0:
        print("Seçilen mod: KARMA DENEME SINAVI")
        sinav_adi = "KARMA DENEME"
        for dosya in dosyalar:
            dosya_yolu = os.path.join(soru_klasoru, dosya)
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                sorular.extend(json.load(f))
    elif secim == 99:
        if not os.path.exists("yanlislar_havuzu.json"):
            print("🎉 Henüz kayıtlı yanlış sorunuz yok!")
            return
        with open("yanlislar_havuzu.json", "r", encoding="utf-8") as f:
            sorular = json.load(f)
        if len(sorular) == 0:
            print("🎉 Yanlışlar havuzunuz tamamen temizlenmiş!")
            return
        sinav_adi = "YANLISLAR HAVUZU"
        print(f"Seçilen mod: YANLIŞLAR HAVUZU ({len(sorular)} soru)")
    else:
        secilen_dosya = dosyalar[secim - 1]
        sinav_adi = secilen_dosya
        print(f"Seçilen dosya: {secilen_dosya}")
        dosya_yolu = os.path.join(soru_klasoru, secilen_dosya)
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            sorular = json.load(f)

    random.shuffle(sorular)

    if secim != 99:
        print(f"\nHavuzda toplam {len(sorular)} soru var.")
        limit_giris = input("Kaç soru çözmek istersiniz? (Tümü için Enter'a basın): ").strip()
        if limit_giris.isdigit():
            sorular = sorular[:int(limit_giris)]

    baslangic = time.time()
    dogru_sayisi, yanlis_sorular = testi_calistir(sorular)
    gecen_sure = int(time.time() - baslangic)
    dakika = gecen_sure // 60
    saniye = gecen_sure % 60
    yanlis_sayisi = len(yanlis_sorular)

    toplam = len(sorular)
    puan = (dogru_sayisi / toplam) * 100
    print(f"\n🏁 TEST BİTTİ! Doğru: {dogru_sayisi} | Yanlış: {yanlis_sayisi} | Puan: {puan:.1f} | Süre: {dakika} dk {saniye} sn")

    if secim == 99:
        with open("yanlislar_havuzu.json", "w", encoding="utf-8") as f:
            json.dump(yanlis_sorular, f, ensure_ascii=False, indent=2)
        print(f"🧹 Yanlışlar havuzu güncellendi. Kalan soru sayısı: {len(yanlis_sorular)}")
    elif yanlis_sayisi > 0:
        yanlislari_kaydet(yanlis_sorular)

    if yanlis_sayisi > 0:
        tekrar = input(f"\nYanlış yaptığınız {yanlis_sayisi} soruyu tekrar çözmek ister misiniz? (E/H): ").strip().upper()
        if tekrar == "E":
            testi_calistir(yanlis_sorular, tekrar_mi=True)

    tarih = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open("sonuclar.csv", "a", encoding="utf-8") as f:
        f.write(f"{tarih},{sinav_adi},{toplam},{dogru_sayisi},{yanlis_sayisi},{puan:.1f},{dakika}dk {saniye}sn\n")
    print("💾 Sonuç 'sonuclar.csv' dosyasına kaydedildi.")

if __name__ == "__main__":
    main()