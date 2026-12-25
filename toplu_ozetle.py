from pathlib import Path
from typing import Optional
import sys

from pipeline import (
    guvenli_dosya_adi,
    istemci_olustur,
    ozet_uret,
    pdf_metin_cikar,
    soru_uret,
    sorulari_kaydet,
)

GIRDI_KLASORU = Path("pdfler")
CIKTI_KLASORU = Path("ozetler")
SORU_KLASORU = Path("sorular")
VARSAYILAN_PROFIL = "TSK Mevzuat / Statü Geçiş"
OZET_SORU_SAYISI = 20
JSON_SORU_SAYISI = 15


def _mevcut_soru_dosyasi(pdf_adi: str, soru_klasoru: Path) -> Optional[Path]:
    """Yeni ({ad}_soru.json) veya eski ({ad}.pdf_soru.json) formatta dosya var mı kontrol eder."""
    yeni_yol = soru_klasoru / guvenli_dosya_adi(pdf_adi, "_soru.json")
    eski_yol = soru_klasoru / f"{pdf_adi}_soru.json"
    if yeni_yol.exists():
        return yeni_yol
    if eski_yol.exists():
        return eski_yol
    return None


def toplu_isle(
    girdi_klasoru: Path = GIRDI_KLASORU,
    cikti_klasoru: Path = CIKTI_KLASORU,
    soru_klasoru: Path = SORU_KLASORU,
    profil: str = VARSAYILAN_PROFIL,
) -> None:
    cikti_klasoru.mkdir(parents=True, exist_ok=True)
    soru_klasoru.mkdir(parents=True, exist_ok=True)

    if not girdi_klasoru.exists():
        girdi_klasoru.mkdir(parents=True, exist_ok=True)
        print(f"'{girdi_klasoru}' klasörü oluşturuldu. PDF dosyalarını içine ekleyip tekrar çalıştırın.")
        return

    pdf_dosyalari = sorted(
        p for p in girdi_klasoru.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"
    )
    if not pdf_dosyalari:
        print(f"'{girdi_klasoru}' klasöründe işlenecek PDF dosyası bulunamadı.")
        return

    client = None

    for pdf_yolu in pdf_dosyalari:
        ozet_yolu = cikti_klasoru / guvenli_dosya_adi(pdf_yolu.name, "_ozet.md")
        soru_yolu = soru_klasoru / guvenli_dosya_adi(pdf_yolu.name, "_soru.json")
        mevcut_soru = _mevcut_soru_dosyasi(pdf_yolu.name, soru_klasoru)

        ozet_gerekli = not ozet_yolu.exists()
        soru_gerekli = mevcut_soru is None

        if not ozet_gerekli and not soru_gerekli:
            print(f"Zaten mevcut, atlanıyor: {pdf_yolu.name}")
            continue

        print(f"\nİşleniyor: {pdf_yolu}")
        try:
            pdf_icerigi = pdf_metin_cikar(pdf_yolu)
        except Exception as hata:
            print(f"PDF okunamadı ({pdf_yolu.name}): {hata}")
            continue

        bos_notu = (
            f" (boş/taranmış atlanan: {pdf_icerigi.bos_sayfa_sayisi})"
            if pdf_icerigi.bos_sayfa_sayisi
            else ""
        )
        print(f"Okunan sayfa sayısı: {pdf_icerigi.sayfa_sayisi}{bos_notu}")

        if client is None:
            try:
                client = istemci_olustur()
            except RuntimeError as hata:
                print(f"Durduruldu: {hata}")
                sys.exit(1)

        if ozet_gerekli:
            try:
                ozet_metni, kullanilan_model = ozet_uret(
                    pdf_icerigi=pdf_icerigi,
                    soru_sayisi=OZET_SORU_SAYISI,
                    profil=profil,
                    client=client,
                    durum_bildir=print,
                )
                ozet_yolu.write_text(ozet_metni, encoding="utf-8")
                print(f"Başarılı! Özet '{ozet_yolu}' dosyasına kaydedildi ({kullanilan_model}).")
            except Exception as hata:
                print(f"Özet üretilemedi ({pdf_yolu.name}): {hata}")

        if soru_gerekli:
            try:
                sonuc = soru_uret(
                    pdf_icerigi=pdf_icerigi,
                    soru_sayisi=JSON_SORU_SAYISI,
                    profil=profil,
                    client=client,
                    durum_bildir=print,
                )
                sorulari_kaydet(sonuc.sorular, soru_yolu)
                print(
                    f"Başarılı! {len(sonuc.sorular)} doğrulanmış soru "
                    f"'{soru_yolu}' dosyasına kaydedildi ({sonuc.model_adi})."
                )
            except Exception as hata:
                print(f"Soru bankası üretilemedi ({pdf_yolu.name}): {hata}")


if __name__ == "__main__":
    toplu_isle()