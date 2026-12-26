import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import pytest
from titreslab import analiz as A
from titreslab import dosya


def test_sinus_frekans_ve_genlik():
    fs = 5000.0; t = np.arange(10000) / fs
    x = 3.0 * np.sin(2 * np.pi * 120.0 * t)                       # tam periyot sayısı → sızıntı yok
    f, g = A.spektrum(x, fs, "Dikdörtgen")
    i = np.argmax(g)
    assert f[i] == pytest.approx(120.0, abs=0.5) and g[i] == pytest.approx(3.0, rel=0.01)

def test_pencereli_genlik_dogru_okunur():
    fs = 5000.0; t = np.arange(8192) / fs
    x = 2.0 * np.sin(2 * np.pi * 333.3 * t)                       # periyot tam sığmıyor
    for p in ("Hann", "Düz tepe"):
        f, g = A.spektrum(x, fs, p)
        assert g.max() == pytest.approx(2.0, rel=0.20 if p == "Hann" else 0.02)
    f, g = A.spektrum(x, fs, "Düz tepe")
    fi, gi = A.tepe_enterpole(f, g, int(np.argmax(g)))
    assert fi == pytest.approx(333.3, abs=0.3)

def test_rms_parseval():
    rng = np.random.default_rng(0); x = rng.standard_normal(8192); fs = 1000.0
    f, g = A.spektrum(x, fs, "Dikdörtgen")
    rms_f = math.sqrt(np.sum((g / math.sqrt(2)) ** 2) - 0)      # tek taraflı genlikten RMS
    assert rms_f == pytest.approx(A.istatistikler(x - x.mean())["rms"], rel=0.02)

def test_istatistikler_bilinen():
    t = np.linspace(0, 1, 10000, endpoint=False)
    s = A.istatistikler(5 * np.sin(2 * np.pi * 10 * t))
    assert s["rms"] == pytest.approx(5 / math.sqrt(2), rel=1e-3)
    assert s["tepe_faktoru"] == pytest.approx(math.sqrt(2), rel=1e-3)
    assert s["basiklik"] == pytest.approx(1.5, rel=1e-2)          # sinüs basıklığı 1.5
    g = np.random.default_rng(1).standard_normal(200000)
    assert A.istatistikler(g)["basiklik"] == pytest.approx(3.0, abs=0.1)

def test_rulman_6205():
    r = A.Rulman(9, 7.94, 39.04, 0.0)                             # 6205 geometrisi
    f = A.rulman_frekanslari(r, 1.0)
    assert f["BPFO"] == pytest.approx(3.585, abs=0.002)
    assert f["BPFI"] == pytest.approx(5.415, abs=0.002)
    assert f["FTF"] == pytest.approx(0.3983, abs=0.001)
    assert f["BSF"] == pytest.approx(2.357, abs=0.005)
    assert f["BPFO"] + f["BPFI"] == pytest.approx(9.0)            # n * devir

def test_zarf_spektrumu_kusur_frekansini_bulur():
    fs, kusur = 20000.0, 89.6
    t, x = A.sentetik_rulman(fs, 2.0, 25.0, kusur)
    f, g, _ = A.zarf_spektrumu(x, fs, 2500, 4500)
    pk = A.tepeler(f[f < 600], g[f < 600], 3)
    assert min(abs(p[0] - kusur) for p in pk) < 1.0               # kusur frekansı ilk 3 tepe içinde
    # ham spektrumda kusur frekansında belirgin tepe yok, zarfta var
    fr, gr = A.spektrum(x, fs)
    ham = gr[(fr > kusur - 1) & (fr < kusur + 1)].max()
    zarf = g[(f > kusur - 1) & (f < kusur + 1)].max()
    assert zarf / np.median(g[(f > 20) & (f < 600)]) > 10 * (ham / np.median(gr[(fr > 20) & (fr < 600)]))

def test_en_iyi_bant_rezonansi_secer():
    fs = 20000.0
    t, x = A.sentetik_rulman(fs, 2.0, 25.0, 89.6, rezonans=3500)
    f1, f2, k = A.en_iyi_bant(x, fs, 8)
    assert f1 < 3500 < f2 and k > 3

def test_integral_ivme_hiz():
    fs = 2000.0; t = np.arange(4000) / fs
    a = np.cos(2 * np.pi * 50 * t) * 10                           # a = 10 cos(wt) → v = 10/w sin(wt)
    v = A.integral(a, fs)
    assert np.max(np.abs(v)) == pytest.approx(10 / (2 * math.pi * 50), rel=0.01)

def test_spektrogram_frekans_degisimi():
    fs = 4000.0; t = np.arange(8000) / fs
    x = np.where(t < 1, np.sin(2 * np.pi * 200 * t), np.sin(2 * np.pi * 800 * t))
    f, tt, S = A.spektrogram(x, fs, 512)
    assert f[np.argmax(S[:, 2])] == pytest.approx(200, abs=10)
    assert f[np.argmax(S[:, -3])] == pytest.approx(800, abs=10)

def test_gecersiz_bant():
    with pytest.raises(ValueError):
        A.bant_gecir(np.zeros(100), 1000, 600, 100)

def test_dosya_gidis_donus(tmp_path):
    x = np.sin(np.arange(500) / 10)
    y = str(tmp_path / "s.csv"); dosya.yaz_csv(y, x, 1000.0, "ivme")
    a, fs, ad = dosya.oku(y)
    assert fs == pytest.approx(1000.0) and ad == "ivme" and np.allclose(a, x)
    tek = tmp_path / "tek.txt"; tek.write_text("\n".join(f"{v:.5f}".replace(".", ",") for v in x[:50]))
    a, fs, _ = dosya.oku(str(tek), fs=500)
    assert len(a) == 50 and fs == 500
    with pytest.raises(ValueError):
        dosya.oku(str(tek))

def test_wav_okuma(tmp_path):
    import wave
    y = str(tmp_path / "a.wav"); fs = 8000
    x = (np.sin(2 * np.pi * 440 * np.arange(8000) / fs) * 16000).astype("<i2")
    with wave.open(y, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fs); w.writeframes(x.tobytes())
    a, f, _ = dosya.oku(y)
    assert f == fs and len(a) == 8000 and a.max() == pytest.approx(16000 / 32768, rel=0.01)
