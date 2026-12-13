# Borsa — BIST 100 bilanço + destek taraması

`python tara.py` (dönem otomatik; elle: `--son-donem 2026/9`) →  `rapor/<tarih>/LISTE.md` (5 hisselik liste), `grafikler/*.png`, `tum_sonuclar.csv`.

- Mali tablolar: İş Yatırım (çeyreklik, TL). Kâr kümülatiften çeyrekliğe çevrilir.
- Kriter: son 3 çeyrek art arda kâr artışı (son çeyrek > 0) **ve** son 3 bilançoda finansal borç sürekli azalış.
- Destek: salınım diplerinin %3 bantla kümelenmesi; en yakın ≥2 temaslı seviye.
- Bankalar/sigortalar borç kriteri anlamsız olduğu için elenir.
- Güncel BIST 100 listesi için `hisseler.txt` koyun (yoksa yaklaşık liste kullanılır).

Hiçbir alım-satım işlemi yapmaz. Yatırım tavsiyesi değildir.
