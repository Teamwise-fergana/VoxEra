# VoxEra

**Loyiha maqsadi**

Sun’iy intellekt va neyron tarmoqlar asosida ingliz tilidagi audiovizual kontentni real vaqt rejimida o‘zbek tiliga sinxron tarjima va ovozli sintez.

## Ishga tushirish

Shu kompyuterda [dasturni oching](http://127.0.0.1:5009/). Server ishlamasa, Ishga_tushirish.cmd faylini ikki marta bosing va ochilgan oynani qoldiring. O‘zbek tili oldindan tanlangan. Boshqa til kerak bo‘lsa avval uni tanlang. YouTube havolasini joylash bilan dublyaj boshlanadi. Havolani qo‘lda yozsangiz «Boshlash»ni yoki Enter tugmasini bosing. Dastur butun faylni kutmasdan birinchi tayyor qismlarni HLS oqimi orqali ijro etadi. Jarayon tugagach bitta MP4 ham saqlanadi. Ijro avtomatik boshlanmasa ▶ ni bosing. MP4 va MP3 fayllari downloads jildida qoladi. Shu brauzer oynasi yangilansa davom etayotgan vazifa tiklanadi.

Boshqa kompyuterda arxivni oching. [uv](https://docs.astral.sh/uv/), [FFmpeg va FFprobe](https://ffmpeg.org/download.html) va [Node.js](https://nodejs.org/) kerak. FFmpeg hamda FFprobe dasturlarini PATH yoki VoxEra/bin jildiga joylashtiring. Ishga_tushirish.cmd birinchi marta internetdan Python 3.11 va kutubxonalarni yuklaydi. Modellar install_models.py orqali birinchi ishga tushishda yuklanadi va SHA-256 bo‘yicha tekshiriladi. Internet va bir necha gigabayt bo‘sh joy talab etiladi. Keyingi ishga tushirishda mavjud fayllar ishlatiladi. To‘liq qayta tekshirish uchun virtual muhitda python install_models.py buyrug‘ini bajaring. Dastur Windows uchun tayyorlangan. Ichki sinovlarni verify.py bajaradi.

## Tarjima va maxfiylik

Dastur subtitrlari bor, avvaldan yozib olingan YouTube videolarini qo‘llaydi. YouTube Live efiri va subtitrsiz nutqni tanish ushbu versiyaga kirmaydi. Yangi video va subtitrni yuklash internet talab qiladi. Mahalliy keshda avvaldan bor videolar internet uzilganda ishlashi mumkin. Matn tarjimasida asl va maqsad tilini ko‘rsating. O‘zbek, ingliz, rus va turk tillari qo‘llanadi.

**Kalit kerak bo‘lsa, o‘zingizning API kalitingizni kiriting.** Dastur odatda kalitsiz ishlaydi. Gemini ixtiyoriy. Uni yoqish uchun Windows PowerShell 7 oynasida loyiha jildiga o‘ting va quyidagi buyruqlarni bajaring. Kiritilgan belgilar ko‘rinmaydi.

    $env:VOXERA_GEMINI_API_KEY = Read-Host "Shaxsiy Gemini kaliti" -MaskInput
    try { & ./Ishga_tushirish.cmd } finally { Remove-Item Env:VOXERA_GEMINI_API_KEY -ErrorAction SilentlyContinue }

Kalit server jarayoniga beriladi. Uni kodga yozmang va GitHub’ga yubormang. Dastur oynasida kalit ko‘rsatilmaydi. Gemini tanlansa matn shu xizmatga yuboriladi. Kvota va tarif hisobingizga bog‘liq. Xizmat javob bermasa NLLB ishga tushadi. Kalitsiz rejimga qaytish uchun serverni to‘xtatib, odatiy usulda qayta ishga tushiring. Avval ommaga oshkor bo‘lgan kalitlarni provayder sahifasida almashtiring.

Kalitsiz rejimda matn va subtitrlar dastlab Google tarjima xizmatining kalitsiz manziliga yuboriladi. Unda uzluksiz xizmat kafolati yo‘q. Tarmoq uzilgan, javob yaroqsiz yoki so‘rov cheklangan bo‘lsa, shu ishning qolgan tarjimasi NLLB orqali bajariladi. Ayrim tayyor iboralar mahalliy lug‘atdan olinadi. Uzoq subtitrda ovoz tavsifi uchun ichkaridan to‘rt soniyagacha namuna olinadi. Ovoz uchun Microsoft Edge xizmatiga matn yuborilishi mumkin. Qo‘shimcha personajlar uchun mahalliy Gapiring ovozlari ham ishlatiladi. Tarmoq uzilganda o‘zbek nutqini Gapiring, qolgan tillarni eSpeak NG yaratadi. Bunda tovush sifati farq qiladi.

## Personajlar va vaqt

Dastur har bir subtitrning asl ovozini tahlil qiladi. CAM++ ovoz xususiyatlarini avvalgi nutq bilan solishtiradi. YuNet, SFace va og‘iz atrofidagi harakat gapiruvchi kadrda bo‘lganda qo‘shimcha dalil beradi. Ovoz va yuzning sonli tavsiflari faqat joriy vazifa davomida xotirada turadi. Dastur odamlarning ismini aniqlamaydi. Asl video va subtitrlar temp/cache ichida qolishi mumkin.

Suhbatdoshlar soni oldindan berilmaydi. Har bir guruh uchun tayanch ovoz va ohang belgilanadi. Masalan, uch ayol uchun Madina, f1 va Nano, ikki erkak uchun Sardor va m1 ishlatiladi. Qo‘shimcha farqlar tovush balandligini yarim tonlarda siljitish orqali yaratiladi. Bolaga o‘xshash o‘zbek ovozi uchun ayol ovozi 5,3 yarim tonga ko‘tariladi. Profillar ko‘payganda ayrimlari juda o‘xshash eshitilishi mumkin.

Nutq original vaqt belgilariga joylashtiriladi. Juda uzun tarjima tezlashishi mumkin. Bir subtitrda bir nechta odam bir paytning o‘zida gapirsa, musiqa kuchli bo‘lsa yoki replika juda qisqa bo‘lsa, ayrim odamlar qo‘shilib yoki bittasi ikkita bo‘lib chiqishi mumkin. Ovozlar soni taxminiy. Oqim o‘rtasida tarmoq uzilsa, tayanch ovoz o‘zgarishi mumkin. Til va lab harakatining mukammal mosligi kafolatlanmaydi.

## Ijro va saqlash

YouTube ba’zan video, subtitr yoki oqimni berishni vaqtincha cheklaydi. Bunday holatda dastur boshqa formatni sinaydi. Boshlang‘ich kechikish tarmoq tezligi, kompyuter va xizmatlarning yuklanishiga bog‘liq. «Birinchi qismlar tayyor» serverda ikki bo‘lak yozilganini, «Ijro» brauzerda ilk ijro hodisasi kuzatilganini bildiradi. Brauzer ovozli ijroni cheklasa, ▶ tugmasini bosing. Birinchi gap videoning o‘zida kech boshlanishi ham mumkin.

M3U8 va TS bo‘laklari hamda yakuniy MP4 downloads jildida qoladi. Tomosha tugagach kerakli MP4 ni saqlab, keraksiz bo‘laklarni tozalash mumkin. Dastur lokal server, internetga ochmang.

## Modellar va litsenziyalar

[hls.js 1.7.5](https://github.com/video-dev/hls.js) uchun litsenziya static/hls_LICENSE.txt faylida.

[YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) va [SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) uchun litsenziya matnlari paketda. [3D-Speaker CAM++](https://www.modelscope.cn/models/iic/speech_campplus_sv_en_voxceleb_16k) uchun [sherpa-onnx eksporti](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models) ishlatilgan.

[audEERING modeli](https://huggingface.co/audeering/wav2vec2-large-robust-6-ft-age-gender) va [pirisman-weber ONNX int8 eksporti](https://huggingface.co/pirisman-weber/wav2vec2-large-robust-6-ft-age-gender-onnx) o‘zgartirilmagan. [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Ushbu paketdan notijoriy tadqiqot maqsadida foydalaning. [eSpeak NG](https://github.com/espeak-ng/espeak-ng) alohida ishchi jarayonda ishlaydi.


[Meta NLLB-200 distilled 600M](https://huggingface.co/facebook/nllb-200-distilled-600M) · [CTranslate2 int8 nusxasi](https://huggingface.co/skywood/nllb-200-distilled-600M-ct2-int8) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Faqat notijoriy tadqiqot uchun. O‘rnatuvchi tayyor int8 nusxasini yuklaydi.

[Gapiring Nano by Gapi](https://huggingface.co/islomov/gapi-uz-gapiring-nano-v1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Model fayllari o‘zgartirilmagan.

Gapiring by Gapi, an adaptation of Kyutai Pocket TTS. [Model va ovozlar](https://huggingface.co/islomov/gapi-uz-gapiring-v2) [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) asosida. Edge v2 model fayllari o‘zgartirilmagan. Reviziya 6d66dbee4024c3a04b0ef7c74f035ff06251d758.

[Gapiring Python moduli](https://pypi.org/project/gapiring/) · [Edge-TTS](https://github.com/rany2/edge-tts) · [yt-dlp](https://github.com/yt-dlp/yt-dlp)
