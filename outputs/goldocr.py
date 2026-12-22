"""Recognize a shop balance using the existing digit templates."""
import cv2 as cv
import numpy as np


def _binary(area,threshold):
    import recognition as r
    if not isinstance(area, np.ndarray) or area.shape != (22, 29) or area.dtype != np.uint8:
        return '?'
    components = cv.connectedComponentsWithStats((area > threshold).astype('uint8'))[2][1:]
    boxes = sorted(components.tolist())
    if not 1 <= len(boxes) <= 2:
        return '?'
    if any(not (3 <= w <= 11 and 10 <= h <= 13 and 20 <= n <= 85 and 2 <= y <= 7) for x, y, w, h, n in boxes):
        return '?'
    if not 21 <= boxes[-1][0] + boxes[-1][2] <= 27:
        return '?'
    if len(boxes) == 2 and not 0 <= boxes[1][0] - boxes[0][0] - boxes[0][2] <= 4:
        return '?'
    digits = ''
    for x, y, w, h, _ in boxes:
        part = cv.resize((area[y:y+h, x:x+w] > threshold).astype('float32'), (12, 16))
        scores = {}
        for digit, template in r._gold_digits:
            value = float(cv.matchTemplate(part, (template > 125).astype('float32'), cv.TM_CCOEFF_NORMED)[0, 0])
            scores[digit] = max(scores.get(digit, -1), value)
        ranked = sorted(scores, key=scores.get, reverse=True)
        if len(ranked) < 2 or scores[ranked[0]] < .55 or scores[ranked[0]] - scores[ranked[1]] < .05:
            return '?'
        digits += ranked[0]
    return digits if len(digits) == 1 or digits[0] != '0' else '?'

def read_balance(area):
    # Threshold voting recovers touching digits without accepting a lone weak reading.
    from collections import Counter
    votes=Counter(_binary(area,t) for t in (125,145,165,105,185))
    votes.pop('?',None)
    if not votes:return '?'
    best,count=votes.most_common(1)[0]
    if count<2 or count<=sum(votes.values())-count:return '?'
    return best
