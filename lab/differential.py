"""morpha against SciPy and scikit-image on the same random images."""

import numpy as np
from scipy import ndimage
from skimage import morphology

from morpha import ByteImage, Point
from morpha.algorithms.mm.gray.GDilation import GDilation
from morpha.algorithms.mm.gray.GErosion import GErosion
from morpha.util.se.FlatSE import FlatSE


def images(count=500, seed=0):
    """Small images of any shape, so that most pixels are near a border."""
    rng = np.random.default_rng(seed)
    for _ in range(count):
        yield rng.integers(1, 256, size=rng.integers(1, 10, size=2), dtype=np.uint8)


def morpha(operator, f, se):
    image = ByteImage(f.shape[1], f.shape[0], 1)
    image.setByteArray(f.reshape(-1))
    return np.asarray(operator.invoke(image, se).getByteArray()).reshape(f.shape)


def element(footprint):
    """A morpha structuring element, centred, from a 3x3 boolean array."""
    se = FlatSE(3, 3, Point(1, 1))
    for y in range(3):
        for x in range(3):
            se.setXYBoolean(x, y, bool(footprint[y, x]))
    return se


SQUARE = np.ones((3, 3), dtype=bool)
# The centre, its right neighbour and the one below: not symmetric.
CORNER = np.array([[0, 0, 0], [0, 1, 1], [0, 1, 0]], dtype=bool)
MIRRORED = CORNER[::-1, ::-1]


def compare(label, operator, footprint, reference):
    wrong, smallest = 0, None
    for f in images():
        if not np.array_equal(morpha(operator, f, element(footprint)), reference(f)):
            wrong += 1
            if smallest is None or f.size < smallest.size:
                smallest = f
    size = "" if smallest is None else "x".join(map(str, smallest.shape))
    print(f"{label:<52}{wrong:>4}/500  {size}")


def scipy(operation, footprint, **options):
    return lambda f: getattr(ndimage, operation)(f, footprint=footprint, **options)


print(f"{'morpha against':<52}{'differ':>8}  smallest image that differs")
print("\nDilation, 3x3 square")
compare("scipy, defaults", GDilation, SQUARE, scipy("grey_dilation", SQUARE))
compare("scipy, outside is 0", GDilation, SQUARE, scipy("grey_dilation", SQUARE, mode="constant", cval=0))
compare("scikit-image, defaults", GDilation, SQUARE, lambda f: morphology.dilation(f, SQUARE))
print("\nErosion, 3x3 square")
compare("scipy, defaults", GErosion, SQUARE, scipy("grey_erosion", SQUARE))
compare("scipy, outside is 0", GErosion, SQUARE, scipy("grey_erosion", SQUARE, mode="constant", cval=0))
compare("scipy, outside is 255", GErosion, SQUARE, scipy("grey_erosion", SQUARE, mode="constant", cval=255))
print("\nAn element that is not symmetric")
for name, footprint in (("the same", CORNER), ("the mirrored", MIRRORED)):
    compare(f"dilation: scipy, {name} footprint", GDilation, CORNER,
            scipy("grey_dilation", footprint, mode="constant", cval=0))
    compare(f"erosion: scipy, {name} footprint", GErosion, CORNER,
            scipy("grey_erosion", footprint, mode="constant", cval=255))
compare("dilation: scipy, the same footprint, default border", GDilation, CORNER, scipy("grey_dilation", CORNER))
compare("erosion: scipy, the same footprint, default border", GErosion, CORNER, scipy("grey_erosion", CORNER))
print("\nAn element of two pixels: the centre and the one diagonally below")
DIAGONAL = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=bool)
compare("dilation: scipy, outside is 0", GDilation, DIAGONAL,
        scipy("grey_dilation", DIAGONAL, mode="constant", cval=0))
compare("dilation: scipy, default border", GDilation, DIAGONAL, scipy("grey_dilation", DIAGONAL))
