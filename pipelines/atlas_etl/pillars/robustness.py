"""Leave one signal out, keeping equal sibling weights within each remaining branch."""

from statistics import mean


def omission_levels(plan, raw):
    if not plan.measures.keys() <= raw.keys():
        return None

    def score(key, omitted):
        if key == omitted:
            return None
        if key not in plan.branches:
            return raw[key]["normalized"]
        children = [score(child, omitted) for child in plan.branches[key][1]]
        present = [v for v in children if v is not None]
        return mean(present) if present else None

    return {key: score("progress", key) for key in plan.measures}
