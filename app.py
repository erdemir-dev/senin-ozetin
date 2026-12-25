from datetime import datetime
from pathlib import Path
import csv
import json
import random
import re

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from pipeline import (
    PROFILLER,
    UretimSonucu,
    guvenli_dosya_adi,
    pdf_metin_cikar,
    soru_uret,
    sorulari_kaydet,
)
from quiz_yap import yanlislari_kaydet
from schemas import sorulari_dogrula

SORU_KLASORU = Path("sorular")
YANLISLAR_DOSYASI = Path("yanlislar_havuzu.json")
YANLISLAR_ETIKET = "yanlislar_havuzu.json (Yanlışlarım)"
SONUCLAR_DOSYASI = Path("sonuclar.csv")


def _sinav_durumunu_sifirla(secilen: str, sorular: list[dict]) -> None:
    st.session_state.oturum_id = st.session_state.get("oturum_id", 0) + 1
    st.session_state.secilen_sinav = secilen
    st.session_state.karisik_sorular = random.sample(sorular, len(sorular))
    st.session_state.soru_no = 0
    st.session_state.dogru = 0
    st.session_state.yanlis = 0
    st.session_state.cevaplananlar = {}
    st.session_state.yanlis_sorular = []
    st.session_state.dogru_bilinen_yanlislar = []
    st.session_state.bitti = False
    st.session_state.kaydedildi = False


def _sorulari_yukle(dosya_yolu: Path) -> list[dict]:
    ham_veri = json.loads(dosya_yolu.read_text(encoding="utf-8"))
    dogrulanmis = sorulari_dogrula(ham_veri)
    return [soru.model_dump(exclude_none=True) for soru in dogrulanmis]


def _sonuc_kaydet(secilen: str, toplam: int, dogru: int, yanlis: int, puan: float) -> None:
    tarih = datetime.now().strftime("%Y-%m-%d %H:%M")
    with SONUCLAR_DOSYASI.open("a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([tarih, secilen, toplam, dogru, yanlis, f"{puan:.1f}", "-"])


def _hedef_json_adi_temizle(ad: str) -> str:
    temiz = re.sub(r'[<>:"/\\|?*]+', "_", ad.strip())
    temiz = re.sub(r"\s+", " ", temiz).strip(" ._")
    if not temiz:
        temiz = "dokuman_soru.json"
    if not temiz.lower().endswith(".json"):
        temiz = f"{temiz}.json"
    return temiz


def _sinav_sekmesi() -> None:
    SORU_KLASORU.mkdir(parents=True, exist_ok=True)
    dosyalar = sorted(p.name for p in SORU_KLASORU.iterdir() if p.is_file() and p.suffix.lower() == ".json")
    if YANLISLAR_DOSYASI.exists():
        dosyalar.append(YANLISLAR_ETIKET)

    if not dosyalar:
        st.info("Henüz soru bankası bulunamadı. **PDF'den Soru Üret** sekmesinden ilk setini oluşturabilirsin.")
        return

    secilen = st.selectbox("Lütfen bir sınav seçin:", dosyalar)
    dosya_yolu = YANLISLAR_DOSYASI if secilen == YANLISLAR_ETIKET else SORU_KLASORU / secilen

    try:
        sorular = _sorulari_yukle(dosya_yolu)
    except (OSError, json.JSONDecodeError, ValidationError) as hata:
        st.error(f"Seçilen sınav dosyası okunamadı veya şema doğrulamasından geçemedi: {hata}")
        return

    if not sorular:
        st.warning("Bu sınav dosyasında soru bulunmuyor.")
        return

    st.caption(f"Seçilen sınav: **{secilen}** — Toplam **{len(sorular)}** doğrulanmış soru yüklendi.")

    if "secilen_sinav" not in st.session_state or st.session_state.secilen_sinav != secilen:
        _sinav_durumunu_sifirla(secilen, sorular)

    toplam_soru = len(st.session_state.karisik_sorular)
    st.write(f"Doğru: **{st.session_state.dogru}** | Yanlış: **{st.session_state.yanlis}**")

    if st.session_state.bitti:
        puan = (st.session_state.dogru / toplam_soru) * 100
        st.success(
            f"🏁 Sınav Bitti! Doğru: {st.session_state.dogru} | "
            f"Yanlış: {st.session_state.yanlis} | Puan: {puan:.1f}"
        )

        if not st.session_state.get("kaydedildi", False):
            if st.session_state.yanlis_sorular:
                yanlislari_kaydet(st.session_state.yanlis_sorular)

            if secilen == YANLISLAR_ETIKET and st.session_state.dogru_bilinen_yanlislar:
                dogru_bilinen_set = set(st.session_state.dogru_bilinen_yanlislar)
                kalan_sorular = [s for s in sorular if s["soru"] not in dogru_bilinen_set]
                if kalan_sorular:
                    YANLISLAR_DOSYASI.write_text(
                        json.dumps(kalan_sorular, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    st.info(f"✅ Doğru bildiğin {len(dogru_bilinen_set)} soru havuzdan silindi!")
                else:
                    YANLISLAR_DOSYASI.unlink(missing_ok=True)
                    st.success("🎉 Tebrikler! Yanlışlar havuzundaki tüm soruları temizledin.")

            _sonuc_kaydet(secilen, toplam_soru, st.session_state.dogru, st.session_state.yanlis, puan)
            st.session_state.kaydedildi = True
            st.info("💾 Sonuçlar 'sonuclar.csv' dosyasına kaydedildi.")

        if st.button("Sınavı Tekrar Çöz", type="primary"):
            _sinav_durumunu_sifirla(secilen, sorular)
            st.rerun()
        return

    soru_no = st.session_state.soru_no
    soru = st.session_state.karisik_sorular[soru_no]
    cevap_kaydi = st.session_state.cevaplananlar.get(soru_no)

    st.progress((soru_no + 1) / toplam_soru, text=f"Soru {soru_no + 1} / {toplam_soru}")
    st.markdown(f"### Soru {soru_no + 1}")
    st.write(soru["soru"])

    sik_harfleri = list(soru["siklar"].keys())
    sik_listesi = [f"{harf}. {soru['siklar'][harf]}" for harf in sik_harfleri]
    radio_key = f"radio_{st.session_state.oturum_id}_{secilen}_{soru_no}"

    if radio_key not in st.session_state:
        varsayilan_index = (
            sik_harfleri.index(cevap_kaydi["secim"])
            if cevap_kaydi is not None and cevap_kaydi["secim"] in sik_harfleri
            else None
        )
        secim = st.radio(
            "Cevabınızı seçin:",
            sik_listesi,
            index=varsayilan_index,
            disabled=cevap_kaydi is not None,
            key=radio_key,
        )
    else:
        secim = st.radio(
            "Cevabınızı seçin:",
            sik_listesi,
            disabled=cevap_kaydi is not None,
            key=radio_key,
        )

    if st.button("Cevabı Kontrol Et", disabled=cevap_kaydi is not None):
        if secim is None:
            st.warning("Lütfen bir şık seçin.")
        else:
            secilen_harf = secim[0]
            dogru_mu = secilen_harf == soru["dogru_cevap"]
            st.session_state.cevaplananlar[soru_no] = {
                "secim": secilen_harf,
                "dogru_mu": dogru_mu,
            }
            if dogru_mu:
                st.session_state.dogru += 1
                if secilen == YANLISLAR_ETIKET:
                    st.session_state.dogru_bilinen_yanlislar.append(soru["soru"])
            else:
                st.session_state.yanlis += 1
                st.session_state.yanlis_sorular.append(soru)
            st.rerun()

    if cevap_kaydi is not None:
        if cevap_kaydi["dogru_mu"]:
            st.success("✅ Doğru cevap!")
        else:
            st.error(f"❌ Yanlış cevap! Doğru cevap: {soru['dogru_cevap']}")
        aciklama_metni = soru["aciklama"]
        if soru.get("kaynak"):
            aciklama_metni = f"{aciklama_metni}\n\n**Kaynak:** {soru['kaynak']}"
        st.info(aciklama_metni)

    col1, col2 = st.columns(2)
    with col1:
        if soru_no > 0:
            if st.button("⬅️ Önceki Soru", use_container_width=True):
                st.session_state.soru_no -= 1
                st.rerun()
    with col2:
        son_soru = soru_no + 1 >= toplam_soru
        buton_etiketi = "Sınavı Bitir 🏁" if son_soru else "Sonraki Soru ➡️"
        if st.button(buton_etiketi, use_container_width=True):
            if son_soru:
                st.session_state.bitti = True
            else:
                st.session_state.soru_no += 1
            st.rerun()


def _uretim_sekmesi() -> None:
    st.subheader("PDF Dokümanından Soru Bankası Üret")
    st.write("Yüklediğin PDF metninden Gemini ile Pydantic doğrulamalı 5 şıklı soru seti oluşturup doğrudan uygulamaya ekleyebilirsin.")

    yuklenen_pdf = st.file_uploader("Bir PDF dosyası seçin:", type=["pdf"])
    col1, col2 = st.columns([2, 1])
    with col1:
        profil = st.selectbox("Üretim profili:", list(PROFILLER.keys()))
    with col2:
        soru_sayisi = st.number_input("Soru sayısı:", min_value=1, max_value=50, value=15, step=1)

    if st.button("Soru Bankası Üret", type="primary", disabled=yuklenen_pdf is None):
        with st.status("PDF işleniyor ve sorular doğrulanıyor...", expanded=True) as durum:
            try:
                durum.write("PDF metni çıkarılıyor...")
                pdf_icerigi = pdf_metin_cikar(yuklenen_pdf)
                durum.write(
                    f"Okunan sayfa: {pdf_icerigi.sayfa_sayisi} "
                    f"(boş/atlanan: {pdf_icerigi.bos_sayfa_sayisi})"
                )
                sonuc: UretimSonucu = soru_uret(
                    pdf_icerigi=pdf_icerigi,
                    soru_sayisi=int(soru_sayisi),
                    profil=profil,
                    durum_bildir=durum.write,
                )
                st.session_state.uretilen_sonuc = sonuc
                st.session_state.uretilen_dosya_adi = guvenli_dosya_adi(yuklenen_pdf.name, "_soru.json")
                durum.update(
                    label=f"Tamamlandı: {len(sonuc.sorular)} doğrulanmış soru üretildi ({sonuc.model_adi})",
                    state="complete",
                    expanded=False,
                )
            except Exception as hata:
                durum.update(label="Üretim başarısız oldu", state="error", expanded=True)
                st.error(str(hata))

    sonuc = st.session_state.get("uretilen_sonuc")
    if sonuc is not None:
        if sonuc.bos_sayfa_sayisi:
            st.warning(
                f"{sonuc.bos_sayfa_sayisi} sayfa boş veya taranmış görüntü olduğu için metin çıkarımında atlandı."
            )

        st.success(
            f"**{len(sonuc.sorular)}** soru Pydantic şema doğrulamasından geçti. "
            f"Kullanılan model: `{sonuc.model_adi}`"
        )

        varsayilan_ad = st.session_state.get("uretilen_dosya_adi", "yeni_soru.json")
        hedef_girdi = st.text_input("Kaydedilecek dosya adı:", value=varsayilan_ad)
        hedef_ad = _hedef_json_adi_temizle(hedef_girdi)
        hedef_yol = SORU_KLASORU / hedef_ad

        uzerine_yaz = True
        if hedef_yol.exists():
            st.warning(f"`{hedef_yol}` zaten mevcut.")
            uzerine_yaz = st.checkbox("Mevcut dosyanın üzerine yaz", value=False)

        json_metni = json.dumps(
            [s.model_dump(exclude_none=True) for s in sonuc.sorular],
            ensure_ascii=False,
            indent=2,
        )

        col_kaydet, col_indir = st.columns(2)
        with col_kaydet:
            if st.button("sorular/ Klasörüne Kaydet", type="primary", disabled=not uzerine_yaz, use_container_width=True):
                kayit_yolu = sorulari_kaydet(sonuc.sorular, hedef_yol)
                st.success(f"`{kayit_yolu}` kaydedildi. **Sınav Çöz** sekmesinde hemen seçebilirsin.")
        with col_indir:
            st.download_button(
                "JSON Olarak İndir",
                data=json_metni.encode("utf-8"),
                file_name=hedef_ad,
                mime="application/json",
                use_container_width=True,
            )

        with st.expander("Üretilen Soruları Önizle", expanded=False):
            for idx, soru in enumerate(sonuc.sorular, start=1):
                st.markdown(f"**{idx}. {soru.soru}**")
                for harf, metin in soru.siklar.model_dump().items():
                    isaret = "✅ " if harf == soru.dogru_cevap else ""
                    st.write(f"{isaret}{harf}) {metin}")
                kaynak_notu = f" *(Kaynak: {soru.kaynak})*" if soru.kaynak else ""
                st.caption(f"Açıklama: {soru.aciklama}{kaynak_notu}")
                st.markdown("---")


def _sonuclar_sekmesi() -> None:
    st.subheader("Geçmiş Sınav Sonuçlarım")
    if not SONUCLAR_DOSYASI.exists() or SONUCLAR_DOSYASI.stat().st_size == 0:
        st.info("Henüz kaydedilmiş bir sınav sonucu yok.")
        return

    try:
        df = pd.read_csv(
            SONUCLAR_DOSYASI,
            names=["Tarih", "Sınav", "Toplam", "Doğru", "Yanlış", "Puan", "Ekstra"],
            header=None,
        )
    except Exception as hata:
        st.error(f"Sonuç dosyası okunamadı: {hata}")
        return

    df["Puan"] = pd.to_numeric(df["Puan"], errors="coerce")
    st.dataframe(df.drop(columns=["Ekstra"]), use_container_width=True, hide_index=True)

    puanlar = df["Puan"].dropna()
    if not puanlar.empty:
        st.markdown("#### 📈 Puan Gelişimim")
        st.line_chart(puanlar.reset_index(drop=True))


st.set_page_config(page_title="Senin Ozetin", layout="wide")
st.markdown(
    """
    <style>
    [data-testid="stRadioOption"] > div {
        align-items: flex-start !important;
    }
    [data-testid="stRadioOption"] > div > div:first-child {
        flex-shrink: 0;
        margin-top: 3px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("Senin Ozetin")

tab_sinav, tab_uret, tab_sonuclar = st.tabs(
    ["📝 Sınav Çöz", "📄 PDF'den Soru Üret", "📊 Geçmiş Sonuçlar"]
)

with tab_sinav:
    _sinav_sekmesi()

with tab_uret:
    _uretim_sekmesi()

with tab_sonuclar:
    _sonuclar_sekmesi()