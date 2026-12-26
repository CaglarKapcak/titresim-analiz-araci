"""Sinyal dosyası okuma (CSV/TXT/WAV) ve CSV yazma."""
import csv
import wave

import numpy as np


def _ayirici_sec(ornek):
    """Sütun ayırıcıyı seçer. Virgül yalnızca ondalık ayırıcı değilse ayırıcı sayılır."""
    if ";" in ornek:
        return ";"
    if "\t" in ornek:
        return "\t"
    satirlar = [l for l in ornek.splitlines()[1:-1] or ornek.splitlines() if l.strip()]
    if satirlar and "," in satirlar[0]:
        sayilar = {l.count(",") for l in satirlar}
        if len(sayilar) == 1:
            c = sayilar.pop()
            if c >= 2 or any("." in l for l in satirlar):
                return ","                                     # "1,2,3" ya da "0.001,5.2"
    return None                                                # boşlukla ayrılmış ya da ondalık virgüllü tek sütun


def oku(yol, fs=None):
    """Döndürür: (x, fs, kanal_adi). CSV/TXT: tek sütun ya da (zaman, değer, …); WAV: ilk kanal.
    CSV'de zaman sütunu varsa fs ondan hesaplanır; yoksa fs parametresi gerekir."""
    k = yol.lower()
    if k.endswith(".wav"):
        with wave.open(yol, "rb") as w:
            n, kanal, genislik, hiz = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
            ham = w.readframes(n)
        tip = {1: np.uint8, 2: np.int16, 4: np.int32}.get(genislik)
        if tip is None:
            raise ValueError("Desteklenmeyen WAV biçimi (8/16/32 bit tamsayı gerekir).")
        v = np.frombuffer(ham, tip).astype(float)
        if genislik == 1:
            v -= 128
        v = v.reshape(-1, kanal)[:, 0] / float(2 ** (8 * genislik - 1))
        return v, float(hiz), "wav"
    satirlar = []
    with open(yol, encoding="utf-8-sig", errors="replace") as f:
        ornek = f.read(4096); f.seek(0)
        ayirici = _ayirici_sec(ornek)
        for s in csv.reader(f, delimiter=ayirici) if ayirici else (l.split() for l in f):
            satirlar.append(s)
    veri, adlar = [], None
    for s in satirlar:
        try:
            veri.append([float(h.replace(",", ".")) for h in s if h.strip() != ""])
        except ValueError:
            if not veri and adlar is None:
                adlar = [h.strip() for h in s]
            continue
    if not veri:
        raise ValueError("Dosyada sayısal veri bulunamadı.")
    sutun = min(len(s) for s in veri)
    a = np.array([s[:sutun] for s in veri])
    if sutun == 1:
        if not fs:
            raise ValueError("Tek sütunlu dosyada örnekleme frekansı (Hz) girilmelidir.")
        return a[:, 0], float(fs), (adlar or ["sinyal"])[0]
    t = a[:, 0]
    dt = np.median(np.diff(t))
    if dt <= 0:
        raise ValueError("Zaman sütunu artan değil.")
    hiz = 1 / dt
    if dt > 1 and fs is None:                         # zaman ms ise
        pass
    return a[:, 1], float(fs or hiz), (adlar[1] if adlar and len(adlar) > 1 else "sinyal")


def yaz_csv(yol, x, fs, ad="sinyal"):
    with open(yol, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["zaman_s", ad])
        for i, v in enumerate(x):
            w.writerow([f"{i / fs:.6f}", repr(float(v))])
