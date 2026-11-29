# Local Photo Upscaler (Türkçe Kılavuz)

**Local Photo Upscaler**, düşük çözünürlüklü veya sıkıştırılmış fotoğrafları **internet gerektirmeden, %100 yerel olarak** ve **NCNN Vulkan GPU hızlandırmasıyla** **2K (2560 px)** veya **4K (3840 px)** seviyesine çıkaran bir Windows masaüstü uygulamasıdır.

> English documentation: [README.md](README.md)

## Temel Özellikler

- **%100 Çevrimdışı ve Gizli:** Kurulumdan sonra fotoğraflar hiçbir sunucuya gönderilmez; telemetri veya abonelik yoktur.
- **NCNN Vulkan GPU Motorları:** `realesrgan-ncnn-vulkan` (`realesrgan-x4plus`) ve `realsr-ncnn-vulkan` (`models-DF2K_JPEG`) kullanır (AMD, NVIDIA ve Intel Vulkan GPU'larla uyumludur).
- **Otomatik Sahne ve Kalite Analizi:** Portre, düşük ışık, aşırı parlak, eski fotoğraf ve genel sahneleri algılar; Laplacian keskinlik ve megapiksel analiziyle 2K / 4K önerisi sunar.
- **Doğal İyileştirme:** Sahte HDR veya plastik görünüm oluşturmadan hafif pozlama, gölge/parlak alan dengesi, gürültü azaltma ve mikro netlik uygular.
- **Görüntü Bütünlüğü:** EXIF yönlendirmesi, ICC renk profili ve şeffaflık (RGBA PNG/WebP) korunur. Kaynak zaten hedef çözünürlükteyse gereksiz 4x AI büyütme atlanır.
- **Kullanıcı Dostu Arayüz:** Tekli veya çoklu (toplu) dosya seçimi, Önce/Sonra önizleme, İptal butonu, VRAM tile boyutu (`Auto`, `256`, `128`, `64`), GPU seçimi ve Türkçe / İngilizce dil desteği.

## Kurulum

Temiz bir Windows bilgisayarda (**Python 3.11+ gerekir, Python 3.12 önerilir**) `setup.bat` dosyasını çalıştırın:

```bat
setup.bat
```

Bu betik `.venv` sanal ortamını oluşturur, Python paketlerini kurar ve resmi `realesrgan-ncnn-vulkan` ile `realsr-ncnn-vulkan` sürümlerini `tools/` klasörüne indirir (boyut ve ZIP CRC-32 doğrulamasıyla).

## Taşınabilir Windows Uygulaması (.exe)

Son kullanıcının Python kurmasına gerek kalmadan taşınabilir klasör dağıtımı oluşturmak için:

```powershell
pip install pyinstaller
python scripts/build_exe.py
```

Çıktı `dist/LocalPhotoUpscaler/LocalPhotoUpscaler.exe` ve `setup_models.bat` olarak oluşur. Son kullanıcıların Python kurmasına gerek yoktur: ilk kullanımda `setup_models.bat` çalıştırılarak modeller `tools/` klasörüne indirilir ve ardından `LocalPhotoUpscaler.exe` çevrimdışı çalışır.

## Çalıştırma

`run.bat` dosyasına çift tıklayın veya terminalden çalıştırın:

```powershell
.\.venv\Scripts\python.exe main.py
```

Komut satırından kalite raporu (SSIM, kenar enerjisi, gürültü tahmini) üretmek için:

```powershell
.\.venv\Scripts\python.exe professional_pipeline.py foto.jpg --target 4K --profile Auto
```

## Geliştirme ve Testler

```powershell
pip install -r requirements-dev.txt
ruff check .
pytest -m "not gpu"
```

## Lisans ve Üçüncü Taraf Bildirimleri

Bu depodaki özgün kaynak kodları [MIT Lisansı](LICENSE) ile lisanslanmıştır. Üçüncü taraf bileşen ve model lisansları için [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) dosyasına bakın.
