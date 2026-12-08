# Demo provası

## Nadir: animasyon ve doğrulama

“Animasyon, SimPy modelinin `run(until=...)`, `snapshot()` ve `on_event`
arayüzlerini kullanıyor. Ekrandaki araç kimlikleri ve kuyruk sırası gerçek model
durumundan geliyor. Sürüş hareketleri görsel geçiş; hesaplanan bekleme veya
hizmet sürelerine ek fiziksel yolculuk süresi koymuyoruz.”

“Turuncu araç nakit/kart, mavi araç ETC kullanıyor. Mor hibrit şerit her iki türü
de kabul ediyor. Bir manuel şeridi hibrite çevirdiğimizde toplam beş şerit
korunuyor; yeni bir altıncı gişe eklemiyoruz.”

“Random peak gösteriminde iki saatlik kesintisiz yoğun dönem, 12 saatlik günün
içine yerleştiriliyor. Reset aynı seed'i ve günü tekrar ediyor. New day yeni
seed seçiyor. Go to peak, önceki trafiği gerçekten işleyip yoğun döneme geçiyor;
sadece ekrandaki saati değiştirmiyor. Ana deneylerde bu dönem sabit.”

“Kapanışta gelişleri durduruyor, içerideki tüm araçların işlemlerini bitiriyoruz.
Son durumda gelen ve çıkan sayıları eşit, içerideki sayı sıfır oluyor. Kullanım
ve kuyruk zaman ortalamalarının paydası yine 12 saat. Son araçların ek çalışma
süresini ayrıca raporluyoruz.”

Gösterim sırası: kısa hibrit demo, Pause/Resume, Reset, rastgele yoğun dönem,
Go to peak, New day. Hareketleri yakından göstermek için hızı düşürün.

## Emmanuel: model ve olay çizgesi

- Araç, kaynak, kuyruk ve sistem durumu kavramlarını açıklayın.
- Geliş, kuyruğa katılma, hizmet başlangıcı ve bitişi olaylarını takip edin.
- Olay çizgesindeki okların bir sonraki olayı hangi süre/koşulla planladığını söyleyin.
- ETC araçları ETC/hibrit; nakit/kart araçları manuel/hibrit şerit seçer.
- En kısa kuyruk eşitliğinde boş gişe, sonra rastgele seçim kullanılır.
- Yoğun dönem sınırında üstel geliş örneğinin kalan hazard'ı yeni hızla devam eder.
- Ayrı rastgele sayı akışları ve gelişte çekilen hizmet ihtiyacı, aynı trafik
  parametreleriyle farklı düzenlere aynı araçların verilmesini sağlar.

## Emre: analiz

Önce 4. bölümdeki tasarım matrisinde 3 manuel, 2 ETC ve %60 ETC oranlı temel
satırı gösterin. Aynı trafik oranında bir manuel şerit hibrite çevrilince sonuçları
karşılaştırın. Eşleştirilmiş fark tablosunda güven aralığını okuyun. Temel günün
doğrulamasında her şerit için Little yasasını ve kapanışta içeride kalan araçları gösterin.


- Tek bir aracın veya tek bir günün sonucu ile bağımsız tekrar ortalamasını ayırın.
- Kuyruk uzunluğunun zaman ortalaması, olay anlarındaki uzunlukların düz
  aritmetik ortalaması değildir; uzunluk × geçen süre alanından hesaplanır.
- B(t) boş/dolu göstergesi, kullanım oranı ise bu eğrinin gözlem süresine
  bölünmüş alanıdır.
- Her günün ortalama beklemesi bir gözlem olur. %95 Student-t aralığı,
  ortalama ± t × örnek standart sapma / sqrt(n) biçimindedir.
- İlk 10 tekrar hata hedefini sabitler. Pilotun n* tahmini sonucun hedefi
  karşılayacağını garanti etmez; gerçekleşen yarı genişlik yeniden kontrol edilir.
- İki araç türü ve her gişe için hedef kontrol edilir. Aynı seed çiftleriyle
  standart/hibrit farkları değerlendirilir. Aralıkta sıfır bulunması, eşitliğin
  kanıtı değil, bu analizde anlamlı fark gösterilememesidir.
- Manuel yük yoğun dönemde birin üstüne çıktığında kuyruk o dönemde büyür.
  Gün sonlu olduğu ve yoğunluk sonra azaldığı için bunu sonsuz-zamanlı
  kararsızlık iddiası olarak sunmayın.

## Herkesin bilmesi gereken sınırlamalar

Fiziksel otoyol taşması, sınırlı yol depolama alanı, şerit değiştirme ve zamanlı
bakım kapatmaları uygulanmadı. Gün boş başlıyor ve sonlu; ısınma dönemi
kullanılmıyor. Güven aralıkları her ölçüt için nominal %95'tir; bütün ölçütlerin
aynı anda %95 kapsanması iddia edilmiyor.
