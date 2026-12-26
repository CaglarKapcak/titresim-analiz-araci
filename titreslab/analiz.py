"""Titreşim sinyali analizi: spektrum, PSD, spektrogram, zarf spektrumu, istatistikler, rulman frekansları."""
import math
from dataclasses import dataclass

import numpy as np
from scipy import signal


# --------------------------------------------------------------- istatistik
def istatistikler(x):
    """RMS, tepe, tepe-tepe, tepe faktörü, basıklık (kurtosis), çarpıklık, ortalama."""
    x = np.asarray(x, float)
    ort = x.mean()
    rms = float(np.sqrt(np.mean(x ** 2)))
    tepe = float(np.max(np.abs(x)))
    s = x.std()
    kurt = float(np.mean((x - ort) ** 4) / s ** 4) if s > 0 else math.nan      # normal dağılım = 3
    carp = float(np.mean((x - ort) ** 3) / s ** 3) if s > 0 else math.nan
    return dict(ortalama=float(ort), rms=rms, tepe=tepe, tepe_tepe=float(x.max() - x.min()),
                tepe_faktoru=tepe / rms if rms > 0 else math.nan, basiklik=kurt, carpiklik=carp)


# ---------------------------------------------------------------- spektrum
def pencere_olustur(ad, n):
    return {"Dikdörtgen": np.ones(n), "Hann": np.hanning(n), "Hamming": np.hamming(n),
            "Blackman": np.blackman(n), "Düz tepe": signal.windows.flattop(n)}[ad]


PENCERELER = ["Hann", "Hamming", "Blackman", "Düz tepe", "Dikdörtgen"]


def spektrum(x, fs, pencere="Hann", dc_at=True):
    """Tek taraflı genlik spektrumu. Pencere kazancı düzeltilir; sinüs genliği doğrudan okunur.
    Döndürür: (frekans, genlik)."""
    x = np.asarray(x, float)
    if dc_at:
        x = x - x.mean()
    n = len(x)
    w = pencere_olustur(pencere, n)
    X = np.fft.rfft(x * w)
    g = np.abs(X) * 2 / w.sum()
    g[0] /= 2
    if n % 2 == 0:
        g[-1] /= 2
    return np.fft.rfftfreq(n, 1 / fs), g


def psd(x, fs, nperseg=1024):
    """Welch güç spektral yoğunluğu: (frekans, PSD)."""
    nperseg = min(nperseg, len(x))
    return signal.welch(np.asarray(x, float), fs, nperseg=nperseg, window="hann")


def spektrogram(x, fs, nperseg=256, ortusme=0.75):
    """Kısa zamanlı Fourier dönüşümü: (frekans, zaman, genlik[f, t])."""
    nperseg = min(nperseg, len(x))
    f, t, S = signal.spectrogram(np.asarray(x, float), fs, nperseg=nperseg, noverlap=int(nperseg * ortusme),
                                 window="hann", mode="magnitude", scaling="spectrum")
    return f, t, S


def tepeler(f, g, en_cok=8, esik_oran=0.05):
    """En yüksek spektrum tepelerini (frekans, genlik) olarak büyükten küçüğe verir."""
    i, _ = signal.find_peaks(g, height=g.max() * esik_oran if g.size else 0)
    i = i[np.argsort(g[i])[::-1]][:en_cok]
    return [(float(f[k]), float(g[k])) for k in i]


def tepe_enterpole(f, g, i):
    """Tepe frekansını parabolik enterpolasyonla inceltir (FFT çözünürlüğünden daha hassas)."""
    if i <= 0 or i >= len(g) - 1:
        return float(f[i]), float(g[i])
    a, b, c = g[i - 1], g[i], g[i + 1]
    d = a - 2 * b + c
    if d == 0:
        return float(f[i]), float(g[i])
    p = 0.5 * (a - c) / d
    return float(f[i] + p * (f[1] - f[0])), float(b - 0.25 * (a - c) * p)


# ----------------------------------------------------------- zarf analizi
def bant_gecir(x, fs, f1, f2, derece=4):
    nyq = fs / 2
    f2 = min(f2, nyq * 0.99)
    if not 0 < f1 < f2:
        raise ValueError("Bant sınırları geçersiz (0 < alt < üst < fs/2 olmalı).")
    sos = signal.butter(derece, [f1 / nyq, f2 / nyq], btype="band", output="sos")
    return signal.sosfiltfilt(sos, np.asarray(x, float))


def zarf_spektrumu(x, fs, f1, f2, pencere="Hann"):
    """Bant geçiren süzgeç → Hilbert zarfı → zarfın genlik spektrumu. Döndürür: (frekans, genlik, zarf)."""
    y = bant_gecir(x, fs, f1, f2)
    zarf = np.abs(signal.hilbert(y))
    f, g = spektrum(zarf, fs, pencere, dc_at=True)
    return f, g, zarf


def en_iyi_bant(x, fs, sayi=8):
    """Süzülmüş sinyalin basıklığı (kurtosis) en yüksek bandı seçer — basit bir kurtogram yaklaşımı.
    Döndürür: (f1, f2, basıklık)."""
    nyq = fs / 2
    en = (0, 0, -math.inf)
    for k in range(sayi):
        f1 = nyq * (k + 0.2) / (sayi + 1)
        f2 = nyq * (k + 1.8) / (sayi + 1)
        try:
            y = bant_gecir(x, fs, f1, f2, 3)
        except ValueError:
            continue
        s = y.std()
        if s == 0:
            continue
        kurt = float(np.mean((y - y.mean()) ** 4) / s ** 4)       # süzülmüş sinyalin basıklığı: darbeli bant yüksek çıkar
        if kurt > en[2]:
            en = (f1, f2, kurt)
    return en


# ----------------------------------------------------------- dönüştürmeler
def integral(x, fs, f_alt=2.0):
    """İvme → hız (ya da hız → yer değiştirme): frekans bölgesinde 1/(jω), f_alt altı bastırılır."""
    X = np.fft.rfft(np.asarray(x, float) - np.mean(x))
    f = np.fft.rfftfreq(len(x), 1 / fs)
    w = 2j * np.pi * f
    w[f < f_alt] = np.inf
    return np.fft.irfft(X / w, len(x))


# ------------------------------------------------------------------ rulman
@dataclass
class Rulman:
    bilye_sayisi: int
    bilye_capi: float        # d (mm)
    taksim_capi: float       # D (mm)
    temas_acisi: float = 0.0  # derece


def rulman_frekanslari(r: Rulman, devir_hz):
    """Rulman kusur frekansları (Hz): BPFO, BPFI, BSF, FTF. devir_hz = mil dönüş frekansı."""
    oran = r.bilye_capi / r.taksim_capi * math.cos(math.radians(r.temas_acisi))
    n = r.bilye_sayisi
    return dict(
        BPFO=n / 2 * (1 - oran) * devir_hz,
        BPFI=n / 2 * (1 + oran) * devir_hz,
        BSF=r.taksim_capi / (2 * r.bilye_capi) * (1 - oran ** 2) * devir_hz,
        FTF=0.5 * (1 - oran) * devir_hz,
    )


# ------------------------------------------------------- sentetik sinyaller
def sentetik_rulman(fs=20000.0, sure=2.0, devir_hz=25.0, kusur_hz=89.6, rezonans=3500.0, gurultu=0.3, tohum=1):
    """Dış bilezik arızalı rulman benzeri ivme sinyali: mil dönüşü + rezonansı tetikleyen periyodik darbeler + gürültü."""
    rng = np.random.default_rng(tohum)
    t = np.arange(int(fs * sure)) / fs
    x = 1.0 * np.sin(2 * np.pi * devir_hz * t) + 0.4 * np.sin(2 * np.pi * 2 * devir_hz * t)
    darbe = np.zeros_like(t)
    for tk in np.arange(0.01, sure, 1 / kusur_hz):
        k = int(tk * fs)
        m = t[: len(t) - k]
        darbe[k:] += np.exp(-900 * m) * np.sin(2 * np.pi * rezonans * m)
    return t, x + 2.5 * darbe + gurultu * rng.standard_normal(len(t))
