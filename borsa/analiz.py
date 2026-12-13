"""Bilanço kriterleri ve teknik destek seviyesi."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

_TR = str.maketrans("İIŞĞÜÖÇ", "iışğüöç")


def norm(s: str) -> str:
    return " ".join(str(s).translate(_TR).lower().split())


def _satirlar(tablo: pd.DataFrame, *adlar: str) -> pd.DataFrame:
    n = tablo["itemDescTr"].map(norm)
    return tablo[n.isin([norm(a) for a in adlar])]


def net_kar_kumulatif(tablo: pd.DataFrame) -> pd.Series:
    """Ana ortaklık payına düşen dönem karı (yıl başından kümülatif)."""
    n = tablo["itemDescTr"].map(norm).tolist()
    for i, ad in enumerate(n):
        if ad in ("dönem karı (zararı)", "dönem net karı veya zararı", "dönem net kar/zararı"):
            for k in range(i + 1, min(i + 4, len(n))):
                if n[k].startswith("ana ortaklık pay"):
                    return tablo.iloc[k, 2:]
            return tablo.iloc[i, 2:]
    raise ValueError("net kar kalemi yok")


def ceyreklik(kum: pd.Series) -> pd.Series:
    """Kümülatif seriyi (index 'YYYY/MM') çeyreklik değerlere çevirir, eskiden yeniye."""
    kum = kum.sort_index()
    out = {}
    for d, v in kum.items():
        y, m = map(int, d.split("/"))
        if m == 3:
            out[d] = v
        else:
            onceki = f"{y}/{m - 3:02d}"
            out[d] = v - kum[onceki] if onceki in kum and pd.notna(kum[onceki]) else np.nan
    return pd.Series(out, dtype=float)


def finansal_borc(tablo: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """(brüt finansal borç, net borç) — KV + UV finansal borçlar; net = brüt − nakit − KV fin. yatırım."""
    fb = _satirlar(tablo, "Finansal Borçlar")
    if fb.empty:
        raise ValueError("finansal borç kalemi yok (finansal kuruluş olabilir)")
    brut = fb.iloc[:, 2:].fillna(0).sum()
    nakit = _satirlar(tablo, "Nakit ve Nakit Benzerleri").iloc[:1, 2:].fillna(0).sum()
    fy = _satirlar(tablo, "Finansal Yatırımlar").iloc[:1, 2:].fillna(0).sum()
    return brut, brut - nakit - fy


def toplam_varlik(tablo: pd.DataFrame) -> pd.Series:
    s = _satirlar(tablo, "TOPLAM VARLIKLAR", "AKTİF TOPLAMI", "Toplam Aktifler")
    return s.iloc[0, 2:] if not s.empty else pd.Series(dtype=float)


@dataclass
class BilancoSonuc:
    kod: str
    son_donem: str = ""
    ceyrek_kar: dict = field(default_factory=dict)   # son 4 çeyrek
    borc: dict = field(default_factory=dict)         # son 3 bilanço brüt fin. borç
    net_borc: dict = field(default_factory=dict)
    kar_buyuyor: bool = False
    borc_azaliyor: bool = False
    borcsuz: bool = False
    kar_yakin: bool = False   # son çeyrek > 4 çeyrek önce, 3 adımın ≥2'si artış, son çeyrek > 0
    borc_yakin: bool = False  # borç 3 bilançoda %5'ten fazla artmamış ya da varlıkların %1'inden az
    kar_son2: bool = False    # son 2 çeyrek art arda artış, son çeyrek > 0
    borc_kesin: bool = False  # borç 3 bilançoda gerçekten (borçsuzluk istisnası olmadan) azalmış
    not_: str = ""

    @property
    def izleme(self) -> bool:
        return not self.gecti and not self.yakin and self.borc_kesin and self.kar_son2

    @property
    def gecti(self) -> bool:
        return self.kar_buyuyor and self.borc_azaliyor

    @property
    def yakin(self) -> bool:
        return not self.gecti and ((self.kar_buyuyor and self.borc_yakin) or (self.borc_azaliyor and self.kar_yakin))


def bilanco_degerlendir(kod: str, tablo: pd.DataFrame, grup: str) -> BilancoSonuc:
    s = BilancoSonuc(kod)
    if grup != "XI_29":
        s.not_ = "Finansal kuruluş (banka/sigorta): borç kriteri uygulanamaz"
        return s
    donemler = sorted(c for c in tablo.columns[2:] if tablo[c].notna().sum() > 5)
    if len(donemler) < 5:
        s.not_ = "Yeterli dönem verisi yok"
        return s
    tablo = tablo[["itemCode", "itemDescTr", *donemler]]
    s.son_donem = donemler[-1]

    q = ceyreklik(net_kar_kumulatif(tablo)).dropna().iloc[-4:]
    s.ceyrek_kar = q.to_dict()
    if len(q) == 4:
        v = q.values
        artis = int(v[1] > v[0]) + int(v[2] > v[1]) + int(v[3] > v[2])
        s.kar_buyuyor = bool(artis == 3 and v[3] > 0)
        s.kar_son2 = bool(v[2] > v[1] and v[3] > v[2] and v[3] > 0)
        s.kar_yakin = bool(artis >= 2 and v[3] > v[0] and v[3] > 0)

    brut, net = finansal_borc(tablo)
    brut, net = brut[donemler[-3:]], net[donemler[-3:]]
    s.borc, s.net_borc = brut.to_dict(), net.to_dict()
    tv = toplam_varlik(tablo)
    tv_son = tv.get(donemler[-1], np.nan) if len(tv) else np.nan
    b = brut.values
    kucuk = bool(pd.notna(tv_son) and tv_son > 0 and b.max() < 0.01 * tv_son)
    # borçsuz sayılması için borç hem çok küçük hem de artmamış olmalı
    s.borcsuz = kucuk and b[2] <= b[0]
    s.borc_kesin = bool(b[0] > b[1] > b[2])
    s.borc_azaliyor = s.borc_kesin or s.borcsuz
    s.borc_yakin = bool(s.borc_azaliyor or kucuk or b[2] <= b[0] * 1.05)
    return s


# ---------------------------------------------------------------- teknik


def destekler(df: pd.DataFrame, pencere: int = 10, tolerans: float = 0.03) -> list[dict]:
    """Salınım diplerini (swing low) kümeleyip fiyatın altındaki destekleri döndürür.

    Her destek: seviye, dokunma sayısı, son dokunma tarihi. En yakından uzağa sıralı.
    """
    d = df["dusuk"].values
    dipler = []
    for i in range(pencere, len(d) - 2):
        sag = min(len(d), i + pencere + 1)
        if d[i] == d[i - pencere:sag].min():
            dipler.append((df.index[i], d[i]))
    if not dipler:
        return []
    dipler.sort(key=lambda x: x[1])
    kumeler: list[list] = []
    for t, v in dipler:
        if kumeler and v <= kumeler[-1][-1][1] * (1 + tolerans):
            kumeler[-1].append((t, v))
        else:
            kumeler.append([(t, v)])
    fiyat = df["kapanis"].iloc[-1]
    out = []
    for k in kumeler:
        seviye = float(np.mean([v for _, v in k]))
        if seviye < fiyat:
            out.append({"seviye": seviye, "dokunma": len(k), "son": max(t for t, _ in k)})
    out.sort(key=lambda x: -x["seviye"])
    return out


def ana_destek(df: pd.DataFrame) -> dict | None:
    """En yakın anlamlı destek: ≥2 dokunmalı en yakın küme, yoksa en yakın dip."""
    ds = destekler(df)
    if not ds:
        return None
    guclu = [x for x in ds if x["dokunma"] >= 2]
    sec = guclu[0] if guclu and guclu[0]["seviye"] > ds[0]["seviye"] * 0.85 else ds[0]
    return sec
