# Differential testing: do two implementations agree?

Two image libraries give the same dilation on 500 random images out of 500.
They do not compute the same thing. Change the shape of the neighbourhood and
they disagree on 483 of them: they treat the edge of the image differently, and
the usual square shape hides it.

**Question:** is there a second program that should give the same answer?

## The test

Give both the same input and compare. The other program is the oracle, so no
expected values are written by hand:

```python
for f in images():          # random, small, any shape
    if not np.array_equal(morpha(operator, f, element(footprint)), reference(f)):
        wrong += 1
        smallest = min_by_size(smallest, f)   # keep the easiest case to read
```

Two details do the work. The images are tiny, so most pixels are at an edge,
where implementations differ. And the smallest disagreement is kept, because a
2 by 1 image can be checked by hand.

## The experiment

[morpha](https://github.com/muratcanozdemir/morpha) implements mathematical
morphology on images. SciPy and scikit-image implement some of the same
operators, and morpha's tests already compare against them. The script compares
dilation and erosion on 500 random images of up to 9 by 9 pixels, small enough
that most pixels are near a border. It runs morpha's pure-Python operators.

```python
{{#include ../lab/differential.py}}
```

```text
{{#include ../lab/out/differential.txt}}
```

```sh
{{#include ../lab/differential.sh}}
```

## A disagreement is a question

None of the differences above is a bug in morpha or in SciPy. Each one is a
convention that the comparison got wrong:

- **Outside the image.** An erosion takes a minimum, so pretending the outside
  is 0 drags every border pixel to 0. It has to be 255, or ignored.
- **Which way an element points.** morpha and SciPy agree on a footprint as
  written. Mirroring it, as some definitions of dilation do, breaks almost every
  image.

## An agreement is a question too

SciPy's default is to reflect the image at its border, and morpha ignores what
is outside. They agree on the square and on the corner-shaped element, on all
500 images. They are not the same rule. For those 3 by 3 elements, every value a
reflection brings in happens to be in the window already. With the two-pixel
diagonal element it is not, and they differ on 483 images.

Testing with the usual square would never have shown it. The inputs that matter
include the parameters, not only the data.

## What it still misses

The method needs a second implementation, and most of a program has none. It
also cannot say anything when both are wrong in the same way, which is likelier
when one was written by reading the other.

## Change one thing

Raise the image size to 100 by 100. Before running it, guess which counts change.
