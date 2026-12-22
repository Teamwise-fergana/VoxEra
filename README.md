# VoxEra

**Loyiha egasi** [@murod7585](https://github.com/murod7585)

Inglizcha subtitrli YouTube videosini o‘zbekcha ovoz bilan bo‘laklab ijro etadigan mahalliy tadqiqot dasturi. Bir videoda bir nechta suhbatdoshga alohida ovoz profillari tayinlanadi.

## Windows’da boshlash

1. Loyihani ajratib oling. [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) hamda [FFmpeg va FFprobe](https://ffmpeg.org/download.html) o‘rnating. Bu buyruqlar PATH orqali ishlashi kerak. FFmpeg uchun libx264 kerak.
2. Ishga_tushirish.cmd faylini oching. Dastlab Python 3.11 muhiti, kutubxonalar va modellar yuklanadi. Yuklash uzilsa ishga tushirishni takrorlang.
3. [VoxEra sahifasini oching](http://127.0.0.1:5009/). Manzil satriga emas, «Video dublyaj» maydoniga ruxsat berilgan videoning YouTube havolasini joylang. Ovozli ijro bloklansa pleyerda ▶ tugmasini bosing.
4. Ish tugagach MP4 faylini saqlang. Serverni to‘xtatish uchun terminalda Ctrl+C bosing.

**Ixtiyoriy Gemini uchun o‘zingizning API kalitingizni kiriting.** Standart rejimda kalit talab qilinmaydi. Kalitni faqat VOXERA_GEMINI_API_KEY muhit o‘zgaruvchisi orqali bering. Kalitni kodga, suhbatga yoki GitHub’ga joylamang. [Batafsil yo‘riqnoma](YORIQNOMA.md) ichida yashirin kiritish misoli keltirilgan.

Tarjima va nutq sintezida matn tashqi xizmatlarga uzatilishi mumkin. Ular ishlamasa kompyuterdagi modellar yordam beradi. YouTube’dan yangi manba olishga internet kerak. Jonli efirlar va subtitrsiz videolar qo‘llanmaydi. Ovoz guruhlari taxminiy. Bolaga o‘xshash ovoz sun’iy o‘zgartiriladi. Birinchi kadrga qadar kutish tarmoq va kompyuterga bog‘liq.

## Tekshiruv

Modellar o‘rnatilgach loyiha jildida PowerShell orqali quyidagilarni bajaring.

    .\.venv\Scripts\python.exe install_models.py
    .\.venv\Scripts\python.exe verify.py

Modellar va tashqi modullar o‘z litsenziyalari bilan tarqatiladi. Mazkur konfiguratsiya notijoriy tadqiqot uchun. [Manbalar va litsenziyalar](YORIQNOMA.md#modellar-va-litsenziyalar).
