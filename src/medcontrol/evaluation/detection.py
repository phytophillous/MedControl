"""Case- and class-specific evaluation of external 2D and 3D detections."""
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from ..core.schemas import Name, Record, Unit


Coordinate = Annotated[float, Field(strict=True)]


class Box(Record):
    class_id: Name
    bounds: tuple[Coordinate, ...]

    @model_validator(mode="after")
    def valid_box(self) -> Self:
        d = len(self.bounds)//2
        if len(self.bounds) not in (4,6) or any(
                self.bounds[i] >= self.bounds[i+d] for i in range(d)):
            raise ValueError("use positive-volume XYXY or XYZXYZ bounds")
        return self


class Detection(Box):
    score: Unit


class DetectionCase(Record):
    case_id: Name
    reference: tuple[Box, ...]
    predictions: tuple[Detection, ...]


class DetectionPanel(Record):
    source: Name
    task: Name
    model_version: Name
    frame: Literal["voxel","millimeter"]
    dimensions: Literal[2,3]
    classes: tuple[Name, ...] = Field(min_length=1)
    cases: tuple[DetectionCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if len(set(self.classes)) != len(self.classes) or len({c.case_id for c in self.cases}) != len(self.cases):
            raise ValueError("unique classes and cases required")
        for case in self.cases:
            for box in (*case.reference,*case.predictions):
                if box.class_id not in self.classes or len(box.bounds) != 2*self.dimensions:
                    raise ValueError("box class or dimensions disagree with panel")
            if len(set(case.reference)) != len(case.reference):
                raise ValueError("duplicate reference boxes")
        return self


def _iou(first, second):
    import math
    d = len(first)//2
    intersection = math.prod(max(0,min(first[d+i],second[d+i])-max(first[i],second[i]))
                             for i in range(d))
    union = math.prod(first[d+i]-first[i] for i in range(d)) + math.prod(
        second[d+i]-second[i] for i in range(d)) - intersection
    if not math.isfinite(union) or not math.isfinite(intersection) or union <= 0:
        raise ValueError("box volumes exceed numerical range")
    return intersection/union


def _ratio(n, d):
    return n/d if d else None


def evaluate_detection(panel: DetectionPanel, *, iou_threshold: float = .5,
                       score_threshold: float = .5) -> dict:
    """Rank every prediction, greedily match within case and class, and report AP/FROC.

    AP is non-interpolated stepwise precision weighted by recall increase,
    admitting equal-score groups together. Overlaps use a prespecified common
    coordinate system per case. Confidence scores are only used for ranking.
    """
    panel = DetectionPanel.model_validate(panel)
    if (type(iou_threshold) not in (int,float) or not 0<iou_threshold<=1
            or type(score_threshold) not in (int,float) or not 0<=score_threshold<=1):
        raise ValueError("invalid detection threshold")
    results = {}
    for label in panel.classes:
        unmatched = {c.case_id:sorted(b.bounds for b in c.reference if b.class_id==label)
                     for c in panel.cases}
        references = sum(map(len,unmatched.values()))
        ranked = sorted(((p.score,c.case_id,p.bounds) for c in panel.cases
                         for p in c.predictions if p.class_id==label),
                        key=lambda r:(-r[0],r[1],r[2]))
        from itertools import groupby
        tp = fp = at_tp = at_fp = 0
        previous_recall = ap = 0.0
        curve = []
        for score, group in groupby(ranked,key=lambda r:r[0]):
            for _,case,bounds in group:
                options = unmatched[case]
                overlaps = [_iou(bounds,r) for r in options]
                best = max(overlaps,default=0)
                if options and best >= iou_threshold:
                    options.pop(overlaps.index(best))
                    tp += 1
                else:
                    fp += 1
            recall, precision = _ratio(tp,references),_ratio(tp,tp+fp)
            if recall is not None:
                ap += (recall-previous_recall)*precision
                previous_recall = recall
            curve.append(dict(score=score,precision=precision,recall=recall,
                              false_positives_per_case=fp/len(panel.cases)))
            if score >= score_threshold:
                at_tp,at_fp = tp,fp
        results[label] = dict(reference_objects=references,predictions=len(ranked),
                              tp=at_tp,fp=at_fp,fn=references-at_tp,
                              precision=_ratio(at_tp,at_tp+at_fp),recall=_ratio(at_tp,references),
                              f1=_ratio(2*at_tp,references+at_tp+at_fp),
                              false_positives_per_case=at_fp/len(panel.cases),
                              average_precision=ap if references else None,curve=curve)
    return dict(task=panel.task,source=panel.source,model_version=panel.model_version,
                cases=len(panel.cases),frame=panel.frame,dimensions=panel.dimensions,
                iou_threshold=iou_threshold,score_threshold=score_threshold,by_class=results)
