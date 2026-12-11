"""Offline, read-only saved-record verification. No historical experiment runs.

MIT License, Copyright (c) 2026 Sho Miyazaki; see ../LICENSE.
Python 3.10+; standard library only. Output is JSON on stdout.
"""

import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CHECKS = []


def check(name, condition, scope="public bytes / saved-record consistency"):
    CHECKS.append(
        {"check": name, "status": "PASS" if condition else "FAIL", "scope": scope}
    )


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def events(name):
    return [
        json.loads(l)
        for l in (ROOT / name).read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def visible_files():
    return {
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*")
        if p.is_file()
        and not any(x in (".git", "__pycache__") for x in p.relative_to(ROOT).parts)
        and p.suffix != ".pyc"
    }


def verify():
    listed = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        h, n = line.split("  ", 1)
        if n in listed or re.fullmatch("[0-9a-f]{64}", h) is None:
            raise ValueError("Invalid or duplicate checksum entry")
        p = (ROOT / n).resolve()
        if ROOT not in p.parents:
            raise ValueError("Checksum path escapes root")
        listed[n] = h
    check(
        "checksum exact coverage", set(listed) == visible_files() - {"SHA256SUMS.txt"}
    )
    check(
        "checksum byte identity",
        all((ROOT / n).is_file() and digest(ROOT / n) == h for n, h in listed.items()),
    )
    mf = rows("docs/EVIDENCE_MANIFEST.csv")
    check(
        "manifest public hashes",
        all(
            (ROOT / m["public_path"]).is_file()
            and digest(ROOT / m["public_path"]) == m["public_sha256"]
            for m in mf
        ),
    )
    check(
        "manifest exact evidence coverage",
        {m["public_path"] for m in mf}
        == {
            p
            for p in visible_files()
            if p.startswith("evidence/") and not p.startswith("evidence/nucleic_acid/")
        },
    )
    cross = rows("data/table3_claim_evidence_crosswalk.csv")
    check(
        "ten claim records",
        {x["claim_id"] for x in cross} == {f"CD{i:02d}" for i in range(1, 11)},
    )
    check(
        "claim links resolve",
        all(
            (ROOT / p).exists()
            for c in cross
            for p in c["public_evidence_path"].split(";")
        ),
    )
    check(
        "each claim has selected source identity",
        all(any(c["claim_id"] in m["claim_ids"].split(";") for m in mf) for c in cross),
    )

    projection = rows("data/memory_samples_curated.csv")
    table = rows("data/execution_summary.csv")
    expected = load("verification/expected_results.json")
    check(
        "expected execution table rows",
        [dict(x) for x in table]
        == [{k: str(v) for k, v in r.items()} for r in expected["executions"]],
    )
    for run, n, last_t, commit, avail, rss, private in [
        ("standard", 271, 46.75, 0.45690, 2.22477, 8515.270, 10881.168),
        ("chunking", 305, 53.0, 0.38760, 1.87646, 8678.559, 10875.980),
    ]:
        mem = load(f"evidence/cpu_run_records/{run}_memory.json")
        report = load(f"evidence/cpu_run_records/{run}_report.json")
        cfg = load(f"evidence/cpu_run_records/{run}_config.json")
        data = [x for x in projection if x["execution"] == run]
        check(
            run + " sample count",
            len(mem) == len(data) == n == report["monitor_samples"],
        )
        check(
            run + " sample time order",
            all(a["elapsed_s"] < b["elapsed_s"] for a, b in zip(mem, mem[1:])),
        )
        fields = {
            "elapsed_s": "elapsed_s",
            "stage": "stage",
            "system_commit_headroom_gib": "commit_headroom_gib",
            "available_physical_ram_gib": "available_gib",
        }
        match = all(
            all(str(s[mk]) == d[dk] for dk, mk in fields.items())
            and d["sample_index"] == str(i)
            and d["process_tree_rss_mib"] == str(s["tree"]["rss_sum_mib"])
            and d["process_tree_private_bytes_mib"] == str(s["tree"]["private_sum_mib"])
            for i, (s, d) in enumerate(zip(mem, data))
        )
        check(run + " all sample CSV projections", match)
        numeric_sums = all(
            abs(
                sum(Decimal(str(p["rss_mib"])) for p in s["tree"]["processes"])
                - Decimal(str(s["tree"]["rss_sum_mib"]))
            )
            <= Decimal(".002")
            and abs(
                sum(Decimal(str(p["private_mib"])) for p in s["tree"]["processes"])
                - Decimal(str(s["tree"]["private_sum_mib"]))
            )
            <= Decimal(".002")
            for s in mem
        )
        check(
            run + " process tree numeric sums (rounding tolerance 0.002 MiB)",
            numeric_sums,
        )
        last = mem[-1]
        check(
            run + " terminal values",
            (
                last["elapsed_s"],
                last["commit_headroom_gib"],
                last["available_gib"],
                last["tree"]["rss_sum_mib"],
                last["tree"]["private_sum_mib"],
            )
            == (last_t, commit, avail, rss, private),
        )
        check(
            run + " first sampled commit STOP breach",
            [i for i, s in enumerate(mem) if s["commit_headroom_gib"] < 2] == [n - 1],
        )
        check(
            run + " MEMORY_STOP and no success",
            report["reason"] == "MEMORY_STOP"
            and report["prediction_success"] is False
            and report["output_qc_status"] == "NOT_RUN"
            and "TRAINER_PREDICT_RETURNED"
            not in [x["event"] for x in report["events"]],
            "historical report inspection; no original-PC output census",
        )
        check(
            run + " polling guard not hard cap",
            report["memory_guard_os_hard_limit"] is False,
        )
        check(
            run + " frozen config",
            all(
                cfg[k] == v
                for k, v in {
                    "precision": "32-true",
                    "seed": 101,
                    "sampling_steps": 200,
                    "recycling_steps": 3,
                    "diffusion_samples": 1,
                    "step_scale": 1.5,
                    "msa_cap": 4096,
                }.items()
            ),
        )
        st = next(t for t in table if t["execution"] == run)
        check(
            run + " summary against records",
            int(st["monitor_samples"]) == len(mem)
            and float(st["gate_b_commit_headroom_gib"])
            == report["gate_b"]["commit_headroom_gib"]
            and float(st["terminal_commit_headroom_gib"]) == last["commit_headroom_gib"]
            and st["stop_event_elapsed_s"] == "NOT_RECORDED",
        )
    env = load("data/frozen_environment.json")
    msa = load("evidence/cpu_run_records/msa_dataset_qc.json")
    rescue = load("evidence/cpu_run_records/msa_rescue_qc.json")
    check(
        "MSA shape and denominators",
        msa["real_dataset"]["seed_a"]["msa"]["shape"]
        == env["combined_prediction_dataset_msa_shape"]
        == [6634, 263]
        and rescue["chains"]["A"]["raw_rows"] == 8116
        and rescue["chains"]["B"]["raw_rows"] == 7149
        and env["per_chain_preprocessing_cap"] == 4096
        and next(c for c in msa["caps"] if c["cap"] == 4096)["fully_paired_rows"]
        == env["fully_paired_rows"]
        == 2539,
    )

    isolated = rows("data/isolated_test_summary.csv")
    child_paths = sorted(
        (ROOT / "evidence/isolated_operator_tests/step3").glob("*.json")
    )
    child = [json.loads(p.read_text(encoding="utf-8")) for p in child_paths]
    check(
        "Step 3 saved child records",
        len(child) == 16
        and all(
            j["status"] == "COMPLETE"
            and j["checkpoint_loaded"] is False
            and j["predict_called"] is False
            and j["check"] == 0
            for j in child
        ),
    )
    check(
        "Step 3 summary end RSS",
        [
            float(x["rss_end_mib"])
            for x in isolated
            if x["test_level"] == "Step 3 isolated operator"
        ]
        == [j["rss_end_mib"] for j in child],
    )
    check(
        "Step 3 no claimed operator peak",
        all("peak_sampled_rss_mib" not in j for j in child),
    )
    step = load("evidence/isolated_operator_tests/step4_results.json")
    check(
        "Step 4 six saved numeric flags",
        len(step["numerics"]) == 6
        and all(
            all(
                j[k] is True
                for k in [
                    "shape_equal",
                    "finite",
                    "allclose_1e-5",
                    "rng_std_unchanged",
                    "rng_chunk_unchanged",
                ]
            )
            for j in step["numerics"]
        )
        and step["checkpoint_loaded"] is False
        and step["prediction_performed"] is False,
        "saved flags only; no tensor numerical rerun",
    )
    probes = step["patch_integration"]["probes"]
    check(
        "Step 4 three saved probes",
        len(probes) == 3
        and all(j["pass"] for j in probes)
        and [j["token_count"] for j in probes] == [64, 263, 385]
        and probes[1]["capture"]["chunk_transition_msa"] == 32
        and probes[1]["capture"]["chunk_outer_product"] == 4,
    )
    check(
        "Step 4 summary matches stored max_abs",
        [
            float(x["max_abs"])
            for x in isolated
            if x["test_level"] == "Step 4 test-only weights"
        ]
        == [j["max_abs"] for j in step["numerics"]],
    )
    chunk = load("evidence/cpu_run_records/chunking_report.json")
    names = [x["event"] for x in chunk["events"]]
    check(
        "adapter applied before recorded model load",
        names.index("CHUNK_PATCH_APPLIED")
        < names.index("MODEL_LOADED_WAITING_FOR_GATE_B"),
    )

    trace = events("evidence/diagnostic_tests/synthetic_events.jsonl")
    stack = []
    balanced = True
    for t in trace:
        if t["phase"] == "enter":
            stack.append(t["name"])
        if t["phase"] == "exit":
            if not stack or stack.pop() != t["name"]:
                balanced = False
    check(
        "synthetic completed event contract",
        len(trace) == 26
        and [x["seq"] for x in trace] == list(range(26))
        and trace[-1]["name"] == "TRACE_COMPLETE"
        and balanced
        and not stack
        and sum(x["name"] == "MSAModule" and x["phase"] == "enter" for x in trace) == 4
        and sum(
            x["name"] == "PairformerModule" and x["phase"] == "enter" for x in trace
        )
        == 4,
        "synthetic saved trace; no real-model event claim",
    )
    exc = events("evidence/diagnostic_tests/exception_events.jsonl")
    abrupt = events("evidence/diagnostic_tests/abrupt_trace.jsonl")
    check(
        "incomplete traces not success",
        exc[-1]["name"] == "TRACE_INCOMPLETE"
        and all(x["name"] != "TRACE_COMPLETE" for x in exc + abrupt)
        and len(abrupt) == 1
        and abrupt[0]["phase"] == "enter",
    )

    final = load("evidence/diagnostic_tests/s3_final_summary.json")
    expected_last = {
        "normal": ("NORMAL_COMPLETE", 0),
        "overlimit": ("MEMORY_ERROR_OBSERVED", 42),
        "exception": ("WORKER_EXCEPTION", 1),
        "unlimited": ("NORMAL_COMPLETE", 0),
    }
    for case, (last, code) in expected_last.items():
        c = final["cases"][case]
        log = events(f"evidence/diagnostic_tests/s3_final/{case}/events.jsonl")
        done = load(f"evidence/diagnostic_tests/s3_final/{case}/completed.json")
        setup = load(f"evidence/diagnostic_tests/s3_final/{case}/setup.json")
        check(
            "final S3 " + case + " event/exit/readback",
            c["pass"]
            and c["last_event"] == log[-1]["event"] == last
            and c["completed"]["worker_exitcode"] == done["worker_exitcode"] == code
            and c["setup"] == setup
            and c["completed"] == done
            and setup["membership_confirmed"]
            and setup["assignment_before_resume"],
            "historical Windows small-worker record only",
        )
    check(
        "final S3 96 MiB cap",
        all(
            final["cases"][x]["setup"]["cap_bytes"] == 100663296
            and final["cases"][x]["setup"]["readback"]["job_memory_limit_bytes"]
            == 100663296
            for x in ["normal", "overlimit", "exception", "parent_kill"]
        ),
    )
    peak = final["cases"]["overlimit"]["completed"]["readback_after"][
        "peak_job_memory_used_bytes"
    ]
    check("overlimit counter caveat preserved", peak == 101978112 and peak > 100663296)
    check(
        "final S3 parent cleanup observation",
        final["cases"]["parent_kill"]["child_gone_after_parent_kill"] is True
        and final["cases"]["parent_kill"]["controller_exit"] == 1,
        "saved assertion; not dynamically re-executed",
    )
    old = load("evidence/diagnostic_tests/s3_superseded_summary.json")
    check(
        "old S3 contradiction retained",
        all(
            old["cases"][x]["pass"]
            and old["cases"][x]["last_event"] == "WORKER_EXCEPTION"
            and old["cases"][x]["completed"]["worker_exitcode"] == 0
            for x in ["normal", "unlimited"]
        ),
    )
    check(
        "Step 6 contradictory child exit retained",
        load("evidence/diagnostic_tests/step6_job_summary.json")["results"]["normal"][
            "pass"
        ]
        and load("evidence/diagnostic_tests/step6_normal_parent_done.json")[
            "child_exitcode"
        ]
        == 1,
    )
    check(
        "B1 final saved decision",
        load("evidence/stop_decisions/b1_decision.json")["decision"]
        == "NO_GO_TO_B2_UNDER_FIXED_STOP_RULE",
        "decision inspection; not universal infeasibility proof",
    )
    fig = load("figures/figure1_states.json")
    check(
        "figure state boundaries",
        fig["real_inference"]["standard"]
        == fig["real_inference"]["official_chunking"]
        == "MEMORY_STOP"
        and fig["real_model_stage_diagnostics"] == "NOT RUN"
        and fig["final_decision"] == "NO-GO / research STOP"
        and fig["campaign"] == expected["campaign"] == "November 263-token campaign"
        and fig["isolated_tests"]["step3_cases"] == len(child)
        and fig["isolated_tests"]["step4_numeric_checks"] == len(step["numerics"])
        and fig["isolated_tests"]["step4_branch_probes"] == len(probes)
        and fig["windows_small_workers"]["cap_bytes"] == 100663296,
    )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    check(
        "README twelve main sections", len(re.findall(r"^## \d+\.", readme, re.M)) == 12
    )
    broken = []
    for md in ROOT.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if link.startswith(("https://", "http://", "#", "mailto:")):
                continue
            if not (md.parent / link.split("#", 1)[0]).exists():
                broken.append(str(md.relative_to(ROOT)) + ":" + link)
    check("Markdown relative file links", not broken)
    check(
        "figure source uses samples without interpolated lines",
        "ax.scatter(xx,yy"
        in (ROOT / "figures/make_figures.py").read_text(encoding="utf-8")
        and "ax.plot(xx,yy"
        not in (ROOT / "figures/make_figures.py").read_text(encoding="utf-8"),
        "static source/data consistency; no independent pixel regeneration",
    )

    integrated()


def git_tree(files):
    """Reconstruct tree hashes from the original blob list. No Git checkout needed."""
    groups = {}
    nodes = []
    for path, sha in files.items():
        if "/" in path:
            folder, name = path.split("/", 1)
            groups.setdefault(folder, {})[name] = sha
        else:
            nodes.append((path, b"100644", bytes.fromhex(sha)))
    for folder, group in groups.items():
        nodes.append((folder, b"40000", git_tree(group)))
    body = b"".join(
        mode + b" " + name.encode() + b"\0" + oid
        for name, mode, oid in sorted(
            nodes, key=lambda r: r[0] + ("/" if r[1] == b"40000" else "")
        )
    )
    return hashlib.sha1(b"tree " + str(len(body)).encode() + b"\0" + body).digest()


def integrated():
    def text(name):
        return (ROOT / name).read_text(encoding="utf-8")

    def okhex(v):
        return re.fullmatch("[0-9a-f]{64}", v) is not None

    files = {
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(ROOT).parts
    }
    check(
        "no symlinks or ignored generated files",
        files == visible_files()
        and not any(
            f.is_symlink()
            for f in ROOT.rglob("*")
            if ".git" not in f.relative_to(ROOT).parts
        ),
    )
    old = rows("docs/NOVEMBER_INVENTORY.csv")
    check(
        "historical blob inventory reconstructs fixed tree",
        len(old) == 90 == len({x["path"] for x in old})
        and all(x["mode"] == "100644" for x in old)
        and git_tree({x["path"]: x["git_blob"] for x in old}).hex()
        == "68196064941d53a098a158a7aaf1f3970eddf3cc",
        "historical IDs, full source bytes available from prior archive",
    )
    check(
        "retained November bytes and explicit revision list",
        all(
            x["path"] in files
            and (
                x["revision"] != "Exact member bytes"
                or digest(ROOT / x["path"]) == x["sha256"]
            )
            for x in old
        ),
    )
    for run, value in [("standard", 5.39563), ("chunking", 5.25620)]:
        sample = next(
            s
            for s in load("evidence/cpu_run_records/" + run + "_memory.json")
            if s["stage"] == "GATE_B_PASS"
        )
        check(
            run + " separate monitor snapshot", sample["commit_headroom_gib"] == value
        )
    pr = rows("docs/PUBLIC_PROVENANCE.csv")
    check(
        "provenance exact coverage",
        {v["public_path"] for v in pr}
        == files - {"SHA256SUMS.txt", "docs/PUBLIC_PROVENANCE.csv"},
    )
    check(
        "provenance hashes and attribution",
        all(
            v["public_path"] in files
            and digest(ROOT / v["public_path"]) == v["public_sha256"]
            and all(
                v[k]
                for k in (
                    "source_id",
                    "rights",
                    "transformation",
                    "claims",
                    "verification",
                )
            )
            and (
                v["source_archive_sha256"] == "N/A" or okhex(v["source_archive_sha256"])
            )
            and (v["source_member_sha256"] == "N/A" or okhex(v["source_member_sha256"]))
            for v in pr
        ),
    )
    cl = rows("data/claims.csv")
    check(
        "18 unique claims and routes",
        [x["claim_id"] for x in cl]
        == [f"CD{i:02}" for i in range(1, 11)] + [f"NA{i:02}" for i in range(1, 9)]
        and all(
            x["limit"]
            and x["verification"]
            and all(
                (ROOT / p).exists() and ROOT in (ROOT / p).resolve().parents
                for p in x["public_evidence"].split(";")
            )
            for x in cl
        ),
    )
    check(
        "November claims paired with historical paths",
        all(
            r["claim_id"] == s["claim_id"]
            and r["public_evidence"] == s["public_evidence_path"]
            and r["scope"] == "November, 263 tokens"
            for r, s in zip(cl[:10], rows("data/table3_claim_evidence_crosswalk.csv"))
        )
        and "NO-GO" in cl[9]["statement"],
    )
    headings = [
        "At a Glance",
        "Research Scope and Technical Questions",
        "Principal Findings",
        "Frozen Environment and Inputs",
        "CPU Execution and Memory Observations",
        "Official Chunking and Isolated Tests",
        "Diagnostic Instrumentation and Windows Job Tests",
        "Evidence, Provenance, and Verification",
        "Failed and Superseded Checks",
        "Limitations, NO-GO, and STOP",
        "Repository Contents and Reproducibility",
        "Rights, AI Disclosure, and Citation",
    ]
    readme = text("README.md")
    check(
        "section names and supplement",
        re.findall(r"^## (.+)$", readme, re.M)
        == [str(i) + ". " + s for i, s in enumerate(headings, 1)]
        and re.findall(r"^## S(\d)\.", text("docs/TECHNICAL_SUPPLEMENT.md"), re.M)
        == list("12345678"),
    )
    for_display = [
        "0.6269911377",
        "1.210963",
        "63/63",
        "0/64",
        "87.44",
        "98.59",
        "1.470765",
        "1.913484",
        "70.696166",
        "5,726,195,712",
        "5,725,646,848",
        "459,288,576",
        "156 ms",
        "2,973",
        "REAL_OUTPUT_QC_FAILED",
        "PILOT_GATE_A_DENIED_BEFORE_LOAD",
        "NO-GO",
    ]
    check("main results in public narrative", all(w in readme for w in for_display))
    bad = []
    for f in sorted(ROOT.rglob("*.md")):
        if ".git" in f.relative_to(ROOT).parts:
            continue
        for link in re.findall(r"\]\(([^)]+)\)", f.read_text(encoding="utf-8")):
            if link.startswith(("http://", "https://", "mailto:")):
                continue
            path, _, anchor = link.partition("#")
            target = (f.parent / path).resolve() if path else f
            if (target != ROOT and ROOT not in target.parents) or not target.exists():
                bad.append(link)
            elif anchor:
                names = re.findall(
                    r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M
                )
                if anchor not in [
                    re.sub(r"[^\w -]", "", name.lower()).replace(" ", "-")
                    for name in names
                ]:
                    bad.append(link)
    check("local links including heading fragments", not bad, str(bad))
    z = load(".zenodo.json")
    form = load("docs/ZENODO_DEPOSIT_METADATA.json")
    cff = text("CITATION.cff")
    title = readme.splitlines()[0][2:]
    check(
        "title, author, version and scoped metadata",
        title == form["title"] == z["title"]
        and 'title: "' + title + '"' in cff
        and 'version: "1.1.0"' in cff
        and form["version"] == z["version"] == "1.1.0"
        and z["creators"]
        == form["creators"]
        == [
            dict(
                name="Miyazaki, Sho", affiliation="Independent researcher, Tokyo, Japan"
            )
        ]
        and "family-names: Miyazaki" in cff
        and "given-names: Sho" in cff
        and "Independent researcher, Tokyo, Japan" in cff
        and form["description"] == z["description"]
        and form["licenses"] == ["CC-BY-4.0", "MIT"]
        and "doi" not in z
        and "doi" not in form
        and not re.search("^doi:", cff, re.M)
        and form["version_doi"] is None
        and form["concept_doi"] == "10.5281/zenodo.23934897"
        and form["prior_version_doi"] == "10.5281/zenodo.23934898"
        and "1.1.0" in text("CHANGELOG.md"),
    )
    for ext in ("png", "svg"):
        check(
            "five figures " + ext,
            all(
                any(
                    f.startswith("figures/figure" + str(i) + "_")
                    and f.endswith("." + ext)
                    for f in files
                )
                for i in range(1, 6)
            ),
        )
    n = "data/nucleic_acid/"
    e = "evidence/nucleic_acid/"
    summary = rows("data/campaign_outcomes.csv")
    check(
        "five outcome rows and stage distinctions",
        [
            (x["tokens"], x["technical_contract"], x["chemical_assessment"])
            for x in summary
        ]
        == [("263", "Not run", "Not assessed")] * 2
        + [
            ("18", "Fail", "Limited pass"),
            ("16", "Pass", "Fail"),
            ("16", "Not run", "Not evaluated"),
        ],
    )
    for case, peak, count in [
        ("H", 5726195712, 176),
        ("L", 5725646848, 192),
        ("steering", 459288576, 199),
    ]:
        p = n + case + "/"
        q = e + case + "/"
        state = load(p + "pilot_state.json")
        report = load(p + "run_summary.json")
        job = report["job_readback_final"]
        caps = load(q + "limits.json")
        stat, run = (
            ("BLOCKED", "NOT_OBSERVED")
            if case == "steering"
            else ("REAL_OUTPUT_QC_FAILED", "RETURNED")
        )
        check(
            case + " historical state",
            state["status"] == report["status"] == stat
            and state["attempt_consumed"]
            and state["science_review"] == "PENDING"
            and all(state[k] == report[k] == run for k in ("real_load", "real_predict"))
            and state["stop_reason"] == report["stop_reason"],
        )
        check(
            case + " job and thresholds",
            report["job_cap_bytes"]
            == job["job_memory_limit_bytes"]
            == caps["job_cap_bytes"]
            == 6 * 2**30
            and job["job_peak_bytes"] == peak
            and job["accounting"]["active_processes"]
            == job["accounting"]["terminated_by_limit"]
            == 0
            and [caps[f] for f in ["gate_a_bytes", "gate_b_bytes", "memory_stop_bytes"]]
            == [g * 2**30 for g in [9, 4, 2]]
            and caps["poll_ns"] == 150000000,
        )
        val = load(q + "windows_validation.json")
        check(
            case + " Windows saved test status",
            len(val["tests"])
            == len({x["id"] for x in val["tests"]})
            == val["counts"]["PASS"]
            == val["tests_run"]
            == val["tests_planned"]
            == count
            and all(x["status"] == "PASS" for x in val["tests"])
            and val["real_load"] == val["real_predict"] == "NOT_RUN",
        )
        st = load(q + "runtime_settings.json")
        cfg = load(q + "settings.json")
        pred = st["checkpoint_kwargs"]["predict_args"]
        steer = st["checkpoint_kwargs"]["steering_args"]
        runtime = st["runtime"]
        check(
            case + " input identity and configuration",
            cfg["input"]["sha256"]
            == digest(ROOT / n / ("H" if case == "H" else "L") / "input.yaml")
            and st["trainer"]["precision"] == "32-true"
            and st["trainer"]["accelerator"] == "cpu"
            and [
                runtime[k]
                for k in ["seed", "torch_intraop_threads", "torch_interop_threads"]
            ]
            == [42, 2, 1]
            and [
                pred[k]
                for k in ["recycling_steps", "sampling_steps", "diffusion_samples"]
            ]
            == [3, 200, 1]
            and cfg["use_potentials"]
            == steer["fk_steering"]
            == steer["physical_guidance_update"]
            == (case == "steering")
            and steer["contact_guidance_update"] is True,
        )
        if case == "steering":
            continue
        h = case == "H"
        geo = load(p + "expected_summary.json")
        conf = load(p + "confidence.json")
        qc = load(q + "runtime_qc.json")
        check(
            case + " contract and original chemical status",
            (qc["technical_output_complete"], qc["chemical_geometry_eligibility"])
            == (("FAIL", "NOT_ASSESSED") if h else ("PASS", "FAIL")),
        )
        check(
            case + " CIF digest and geometry",
            geo["coordinate_sha256"] == digest(ROOT / p / "prediction.cif")
            and geo["atoms"] == cfg["input"]["heavy_atoms"] == (374 if h else 344)
            and geo["stereo_pass"] == (63 if h else 0)
            and abs(
                geo["bond"]["min"] - (1.2109625747313575 if h else 0.6269911376566655)
            )
            < 1e-9
            and geo["overlap_gt04"]
            == ({"1-4": 74, "other": 0} if h else {"1-4": 78, "other": 1})
            and (
                geo["links"]["n"] == 16
                and 1.3 <= geo["links"]["min"] <= geo["links"]["max"] <= 1.9
                if h
                else geo["stereo_inverted"] == 64
            ),
        )
        check(
            case + " archived confidence",
            conf["complex_plddt"] == (0.9859480261802673 if h else 0.8744299411773682)
            and [round(conf[k], 6) for k in ["ptm", "iptm"]]
            == ([0.164903, 0.136663] if h else [0.106275, 0.074613]),
        )
        contract = load(q + "core_replay.json") if h else qc
        check(
            case + " validated file identities",
            contract["technical_output_complete"] == "PASS"
            and {r["sha256"] for r in contract["files"]}
            == {
                digest(ROOT / p / f)
                for f in ["prediction.cif", "plddt.npz", "confidence.json"]
                + ([] if h else ["pae.npz", "pde.npz"])
            },
        )
    counts = rows("data/coordinate_coverage.csv")
    check(
        "geometry table count and replay exclusion",
        sum(int(r["rows"]) for r in counts if r["outside_abs_1e_9"] == "0") == 2973
        and sum(int(r["rows"]) for r in counts if not r["outside_abs_1e_9"]) == 94,
    )
    x = load(e + "potential_linux.json")
    y = load(e + "potential_windows.json")
    a = load("data/potential_reference.json")
    check(
        "non-inference platform records",
        len(x["results"]) == 60
        and x["results"] == y["results"]
        and not x["failures"]
        and not y["failures"]
        and x["reference_satisfied"] == x["mirror_violations"] == 64
        and x["N1_indices"] == [175, 177]
        and x["results"][0]["energy"] == [0.0]
        and x["results"][1]["energy"][0] == a["saved_mirror_penalty"]
        and x["actual_synthetic_distance"]
        == a["artificial_distance"]
        != a["actual_cif_distance"],
    )
    ids = rows("docs/SOURCE_IDENTITY.csv")
    check(
        "20 source identities and potential linkage",
        len(ids) == len({r["path"] for r in ids}) == 20
        and sum(r["raw_blob_match"] == "PASS" for r in ids) == 16
        and all(
            any(r["path"] == k and r["sha256"] == v for r in ids)
            for k, v in x["source_hashes"].items()
        ),
    )
    feat = rows(e + "steering/feature_comparison.csv")
    check(
        "78 archived prepared array hash pairs",
        len(feat) == len({r["key"] for r in feat}) == 78
        and all(
            r["direct_hash"] == r["steering_hash"]
            and okhex(r["direct_hash"])
            and r["equal"] == "True"
            for r in feat
        ),
    )

    def flatten(o, k=""):
        if not isinstance(o, dict):
            return {k: o}
        return {
            a: b
            for i, v in o.items()
            for a, b in flatten(v, (k + "." if k else "") + i).items()
        }

    plans = []
    for case in ["L", "steering"]:
        q = e + case + "/"
        r = load(q + "runtime_settings.json")
        r.pop("base_config_sha256")
        plans.append(flatten(dict(r, **load(q + "settings.json"))))
    l, s = plans
    check(
        "three scientific setting changes",
        l.keys() == s.keys()
        and {k for k in l if l[k] != s[k]}
        == {
            "use_potentials",
            "checkpoint_kwargs.steering_args.fk_steering",
            "checkpoint_kwargs.steering_args.physical_guidance_update",
        },
    )
    ms = load(n + "steering/memory_relative.json")
    ev = load(n + "steering/worker_events.json")
    tt = [r["elapsed_ns"] for r in ms]
    dt = [b - a for a, b in zip(tt, tt[1:])]
    ram = [v["available_physical_bytes"] for v in ms]
    check(
        "62 observations, relative timing and recorded tie",
        len(ms) == 62
        and [v["seq"] for v in ms] == list(range(1, 63))
        and tt[0] == 0
        and tt[-1] == 8891000000
        and min(dt) == 0
        and dt.count(0) == 1
        and max(dt) == 156000000,
    )
    check(
        "supervisor thresholds and physical RAM extrema",
        sum(v < 9 * 2**30 for v in ram) == 33
        and min(r["commit_headroom_bytes"] for r in ms) >= 9 * 2**30
        and min(ram) / 2**30 == 8.883258819580078
        and ram[-1] / 2**30 == 8.887039184570312,
    )
    reason = "PILOT_GATE_A_DENIED_BEFORE_LOAD"
    check(
        "pre-load denial with no observed model entry",
        [v["event"] for v in ev] == ["CLAIMED", "WORKER_EXCEPTION"]
        and ev[1]["error_reason"] == reason
        and [v["elapsed_ns"] for v in ev] == [407000000, 9000000000]
        and reason in report["stop_reason"]
        and load(e + "steering/exception.json")["last_line"] == "MemoryError: " + reason
        and not any(
            f.startswith(n + "steering/") and f.endswith(".cif") for f in files
        ),
    )


def main():
    try:
        verify()
    except Exception as exc:
        CHECKS.append(
            {
                "check": "verification completed without missing/malformed evidence",
                "status": "FAIL",
                "detail": str(exc),
            }
        )
    ok = all(x["status"] == "PASS" for x in CHECKS)
    print(
        json.dumps(
            {
                "status": "PASS WITH EXPLICIT LIMITATIONS" if ok else "FAIL",
                "checks": CHECKS,
                "not_run": [
                    "historical Windows execution",
                    "Boltz inference",
                    "checkpoint/sequence input regeneration",
                    "tensor allclose/RNG recomputation",
                    "real-model stage diagnostics",
                    "Zenodo/GitHub publication",
                ],
            },
            indent=2,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
