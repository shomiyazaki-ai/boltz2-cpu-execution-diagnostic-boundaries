"""Recompute frozen geometry and optional isolated controls. MIT, Sho Miyazaki, 2026.
Run without -O. A failure raises an exception and returns a nonzero status.
"""

import argparse, ast, csv, hashlib, itertools, json, math, sys
from collections import defaultdict, deque
from pathlib import Path
import gemmi
import numpy as np

if not __debug__:
    sys.exit("Optimization disables contracts. Do not use -O or -OO.")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output-dir", required=True, type=Path)
parser.add_argument(
    "--v3", action="store_true", help="Also calculate isolated energies and derivatives"
)
args = parser.parse_args()
ROOT = Path(__file__).resolve().parents[1]
OUT = args.output_dir.resolve()
if ROOT == OUT or ROOT in OUT.parents or OUT.exists():
    parser.error("Choose a new directory outside the repository.")
OUT.mkdir(parents=True)
N = ROOT / "data/nucleic_acid"
E = ROOT / "evidence/nucleic_acid"
TOL = 1e-9


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def local_rows(n):
    return rows(OUT / n)


def save(n, rr):
    with (OUT / n).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rr)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def close(a, b, tol=TOL):
    err = abs(float(a) - float(b))
    if not math.isfinite(err) or err > tol:
        raise ValueError(f"Absolute difference {err} for {a} vs {b}, limit {tol}")
    return err


def compare(x, y, where=""):
    if isinstance(x, dict):
        assert set(x) == set(y), where
        for name in x:
            compare(x[name], y[name], where + "/" + str(name))
    elif isinstance(x, list):
        assert len(x) == len(y), where
        for a, b in zip(x, y):
            compare(a, b, where)
    elif isinstance(x, (int, float, np.number)):
        close(x, y)
    else:
        assert x == y, where


def vec(a, b):
    return np.asarray(a, dtype=float) - np.asarray(b, dtype=float)


def dcheck(a):
    assert all(math.isfinite(v) and v <= TOL for v in a)
    return check_delta(a)


def key(v):
    return v["chain"], v["position"], v["name"]


def sub(a, b):
    return tuple(float(x) - float(y) for x, y in zip(a, b))


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def norm(a):
    return math.hypot(*a)


def signed(q, k, ns):
    a, b, c = [sub(q[k[:2] + (n,)], q[k]) for n in ns]
    return dot(a, cross(b, c)) / (norm(a) * norm(b) * norm(c))


def angle(q, a, k, b):
    v, w = sub(q[a], q[k]), sub(q[b], q[k])
    return math.degrees(math.atan2(norm(cross(v, w)), dot(v, w)))


def edge(a, b):
    return tuple(sorted((a, b)))


def check_delta(vals):
    return {
        "n": len(vals),
        "max_abs": max(vals, default=0),
        "outside_1e-9": sum(x > 1e-9 for x in vals),
    }


def stats(v):
    return {"n": len(v), "min": min(v), "max": max(v), "median": float(np.median(v))}


# Controls: proper rotation/translation, reflection, degeneracy.
k = ("X", 1, "o")
ns = ["a", "b", "c"]
q = {
    k: (0, 0, 0),
    ("X", 1, "a"): (1, 0, 0),
    ("X", 1, "b"): (0, 1, 0),
    ("X", 1, "c"): (0, 0, 1),
}
assert (
    signed(q, k, ns) == 1
    and signed({k: (-v[0], v[1], v[2]) for k, v in q.items()}, k, ns) == -1
)
assert signed({k: (-v[1] + 4, v[0] + 2, v[2] - 3) for k, v in q.items()}, k, ns) == 1
assert signed({**q, ("X", 1, "c"): (1, 1, 0)}, k, ns) == 0

results = {}
refcross = rows(N / "experimental_crosswalk.csv")
refs0 = refcross
ccd = load(N / "ccd_bond_subset.json")
allccd = []
allref = []
comparison = []


def compared(name, deltas, expected):
    assert len(deltas) == expected
    assert all(math.isfinite(v) and v <= TOL for v in deltas), (name, max(deltas))
    comparison.append(
        dict(case=case, table=name, rows=len(deltas), max_abs=max(deltas), outside=0)
    )


for case in "HL":
    folder = N / case
    raw = (folder / "prediction.cif").read_bytes()

    def oldrows(n):
        return rows(folder / ("expected_" + n))

    def fix(n):
        return load(
            folder
            / (
                {
                    "feature_atom_map.json": "atom_map.json",
                    "feature_chirality.json": "chirality.json",
                }[n]
            )
        )

    # gemmi structure API rather than original category dictionary.
    st = gemmi.make_structure_from_block(
        gemmi.cif.read_string(raw.decode()).sole_block()
    )
    assert len(st) == 1
    xyz = {}
    identity = {}
    for chain in st[0]:
        for res in chain:
            for a in res:
                k = (chain.name, res.seqid.num, a.name)
                assert k not in xyz and a.occ == 1 and a.altloc == "\x00"
                xyz[k] = (a.pos.x, a.pos.y, a.pos.z)
                identity[k] = (res.name, a.element.atomic_number)
    amap = fix("feature_atom_map.json")
    assert identity == {key(v): (v["ccd"], v["element"]) for v in amap}
    assert all(math.isfinite(x) for v in xyz.values() for x in v)
    fi = {key(v): v["feature_index"] for v in amap}
    ref = {key(v): v["ref_pos"] for v in amap}
    assert len(set(fi.values())) == len(fi)
    fixed = np.asarray(load(folder / "fixed_ref_pos.json"))
    real = np.asarray(load(folder / "real_ref_pos.json"))
    fr = {k: fixed[i] for k, i in fi.items()}
    rr = {k: real[i] for k, i in fi.items()}

    assert len(amap) == len(xyz) == (374 if case == "H" else 344)
    assert fixed.shape == real.shape == ((384, 3) if case == "H" else (352, 3))
    assert sorted(fi.values()) == list(range(len(xyz)))
    assert all(np.array_equal(fr[k], ref[k]) for k in fi)
    assert np.isfinite(fixed).all() and np.isfinite(real).all()
    assert len({a[:2] for a in xyz}) == (18 if case == "H" else 16)
    # Establish reference direction from independently ordered named chemical neighbors.
    centers = []
    for c, n in sorted({k[:2] for k in xyz}):
        for name, ns in [
            ("C1'", ["O4'", "C2'", "N9" if (c, n, "N9") in xyz else "N1"]),
            ("C2'", ["C1'", "C3'", "O2'"]),
            ("C3'", ["C2'", "C4'", "O3'"]),
            ("C4'", ["C3'", "O4'", "C5'"]),
        ]:
            if all((c, n, a) in xyz for a in [name] + ns):
                centers.append(((c, n, name), ns))
    fs = {
        (v["chain"], v["position"], v["center"]): v
        for v in fix("feature_chirality.json")
    }
    assert set(fs) == {k for k, ns in centers}
    saved = {ast.literal_eval(v["center"]): v for v in oldrows("stereo.csv")}
    sr = []
    for k, ns in centers:
        assert ns == fs[k]["neighbors"]
        expected = fs[k]["expected_sign"]
        d = signed(xyz, k, ns)
        f = signed(fr, k, ns)
        a = signed(rr, k, ns)
        assert expected == int(math.copysign(1, f))
        assert expected == int(saved[k]["expected"]) and saved[k]["ok"] == str(
            d * expected > 0.001
        )
        assert f * expected > 0.001 and a * expected > 0.001
        assert fs[k]["same_ref_space"] and fs[k]["ccd"] == identity[k][0]
        close(f, fs[k]["normalized_det"])
        sr.append(
            dict(
                center=repr(k),
                neighbors=";".join(ns),
                expected=expected,
                output=d,
                fixed=f,
                real=a,
                classification=(
                    "MATCH"
                    if d * expected > 0.001
                    else "INVERTED" if d * expected < -0.001 else "DEGENERATE"
                ),
                saved_delta=abs(d - float(saved[k]["det"])),
            )
        )
    save(case + "_stereo.csv", sr)

    assert (
        len(fs)
        == len(saved)
        == len(oldrows("stereo.csv"))
        == len(fix("feature_chirality.json"))
    )
    compared("stereo", [v["saved_delta"] for v in sr], 63 if case == "H" else 64)
    # Deposited experimental crosswalk coordinates (not raw PDB re-parsing).
    refs = defaultdict(dict)
    for v in refcross:
        if v["case"] == case and v["status"] == "MATCH":
            refs[v["pdb"]][(v["chain"], int(v["position"]), v["atom"])] = tuple(
                float(v[x]) for x in "xyz"
            )
    ref_stats = {
        pdb: sum(signed(q, k, ns) * fs[k]["expected_sign"] > 0.001 for k, ns in centers)
        for pdb, q in refs.items()
    }
    # Independently construct graph from named chemical topology; no distances used to define edges.
    bonds = set()
    for c, n in sorted({k[:2] for k in xyz}):
        pur = (c, n, "N9") in xyz
        paths = [
            "C1' C2' C3' C4' O4' C1'",
            "N1 C2 N3 C4 C5 C6 N1",
            "O5' C5' C4'",
            "C3' O3'",
            "C2' O2'",
            "P OP1",
            "P OP2",
            "P O5'",
            "C1' " + ("N9" if pur else "N1"),
            "C6 O6",
            "C6 N6",
            "C2 N2",
            "C2 O2",
            "C4 O4",
            "C4 N4",
            "C5 C7",
            "C5 C5A",
        ]
        if pur:
            paths.append("C4 N9 C8 N7 C5")
        for path in paths:
            for a, b in itertools.pairwise(path.split()):
                a, b = (c, n, a), (c, n, b)
                if a in xyz and b in xyz:
                    bonds.add(edge(a, b))
        a, b = (c, n, "O3'"), (c, n + 1, "P")
        if a in xyz and b in xyz:
            bonds.add(edge(a, b))
    graph = defaultdict(set)
    for a, b in bonds:
        graph[a].add(b)
        graph[b].add(a)
    assert set(graph) == set(xyz)
    saved_b = {
        edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"])): v
        for v in oldrows("bonds.csv")
    }
    assert set(saved_b) == bonds
    br = []
    for a, b in sorted(bonds):
        d = math.dist(xyz[a], xyz[b])
        rv = math.dist(ref[a], ref[b]) if a[:2] == b[:2] else None
        oldb = saved_b[a, b]
        assert oldb["kind"] == ("intra" if rv is not None else "link") and (
            rv is not None or oldb["ref_distance"] == ""
        )
        br.append(
            dict(
                a=repr(a),
                b=repr(b),
                distance=d,
                ref_distance=rv,
                delta=abs(d - float(oldb["distance"])),
                ref_delta=(
                    abs(rv - float(oldb["ref_distance"])) if rv is not None else None
                ),
            )
        )
    save(case + "_bonds.csv", br)
    saved_a = {
        (
            ast.literal_eval(v["center"]),
            *edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"])),
        ): v
        for v in oldrows("angles.csv")
    }
    ar = []
    for k, ns in sorted(graph.items()):
        for a, b in itertools.combinations(sorted(ns), 2):
            d = angle(xyz, a, k, b)
            rv = angle(ref, a, k, b) if a[:2] == b[:2] == k[:2] else None
            olda = saved_a[k, a, b]
            assert rv is not None or olda["ref_angle"] == ""
            ar.append(
                dict(
                    a=repr(a),
                    center=repr(k),
                    b=repr(b),
                    angle=d,
                    ref_angle=rv,
                    delta=abs(d - float(olda["angle"])),
                    ref_delta=(
                        abs(rv - float(olda["ref_angle"])) if rv is not None else None
                    ),
                )
            )
    assert len(ar) == len(saved_a)
    save(case + "_angles.csv", ar)
    results[case] = {
        "coordinate_sha256": sha(raw),
        "atoms": len(xyz),
        "residues": len({k[:2] for k in xyz}),
        "centers": len(sr),
        "output_match": sum(v["classification"] == "MATCH" for v in sr),
        "output_inverted": sum(v["classification"] == "INVERTED" for v in sr),
        "fixed_match": sum(v["fixed"] * v["expected"] > 0.001 for v in sr),
        "real_match": sum(v["real"] * v["expected"] > 0.001 for v in sr),
        "output_abs_stereo": stats([abs(v["output"]) for v in sr]),
        "experimental_crosswalk_match": ref_stats,
        "stereo_delta": check_delta([v["saved_delta"] for v in sr]),
        "bond_delta": check_delta([v["delta"] for v in br]),
        "bond_ref_delta": check_delta(
            [v["ref_delta"] for v in br if v["ref_delta"] is not None]
        ),
        "angle_delta": check_delta([v["delta"] for v in ar]),
        "angle_ref_delta": check_delta(
            [v["ref_delta"] for v in ar if v["ref_delta"] is not None]
        ),
        "bond_stats": stats([v["distance"] for v in br]),
        "angle_stats": stats([v["angle"] for v in ar]),
        "shortest_bond": min(br, key=lambda v: v["distance"]),
        "terminal_p_bonds": [
            v
            for v in br
            if any(ast.literal_eval(v[a])[1:] == (1, "P") for a in ("a", "b"))
        ],
        "terminal_p_angles": [
            v for v in ar if ast.literal_eval(v["center"])[1:] == (1, "P")
        ],
    }

    assert len(saved_a) == len(oldrows("angles.csv")) and len(saved_b) == len(
        oldrows("bonds.csv")
    )
    compared(
        "bonds",
        [max(x["delta"], x["ref_delta"] or 0) for x in br],
        417 if case == "H" else 382,
    )
    compared(
        "angles",
        [max(x["delta"], x["ref_delta"] or 0) for x in ar],
        645 if case == "H" else 592,
    )
    if case == "L":
        ix = {v["structure_index"]: key(v) for v in amap}
        tb = load(folder / "intra_edges.json")
        assert len(tb) == 368 and bonds == {edge(ix[a], ix[b]) for a, b in tb} | {
            edge((c, n, "O3'"), (c, n + 1, "P")) for c in "MN" for n in range(1, 8)
        }
        Lxyz = xyz
        Lmap = amap
        Lcenters = centers
    residues = sorted({k[:2] for k in xyz})
    el = {key(v): v["element"] for v in amap}
    rd = {key(v): v["ccd"] for v in amap}
    # Cross-check named bond graph against the stored CCD bond table where exact CCD is present.
    for c, n in residues:
        keys = {k for k in xyz if k[:2] == (c, n)}
        code = rd[next(iter(keys))]
        names = {k[2] for k in keys}
        act = {e for e in bonds if e[0] in keys and e[1] in keys}
        if code in ccd:
            d = ccd[code]
            chem = {a["name"] for a in d["atoms"] if a["element"] != "H"}
            expected = {
                edge((c, n, b["atoms"][0]), (c, n, b["atoms"][1]))
                for b in d["bonds"]
                if set(b["atoms"]) <= names
            }
            missing = expected - act
            extra = act - expected
            allccd.append(
                {
                    "case": case,
                    "chain": c,
                    "pos": n,
                    "ccd": code,
                    "status": (
                        "MATCH"
                        if not missing and not extra and names <= chem
                        else "MISMATCH"
                    ),
                    "expected_edges": len(expected),
                    "actual_edges": len(act),
                    "missing_edges": repr(sorted(missing)),
                    "extra_edges": repr(sorted(extra)),
                    "unexpected_atoms": repr(sorted(names - chem)),
                    "absent_ccd_atoms": repr(sorted(chem - names)),
                }
            )
        else:
            allccd.append(
                {
                    "case": case,
                    "chain": c,
                    "pos": n,
                    "ccd": code,
                    "status": "NO_EXACT_CCD_TABLE",
                    "expected_edges": "",
                    "actual_edges": len(act),
                    "missing_edges": "",
                    "extra_edges": "",
                    "unexpected_atoms": "",
                    "absent_ccd_atoms": "",
                }
            )
    # Exclusion and graph-distance class via bounded BFS, separate from geometry.
    radii = {6: 1.70, 7: 1.55, 8: 1.52, 15: 1.80}
    near = {}
    contacts = []
    for a in sorted(xyz):
        distance = {a: 0}
        q = deque([a])
        while q:
            b = q.popleft()
            if distance[b] == 3:
                continue
            for c in graph[b]:
                if c not in distance:
                    distance[c] = distance[b] + 1
                    q.append(c)
        near[a] = distance
    for a, b in itertools.combinations(sorted(xyz), 2):
        sep = near[a].get(b, 4)
        if sep <= 2:
            continue
        d = math.dist(xyz[a], xyz[b])
        ov = radii[el[a]] + radii[el[b]] - d
        if d < 2 or ov > 0:
            contacts.append(
                {
                    "a": repr(a),
                    "b": repr(b),
                    "distance": d,
                    "overlap": ov,
                    "separation": "1-4" if sep == 3 else "other",
                    "interchain": a[0] != b[0],
                }
            )
    old_c = {
        edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"])): v
        for v in oldrows("contacts_vdw.csv")
    }
    assert set(old_c) == {
        edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"])) for v in contacts
    }
    assert all(
        v["separation"]
        == old_c[edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"]))]["separation"]
        and str(v["interchain"])
        == old_c[edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"]))]["interchain"]
        for v in contacts
    )
    dc = [
        abs(
            v["distance"]
            - float(
                old_c[edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"]))][
                    "distance"
                ]
            )
        )
        for v in contacts
    ]
    oc = [
        abs(
            v["overlap"]
            - float(
                old_c[edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"]))][
                    "overlap"
                ]
            )
        )
        for v in contacts
    ]
    save(case + "_contacts.csv", contacts)
    # Independent base-pair contact and ring-plane RMS; fixed definitions, not assessment of pairing accuracy.
    pair = []
    if case == "H":
        for n in range(1, 10):
            a = ("A", n)
            b = ("B", 10 - n)
            names = (
                [("O6", "N4"), ("N1", "N3"), ("N2", "O2")]
                if rd[a + ("C1'",)] in ("G", "GMP")
                else [("N6", "O4"), ("N1", "N3")]
            )
            for x, y in names:
                pair.append(
                    {
                        "a": repr(a + (x,)),
                        "b": repr(b + (y,)),
                        "distance": math.dist(xyz[a + (x,)], xyz[b + (y,)]),
                    }
                )
    else:
        for n in range(1, 9):
            a, b = ("M", n), ("N", 9 - n)
            g, o = (a, b) if rd[a + ("C1'",)] == "0G" else (b, a)
            names = (
                [("O6", "N4"), ("N1", "N3"), ("N2", "O2")]
                if rd[o + ("C1'",)] == "0C"
                else [("O6", "N3"), ("N1", "O2")]
            )
            for x, y in names:
                pair.append(
                    {
                        "a": repr(g + (x,)),
                        "b": repr(o + (y,)),
                        "distance": math.dist(xyz[g + (x,)], xyz[o + (y,)]),
                    }
                )
    old_p = {
        edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"])): float(v["distance"])
        for v in oldrows("base_pairs.csv")
    }
    assert len(pair) == len(old_p) and set(old_p) == {
        edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"])) for v in pair
    }
    save(case + "_pair_distances.csv", pair)
    rings = []
    for c, n in residues:
        for name, atoms in [
            ("sugar", "C1' C2' C3' C4' O4'".split()),
            (
                "full_base",
                "N1 C2 N3 C4 C5 C6".split()
                + (["N9", "C8", "N7"] if (c, n, "N9") in xyz else []),
            ),
        ]:
            q = np.array([xyz[c, n, a] for a in atoms])
            q -= q.mean(axis=0)
            rms = math.sqrt(max(0.0, float(np.linalg.eigvalsh(q.T @ q / len(q))[0])))
            rings.append({"chain": c, "pos": n, "kind": name, "rms": rms})
    old_r = {
        (v["chain"], int(v["pos"]), v["kind"]): float(v["rms"])
        for v in oldrows("rings.csv")
    }
    assert len(rings) == len(old_r)
    save(case + "_rings.csv", rings)
    refs = defaultdict(dict)
    for v in refs0:
        if v["case"] == case and v["status"] == "MATCH":
            refs[v["pdb"]][(v["chain"], int(v["position"]), v["atom"])] = tuple(
                float(v[x]) for x in "xyz"
            )
    if case == "H":
        assert all(set(xyz) == set(q) for q in refs.values())
    else:
        assert all(
            set(xyz) - set(q) == {(c, 1, n) for c in "MN" for n in ["P", "OP1", "OP2"]}
            and set(q) <= set(xyz)
            for q in refs.values()
        )

    assert (
        len(old_c) == len(oldrows("contacts_vdw.csv"))
        and len(old_r) == len(oldrows("rings.csv"))
        and len(old_p) == len(oldrows("base_pairs.csv"))
    )
    if case == "L":
        for v in oldrows("base_pairs.csv"):
            assert v["kind"] == "G" + rd[ast.literal_eval(v["b"])][1]
    assert len(refs) == (4 if case == "H" else 6) and all(
        n == len(centers) for n in ref_stats.values()
    )
    conf = load(folder / "confidence.json")
    arrays = {}
    for n in ["plddt", "pae", "pde"]:
        with np.load(folder / (n + ".npz"), allow_pickle=False) as archive:
            assert archive.files == [n]
            q = archive[n]
        assert (
            q.dtype == np.float32
            and np.isfinite(q).all()
            and q.shape
            == ((len(residues),) if n == "plddt" else (len(residues), len(residues)))
        )
        if n == "plddt":
            pl = q
            close(pl.mean(), conf["complex_plddt"])
            continue
        arrays[n] = {
            "shape": list(q.shape),
            "min": float(q.min()),
            "max": float(q.max()),
            "source": "post hoc recovered" if case == "H" else "original pilot export",
        }
    summary = load(folder / "expected_summary.json")
    assert (
        sha(raw) == summary["coordinate_sha256"]
        and summary["stereo_pass"] == results[case]["output_match"]
    )
    compare(results[case]["bond_stats"], summary["bond"])
    compare(results[case]["angle_stats"], summary["angles"])
    # Coordinate stereochemistry against an archived D input fixture.
    stereo = local_rows(case + "_stereo.csv")
    for pdb, q in refs.items():
        for row in stereo:
            k = ast.literal_eval(row["center"])
            ns = row["neighbors"].split(";")
            vs = [vec(q[k[:2] + (n,)], q[k]) for n in ns]
            d = float(
                vs[0]
                @ np.cross(vs[1], vs[2])
                / math.prod(np.linalg.norm(v) for v in vs)
            )
            allref.append(
                {
                    "case": case,
                    "pdb": pdb,
                    "center": repr(k),
                    "det": d,
                    "expected": row["expected"],
                    "match": d * int(row["expected"]) > 0.001,
                }
            )
    rec = {
        "nonbonded_rows": len(contacts),
        "nonbonded_distance_delta": dcheck(dc),
        "nonbonded_overlap_delta": dcheck(oc),
        "contacts_lt2": sum(v["distance"] < 2 for v in contacts),
        "overlap_gt04": {
            k: sum(v["separation"] == k and v["overlap"] > 0.4 for v in contacts)
            for k in ["1-4", "other"]
        },
        "pair_distance": stats([v["distance"] for v in pair]),
        "pair_delta": dcheck(
            [
                abs(
                    v["distance"]
                    - old_p[edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"]))]
                )
                for v in pair
            ]
        ),
        "ring_delta": dcheck(
            [abs(v["rms"] - old_r[v["chain"], v["pos"], v["kind"]]) for v in rings]
        ),
        "common_atoms": {pdb: len(q) for pdb, q in refs.items()},
        "confidence": conf,
        "plddt_array_mean_float64": float(pl.astype(float).mean()),
        "plddt_array_mean_float32": float(pl.mean()),
        "plddt_json_delta_float64": abs(
            float(pl.astype(float).mean()) - conf["complex_plddt"]
        ),
        "arrays": arrays,
        "links": stats([math.dist(xyz[a], xyz[b]) for a, b in bonds if a[:2] != b[:2]]),
    }
    if case == "H":
        pooled = {}
        vals = []
        for metric in ["P_OP2", "P_O5_C5"]:
            by = defaultdict(list)
            for c, n in residues:
                if n == 1:
                    continue
                for name, q in [
                    ("pred", xyz),
                    ("fixed_monomer", ref),
                    *[(pdb, q) for pdb, q in refs.items()],
                ]:
                    v = (
                        math.dist(q[c, n, "P"], q[c, n, "OP2"])
                        if metric == "P_OP2"
                        else angle(q, (c, n, "P"), (c, n, "O5'"), (c, n, "C5'"))
                    )
                    group = (
                        name
                        if name in ["pred", "fixed_monomer"]
                        else "pooled_experimental"
                    )
                    by[group].append(v)
                    vals.append(
                        {
                            "metric": metric,
                            "chain": c,
                            "position": n,
                            "source": name,
                            "value": v,
                        }
                    )
            pooled[metric] = {k: stats(v) for k, v in by.items()}
            oldpool = summary["pooled_geometry"][metric]
            assert all(
                abs(pooled[metric][k][m] - oldpool[k][m]) < 1e-9
                for k in by
                for m in ["min", "max", "median", "n"]
            )
        rec["pooled_geometry"] = pooled
        save("H_pooled_geometry.csv", vals)
    else:

        dm = load(N / "D/atom_map.json")
        df = {"ref_pos": np.asarray(load(N / "D/ref_pos.json"))}
        dkeys = {key(v): v["feature_index"] for v in dm}
        lm = fi
        mapping = rows(N / "D/mirror_map.csv")
        assert len(dkeys) == len(dm) == len(mapping) == 344 and set(dkeys) == set(
            lm
        ) == {(v["chain"], int(v["position"]), v["atom"]) for v in mapping}
        assert all(
            dkeys[v["chain"], int(v["position"]), v["atom"]] == int(v["D_feature"])
            and lm[v["chain"], int(v["position"]), v["atom"]] == int(v["L_feature"])
            for v in mapping
        )
        dq = {k: df["ref_pos"][i] for k, i in dkeys.items()}
        assert all(np.array_equal(v["ref_pos"], dq[key(v)]) for v in dm)
        ds = []
        for row in stereo:
            k = ast.literal_eval(row["center"])
            vs = [vec(dq[k[:2] + (n,)], dq[k]) for n in row["neighbors"].split(";")]
            d = float(
                vs[0]
                @ np.cross(vs[1], vs[2])
                / math.prod(np.linalg.norm(v) for v in vs)
            )
            ds.append(
                {
                    "center": repr(k),
                    "D_fixture_det": d,
                    "L_expected_sign": int(row["expected"]),
                    "L_output_det": float(row["output"]),
                    "D_vs_L_input_opposite": d * int(row["expected"]) < -0.001,
                    "D_vs_L_output_same": d * float(row["output"]) > 0,
                }
            )
        save("L_D_fixture_sign_comparison.csv", ds)
        rec["D_fixture_comparison"] = {
            "n": len(ds),
            "D_vs_L_input_opposite": sum(v["D_vs_L_input_opposite"] for v in ds),
            "D_vs_L_output_same": sum(v["D_vs_L_output_same"] for v in ds),
            "D_L_atom_map_entries": len(mapping),
            "D_prediction_performed": False,
        }
        # Compare both input determinants to the historical table.
        saved = {ast.literal_eval(v["center"]): v for v in oldrows("input_stereo.csv")}
        rec["input_stereo_fixed_delta"] = dcheck(
            [
                abs(
                    float(v["fixed"])
                    - float(saved[ast.literal_eval(v["center"])]["fixed"])
                )
                for v in stereo
            ]
        )
        rec["input_stereo_real_delta"] = dcheck(
            [
                abs(
                    float(v["real"])
                    - float(saved[ast.literal_eval(v["center"])]["real"])
                )
                for v in stereo
            ]
        )

        assert len(saved) == len(oldrows("input_stereo.csv")) == 64
        assert all(
            int(saved[ast.literal_eval(v["center"])]["expected"]) == int(v["expected"])
            for v in stereo
        )
        assert len(ds) == 64 and all(
            v["D_vs_L_input_opposite"] and v["D_vs_L_output_same"] for v in ds
        )
        for x, y in zip(ds, rows(N / "D/expected_signs.csv"), strict=True):
            for col, val in x.items():
                if col in ["D_fixture_det", "L_output_det"]:
                    close(val, y[col])
                else:
                    assert str(val) == y[col]
        compared(
            "input_stereo",
            [
                max(
                    abs(
                        float(v[fld]) - float(saved[ast.literal_eval(v["center"])][fld])
                    )
                    for fld in ("fixed", "real")
                )
                for v in stereo
            ],
            64,
        )
    compared(
        "nonbonded",
        [max(x, y) for x, y in zip(dc, oc, strict=True)],
        328 if case == "H" else 306,
    )
    compared(
        "base_pairs",
        [
            abs(
                v["distance"]
                - old_p[edge(ast.literal_eval(v["a"]), ast.literal_eval(v["b"]))]
            )
            for v in pair
        ],
        22,
    )
    compared(
        "ring_RMS",
        [abs(v["rms"] - old_r[v["chain"], v["pos"], v["kind"]]) for v in rings],
        36 if case == "H" else 32,
    )
    compare(rec["pair_distance"], summary["pair_distances"])
    for kind in ["sugar", "full_base"]:
        compare(
            stats([row["rms"] for row in rings if row["kind"] == kind]),
            summary["rings"][kind],
        )
    compare(rec["common_atoms"], summary["common_atom_counts"])
    compare(rec["links"], summary["links"])
    compare(rec["overlap_gt04"], summary["overlap_gt04"])
    assert rec["contacts_lt2"] == summary["contacts_lt2"] == 0
    if case == "H":
        assert (
            rec["links"]["n"] == 16
            and rec["links"]["min"] >= 1.3
            and rec["links"]["max"] <= 1.9
        )
        assert (
            rec["overlap_gt04"] == {"1-4": 74, "other": 0}
            and results["H"]["output_match"] == 63
        )
    else:
        assert (
            rec["overlap_gt04"] == {"1-4": 78, "other": 1}
            and results["L"]["output_inverted"] == 64
        )
    results[case]["additional"] = rec
save("CCD_graph_crosscheck.csv", allccd)
save("experimental_reference_stereo.csv", allref)
assert len(allref) == 636 and all(v["match"] for v in allref)
assert rows(N / "ccd_comparison.csv") == local_rows("CCD_graph_crosscheck.csv")
assert [
    sum(x["case"] == c and x["status"] == "MATCH" for x in allccd) for c in "HL"
] == [6, 16]
assert len(allccd) == 34 and not any(x["status"] == "MISMATCH" for x in allccd)
coverage = rows(ROOT / "data/coordinate_coverage.csv")
assert {
    (x["case"], x["table"], int(x["rows"]))
    for x in coverage
    if x["outside_abs_1e_9"] == "0"
} == {(x["case"], x["table"], x["rows"]) for x in comparison}
assert len(comparison) == 13 and sum(x["rows"] for x in comparison) == 2973
save("comparison.csv", comparison)
results["coverage"] = comparison
results["max_abs"] = max(x["max_abs"] for x in comparison)
# Pinned target features. Test center and unordered neighbor identities, then evaluate
# in the official order. Archived outputs are used only for comparison.
f = {
    k: np.asarray(
        v,
        dtype=(
            np.float32
            if k in ("ref_pos", "rdkit_lower_bounds", "rdkit_upper_bounds")
            else None
        ),
    )
    for k, v in load(N / "L/potential_arrays.json").items()
}
assert np.array_equal(f["ref_pos"], load(N / "L/real_ref_pos.json"))
assert all(f["ref_space_uid"][v["feature_index"]] == v["ref_space_uid"] for v in Lmap)
ix = f["chiral_atom_index"].T
orient = np.where(f["chiral_atom_orientations"], 1, -1)
coord = f["ref_pos"].astype(float)
coord[:, 0] += f["ref_space_uid"] * 20
mir = coord.copy()
mir[:, 0] *= -1
idxkey = {v["feature_index"]: key(v) for v in Lmap}
expected_center = {k: set(k[:2] + (n,) for n in ns) for k, ns in Lcenters}
assert len(ix) == 64 and {idxkey[int(i[3])] for i in ix} == set(expected_center)
for i in ix:
    assert {idxkey[int(j)] for j in i[:3]} == expected_center[idxkey[int(i[3])]]


def phi(q, i):
    a, b, c, d = [q[j] for j in i]
    u, v, w = sub(a, b), sub(c, b), sub(c, d)
    n, m = cross(u, v), cross(v, w)
    return math.atan2(dot(v, cross(n, m)) / norm(v), dot(n, m))


def energy(q):
    return math.fsum(max(0, 0.52360 - s * phi(q, i)) for i, s in zip(ix, orient))


# Compare saved input to actual output via same official constraint convention, no inference.
outcoord = coord.copy()
for i, k in idxkey.items():
    outcoord[i] = Lxyz[k]
pr = [
    dict(
        center=repr(idxkey[int(i[3])]),
        indices=",".join(map(str, i)),
        orientation=int(s),
        reference_phi=phi(coord, i),
        mirror_phi=phi(mir, i),
        output_phi=phi(outcoord, i),
        reference_margin=s * phi(coord, i) - 0.52360,
        mirror_margin=s * phi(mir, i) - 0.52360,
        output_margin=s * phi(outcoord, i) - 0.52360,
    )
    for i, s in zip(ix, orient)
]
save("official_chiral_constraints.csv", pr)
for a, b in zip(pr, rows(N / "L/expected_constraints.csv"), strict=True):
    for key, val in a.items():
        if key in ["center", "indices", "orientation"]:
            assert str(val) == b[key]
        else:
            close(val, b[key])
ids = {
    v["name"]: v["feature_index"]
    for v in Lmap
    if v["chain"] == "N" and v["position"] == 1
}
i, j = ids["P"], ids["OP2"]
sel = [k for k, pair in enumerate(f["rdkit_bounds_index"].T) if set(pair) == {i, j}]
(k,) = sel
assert f["rdkit_bounds_bond_mask"][k] and not f["rdkit_bounds_angle_mask"][k]

assert (i, j) == (175, 177)
lo = float(f["rdkit_lower_bounds"][k]) * 0.875
hi = min(float(f["rdkit_upper_bounds"][k]) * 1.125, 0.35 + (1.95 + 1.55) / 2)
target = load(ROOT / "data/potential_reference.json")
saved = load(E / "potential_linux.json")
assert saved["results"] == load(E / "potential_windows.json")["results"]
actual = math.dist(Lxyz["N", 1, "P"], Lxyz["N", 1, "OP2"])
obs = dict(
    reference_satisfied=sum(v["reference_margin"] >= 0 for v in pr),
    mirror_violations=sum(v["mirror_margin"] < 0 for v in pr),
    output_violations=sum(v["output_margin"] < 0 for v in pr),
    indices=[i, j],
    actual_cif_distance=actual,
    effective_bounds=[lo, hi],
    raw_bounds=[float(f["rdkit_lower_bounds"][k]), float(f["rdkit_upper_bounds"][k])],
)
compare(obs, {k: target[k] for k in obs})
assert (
    obs["reference_satisfied"]
    == obs["mirror_violations"]
    == obs["output_violations"]
    == 64
)
for value, s in zip([lo, hi], saved["effective_bounds"], strict=True):
    close(value, s, 1e-7)
results["target"] = obs

if args.v3:
    # independent full finite-difference gradient on active indices; directional derivative check at separate step.
    g = np.zeros_like(mir)
    h = 1e-5
    for atom_index in sorted(set(ix.ravel())):
        for a in range(3):
            q = mir.copy()
            q[atom_index, a] += h
            ep = energy(q)
            q[atom_index, a] -= 2 * h
            em = energy(q)
            g[atom_index, a] = (ep - em) / (2 * h)
    gn = float(np.linalg.norm(g))
    direction = -g / gn
    eps = 0.002
    fd = (energy(mir + eps * direction) - energy(mir - eps * direction)) / (2 * eps)
    # Match archived float32 artificial coordinate construction; separate from actual CIF.
    x = f["ref_pos"].copy()
    x[:, 0] += f["ref_space_uid"].astype(np.float32) * 20
    y = x.copy()
    y[j] = y[i] + np.array([0.626991, 0, 0], np.float32)
    d = math.dist(y[i], y[j])
    E = lambda q: max(0, lo - math.dist(q[i], q[j]), math.dist(q[i], q[j]) - hi)
    gb = np.zeros_like(coord)
    u = np.array(sub(y[j], y[i])) / d
    gb[i] = u
    gb[j] = -u
    db = -gb / np.linalg.norm(gb)
    fd_b = (E(y + eps * db) - E(y - eps * db)) / (2 * eps)
    results["potential"] = {
        "reference_satisfied": sum(v["reference_margin"] >= 0 for v in pr),
        "mirror_violations": sum(v["mirror_margin"] < 0 for v in pr),
        "output_violations": sum(v["output_margin"] < 0 for v in pr),
        "reference_penalty": energy(coord),
        "mirror_penalty": energy(mir),
        "saved_mirror_penalty": saved["results"][1]["energy"][0],
        "mirror_fd_gradient_norm": gn,
        "saved_gradient_norm": saved["results"][1]["gradient_norm"],
        "mirror_directional_fd": fd,
        "mirror_descent_energy": energy(mir + eps * direction),
        "indices": [int(i), int(j)],
        "raw_bounds": [
            float(f["rdkit_lower_bounds"][k]),
            float(f["rdkit_upper_bounds"][k]),
        ],
        "effective_bounds": [lo, hi],
        "saved_bounds": saved["effective_bounds"],
        "artificial_distance": d,
        "actual_cif_distance": math.dist(Lxyz["N", 1, "P"], Lxyz["N", 1, "OP2"]),
        "isolated_penalty": E(y),
        "isolated_gradient_norm": float(np.linalg.norm(gb)),
        "isolated_directional_fd": fd_b,
        "isolated_descent_distance": math.dist((y + eps * db)[i], (y + eps * db)[j]),
        "saved_isolated_penalty": saved["results"][3]["energy"][0],
    }

    v = results["potential"]
    compare(v, target)
    assert energy(coord) == 0 and energy(mir) > v["mirror_descent_energy"] > 0
    assert (
        d == saved["actual_synthetic_distance"]
        and d != actual
        and v["isolated_descent_distance"] > d
    )
    close(v["mirror_penalty"], saved["results"][1]["energy"][0], 1e-5)
    close(gn, saved["results"][1]["gradient_norm"], 1e-5)
    close(v["isolated_penalty"], saved["results"][3]["energy"][0], 1e-7)
    close(v["isolated_gradient_norm"], saved["results"][3]["gradient_norm"], 1e-7)
    for rec, slope, scale in [
        (saved["results"][1], fd, gn),
        (saved["results"][3], fd_b, v["isolated_gradient_norm"]),
    ]:
        assert (
            slope < 0
            and rec["fd"] < 0
            and abs(slope + scale) / scale < 0.03
            and abs(rec["fd"] - slope) / scale < 0.03
        )
        assert abs(rec["fd"] - rec["analytic"]) / abs(rec["analytic"]) < 0.03
results["status"] = "PASS"
results["level"] = "V2 + V3" if args.v3 else "V2"
(OUT / "results.json").write_text(
    json.dumps(results, indent=2, default=lambda x: x.item(), allow_nan=False) + "\n",
    encoding="utf-8",
)
print(
    json.dumps(
        dict(
            level=results["level"],
            status="PASS",
            tables=13,
            rows=2973,
            outside=0,
            max_abs=results["max_abs"],
            target=obs,
            controls=results.get("potential"),
        ),
        default=lambda x: x.item(),
        allow_nan=False,
    )
)
