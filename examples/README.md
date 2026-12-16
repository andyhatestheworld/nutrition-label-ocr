# Examples

Photos taken with a phone in a shop. They come from the tuning set, not from the test set, so they show *how* the reader works, not how often it is right: for that see [Results](../README.md#results). Green rectangles hold a number, blue ones only words.

Written by `python scripts/make_examples.py`; do not edit by hand.

## A plain label

One language, one column, good light. The easy case.

| Photo | What was read |
| --- | --- |
| <img src="photos/simple.jpg" alt="The photo" width="360"> | <img src="results/simple/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 1515 kJ | 1515 kJ | ok |
| Energy | 358 kcal | 358 kcal | ok |
| Fat | 3 g | 3 g | ok |
| of which saturates | 0.8 g | 0.8 g | ok |
| Carbohydrate | 68 g | 68 g | ok |
| of which sugars | 2.5 g | 2.5 g | ok |
| Fibre | 3.3 g | 3.3 g | ok |
| Protein | 13 g | 13 g | ok |
| Salt | 0.08 g | 0.08 g | ok |

<details><summary>Plain text</summary>

```text
Declaratie
TDI
nutritională
ø/100 g
Valoare energetică 1515 kJ/358 kcal
Grăsimi 3,0 g
din care acizi grași saturați 0,8 g
Glucide 68,0 g
din care zaharuri 2,5g
Fibre 3,3 g
-SÍ6ε80ZΙ- Proteine 13,0 g
Sare
0,08 g
Cantitate netă:
200g0 COLECTARE CORECTĂ
```

</details>

## Five languages on a round can

Estonian, Latvian, Romanian, Serbian and Bulgarian share every cell, and the can curves away at the edges. Each value sits on the last line of its cell.

| Photo | What was read |
| --- | --- |
| <img src="photos/many-languages.jpg" alt="The photo" width="360"> | <img src="results/many-languages/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 350 kJ | 350 kJ | ok |
| Energy | 83 kcal | 83 kcal | ok |
| Fat | 0.6 g | 0.6 g | ok |
| of which saturates | 0.2 g | 0.2 g | ok |
| Carbohydrate | 12.4 g | 12.4 g | ok |
| of which sugars | 5 g | 5 g | ok |
| Fibre | 5.9 g | 5.9 g | ok |
| Protein | 4.1 g | 4.1 g | ok |
| Salt | 0.85 g | 0.85 g | ok |

<details><summary>Plain text</summary>

```text
hewetaneh cbu u kohcymupaute d0 2 phu tou3sepeho 3a Ludn uupryr eu la l,0e
Toitumisalane teave/Uzturvērtiba/ Netokogus en d
Cantiate net,/N
LDr Declarație nutritională/Hranljive vrednosti/ Hetho kdnvect
Xpahutenhu ctouhoctu
0/100g Tustaa: Dortu
Lidl Sohurg 0 
Energiasisaldus/Enerģētiská vērtiba/Valoare energetică/ 350 kJ/ DE-1467 Keclarui
Energija/Ehepruuha ctouhoct 83 kcal Germania/eral
Rasvad/Tauki/Grăsimi/Masti/Ma3huhu 0,6 g
milest küllatunud rasvhapped/tostar piesātinātăs taukskábes/ DÁTMED NÁD
SSRO
din car cizi grași saturați/od kojih zasićene masne kiseline/
ot kouto hacutehu macthu kucenuhu 0,2 g g COLECTR
Ssivsiku/Oglhidráti/Glucide/Ugljeni hidrati/Bbrnexudpatu 12,4 g
milestsuhkrud/tostar cukuri/din cdre zaharuri/o ojh šećeri
5,0 g
ot kouto 3axapu 5,9 g
Kiudained/Skiedrvielas/Fibre/Vlakna/Bnakhuhu 4,1 g Εεε9ΕSOZΙ
Valgud/Olbaltumvielas/Proteine/Proteini/Bentbuu 0,85g
Sool/Sāls/Sare/So/Con
```

</details>

## Two columns of values

Per 100 ml and per 330 ml bottle, plus a percentage. Only the first column counts, and the 8400 kJ / 2000 kcal reference intake below the table must not be taken for the energy.

| Photo | What was read |
| --- | --- |
| <img src="photos/two-columns.jpg" alt="The photo" width="360"> | <img src="results/two-columns/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 213 kJ | 213 kJ | ok |
| Energy | 50 kcal | 50 kcal | ok |
| Fat | 0.1 g | 0.1 g | ok |
| of which saturates | 0.1 g | 0.1 g | ok |
| Carbohydrate | 4.2 g | 4.2 g | ok |
| of which sugars | 4.2 g | 4.2 g | ok |
| Fibre | 0.2 g | 0.2 g | ok |
| Protein | 8 g | 8 g | ok |
| Salt | 0.13 g | 0.13 g | ok |

<details><summary>Plain text</summary>

```text
TA
Declaratie nutritională/ RO) Battui
LiDL Produs paatrui
Hranljive vrednosti femeile înnsărci
ø/100 mlo/330 ml %RI 60% prteinediv
Valoare energetică/ 213 kJ/ 702 kJ/ de sodiu, ffostii
Energija 50 kcal 165 kcal8% RainforestAlini
Grăsimi/Masti 0,1 g 0,3 g <1% de:/Nc Locbr
din care acizi grași saturați/ o tempertul!
od kojih zasićene masne și a se carusi
kiseline 0,1 g 0,3g2%
Glucide/Ugljeni hidrati 4,2g 13,9g5% recinente
zaharuri Conri
din care zaharuri/ (RS/ Pot
od kojih šećeri 4,2g 13,9g15%
Fibre/Vlakna 0,2 g 0,7 g Sa zasai
Proteine/Proteini 8,0g 26,4g53% Bogato pa
Sare/So 0,13 g 0,43g7% 20% kal
sukraluz ari
R efe =umuldință posetie arși
689/SO1OL Reletentin snuodraslu.osrobu n400/2000)(CR/ <0,1g/100g
na temperai
/8400 kJ/2000 kcal
```

</details>

## No table at all

The values are written in a sentence, between the allergens and the storage advice.

| Photo | What was read |
| --- | --- |
| <img src="photos/no-table.jpg" alt="The photo" width="360"> | <img src="results/no-table/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 1442 kJ | 1442 kJ | ok |
| Energy | 345 kcal | 345 kcal | ok |
| Fat | 25.2 g | 25.2 g | ok |
| of which saturates | 18.1 g | 18.1 g | ok |
| Carbohydrate | 3.1 g | 3.1 g | ok |
| of which sugars | 0 g | 0 g | ok |
| Protein | 23.8 g | 23.8 g | ok |
| Salt | 1.1 g | 1.1 g | ok |

<details><summary>Plain text</summary>

```text
Branza
Ingrediente: lapte de vacă pasteurizat, culturi lactice
selecționate, cheag, clorură de calciu, sare.
Alergeni: conține lactoză prezentă în mod natural Hprox. maturata
în lapte. Poate conține urme de nucă și ou.
Origine lapte: România.
Valori medii nutritionale pentru 100g: Enisal
Valoare energetică 1442 kJ / 345 kcal; Grăsimi 25,2 g,
din care acizi grași saturați 18,1 g; Glucide 3,1 g, 7
din care zaharuri 0 g; Proteine 23,8 g; Sare 1,1 g. PS
Conținut de grăsime raportat la substața uscată 46,5%.
Temperatura de depozitare: 2-6°C.
După deschidere se va consuma în max. 5 zile.
```

</details>

## A tilted can

Held at an angle in the shop. The photo is straightened before it is read.

| Photo | What was read |
| --- | --- |
| <img src="photos/tilted.jpg" alt="The photo" width="360"> | <img src="results/tilted/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 494 kJ | 494 kJ | ok |
| Energy | 118 kcal | 118 kcal | ok |
| Fat | 2.7 g | 2.7 g | ok |
| of which saturates | 0.4 g | 0.4 g | ok |
| Carbohydrate | 0 g | 0 g | ok |
| of which sugars | 0 g | 0 g | ok |
| Fibre | 0 g | 0 g | ok |
| Protein | 23.2 g | 23.2 g | ok |
| Salt | 0.9 g | 0.9 g | ok |

<details><summary>Plain text</summary>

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

</details>

## Printed sideways

The whole label runs up the side of the bag.

| Photo | What was read |
| --- | --- |
| <img src="photos/sideways.jpg" alt="The photo" width="360"> | <img src="results/sideways/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 2036 kJ | 2036 kJ | ok |
| Energy | 486 kcal | 486 kcal | ok |
| Fat | 22.9 g | 22.9 g | ok |
| of which saturates | 21.1 g | 21.1 g | ok |
| Carbohydrate | 61.8 g | 61.8 g | ok |
| of which sugars | 19.7 g | 19.7 g | ok |
| Fibre | 5.3 g | 5.3 g | ok |
| Protein | 5.6 g | 5.6 g | ok |
| Salt | 0.02 g | 0.02 g | ok |

<details><summary>Plain text</summary>

```text
m
i de palmier total Declarație
TSDI
inulină, amidon, nutritională
rez alb.*Certificat
ate contine urme ø/100 g
ereale care conțin Valoare energetică 2036 kJ/486 kcal
vezi fată ambalaj. Grăsimi 22,9 g
din care acizi grași saturați 21,1 g
Glucide 61,8 g
din care zaharuri 19,7g
Cantitate netă: Fibre 5,3 g
66 ge -Ρ8ΙεS90Z- Proteine 5,6 g
Sare 0,02 g
```

</details>

## Upside down, with a printing mistake

The photo is upside down, and the label itself is wrong: the fat row is called "Glucide" (carbohydrate) and its saturates "din care zaharuri" (of which sugars). The calories only add up when that row is read as fat.

| Photo | What was read |
| --- | --- |
| <img src="photos/upside-down.jpg" alt="The photo" width="360"> | <img src="results/upside-down/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 1918 kJ | 1918 kJ | ok |
| Energy | 458 kcal | 458 kcal | ok |
| Fat | 21 g | 21 g | ok |
| of which saturates | 12 g | 12 g | ok |
| Carbohydrate | 57 g | 57 g | ok |
| of which sugars | 33 g | 33 g | ok |
| Fibre | 2.1 g | 2.1 g | ok |
| Protein | 6 g | 6 g | ok |
| Salt | 0.49 g | 0.49 g | ok |

<details><summary>Plain text</summary>

```text
A se p
VALORI NUTRITIONALE MEDII PER 100G uscat
Valoare energetică 1918 kJ
458 kcal 18
Glucide 21g URM
din care zaharuri 12g
RETE
Carbohidrați 57 g
din care zaharurir 33g
Fibre 2,1 g REUTILIZ
Proteine 6,0g REUT
Sare 0,49 g
```

</details>

## Where it fails: a crease in the film

A fold runs through the column of values and swallows digits: 254 kcal is read as 25, 1062 kJ as 109 and 22,0 g of fat as 12,0. Lentila then makes it worse: with only 25 kcal to go by, it takes the rest for lost decimal commas and divides it by ten. The result agrees with itself, so nothing warns about it. The printed energy was worked out from the other rows.

| Photo | What was read |
| --- | --- |
| <img src="photos/crease.jpg" alt="The photo" width="360"> | <img src="results/crease/boxes.jpg" alt="The straightened photo with a rectangle around each piece of text" width="360"> |

| | Read | On the label | |
| --- | ---: | ---: | --- |
| Energy | 109 kJ | 1062 kJ | **wrong** |
| Energy | 25 kcal | 254 kcal | **wrong** |
| Fat | 1.2 g | 22 g | **wrong** |
| of which saturates | 0.73 g | 7.3 g | **wrong** |
| Carbohydrate | 0 g | 0 g | ok |
| of which sugars | 0 g | 0 g | ok |
| Fibre | 0 g | 0 g | ok |
| Protein | 1.4 g | 14 g | **wrong** |
| Salt | 1.7 g | 1.7 g | ok |

<details><summary>Plain text</summary>

```text
e pătra la frigider și
decurs de 2 zile.
Declaratie
nutritională 0/00 g
LDI Valoare 109kJ/
energetică 25 kcal
Grăsimi 12,0 g
din care acizi
grași saturați 7,3 g
-ŠEH8SSOZΙ- Glucide 0g
din care zaharuri 0g
Fibre 0g
e Proteine 14,0g
Sare 1,70g
epreferință înainte de:/Nr, Lot:
```

</details>
