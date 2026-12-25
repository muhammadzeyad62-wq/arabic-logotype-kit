# عدّة الشعار العربي الفيكتور — arabic-logotype-kit

كلمة عربية تدخل، ويخرج شعار فيكتور قابل للتسليم: مسار واحد نضيف، شبكة بناء، نسخ لونية، وتصدير للطباعة والسوشيال — كلهم من نفس المسار، فمستحيل يختلفوا عن بعض.

A small toolkit that turns an Arabic word into a deliverable vector logotype: one clean path, a construction grid, approved colourways, and print and social exports generated from that single path.

---

## بالعربي

### المشكلة

الشعار العربي بيتظلم في مكانين: الخط الجاهز الملوّن بيتقدّم كأنه شعار، والصورة المولّدة بالذكاء الاصطناعي بتعجب العين وبتبكسل أول ما تتكبّر. الاتنين مش ملف مصمم.

### العدّة بتعمل إيه

بتاخد الكلمة من واحد من مدخلين، وبتطلع نفس نوع الملف في الآخر:

1. **من صورة أو رسم**: صورة مسطحة (أسود على أبيض) → تتبع الحدود → تبسيط وإعادة رسم المنحنيات → مسار فيه عشرات النقاط بدل آلاف.
2. **من خط**: كلمة في خط موجود → تشكيل عربي بـHarfBuzz (الحروف بتوصل وبتتغير بشكلها حسب موقعها) → تحويل الحروف لمسارات.

وبعد كده، على نفس المسار: ضبط داخل مربع، شبكة بناء (دواير ونسبة ذهبية ومحاور)، نسخ لونية معتمدة، وتصدير SVG وPNG بكل المقاسات وPDF للطباعة.

### التركيب

```bash
pip install -r requirements.txt
```

`numpy` و`Pillow` و`reportlab` للمسار الأساسي. `uharfbuzz` و`fonttools` للمدخل من الخط بس — لو مش محتاجه مش لازم تسطّبه.

### التشغيل في أمر واحد

```bash
python -m logotypekit build examples/dar.json
```

بيقرأ إعدادات الشغل من JSON (الكلمة، المصدر، المقاسات، الألوان) ويكتب كل الملفات في `out/dar/`.

### الأوامر الفرعية

```bash
# تتبع صورة مسطحة إلى مسار واحد
python -m logotypekit trace flat.png -o out/mark.svg --size 1024 --tolerance 1.2 --corner 48

# من خط: تشكيل الكلمة وتحويلها لمسارات
python -m logotypekit fontpath "دار" --font /path/NotoNaskhArabic-Bold.ttf -o out/word.svg

# شبكة البناء
python -m logotypekit grid out/mark.svg -o out/mark-grid.svg

# النسخ اللونية
python -m logotypekit variants out/mark.svg --outdir out/colourways

# تصدير PNG بكل المقاسات
python -m logotypekit export out/mark.svg --sizes 1024,512,128,32 --outdir out/png

# PDF للطباعة (بالمليمتر)
python -m logotypekit pdf out/mark.svg -o out/print.pdf --size-mm 120x120

# صفحة العرض
python -m logotypekit sheet out/mark.svg -o out/sheet.png --word "دار" --subtitle "مسار واحد مبني على شبكة"
```

### إيه اللي بيطلع في الآخر

| الملف | لمين |
| --- | --- |
| `mark.svg` | الملف الأساسي: بيتكبّر لأي مقاس، بيتلوّن، بيتعدّل |
| `mark-grid.svg` | يوضّح للعميل إن الشعار مبني على هندسة مش حروف مركونة |
| `colourways/*.svg` | النسخ المعتمدة: ذهبي على غامق، غامق على كريمي، أبيض وأسود |
| `mark-1024/512/128/32.png` | سوشيال وموقع وواتساب وفافيكون |
| `mark-print-120mm.pdf` | للمطبعة: صفحة فيكتور بمقاس حقيقي |
| `mark-sheet.png` | صفحة واحدة يعرضها على عميله |

### العيّنة

`assets/` فيها الشعار المستخدم في التجربة، و`book/` فيه كتاب هوية تسع صفحات لنفس الشعار.

**ملاحظة صريحة عن العيّنة:** الشعار «دار» اتعمل على مرحلتين — موديل صور ولّد رسمة مسطحة سودا على أبيض للكلمة، والرسمة دي اتتبعتت فيكتور بـ`trace` وبعدها اتنضفت (تقليل النقاط، ضبط الفتحات، المسافات). يعني اللي في `assets/dar-mark.svg` مسار مبني على صورة مولّدة، مش حروف مرسومة من الصفر. السكربتات هنا بتعمل النص التاني من الشغل: التتبع، التنضيف، الشبكة، الألوان، والتصدير. مدخل الخط (`fontpath`) موجود لو الكلمة هتبدأ من خط.

الكتاب في `book/` عيّنة مخرج نهائي، مش متولّد بالسكربتات دي.

### حدود معروفة

- التتبع بيشتغل على فن مسطح بلون واحد. التدرجات والصور مش مدعومة.
- مسارات SVG بتحتوي أوامر قوس (`A`) بترفض برسالة واضحة؛ حوّلها لكيوبيك الأول.
- `fontpath` بيرفض يشتغل من غير `uharfbuzz` بدل ما يرص الحروف منفصلة — ده أشهر سبب إن شعار عربي يطلع غلط.
- مفيش ضبط تباعد بصري تلقائي بين الحروف؛ المسافة اليدوية بتفضل شغل مصمم.

### الترخيص

MIT — استخدمه وعدّل فيه، حتى تجاريًا.

---

## English

### The problem

Arabic logotypes usually arrive as one of two things: a tinted system font presented as a logo, or an AI-generated image that looks good until someone scales it. Neither is a designer's file.

### What this does

Two ways in, one kind of output:

1. **From an image or a drawing**: a flat black-on-white render goes through boundary tracing, simplification, corner detection and curve refitting — so the outline comes back with tens of nodes instead of thousands.
2. **From a typeface**: a word is shaped with HarfBuzz (Arabic letters join and change form by position) and the glyphs are outlined with fontTools.

Then, on that same path: fitting, a construction grid (circles, golden ratio, centre axes, box diagonals), approved colourways, and SVG / PNG / print PDF exports.

### Install

```bash
pip install -r requirements.txt
```

`numpy`, `Pillow` and `reportlab` cover the core pipeline. `uharfbuzz` and `fonttools` are only needed for the font route.

### One command

```bash
python -m logotypekit build examples/dar.json
```

Reads a job from JSON (word, source, sizes, palette) and writes everything to `out/dar/`.

### Subcommands

```bash
python -m logotypekit trace flat.png -o out/mark.svg --size 1024 --tolerance 1.2 --corner 48
python -m logotypekit fontpath "دار" --font /path/NotoNaskhArabic-Bold.ttf -o out/word.svg
python -m logotypekit grid out/mark.svg -o out/mark-grid.svg
python -m logotypekit variants out/mark.svg --outdir out/colourways
python -m logotypekit export out/mark.svg --sizes 1024,512,128,32 --outdir out/png
python -m logotypekit pdf out/mark.svg -o out/print.pdf --size-mm 120x120
python -m logotypekit sheet out/mark.svg -o out/sheet.png --word "دار"
```

### What you get

| File | Who it is for |
| --- | --- |
| `mark.svg` | the master: scales, recolours, edits |
| `mark-grid.svg` | shows the geometry the mark sits on |
| `colourways/*.svg` | positive, negative, one-colour |
| `mark-1024/512/128/32.png` | social, web, WhatsApp, favicon |
| `mark-print-120mm.pdf` | the printer: one vector page at a real size |
| `mark-sheet.png` | one page to show a client |

### The sample

`assets/` holds the mark used for the sample run; `book/` holds a nine-page identity book for the same mark.

**Honest note on the sample:** the «دار» mark was made in two stages. An image model generated a flat black-on-white render of the word; that render was vector-traced with `trace` and then cleaned up (fewer nodes, fixed counters, spacing). So `assets/dar-mark.svg` is a path built from a generated image, not lettering drawn from scratch. These scripts cover the second half of that work: tracing, cleaning, grid, colourways, exports. The font route (`fontpath`) is there for words that start from a typeface.

The book in `book/` is sample output from the studio's own layout, not something these scripts generate.

### Known limits

- Tracing expects flat single-colour art. Gradients and photographs are not supported.
- SVG input containing arc commands (`A`) is refused with a clear message; convert to cubics first.
- `fontpath` refuses to run without `uharfbuzz` rather than laying out isolated glyphs, which is the usual reason an Arabic logo comes out wrong.
- There is no automatic optical spacing between letters; that stays a designer's call.

### Licence

MIT. Use it, change it, ship it commercially.

---

## How it works, in one paragraph

`trace` thresholds the bitmap (Otsu by default), walks the pixel boundary with crack following to get closed contours, simplifies each contour with Douglas–Peucker, marks the corners that must stay sharp, and refits everything between them as Catmull–Rom cubics. `svgpath` holds the path as segments and can transform, fit, flatten and re-emit it. `export` writes the same path as SVG, as an even-odd scanline raster (so counters stay open) and as a one-page PDF with even-odd fill. `grid`, `variants` and `sheet` are pure presentations of that one path.
