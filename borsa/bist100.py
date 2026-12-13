"""BIST 100 hisse listesi.

Endeks bileşimi her çeyrek değişir. Bu liste yaklaşık bir başlangıç listesidir;
güncel liste için `hisseler.txt` dosyası (her satıra bir kod) verilirse o kullanılır.
"""
from pathlib import Path

VARSAYILAN = """
AEFES AGHOL AKBNK AKSA AKSEN ALARK ALFAS ALTNY ANSGR ARCLK ASELS ASTOR BALSU
BIMAS BRSAN BRYAT BSOKE BTCIM CANTE CCOLA CIMSA CLEBI CWENE DOAS DOHOL DSTKF
ECILC EFOR EGEEN EKGYO ENERY ENJSA ENKAI EREGL EUPWR FENER FROTO GARAN GESAN
GOLTS GRSEL GRTHO GSRAY GUBRF HALKB HEKTS IEYHO ISCTR ISMEN KARSN KCAER KCHOL
KONTR KRDMD KTLEV KUYAS LMKDC MAGEN MAVI MGROS MIATK MPARK OBAMS ODAS OTKAR
OYAKC PASEU PETKM PGSUS QUAGR RALYH REEDR SAHOL SASA SISE SKBNK SMRTG SOKM
TABGD TAVHL TCELL THYAO TKFEN TOASO TRALT TRENJ TRMET TSKB TTKOM TTRAK TUKAS
TUPRS TUREX TURSG ULKER VAKBN VESTL YEOTK YKBNK ZOREN
""".split()


def hisseler(dosya: str | None = "hisseler.txt") -> list[str]:
    if dosya and Path(dosya).exists():
        kodlar = [s.strip().upper() for s in Path(dosya).read_text().split() if s.strip()]
        if kodlar:
            return kodlar
    return list(VARSAYILAN)
