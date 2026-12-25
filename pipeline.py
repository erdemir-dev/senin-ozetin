from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Callable, Optional, Union
import json
import os
import re

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import ValidationError
from pypdf import PdfReader

from schemas import Soru, SoruSeti

VARSAYILAN_MODELLER: list[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]

PROFILLER: dict[str, str] = {
    "TSK Mevzuat / Statü Geçiş": (
        "Sen deneyimli bir Türk Silahlı Kuvvetleri muvazzaf astsubaylıktan subaylığa "
        "geçiş sınavı eğiticisisin. Sana verilen kanun veya yönetmelik metnini analiz "
        "ederek sınava hazırlanan bir öğrenci için net, akıcı, bilgi odaklı ve hatasız "
        "özetler ile çoktan seçmeli sorular hazırlarsın. Metin dışından bilgi uydurma; "
        "yalnızca verilen belgeye sadık kal."
    ),
    "Genel Akademik / Sınav": (
        "Sen deneyimli bir akademik eğitici ve ölçme-değerlendirme uzmanısın. Sana verilen "
        "ders notu, makale veya teknik dokümanı analiz ederek anlaşılır özetler ve metne "
        "dayalı çoktan seçmeli sorular hazırlarsın. Metin dışından bilgi uydurma; yalnızca "
        "verilen belgeye sadık kal."
    ),
}

PdfKaynak = Union[str, Path, BinaryIO]


@dataclass
class PdfIcerigi:
    metin: str
    sayfa_sayisi: int
    bos_sayfa_sayisi: int


@dataclass
class UretimSonucu:
    sorular: list[Soru]
    model_adi: str
    sayfa_sayisi: int
    bos_sayfa_sayisi: int


def _bildir(mesaj: str, callback: Optional[Callable[[str], None]]) -> None:
    if callback is not None:
        callback(mesaj)


def istemci_olustur(api_key: Optional[str] = None) -> genai.Client:
    """Ortam değişkeninden veya verilen anahtardan Gemini istemcisi oluşturur."""
    load_dotenv()
    anahtar = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not anahtar:
        raise RuntimeError(
            "GEMINI_API_KEY bulunamadı. Ana klasördeki .env dosyasında tanımladığından emin ol."
        )
    return genai.Client(api_key=anahtar)


def guvenli_dosya_adi(pdf_adi: str, son_ek: str = "_soru.json") -> str:
    """PDF dosya adından Windows/Linux uyumlu çıktı dosya adı üretir."""
    kok = re.sub(r"\.pdf$", "", pdf_adi.strip(), flags=re.IGNORECASE)
    temiz = re.sub(r'[<>:"/\\|?*]+', "_", kok)
    temiz = re.sub(r"\s+", " ", temiz).strip(" ._")
    if not temiz:
        temiz = "dokuman"
    return f"{temiz}{son_ek}"


def pdf_metin_cikar(kaynak: PdfKaynak) -> PdfIcerigi:
    """Dosya yolu veya yüklenmiş dosya akışından PDF metnini güvenle çıkarır."""
    if hasattr(kaynak, "seek"):
        kaynak.seek(0)

    okuyucu = PdfReader(kaynak)
    sayfa_metinleri: list[str] = []
    bos_sayfa = 0

    for sayfa in okuyucu.pages:
        metin = (sayfa.extract_text() or "").strip()
        if not metin:
            bos_sayfa += 1
            continue
        sayfa_metinleri.append(metin)

    birlesik_metin = "\n\n".join(sayfa_metinleri).strip()
    if not birlesik_metin:
        raise ValueError(
            "PDF içinde okunabilir metin bulunamadı (belge taranmış görüntü olabilir)."
        )

    return PdfIcerigi(
        metin=birlesik_metin,
        sayfa_sayisi=len(okuyucu.pages),
        bos_sayfa_sayisi=bos_sayfa,
    )


def _kalici_yetki_hatasi_mi(hata: Exception) -> bool:
    """Model değiştirmenin çözmeyeceği API anahtarı / yetki hatalarını ayırır."""
    kod = getattr(hata, "code", None)
    if kod in (401, 403):
        return True
    if isinstance(hata, errors.APIError):
        mesaj = str(hata).upper()
        if "API_KEY_INVALID" in mesaj or "INVALID API KEY" in mesaj:
            return True
    return False


def _soru_promptu_olustur(metin: str, soru_sayisi: int) -> str:
    return (
        f"Aşağıdaki belgeden sınavda çıkabilecek zorlukta {soru_sayisi} adet çoktan seçmeli "
        "(5 şıklı: A, B, C, D, E) soru hazırla.\n"
        "- Her soru ve doğru cevap doğrudan verilen metne dayanmalı.\n"
        "- A-E şıklarının tamamı anlamlı ve birbirinden farklı olmalı.\n"
        "- 'aciklama' alanında doğru cevabın kısa gerekçesini yaz.\n"
        "- Metinde açık madde/bölüm/sayfa bilgisi varsa 'kaynak' alanına yaz; yoksa null bırak.\n"
        "- Yalnızca verilen şemaya uygun JSON üret.\n\n"
        f"METİN:\n{metin}"
    )


def _ozet_promptu_olustur(metin: str, soru_sayisi: int) -> str:
    return (
        "Aşağıdaki metni incele ve şu iki başlık altında çıktı üret:\n"
        "1. TEMEL KAVRAMLAR VE ÖZET: En kritik maddeleri ve tanımları madde madde özetle.\n"
        f"2. ÇALIŞMA SORULARI: Bu metinden sınavda çıkabilecek {soru_sayisi} adet çoktan seçmeli "
        "soru hazırla ve en alta cevap anahtarını ekle.\n\n"
        f"METİN:\n{metin}"
    )


def soru_uret(
    pdf_icerigi: PdfIcerigi,
    soru_sayisi: int = 15,
    profil: str = "TSK Mevzuat / Statü Geçiş",
    modeller: Optional[list[str]] = None,
    client: Optional[genai.Client] = None,
    durum_bildir: Optional[Callable[[str], None]] = None,
) -> UretimSonucu:
    """PDF metninden Pydantic doğrulamalı soru seti üretir."""
    if not 1 <= soru_sayisi <= 50:
        raise ValueError("Soru sayısı 1 ile 50 arasında olmalıdır.")

    sistem_rolu = PROFILLER.get(profil)
    if sistem_rolu is None:
        raise ValueError(f"Tanımsız profil: {profil}")

    aktif_client = client or istemci_olustur()
    aktif_modeller = modeller or VARSAYILAN_MODELLER
    prompt = _soru_promptu_olustur(pdf_icerigi.metin, soru_sayisi)

    hatalar: list[str] = []
    for model_adi in aktif_modeller:
        try:
            _bildir(f"Soru bankası hazırlanıyor ({model_adi})...", durum_bildir)
            response = aktif_client.models.generate_content(
                model=model_adi,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=sistem_rolu,
                    response_mime_type="application/json",
                    response_schema=SoruSeti,
                ),
            )
            if not response.text:
                raise ValueError("Model boş yanıt döndürdü.")

            soru_seti = SoruSeti.model_validate_json(response.text)
            return UretimSonucu(
                sorular=soru_seti.sorular,
                model_adi=model_adi,
                sayfa_sayisi=pdf_icerigi.sayfa_sayisi,
                bos_sayfa_sayisi=pdf_icerigi.bos_sayfa_sayisi,
            )
        except Exception as hata:
            if _kalici_yetki_hatasi_mi(hata):
                raise RuntimeError(
                    f"API anahtarı veya yetkilendirme hatası: {hata}"
                ) from hata
            if isinstance(hata, (ValidationError, json.JSONDecodeError)):
                sebep = f"JSON/şema doğrulama hatası: {hata}"
            else:
                sebep = str(hata)
            hatalar.append(f"{model_adi}: {sebep}")
            _bildir(f"{model_adi} başarısız ({sebep}), sıradaki model deneniyor...", durum_bildir)

    ozet_hata = "\n".join(hatalar)
    raise RuntimeError(f"Tüm modeller başarısız oldu:\n{ozet_hata}")


def ozet_uret(
    pdf_icerigi: PdfIcerigi,
    soru_sayisi: int = 20,
    profil: str = "TSK Mevzuat / Statü Geçiş",
    modeller: Optional[list[str]] = None,
    client: Optional[genai.Client] = None,
    durum_bildir: Optional[Callable[[str], None]] = None,
) -> tuple[str, str]:
    """PDF metninden Markdown özet üretir. (metin, kullanılan_model) döndürür."""
    sistem_rolu = PROFILLER.get(profil)
    if sistem_rolu is None:
        raise ValueError(f"Tanımsız profil: {profil}")

    aktif_client = client or istemci_olustur()
    aktif_modeller = modeller or VARSAYILAN_MODELLER
    prompt = _ozet_promptu_olustur(pdf_icerigi.metin, soru_sayisi)

    hatalar: list[str] = []
    for model_adi in aktif_modeller:
        try:
            _bildir(f"Özet hazırlanıyor ({model_adi})...", durum_bildir)
            response = aktif_client.models.generate_content(
                model=model_adi,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=sistem_rolu,
                ),
            )
            if not response.text:
                raise ValueError("Model boş yanıt döndürdü.")
            return response.text, model_adi
        except Exception as hata:
            if _kalici_yetki_hatasi_mi(hata):
                raise RuntimeError(
                    f"API anahtarı veya yetkilendirme hatası: {hata}"
                ) from hata
            hatalar.append(f"{model_adi}: {hata}")
            _bildir(f"{model_adi} başarısız ({hata}), sıradaki model deneniyor...", durum_bildir)

    ozet_hata = "\n".join(hatalar)
    raise RuntimeError(f"Tüm modeller başarısız oldu:\n{ozet_hata}")


def sorulari_kaydet(sorular: list[Soru], cikti_yolu: Union[str, Path]) -> Path:
    """Doğrulanmış Soru listesini v1.0 ile %100 uyumlu JSON listesi olarak kaydeder."""
    hedef = Path(cikti_yolu)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    veri = [soru.model_dump(exclude_none=True) for soru in sorular]
    with hedef.open("w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    return hedef