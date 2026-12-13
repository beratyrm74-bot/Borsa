"""BIST 100 tarayıcı: son 3 bilanço → karı 3 çeyrektir büyüyen + borcu azalan şirketler,
grafik + destek seviyesi, 5 hisselik sabah listesi. Alım-satım YAPMAZ, sadece rapor üretir.

Kullanım:  python tara.py [--son-donem 2026/9] [--cikti rapor]
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from borsa import analiz, bist100, veri


def tl(x: float) -> str:
    if pd.isna(x):
        return "—"
    for b, e in ((1e9, " mr"), (1e6, " mn")):
        if abs(x) >= b:
            return f"{x / b:,.1f}{e}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{x:,.0f}"


def grafik(kod: str, df: pd.DataFrame, ds: list[dict], ana: dict | None, yol: Path, baslik: str):
    fig, ax = plt.subplots(figsize=(11, 5.5), dpi=110)
    ax.fill_between(df.index, df["dusuk"], df["yuksek"], color="#cbd5e1", alpha=0.6, lw=0, label="Gün içi aralık")
    ax.plot(df.index, df["kapanis"], color="#1e293b", lw=1.4, label="Kapanış")
    for n, c in ((50, "#2563eb"), (200, "#d97706")):
        if len(df) > n:
            ax.plot(df.index, df["kapanis"].rolling(n).mean(), color=c, lw=1, label=f"HO{n}")
    for x in ds[:3]:
        ana_mi = ana is not None and x["seviye"] == ana["seviye"]
        ax.axhline(x["seviye"], color="#16a34a" if ana_mi else "#86efac", lw=2 if ana_mi else 1,
                   ls="-" if ana_mi else "--")
        ax.text(df.index[0], x["seviye"], f" {'DESTEK' if ana_mi else 'destek'} {x['seviye']:.2f} ({x['dokunma']} temas)",
                va="bottom", fontsize=9, color="#15803d", weight="bold" if ana_mi else "normal")
    son = df["kapanis"].iloc[-1]
    ax.annotate(f"{son:.2f}", (df.index[-1], son), xytext=(5, 0), textcoords="offset points", fontsize=9)
    ax.set_title(baslik, fontsize=12, loc="left")
    ax.grid(alpha=0.25)
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    fig.tight_layout()
    yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--son-donem", default="2026/9", help="En son bilanço dönemi YYYY/M")
    ap.add_argument("--cikti", default="rapor")
    ap.add_argument("--adet", type=int, default=5)
    a = ap.parse_args()

    y, m = map(int, a.son_donem.split("/"))
    periyotlar = veri.donemler((y, m), 8)  # son 3 bilanço + çeyreklik kar farkı için geriye 8 dönem
    kodlar = bist100.hisseler()
    klasor = Path(a.cikti) / f"{date.today():%Y-%m-%d}"

    satirlar, gecenler = [], []
    for i, kod in enumerate(kodlar, 1):
        print(f"[{i}/{len(kodlar)}] {kod}", end=" ", flush=True)
        try:
            tablo, grup = veri.mali_tablo(kod, periyotlar)
            s = analiz.bilanco_degerlendir(kod, tablo, grup)
        except Exception as e:
            s = analiz.BilancoSonuc(kod, not_=f"Veri hatası: {e}")
        print("✔" if s.gecti else "·", s.not_)
        q = list(s.ceyrek_kar.values())
        b = list(s.borc.values())
        satirlar.append({
            "kod": kod, "son_donem": s.son_donem, "kar_buyuyor": s.kar_buyuyor,
            "borc_azaliyor": s.borc_azaliyor, "borcsuz": s.borcsuz, "gecti": s.gecti,
            **{f"ceyrek_kar_{k}": v for k, v in s.ceyrek_kar.items()},
            **{f"fin_borc_{k}": v for k, v in s.borc.items()},
            "not": s.not_,
        })
        if s.gecti:
            gecenler.append((s, q, b))

    klasor.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(satirlar).to_csv(klasor / "tum_sonuclar.csv", index=False)

    # --- teknik: her geçen için grafik + destek
    adaylar = []
    for s, q, b in gecenler:
        try:
            df = veri.fiyat(s.kod)
        except Exception as e:
            print(f"{s.kod}: fiyat alınamadı ({e})")
            continue
        ds = analiz.destekler(df)
        ana = analiz.ana_destek(df)
        fiyat = float(df["kapanis"].iloc[-1])
        mesafe = (fiyat - ana["seviye"]) / fiyat if ana else float("nan")
        kar_buyume = (q[-1] - q[0]) / abs(q[0]) if q[0] else float("inf")
        borc_azalma = 0.0 if s.borcsuz else (b[0] - b[-1]) / b[0]
        ho200 = df["kapanis"].rolling(200).mean().iloc[-1] if len(df) >= 200 else float("nan")
        baslik = (f"{s.kod} — destek {ana['seviye']:.2f} (fiyatın %{mesafe * 100:.1f} altında)" if ana
                  else f"{s.kod} — belirgin destek yok")
        grafik(s.kod, df, ds, ana, klasor / "grafikler" / f"{s.kod}.png", baslik)
        adaylar.append({
            "kod": s.kod, "fiyat": fiyat, "destek": ana["seviye"] if ana else None,
            "destek_temas": ana["dokunma"] if ana else 0, "destek_mesafe": mesafe,
            "ikinci_destek": next((x["seviye"] for x in ds if ana and x["seviye"] < ana["seviye"] * 0.99), None),
            "ho200_ustu": bool(fiyat > ho200) if pd.notna(ho200) else None,
            "kar_buyume": kar_buyume, "borc_azalma": borc_azalma, "borcsuz": s.borcsuz,
            "ceyrek_kar": s.ceyrek_kar, "borc": s.borc, "son_donem": s.son_donem,
        })

    if not adaylar:
        (klasor / "LISTE.md").write_text("# Sabah listesi\n\nKriterleri geçen hisse bulunamadı.\n")
        print("Kriterleri geçen hisse yok.")
        return

    # --- puanlama: kar büyümesi %40, borç azalışı %30, desteğe yakınlık %30 (aday içi sıralama)
    t = pd.DataFrame(adaylar)
    t["p_kar"] = t["kar_buyume"].clip(upper=5).rank(pct=True)
    t["p_borc"] = t["borc_azalma"].rank(pct=True)
    yakin = (1 - t["destek_mesafe"].fillna(1) / 0.15).clip(lower=0)
    t["p_destek"] = yakin
    t["puan"] = 0.4 * t["p_kar"] + 0.3 * t["p_borc"] + 0.3 * t["p_destek"]
    t = t.sort_values("puan", ascending=False)
    t.drop(columns=["ceyrek_kar", "borc"]).to_csv(klasor / "adaylar.csv", index=False)

    md = [f"# BIST 100 sabah listesi — {date.today():%d.%m.%Y}", "",
          f"Taranan: {len(kodlar)} hisse · Bilanço kriterini geçen: {len(gecenler)} · Grafiği çizilen: {len(t)}", "",
          "**Kriterler:** son 4 çeyreklik net kârda (ana ortaklık) art arda 3 çeyrek artış ve son çeyrek kârı pozitif; "
          "son 3 bilançoda toplam finansal borç (KV+UV) her seferinde azalmış (ya da şirket fiilen borçsuz). "
          "Destek: son ~1,5 yıldaki salınım diplerinin %3 bantla kümelenmesi.", "",
          "> Bu liste bir tarama sonucudur, yatırım tavsiyesi değildir. Hiçbir alım-satım işlemi yapılmamıştır.", ""]
    md += ["| # | Hisse | Fiyat | Ana destek | Mesafe | 2. destek | Son 4 çeyrek kâr | Finansal borç (3 bilanço) | Puan |",
           "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(t.head(a.adet).itertuples(), 1):
        kar = " → ".join(tl(v) for v in r.ceyrek_kar.values())
        borc = "borçsuz" if r.borcsuz else " → ".join(tl(v) for v in r.borc.values())
        md.append(f"| {i} | **{r.kod}** | {r.fiyat:.2f} | {r.destek:.2f} ({r.destek_temas} temas) | "
                  f"%{r.destek_mesafe * 100:.1f} | {(f"{r.ikinci_destek:.2f}" if pd.notna(r.ikinci_destek) else "—")} | {kar} | {borc} | {r.puan:.2f} |")
    md += ["", "## Grafikler", ""]
    for r in t.head(a.adet).itertuples():
        md += [f"### {r.kod}", f"![{r.kod}](grafikler/{r.kod}.png)", ""]
    if len(t) > a.adet:
        md += ["## Listeye girmeyen diğer adaylar", ""]
        md += [f"- {r.kod} (puan {r.puan:.2f}, desteğe mesafe %{r.destek_mesafe * 100:.1f})" for r in t.iloc[a.adet:].itertuples()]
    (klasor / "LISTE.md").write_text("\n".join(md) + "\n")
    print(f"\nRapor: {klasor / 'LISTE.md'}")


if __name__ == "__main__":
    main()
