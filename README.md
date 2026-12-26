<p align="center"><img src="assets/logo.png" width="120" alt="Titreşim Lab"></p>

# Titreşim Lab — Titreşim Analiz Aracı

İvme/hız sinyalini yükleyip zaman, frekans ve zaman-frekans bölgesinde inceleyen; rulman arızası için zarf (envelope)
analizi ve kusur frekansı işaretleme sunan masaüstü uygulaması. Python + PySide6 + SciPy.

![Zarf spektrumu](docs/zarf.png)

## Özellikler
- **Zaman:** sinyal grafiği; ivmeyi hıza çevirme (frekans bölgesinde integral)
- **Spektrum:** pencere seçimi (Hann, Hamming, Blackman, düz tepe, dikdörtgen), pencere kazancı düzeltilmiş genlik,
  tepe tablosu (parabolik enterpolasyonla inceltilmiş frekans), logaritmik eksen
- **Spektrogram:** kısa zamanlı Fourier dönüşümü
- **Zarf spektrumu:** bant geçiren süzgeç → Hilbert zarfı → spektrum; basıklığa göre otomatik bant önerisi
- **Rulman kusur frekansları:** BPFO, BPFI, BSF, FTF (bilye sayısı, çaplar, temas açısı ve devirden); 1×, 2×, 3× çizgileri grafiğe işlenir
- **İstatistik:** RMS, tepe, tepe-tepe, tepe faktörü, basıklık, çarpıklık
- Girdi: CSV / TXT / WAV; çıktı: spektrum CSV, grafik PNG
- Sentetik rulman arızası sinyaliyle hemen denenebilir

## Kurulum ve çalıştırma
    python -m pip install -r requirements.txt
    python -m titreslab

Dosya biçimi: tek sütun (örnekleme frekansı sorulur) ya da `zaman;değer` sütunları (frekans zamandan hesaplanır).

## Test
    python -m pip install pytest
    python -m pytest tests -q
Testler bilinen değerlerle karşılaştırır: sinüs genliği/frekansı, RMS (Parseval), sinüs ve normal dağılım basıklığı,
6205 rulmanı kusur frekansları, zarf spektrumunda kusur frekansının bulunması, integral, spektrogram.

> Hesaplar eğitim ve ön inceleme içindir; kritik makine kararlarında ölçüm standartları ve uzman değerlendirmesi esas alınmalıdır.
