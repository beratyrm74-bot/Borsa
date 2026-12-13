"""İş Yatırım (mali tablolar, fiyat) ve Yahoo (fiyat yedeği) veri çekme, disk önbellekli."""
from __future__ import annotations

import json
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ONBELLEK = Path("data/cache")
ISY = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx"
OTURUM = requests.Session()
OTURUM.headers["User-Agent"] = "Mozilla/5.0 (borsa-tarama)"


def _getir(url: str, params: dict, anahtar: str, deneme: int = 3):
    yol = ONBELLEK / f"{anahtar}.json"
    if yol.exists():
        return json.loads(yol.read_text())
    son_hata = None
    for i in range(deneme):
        try:
            r = OTURUM.get(url, params=params, timeout=30)
            r.raise_for_status()
            veri = r.json()
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_text(json.dumps(veri, ensure_ascii=False))
            time.sleep(0.3)
            return veri
        except Exception as e:  # ağ / json hatası
            son_hata = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{url} alınamadı: {son_hata}")


def donemler(bitis: tuple[int, int], adet: int) -> list[tuple[int, int]]:
    """(yıl, ay) çeyrek sonlarını en yeniden geriye doğru üretir."""
    y, m = bitis
    out = []
    for _ in range(adet):
        out.append((y, m))
        m -= 3
        if m <= 0:
            y, m = y - 1, 12
    return out


def mali_tablo(kod: str, periyotlar: list[tuple[int, int]]) -> tuple[pd.DataFrame, str]:
    """Kalem x dönem tablosu döner (değerler TL). Önce sanayi (XI_29), olmazsa banka (UFRS)."""
    for grup in ("XI_29", "UFRS"):
        parcalar = []
        for i in range(0, len(periyotlar), 4):
            dort = periyotlar[i:i + 4]
            params = {"companyCode": kod, "exchange": "TRY", "financialGroup": grup}
            for j, (y, m) in enumerate(dort, 1):
                params[f"year{j}"], params[f"period{j}"] = y, m
            anahtar = f"mali_{kod}_{grup}_" + "_".join(f"{y}{m:02d}" for y, m in dort)
            ham = _getir(f"{ISY}/MaliTablo", params, anahtar).get("value") or []
            if not ham:
                break
            df = pd.DataFrame(ham)
            sutunlar = {}
            for j, (y, m) in enumerate(dort, 1):
                sutunlar[f"value{j}"] = f"{y}/{m:02d}"
            df = df.rename(columns=sutunlar)
            df = df[["itemCode", "itemDescTr", *[c for c in sutunlar.values() if c in df]]]
            parcalar.append(df)
        if parcalar:
            tablo = parcalar[0]
            for p in parcalar[1:]:
                p = p.drop(columns=["itemDescTr"])
                tablo = tablo.merge(p, on="itemCode", how="left")
            for c in tablo.columns[2:]:
                tablo[c] = pd.to_numeric(tablo[c], errors="coerce")
            return tablo, grup
    raise RuntimeError(f"{kod}: mali tablo bulunamadı")


def fiyat(kod: str, gun: int = 420) -> pd.DataFrame:
    """Günlük OHLC. Önce Yahoo (bölünme/bedelsiz düzeltmeli), olmazsa İş Yatırım."""
    bugun = date.today()
    try:
        ham = _getir(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{kod}.IS",
            {"range": "2y", "interval": "1d"},
            f"yahoo_{kod}_{bugun:%Y%m%d}",
        )
        r = ham["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        df = pd.DataFrame(
            {"acilis": q["open"], "yuksek": q["high"], "dusuk": q["low"], "kapanis": q["close"]},
            index=pd.to_datetime(r["timestamp"], unit="s").normalize(),
        ).dropna()
        if len(df) > 60:
            return df.iloc[-gun:]
    except Exception:
        pass
    bas = bugun - timedelta(days=int(gun * 1.5))
    ham = _getir(
        f"{ISY}/HisseTekil",
        {"hisse": kod, "startdate": f"{bas:%d-%m-%Y}", "enddate": f"{bugun:%d-%m-%Y}"},
        f"isy_fiyat_{kod}_{bugun:%Y%m%d}",
    ).get("value") or []
    df = pd.DataFrame(ham)
    df.index = pd.to_datetime(df["HGDG_TARIH"], dayfirst=True)
    df = df.rename(columns={"HGDG_MAX": "yuksek", "HGDG_MIN": "dusuk", "HGDG_KAPANIS": "kapanis"})
    df["acilis"] = df["kapanis"].shift(1)
    return df[["acilis", "yuksek", "dusuk", "kapanis"]].astype(float).dropna().iloc[-gun:]
