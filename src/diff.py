from collections import Counter


def changes(old, new):
    a = {e["path"]: e["sha256"] for e in old}
    b = {e["path"]: e["sha256"] for e in new}
    removed = set(a) - set(b)
    added = set(b) - set(a)
    moved = Counter(a[p] for p in removed) & Counter(b[p] for p in added)
    n = moved.total()
    return {
        "possible_renames": n,
        "added": len(added) - n,
        "deleted": len(removed) - n,
        "modified": sum(a[p] != b[p] for p in a.keys() & b.keys()),
    }
