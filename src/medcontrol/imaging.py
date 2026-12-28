"""Offline evaluation of registered 2D and 3D external outputs."""
from collections.abc import Sequence

import numpy as np
from scipy.ndimage import distance_transform_edt, label


def tensor_array(output) -> np.ndarray:
    """Convert already thresholded PyTorch or MONAI tensor outputs on demand."""
    if hasattr(output, "as_tensor"):
        output = output.as_tensor()
    if hasattr(output, "detach"):
        output = output.detach().cpu().numpy()
    return np.asarray(output)


def masks(reference, prediction, *, spacing: Sequence[float]) -> dict:
    """Symmetric foreground Hausdorff in spacing units. Face-connected components."""
    a,b = map(tensor_array, (reference,prediction))
    if a.shape != b.shape or not a.size or a.ndim not in (2,3):
        raise ValueError("expected aligned 2D or 3D arrays")
    if len(spacing) != a.ndim or not all(np.isfinite(s) and s > 0 for s in spacing):
        raise ValueError("positive spacing per axis required")
    if not all(np.isin(x,[0,1]).all() for x in (a,b)):
        raise ValueError("expected binary masks")
    a,b = a.astype(bool), b.astype(bool)
    intersection = int((a&b).sum())
    size = int(a.sum()+b.sum())
    ids, n = label(a)
    hit = len(np.unique(ids[a&b]))
    hd = None
    if a.any() and b.any():
        hd = float(max(distance_transform_edt(~x, sampling=spacing)[y].max()
                       for x,y in ((a,b),(b,a))))
    return dict(dice=2*intersection/size if size else None,
                iou=intersection/(size-intersection) if size else None,
                hausdorff=hd, lesion_sensitivity=hit/n if n else None)


def boxes(reference: list, prediction: list, threshold: float = .5) -> dict:
    """One class, descending confidence order, greedy one-to-one XYXY IoU matches."""
    if not 0 < threshold <= 1:
        raise ValueError("invalid IoU cutoff")
    # Convert before subtraction/multiplication to avoid overflow in integer
    # arrays (for example 512 x 512 pixels stored as int16).
    reference = [np.asarray(x,dtype=np.float64) for x in reference]
    prediction = [np.asarray(x,dtype=np.float64) for x in prediction]
    for x in [*reference,*prediction]:
        if len(x)!=4 or not np.isfinite(x).all() or x[0]>=x[2] or x[1]>=x[3]:
            raise ValueError("invalid box")
    def area(x):
        return (x[2]-x[0])*(x[3]-x[1])
    unused = list(reference)
    for p in prediction:
        overlaps = []
        for r in unused:
            inter = np.prod([max(0,min(p[i+2],r[i+2])-max(p[i],r[i])) for i in (0,1)])
            overlaps.append(inter/(area(p)+area(r)-inter))
        if overlaps and max(overlaps) >= threshold:
            unused.pop(int(np.argmax(overlaps)))
    hits = len(reference)-len(unused)
    return dict(tp=hits,fp=len(prediction)-hits,fn=len(unused))
