from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator


class Siklar(BaseModel):
    """Çoktan seçmeli sorunun A–E şıkları (response_schema ile uyumlu sabit alanlar)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    A: str = Field(min_length=1)
    B: str = Field(min_length=1)
    C: str = Field(min_length=1)
    D: str = Field(min_length=1)
    E: str = Field(min_length=1)

    @model_validator(mode="after")
    def siklar_benzersiz_olmali(self) -> "Siklar":
        degerler = [
            self.A.lower(),
            self.B.lower(),
            self.C.lower(),
            self.D.lower(),
            self.E.lower(),
        ]
        if len(set(degerler)) != 5:
            raise ValueError("A-E şıklarının tamamı birbirinden farklı olmalıdır.")
        return self


class Soru(BaseModel):
    """Mevcut sorular/*.json formatıyla birebir uyumlu tek soru şeması."""

    model_config = ConfigDict(str_strip_whitespace=True)

    soru: str = Field(min_length=1, description="Net ve anlaşılır soru kökü.")
    siklar: Siklar
    dogru_cevap: Literal["A", "B", "C", "D", "E"]
    aciklama: str = Field(
        min_length=1,
        description="Doğru cevabın belgeye dayalı kısa gerekçesi.",
    )
    kaynak: Optional[str] = Field(
        default=None,
        description="İsteğe bağlı madde/sayfa referansı (v3.0 RAG hazırlığı).",
    )


class SoruSeti(BaseModel):
    """Gemini structured output için sarmalayıcı model."""

    sorular: list[Soru] = Field(min_length=1)


_SORU_LISTESI_ADAPTER = TypeAdapter(list[Soru])


def sorulari_dogrula(veri: Any) -> list[Soru]:
    """Ham JSON listesini Soru modellerine dönüştürüp doğrular."""
    return _SORU_LISTESI_ADAPTER.validate_python(veri)