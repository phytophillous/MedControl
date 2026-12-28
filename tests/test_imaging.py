import numpy as np
import pytest

from medcontrol.imaging import masks, boxes


def test_brain_mri():
    x = np.zeros((4,4,4))
    x[0,0,0] = x[2,0,0] = 1
    y = x.copy()
    y[2,0,0] = 0
    m = masks(x, y, spacing=(2,1,1))
    assert m["dice"] == pytest.approx(2/3)
    assert m["iou"] == m["lesion_sensitivity"] == .5
    assert m["hausdorff"] == 4
    assert masks(y, y*0, spacing=(1,1,1))["hausdorff"] is None
    with pytest.raises(ValueError):
        masks(x, y+.1, spacing=(1,1,1))


def test_detection():
    assert boxes([[0,0,1,1]], [[0,0,1,1]]*2) == dict(tp=1,fp=1,fn=0)
    assert boxes([], []) == dict(tp=0,fp=0,fn=0)
    with pytest.raises(ValueError):
        boxes([[0,0,0,1]], [])
    for dtype in (np.int16,np.uint16):
        x = np.array([[0,0,512,512]],dtype=dtype)
        assert boxes(x,x) == dict(tp=1,fp=0,fn=0)
