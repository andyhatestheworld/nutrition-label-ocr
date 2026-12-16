<p align="center"><img src="docs/banner.svg" alt="nutrition-label-ocr: reads nutrition labels from photos" width="100%"></p>

<p align="center">
  <a href="https://github.com/andyhatestheworld/nutrition-label-ocr/actions/workflows/ci.yml"><img src="https://github.com/andyhatestheworld/nutrition-label-ocr/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-blue" alt="License: Apache 2.0"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/model-21%20MB%20ONNX-555" alt="Model: 21 MB ONNX">
</p>

# Nutrition Label OCR

Take a photo of a food label, get the text and the nutrition values per 100 g. Lupa is a family of small OCR models fine-tuned on nutrition labels, and this repository also has everything around them: straightening the photo, finding the table, and **Lentila**, the parser that turns the text into numbers. *Lupa* is Romanian for magnifying glass and *lentila* for lens: one reads, the other brings it into focus.

> If this saved you time, consider leaving a star - it helps others find it.

**[Try it on your own photo](https://andyhatestheworld.github.io/nutrition-label-ocr/)**: the latest model runs in your browser, so the photo never leaves your device. The page also has ready-made examples, with every rectangle and the text read inside it.

Nutrition labels look like an easy OCR task and are not. The print is tiny, it bends around cans and crinkles on bags, one cell can hold the same word in six languages, and a lost decimal comma turns 3,4 g of fat into 34 g. General OCR models read most of it, but the mistakes they still make are in the digits, and even perfect text is not an answer yet: something has to know which number belongs to which row. So there are two halves here, a model that reads and a parser that understands, and the parser turned out to be the bigger one.

## Why I built it

I am building a personal app for tracking macros, and the most annoying part of any such app is typing in a food that is not in its database. The numbers are already printed on the package, so I wanted to point the phone at the label and be done. This project was made for that, and it is what my app uses.

General OCR models were close, but close is not enough when a person has to trust the numbers. So I trained my own model, on the labels and the kind of photos I actually have: Romanian and multilingual labels, shot by hand in a shop. Over all the test photos the gain looks modest, from 80% to 86%. On the phone photos, the ones I needed it for, **the labels with a mistake were cut in half, from 33 to 17 out of 152**.

I also wanted to learn how a model like this is trained, from making the data to measuring it honestly. The most useful lesson was an unexpected one: [understanding the text brought more than reading it better](#lentila-does-most-of-the-work).

## The models

| Model | Released | Size | Labels read right | |
| --- | --- | ---: | ---: | --- |
| **Lupa 4** | December 2026 | 21 MB | **317 of 368 (86%)** | latest, used by default |
| PP-OCRv6 small | | 21 MB | 293 of 368 (80%) | where Lupa started, for comparison |

A label is right when its energy, protein, carbohydrate, fat and fibre are all right. The details are under [Results](#results). Lupa 1 to 3 were steps on the way and are not published; newer models will be added to this table.

## What's in it

| Part | What it does |
| --- | --- |
| **The models** | [`models`](models): a text recogniser per version. A small picture of a piece of text in, the text out. |
| **The reader** | [`lupa_ocr`](lupa_ocr): straightens the photo, reads it, then cuts out the nutrition table and reads it again, enlarged. |
| **Lentila 8, the parser** | [`lupa_ocr/parser.py`](lupa_ocr/parser.py): text and positions in, values per 100 g out. It does [more than the model](#lentila-does-most-of-the-work) for the final result. Plain Python with no dependencies, so it also works with the output of another OCR. |
| **A command line tool** | [`read_label.py`](read_label.py): a photo in; a table, JSON or a picture with rectangles out. |
| **A web page** | [`site`](site): the same steps in the browser, with no server behind it. |

| Value | Key |
| --- | --- |
| Energy | `energy_kj`, `energy_kcal` |
| Fat, of which saturates | `fat_g`, `saturated_fat_g` |
| Carbohydrate, of which sugars | `carbohydrates_g`, `sugars_g` |
| Fibre, protein, salt | `fiber_g`, `proteins_g`, `salt_g` |

## Try it in 30 seconds

```bash
git clone https://github.com/andyhatestheworld/nutrition-label-ocr
cd nutrition-label-ocr
pip install -r requirements.txt
python read_label.py examples/photos/tilted.jpg
```

```text
== tilted.jpg
per 100 g
Energy                     494 kJ
Energy                     118 kcal
Fat                        2.7 g
  of which saturates       0.4 g
Carbohydrate                 0 g
  of which sugars            0 g
Fibre                        0 g
Protein                   23.2 g
Salt                       0.9 g
```

Add `--text` to see the plain text, `--json` for JSON, or `--out result` to also write `boxes.jpg`, `text.txt` and `values.json`. It needs Python 3.10 or newer and no GPU. Nothing is downloaded at run time and no photo leaves your computer.

## Examples

Photos taken with a phone in a shop. Green rectangles hold a number, blue ones only words. All eight, with their values and plain text, are in [`examples`](examples/README.md).

| A can held at an angle | Five languages in every cell | Upside down |
| --- | --- | --- |
| <img src="examples/photos/tilted.jpg" alt="A tuna can held at an angle" width="260"> | <img src="examples/photos/many-languages.jpg" alt="A green can with a label in five languages" width="260"> | <img src="examples/photos/upside-down.jpg" alt="A label photographed upside down" width="260"> |
| <img src="examples/results/tilted/boxes.jpg" alt="The same can, straightened, with rectangles around the text" width="260"> | <img src="examples/results/many-languages/boxes.jpg" alt="The same label with rectangles around the text" width="260"> | <img src="examples/results/upside-down/boxes.jpg" alt="The same label, turned back, with rectangles around the text" width="260"> |
| 9 of 9 values right | 9 of 9 values right | 9 of 9 values right |

The tilted can, step by step. First the **plain text**:

```text
Declaratie nutritională
-LLOZS80Z- Hranliive vrednosti 0/100g*
Valoare energetică/Energija 494 kJ/118 kcal
Grăsimi/Masti 2,7 g
din care acizi grași saturați/
od kojih zasićene masne kiseline 0,4 g abinos adnp gau eaegue  euode eu as lsoupo,/apnos lauauoduo3 e
Glucide/Ugljeni hidrati 0g
din care zaharuri/od kojih šećeri 0g
stie de Fibre/Vlakna 0g
entare Proteine/Proteini 23,2g
bolična Sare/So 0,90g
```

It is not perfect, and it does not have to be. **Lentila** finds the rows it knows and checks them against the calories:

```json
{
  "values": {
    "energy_kj": 494.0,
    "energy_kcal": 118.0,
    "fat_g": 2.7,
    "saturated_fat_g": 0.4,
    "carbohydrates_g": 0.0,
    "sugars_g": 0.0,
    "fiber_g": 0.0,
    "proteins_g": 23.2,
    "salt_g": 0.9
  },
  "unit": "g",
  "warnings": []
}
```

It also fails. On [this photo](examples/README.md#where-it-fails-a-crease-in-the-film) a crease in the film swallows digits, only 4 of 9 values come out right, and nothing warns about it.

## Usage: Python

```python
from lupa_ocr import LabelReader

reader = LabelReader()                  # the latest model, or LabelReader("lupa4") to stay on one version
label = reader.read("photo.jpg")        # a path or a PIL image

label.values     # {"energy_kj": 494.0, "energy_kcal": 118.0, "fat_g": 2.7, ...}: only the rows that were found
label.unit       # "g" or "ml" (per 100 g or per 100 ml), None when the label does not say
label.warnings   # for example ["energy_kj_kcal_mismatch"]
label.text       # the plain text, one line per printed row
label.boxes      # [{"text": "2,7 g", "quad": [[x, y], ...], "score": 0.99}, ...]
label.image      # the straightened photo; the boxes are in its pixels
```

### Only the model

Every Lupa is an ordinary PP-OCR recognition model, so it drops into RapidOCR on its own:

```python
from rapidocr import RapidOCR

ocr = RapidOCR(params={"Rec.model_path": "models/lupa4_rec.onnx", "Rec.rec_keys_path": "models/charset.txt"})
print(ocr("photo.jpg").txts)
```

### Only Lentila, the parser

```python
from lupa_ocr import parser

parser.parse(["Energie 1515 kJ / 358 kcal", "Fett 3,0 g", "Kohlenhydrate 68,0 g"])["values"]
# {"energy_kj": 1515.0, "energy_kcal": 358.0, "fat_g": 3.0, "carbohydrates_g": 68.0}
```

With the positions of the text as well, use `parser.parse_boxes(boxes, lines)`. It is the better one: it also handles values printed half a row above or below their name.

## How it works

1. **Straighten.** The detected pieces of text vote for a direction, and the photo is turned by that angle. A few pieces are then read both ways up, to tell whether the photo is upside down.
2. **Read.** The PP-OCRv6 small detector finds the pieces of text, and Lupa reads each one.
3. **Zoom in.** The nutrition table is found in that first reading, cut out, enlarged until the text is about 20 pixels high, and read again. When neither reading is complete and in agreement with the calories (about 1 photo in 5), the table is read a third time with its local contrast raised.
4. **Understand.** Lentila reads the label line by line, as a table, and in the row order that EU rules prescribe, then lets the calories decide: 9 x fat + 4 x carbohydrate + 4 x protein + 2 x fibre has to come close to the printed energy. The same check puts back a lost decimal comma or a missing digit.

## Results

Measured on 368 photos that were not used for training. A label counts as right only when **all** of energy, protein, carbohydrate, fat and fibre are right, within 1%.

| Test photos | Photos | PP-OCRv6 small, as published | Lupa 4 |
| --- | ---: | ---: | ---: |
| Open Food Facts, products sold in Romania | 131 | 106 (81%) | 110 (84%) |
| Labels from shops | 85 | 68 (80%) | 72 (85%) |
| Taken with a phone, for my app | 152 | 119 (78%) | **135 (89%)** |
| **All** | **368** | **293 (80%)** | **317 (86%)** |

Labels with a mistake went from 75 to 51, about a third fewer. With saturates, sugars and salt included, every single value is right on 303 labels (82%), up from 267 (73%).

Both columns use the same steps and the same parser, Lentila 8, only the model differs. Photos were shrunk to 1600 pixels first. One photo takes about 3 to 6 seconds on a desktop CPU from 2017 (Intel i5-7400).

### Lentila does most of the work

The same 368 test photos, changing one half at a time:

| Reads the text | Understands it | Labels read right |
| --- | --- | ---: |
| Lupa 4 | Lentila 1, the first version | 211 (57%) |
| PP-OCRv6 small | Lentila 8 | 293 (80%) |
| **Lupa 4** | **Lentila 8** | **317 (86%)** |

Training the model brought 24 labels. Eight rounds of work on the parser brought 106, on exactly the same text. Lentila 1 went line by line: find a name, take the number after it. Real labels break that all the time, so Lentila 8 also:

- **uses the position of the text**, because on a bent can the value often sits half a row above or below its name;
- **knows the order of the rows**, which EU rules fix, so a name that was not read can be filled in from its neighbours;
- **checks the calories**, and uses them to choose between readings and to put back a lost decimal comma or digit;
- **ignores the numbers that do not count**: the portion column, percentages, the 8400 kJ / 2000 kcal reference intake, salt in the ingredients.

How far to trust these numbers:

- **Lentila was tuned on what Lupa reads**, so a small part of the difference between the models may come from there.
- **The test photos were looked at** a few times early on, and a few parser fixes started from them. The comparison between models stays fair, but the absolute numbers are slightly optimistic.
- **Many labels come from one supermarket chain**, because that is where the phone photos were taken.

### In the browser

The web page does the same steps, with the models in [ONNX Runtime Web](https://onnxruntime.ai) and Lentila itself, unchanged, in [Pyodide](https://pyodide.org). On 68 phone photos from the tuning set it got 60 labels right, against 62 for the Python version: the pictures are resized and turned by different code, so a digit sometimes comes out differently. One photo took about 8 seconds on the same computer, after a first download of about 40 MB.

## How Lupa 4 was trained

Only the recogniser was trained. The detector is the original one.

| Step | What | Data |
| --- | --- | --- |
| Lupa 1 | PP-OCRv6 small, 3 epochs | about 210,000 pieces of text cut out of 7,800 generated labels, plus 4,476 pieces of real photos |
| Lupa 2 | 3 more epochs | the same |
| Lupa 2.5 | the average of the weights of Lupa 1 and Lupa 2 | none |
| **Lupa 4** | Lupa 2.5, 2 more epochs at a low learning rate | generated labels, partly new, plus 5,156 pieces of real photos, repeated 4 times |

Most of the training labels never existed. They were generated, so the text on them is known exactly, with the problems of real photos built in:

| | | |
| --- | --- | --- |
| <img src="examples/synthetic/glare.jpg" alt="A generated label, tilted, with glare" width="260"> | <img src="examples/synthetic/languages.jpg" alt="A generated label with three languages in every cell" width="260"> | <img src="examples/synthetic/shadow.jpg" alt="A generated label, white on red, with a shadow and fingers" width="260"> |
| <img src="examples/synthetic/blur.jpg" alt="A generated label, out of focus" width="260"> | <img src="examples/synthetic/jar.jpg" alt="A generated label, bent as on a jar" width="260"> | <img src="examples/synthetic/running-text.jpg" alt="A generated label with the values in a sentence" width="260"> |

- **The real pieces were labelled by the previous model**, and kept only when every number in them is a value that is really on that label. A misread number can never become training data.
- **It all ran on one GTX 1050 Ti.** Three epochs take about 6 hours.

What did not help:

- **More epochs on the same data.** Lupa 2 won some labels and lost about as many. Only the average of the two was better.
- **Training on everything at once.** The same data in one go, from the original model, was worse than training in stages.
- **Trusting the score on generated labels.** Models that scored higher there were sometimes worse on real photos, so every choice was made on real ones.

## Limits

- **Always let a person check the values.** About 1 label in 7 still has a value that is missing or wrong, and a wrong one can look plausible.
- **Romanian labels first.** English, French, German, Italian, Spanish and the central European languages found next to Romanian are covered by the keywords, but were tested far less.
- **EU style labels.** Lentila expects values per 100 g or 100 ml. US labels, with values per serving only, are not supported.
- **Cyrillic is read as Latin letters that look alike.** This is enough to find the rows, but the plain text is not usable Bulgarian.
- **Not medical advice.** Do not use it for allergens, or for anything where a wrong number can hurt somebody.

## Project structure

```text
nutrition-label-ocr/
+-- models/
|   +-- lupa4_rec.onnx       # the latest recogniser
|   +-- ppocrv6_small_det.onnx  # finds the text (PP-OCRv6 small, unchanged)
|   +-- charset.txt          # the characters of the recognisers; they cannot be used without it
+-- lupa_ocr/
|   +-- align.py             # straightens the photo
|   +-- reading.py           # the models: detection + recognition
|   +-- reader.py            # the steps from photo to values
|   +-- lines.py             # pieces of text into lines
|   +-- table.py             # finds the table, picks the best reading
|   +-- parser.py            # Lentila: text and positions into values
|   +-- output.py            # rectangles, table, JSON
+-- read_label.py            # command line tool
+-- examples/                # photos, what was read on each, the correct values, generated labels
+-- scripts/
|   +-- make_examples.py     # reads the photos again and rewrites examples/
|   +-- build_site.py        # puts the web page together
+-- site/                    # the web page (GitHub Pages); ocr.js is the reader in JavaScript
+-- tests/                   # python -m pytest
```

## Contributing

Bug reports are welcome, above all labels that are read wrong. Please attach the photo and say what the label really says. Only send photos you took yourself, with nothing personal in them.

To run the tests: `pip install pytest`, then `python -m pytest`. They read the example photos too, so they take a minute or two.

## How it was built

Built with the help of [Claude Code](https://claude.com/claude-code) (Claude Opus 5.5).

## License

Code and model: [Apache 2.0](LICENSE). You can use them commercially; keep the [NOTICE](NOTICE) file.

Some of the photos the model learned from are by [Open Food Facts](https://world.openfoodfacts.org) contributors, under CC BY-SA 3.0. None of them is included here. The photos in `examples` are mine, under the same license as the code. Brand names and logos on them belong to their owners.

## References

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR): PP-OCRv6, the model Lupa started from, and the training code.
- [RapidOCR](https://github.com/RapidAI/RapidOCR): runs the models with ONNX Runtime and provides the detector.
- [Pyodide](https://pyodide.org) and [ONNX Runtime Web](https://onnxruntime.ai): Python and the models in the browser.
- [Open Food Facts](https://world.openfoodfacts.org): the open database of food products.
- [Regulation (EU) No 1169/2011](https://eur-lex.europa.eu/eli/reg/2011/1169/oj): what a nutrition declaration contains, and in which order.
