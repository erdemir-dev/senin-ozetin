import streamlit as st
import os
import pandas as pd
import random
import json
from datetime import datetime
from quiz_yap import testi_calistir, yanlislari_kaydet, istatistikleri_goster

st.set_page_config(page_title="Senin Ozetin", layout="wide")
st.markdown("""
    <style>
    [data-testid="stRadioOption"] > div {
        align-items: flex-start !important;
    }
    [data-testid="stRadioOption"] > div > div:first-child {
        flex-shrink: 0;
        margin-top: 3px;
    }
    </style>
""", unsafe_allow_html=True)
st.title("Senin Ozetin")
soru_klasoru = "sorular"
dosyalar = [f for f in os.listdir(soru_klasoru) if f.endswith(".json")]
if os.path.exists("yanlislar_havuzu.json"):
    dosyalar.append("yanlislar_havuzu.json (Yanlışlarım)")
st.write("📚 Senin Ozetin Uygulamasına Hoş Geldiniz!")
secilen = st.selectbox("Lütfen bir sınav seçin:", dosyalar)
st.write("Seçilen sınav:", secilen)
if secilen == "yanlislar_havuzu.json (Yanlışlarım)":
    dosya_yolu = "yanlislar_havuzu.json"
else:
    dosya_yolu = os.path.join(soru_klasoru, secilen)
with open(dosya_yolu, "r", encoding="utf-8") as f:
    sorular = json.load(f)

st.write(f"Toplam {len(sorular)} soru yüklendi.")

if "secilen_sinav" not in st.session_state or st.session_state.secilen_sinav != secilen:
    st.session_state.karisik_sorular = random.sample(sorular, len(sorular))
    st.session_state.dogru_bilinen_yanlislar = []
    st.session_state.secilen_sinav = secilen
    st.session_state.soru_no = 0
    st.session_state.dogru = 0
    st.session_state.yanlis = 0
    st.session_state.cevaplandi = False
    st.session_state.yanlis_sorular = []
    st.session_state.bitti = False
    st.session_state.kaydedildi = False    
st.write(f"Doğru: {st.session_state.dogru} | Yanlış: {st.session_state.yanlis}")
if st.session_state.bitti:
    toplam = len(sorular)
    puan = (st.session_state.dogru / toplam) * 100
    st.success(f"🏁 Sınav Bitti! Doğru: {st.session_state.dogru} | Yanlış: {st.session_state.yanlis} | Puan: {puan:.1f}")

    # Sayfa yenilenince aynı sınavı iki kere kaydetmemek için kilit:
    if not st.session_state.get("kaydedildi", False):
        if st.session_state.yanlis_sorular:
            yanlislari_kaydet(st.session_state.yanlis_sorular)
        if secilen == "yanlislar_havuzu.json (Yanlışlarım)" and st.session_state.dogru_bilinen_yanlislar:
            kalan_sorular = [
                s for s in sorular if s["soru"] not in st.session_state.dogru_bilinen_yanlislar
            ]
            if kalan_sorular:
                with open("yanlislar_havuzu.json", "w", encoding="utf-8") as f:
                    json.dump(kalan_sorular, f, ensure_ascii=False, indent=4)
                st.info(f"✅ Doğru bildiğin {len(st.session_state.dogru_bilinen_yanlislar)} soru havuzdan silindi!")
            else:
                os.remove("yanlislar_havuzu.json")
                st.success("🎉 Tebrikler! Yanlışlar havuzundaki tüm soruları temizledin.")

        tarih = datetime.now().strftime("%Y-%m-%d %H:%M")
        with open("sonuclar.csv", "a", encoding="utf-8") as f:
            f.write(f"{tarih},{secilen},{toplam},{st.session_state.dogru},{st.session_state.yanlis},{puan:.1f},-\n")

        st.session_state.kaydedildi = True
        st.info("💾 Sonuçlar 'sonuclar.csv' dosyasına kaydedildi.")


    if st.button("Sınavı Tekrar Çöz"):
        st.session_state.karisik_sorular = random.sample(sorular, len(sorular))
        st.session_state.dogru_bilinen_yanlislar = []
        st.session_state.soru_no = 0
        st.session_state.dogru = 0
        st.session_state.yanlis = 0
        st.session_state.cevaplandi = False
        st.session_state.yanlis_sorular = []
        st.session_state.bitti = False
        st.session_state.kaydedildi = False
        st.rerun()
else:
    soru = st.session_state.karisik_sorular[st.session_state.soru_no]
    ilerleme = (st.session_state.soru_no + 1) / len(st.session_state.karisik_sorular)
    st.progress(ilerleme, text=f"Soru {st.session_state.soru_no + 1} / {len(st.session_state.karisik_sorular)}")
    st.markdown(f"### Soru {st.session_state.soru_no + 1}")
    st.write(soru["soru"])
    sik_listesi = [f"{harf}. {metin}" for harf, metin in soru["siklar"].items()]
    secim = st.radio(
        "Cevabınızı seçin:",
        sik_listesi,
        index=None,
        key=f"radio_{secilen}_{st.session_state.soru_no}"
    )
    if st.button("Cevabı Kontrol Et"):
        if secim is None:
            st.warning("Lütfen bir şık seçin.")
        elif secim[0] == soru["dogru_cevap"]:
            st.success("✅ Doğru cevap!")
            if not st.session_state.cevaplandi:
                if secilen == "yanlislar_havuzu.json (Yanlışlarım)":
                    st.session_state.dogru_bilinen_yanlislar.append(soru["soru"])
                st.session_state.dogru += 1
                st.session_state.cevaplandi = True
        else:
            st.error(f"❌ Yanlış cevap! Doğru cevap: {soru['dogru_cevap']}")
            st.info(soru["aciklama"])
            if not st.session_state.cevaplandi:
                st.session_state.yanlis += 1
                st.session_state.yanlis_sorular.append(soru)
                st.session_state.cevaplandi = True
    col1, col2 = st.columns(2)
    with col1:
        if st.session_state.soru_no > 0:
            if st.button("⬅️ Önceki Soru", use_container_width=True):
                st.session_state.soru_no -= 1
                st.session_state.cevaplandi = False
                st.rerun()
    with col2:
        if st.button("Sonraki Soru ➡️", use_container_width=True):
            if st.session_state.soru_no + 1 < len(st.session_state.karisik_sorular):
                st.session_state.soru_no += 1
                st.session_state.cevaplandi = False
                st.rerun()
            else:
                st.session_state.bitti = True
                st.rerun()

st.markdown("---")
with st.expander("📊 Geçmiş Sınav Sonuçlarım"):
    if os.path.exists("sonuclar.csv"):
        df = pd.read_csv(
            "sonuclar.csv",
            names=["Tarih", "Sınav", "Toplam", "Doğru", "Yanlış", "Puan", "Ekstra"]
        )
        st.dataframe(
            df.drop(columns=["Ekstra"]),
            use_container_width=True,
            hide_index=True
        )
        st.markdown("#### 📈 Puan Gelişimim")
        st.line_chart(df["Puan"])
    else:
        st.info("Henüz kaydedilmiş bir sınav sonucu yok.")
