# Teslim ve çalıştırma

Ana teslim notebook'u: `notebooks/term_project.ipynb`.

Ana notebook ekibin elle çizdiği olay çizgesini, model varsayımlarını ve deney
sonuçlarını içerir. SimPy kodu `src/tollplaza` paketinden gelir. Final notebook
aynı paketi ve doğrulanmış senaryo verisini içinde taşır. Düzenlenebilir analiz
dosyası `notebooks/experiments.ipynb` proje paketini doğrudan içe aktarır.

4. bölümdeki deney tasarım matrisi 18 konfigürasyonun her biri için manuel, ETC
ve hibrit şerit sayılarını, tekrar sayısını, bekleme ve sistemde kalma sürelerini,
iki dakikadan uzun bekleyenlerin oranını ve kuyruk sonuçlarını gösterir.
Yuvarlanmamış ortalamalar ve %95 güven aralığı yarı genişlikleri
`reports/design_matrix.csv` dosyasındadır.

## Windows üzerinde proje kurulumu

ZIP'i çıkarıp `SENG331-P14` klasöründe PowerShell açın:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[notebook,dev]"
.\.venv\Scripts\python.exe -m jupyterlab notebooks/term_project.ipynb
```

Jupyter'da doğru Python ortamını seçip **Restart Kernel and Run All** kullanın.
Varsayılan çalışma, doğrulanmış kayıtlı senaryo sonuçlarını kullanır. Final
notebook içinde `RERUN = True` seçilirse tüm deneyler yeniden hesaplanır.

## Animasyon ve test

```powershell
.\.venv\Scripts\python.exe visualization/animation.py --hybrid --random-peak
.\.venv\Scripts\python.exe -m pytest -q
```

Kısa demo: `--hybrid --duration 60 --speed 5`. Rastgele yoğun dönem gösterimi,
12 saat içinde kesintisiz iki saat seçer; ana analizlerde yoğun dönem 0-2 saat
aralığında sabittir. Pencere açıldıktan sonra Pause/Resume, Reset, New day ve
Go to peak düğmeleri kullanılabilir.

## Deneyleri kaynaktan yeniden üretme

```powershell
.\.venv\Scripts\python.exe scripts/refresh_experiments.py --rebuild
.\.venv\Scripts\python.exe scripts/prepare_submission.py
.\.venv\Scripts\python.exe scripts/execute_notebooks.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/package_submission.py
```

Yalnızca mevcut CSV'yi modele karşı doğrulayıp gerekiyorsa ek tekrar üretmek
için ilk komutta `--rebuild` yerine `--verify-all` kullanılabilir.

`reports/experiment_metadata.json` model/veri hash'lerini, tekrar sayısını ve
ölçüm ayarlarını kaydeder. `reports/precision_checks.csv` her kuyruk ve araç türü
için hedef ve gerçekleşen güven aralığı yarı genişliğini gösterir. Pilot hesabı
tek başına yeterli kabul edilmez; son örnekte hedefler ayrıca kontrol edilir.

Notebook yürütme aracı, her dosyayı yeni bir IPython sürecinde çalıştırır ve
grafik çıktılarını kaydeder. Bu, tarayıcı/Jupyter arayüzünün otomatik kontrolü
değildir. Ekip son dosyayı Jupyter'da açıp bir demo provası yapmalıdır.

## Teslim öncesi ekip kontrolü

- Üç üyenin adını ve gerekiyorsa öğrenci numaralarını doğrulayın.
- Ders ekibinin ilan ettiği güncel teslim ve demo tarihini teyit edin; orijinal
  açıklamadaki tarihler eski yıla aittir.
- Final notebook'u açıp tüm hücreleri çalıştırın ve anlatımları okuyun.
- Ortak dosyayı ve animasyonu üç bilgisayardan en az bir temiz ortamda deneyin.
- Dersin istediği platforma ana notebook'u ve gerekliyse proje ZIP'ini yükleyin.

Bu depodaki dosyaların hazırlanması veya GitHub'a yüklenmesi, ders platformuna
teslim işlemini otomatik olarak yapmaz.
