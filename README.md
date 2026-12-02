# ProteinPick

A C++17 terminal application that finds foods with more protein per calorie and compares merge sort with heap sort. By Edwin Detrez.

Foods are ranked by grams of protein per 100 calories:

```text
score = (protein / calories) * 100
```

## Build and run

You need a C++17 compiler and Make. On macOS, install the command line tools if needed:

```sh
xcode-select --install
```

On Linux, install GCC or Clang and Make using your distribution's package manager.

Open a terminal in the repository folder, then run:

```sh
make run
```

This builds the program if needed and opens the menu. To build without starting it, use `make`; to start an existing build directly, use `./build/proteinpick`.

The prepared dataset of **100,000 distinct Open Food Facts products** is included in `data/foods.tsv`. No download is needed to run the program.

You can also pass a prepared dataset path:

```sh
./build/proteinpick data/foods.tsv
```

## Using the program

1. **Find foods** — enter a product-name keyword such as `chicken`, `yogurt`, or `tuna`. Press Return without a keyword to search all products. Shows up to ten matches with name, brand, protein, calories, and score.
2. **Compare sorting algorithms** — runs five trials per algorithm at 10,000, 50,000, and 100,000 records. Displays median sorting times and verifies that the results match. Saves CSV files in `results/latest/`.
3. **Exit** — closes the program. End of input also exits cleanly.

Merge sort ranks the dataset once at startup; searches reuse that ranking. Scores descend, with ascending product codes breaking ties. Keyword matching ignores ASCII letter case.

Protein and calories share the source's reference amount of **100 g or 100 ml**, depending on the product. The score expresses protein per 100 kcal regardless of that common reference amount.

## Development commands

These commands also require Python 3.9 or newer:

```sh
make test       # C++ checks and Python preparation/terminal tests
make benchmark  # Save measurements and environment details in results/measured/
make prepare    # Rebuild the dataset by streaming the current online export
```

The C++ code uses only the standard library. The Python preparation and test scripts use only the standard library.

## Data

The included subset contains the first 100,000 distinct valid products in export order, rather than a random sample. Preparation removes missing or invalid nutrition, keeps genuine zero-protein values, and screens implausible values. Crowdsourced records can still contain errors.

Contains information from [Open Food Facts](https://world.openfoodfacts.org/data) and its contributors, made available here under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Individual contents use [DbCL 1.0](https://opendatacommons.org/licenses/dbcl/1-0/). See [data/NOTICE.txt](data/NOTICE.txt) for attribution and licenses, and [data/foods.provenance.json](data/foods.provenance.json) for the source, retrieval date, cleaning rules, counts, and checksum.
