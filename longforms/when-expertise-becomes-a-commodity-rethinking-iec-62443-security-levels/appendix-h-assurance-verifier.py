"""Appendix H: educational, offline, finite assurance-dossier checker.

Python 3.10+ standard library only. No OT connections, credentials, agents,
automatic operational authorization, or production cryptographic verification.
The trust file MUST be obtained from a separate authenticated authority in a
real design. Demo fixtures construct that authority's records synthetically.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

AS_OF = "2026-12-28T12:00:00Z"
OBSERVED = "2026-12-20T09:00:00Z"
ISSUED = "2026-12-20T12:00:00Z"
EXPIRES = "2027-01-20T12:00:00Z"
FAMILIES = {"IAC", "UC", "SI", "DC", "RDF", "TRE", "RA"}
PASS = "ESTABLISHED"
BAD = "INVALID_DOSSIER"


class Invalid(ValueError):
    """The input is not a well-formed authenticated snapshot in this model."""


def need(condition, reason):
    if not condition:
        raise Invalid(reason)


def validate_json(x):
    """Local deterministic serialization subset, NOT RFC 8785 JCS."""
    if type(x) in (str, bool, int) or x is None:
        return
    if isinstance(x, list):
        for v in x:
            validate_json(v)
    elif isinstance(x, dict):
        for k, v in x.items():
            need(isinstance(k, str), "non-string object key")
            validate_json(v)
    else:
        raise Invalid("unsupported JSON value (including floating point)")


def digest(x):
    validate_json(x)
    raw = json.dumps(x, sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def text_digest(x):
    need(isinstance(x, str), "artifact is not text")
    return hashlib.sha256(x.encode("utf-8")).hexdigest()


def utc(x):
    need(isinstance(x, str), "timestamp must be a string")
    try:
        dt = datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise Invalid("expected UTC timestamp YYYY-MM-DDTHH:MM:SSZ") from exc
    need(dt.strftime("%Y-%m-%dT%H:%M:%SZ") == x, "noncanonical UTC timestamp")
    return dt


def exact(obj, names, context):
    need(isinstance(obj, dict), f"{context}: expected object")
    need(set(obj) == set(names.split()), f"{context}: unexpected/missing fields")


def id_list(x, context, nonempty=True):
    need(isinstance(x, list) and all(isinstance(s, str) and s for s in x),
         f"{context}: expected list of identifiers")
    need(len(x) == len(set(x)) and (bool(x) or not nonempty),
         f"{context}: duplicate or empty list")


def indexed(rows, context):
    need(isinstance(rows, list), f"{context}: expected list")
    out = {}
    for row in rows:
        need(isinstance(row, dict) and isinstance(row.get("id"), str)
             and row["id"], f"{context}: invalid id")
        need(row["id"] not in out, f"{context}: duplicate {row['id']}")
        out[row["id"]] = row
    return out


def checked_policy(p, t):
    exact(p, "id revision scopes facts claims requirements reviewers risk_approvers", "policy")
    need(digest(p) == t["policy_pin"], "policy pin mismatch")
    need(isinstance(p["scopes"], dict) and bool(p["scopes"]), "no scopes")
    for scope, vec in p["scopes"].items():
        need(isinstance(vec, dict) and set(vec) == FAMILIES
             and all(type(v) is int and 0 <= v <= 4 for v in vec.values()),
             f"{scope}: invalid target vector")
    id_list(p["facts"], "facts")
    id_list(p["reviewers"], "reviewers")
    id_list(p["risk_approvers"], "risk approvers")
    claims = indexed(p["claims"], "claims")
    reqs = indexed(p["requirements"], "requirements")
    id_list(t["expected_requirements"], "approved obligation universe")
    need(bool(claims) and set(reqs) == set(t["expected_requirements"]),
         "approved obligation universe mismatch")
    for c, s in claims.items():
        exact(s, "id scopes facts deps method max_days", c)
        id_list(s["scopes"], c+" scopes")
        id_list(s["facts"], c+" facts", False)
        id_list(s["deps"], c+" dependencies", False)
        need(set(s["scopes"]) <= set(p["scopes"]), c+": unknown scope")
        need(set(s["facts"]) <= set(p["facts"]), c+": unknown fact")
        need(set(s["deps"]) <= set(claims), c+": unknown claim")
        need(bool(s["facts"] or s["deps"]), c+": empty basis")
        need(isinstance(s["method"], str) and bool(s["method"]), c+": no method")
        need(type(s["max_days"]) is int and s["max_days"] > 0, c+": invalid age")
    for r, s in reqs.items():
        exact(s, "id scope fr source claim waivable alternative", r)
        need(s["scope"] in p["scopes"], r+": unknown scope")
        need(s["fr"] in FAMILIES and isinstance(s["source"], str) and s["source"],
             r+": invalid normative/project source")
        need(s["claim"] in claims and s["scope"] in claims[s["claim"]]["scopes"],
             r+": missing or out-of-scope claim")
        need(type(s["waivable"]) is bool, r+": invalid departure flag")
        if s["waivable"]:
            need(s["alternative"] in claims and s["alternative"] != s["claim"]
                 and s["scope"] in claims[s["alternative"]]["scopes"],
                 r+": invalid alternative claim")
        else:
            need(s["alternative"] is None, r+": non-waivable has alternative")
    # Topological order, with facts-before-claims transitive closure.
    order, visiting, finished, ancestors = [], set(), set(), {}
    def visit(c):
        need(c not in visiting, "circular argument at "+c)
        if c in finished:
            return
        visiting.add(c)
        leaves = set(claims[c]["facts"])
        for d in claims[c]["deps"]:
            visit(d)
            leaves.update(ancestors[d])
        visiting.remove(c)
        finished.add(c)
        ancestors[c] = leaves
        order.append(c)
    for c in sorted(claims):
        visit(c)
    return claims, reqs, order, ancestors


def basis_for(policy_pin, claim, fact_ids, manifest):
    # Fact contents, not merely labels or whole-plant hash; policy is a
    # conservative global dependency. Scope and inference live in the policy.
    return digest({"policy": policy_pin, "claim": claim,
                   "facts": {f: manifest[f] for f in sorted(fact_ids)}})


def pinned(rows, pin_map, context):
    idx = indexed(rows, context)
    need(isinstance(pin_map, dict) and set(idx) == set(pin_map),
         context+": manifest mismatch (missing, added or suppressed record)")
    for i, row in idx.items():
        need(digest(row) == pin_map[i], context+": unpinned or changed record "+i)
    return idx


def verify(policy, dossier, trust, as_of=AS_OF):
    """Return policy eligibility only; not a safety decision or a certificate.

    Trust assumptions: the supplied trust snapshot is authentic, current,
    complete for its ledger and not controlled by the dossier submitter.
    All decisions are at the supplied trusted UTC evaluation instant.
    """
    try:
        for x in (policy, dossier, trust):
            validate_json(x)
        exact(trust, "policy_pin baseline_pin expected_requirements review_pins waiver_pins revoked", "trust")
        exact(dossier, "baseline artifacts reviews waivers", "dossier")
        exact(dossier["baseline"], "id facts", "baseline")
        now = utc(as_of)
        claims, reqs, order, ancestors = checked_policy(policy, trust)
        manifest = dossier["baseline"]["facts"]
        need(isinstance(manifest, dict) and set(manifest) == set(policy["facts"]),
             "baseline fact universe mismatch")
        need(all(isinstance(v, str) and v for v in manifest.values()),
             "baseline fact value missing")
        need(digest(dossier["baseline"]) == trust["baseline_pin"], "baseline pin mismatch")
        reviews = pinned(dossier["reviews"], trust["review_pins"], "review ledger")
        waivers = pinned(dossier["waivers"], trust["waiver_pins"], "departure ledger")
        id_list(trust["revoked"], "revoked records", False)
        need(not (set(reviews) & set(waivers)), "overlapping record identifiers")
        need(set(trust["revoked"]) <= set(reviews) | set(waivers), "unknown revocation")
        revoked = set(trust["revoked"])
        need(isinstance(dossier["artifacts"], dict), "invalid artifact map")
        for value in dossier["artifacts"].values():
            need(isinstance(value, str), "invalid artifact text")
        bases = {c: basis_for(trust["policy_pin"], c, ancestors[c], manifest)
                 for c in claims}
        current = {c: [] for c in claims}
        stale = {c: [] for c in claims}
        for i, r in sorted(reviews.items()):
            exact(r, "id claim basis artifact artifact_sha256 method producer reviewer outcome observed issued expires", i)
            c = r["claim"]
            need(c in claims, i+": unknown claim")
            need(r["method"] == claims[c]["method"], i+": wrong evidence method")
            need(r["reviewer"] in policy["reviewers"]
                 and isinstance(r["producer"], str) and bool(r["producer"])
                 and r["producer"] != r["reviewer"], i+": unresolved reviewer independence")
            need(r["outcome"] in ("support", "refute"), i+": invalid outcome")
            need(r["artifact"] in dossier["artifacts"], i+": missing artifact")
            need(text_digest(dossier["artifacts"][r["artifact"]]) == r["artifact_sha256"],
                 i+": artifact digest mismatch")
            observed, issued, expiry = map(utc, (r["observed"], r["issued"], r["expires"]))
            need(observed <= issued < expiry, i+": invalid time ordering")
            if i in revoked:
                continue
            if r["basis"] != bases[c] or issued > now:
                stale[c].append(i)
                continue
            # A matching negative finding stays open until affirmative
            # adjudication/revocation. It cannot disappear by aging out.
            if r["outcome"] == "support" and (
                now >= expiry or now-observed > timedelta(days=claims[c]["max_days"])
            ):
                stale[c].append(i)
                continue
            current[c].append(r)
        states = {}
        for c in order:
            pos = [r["id"] for r in current[c] if r["outcome"] == "support"]
            neg = [r["id"] for r in current[c] if r["outcome"] == "refute"]
            unmet = [d for d in claims[c]["deps"] if states[d]["status"] != PASS]
            if neg and pos:
                status = "CONFLICT"
            elif neg:
                status = "REFUTED"
            elif not pos:
                status = "STALE" if stale[c] else "UNKNOWN"
            elif unmet:
                status = "BLOCKED"
            else:
                status = PASS
            states[c] = {"status": status, "support": pos, "refute": neg,
                         "stale": stale[c], "unmet": unmet}
        by_req = {r: [] for r in reqs}
        for i, w in sorted(waivers.items()):
            exact(w, "id requirement basis alternative alternative_basis approver issued expires reason conditions", i)
            r = w["requirement"]
            need(r in reqs, i+": unknown obligation")
            need(w["approver"] in policy["risk_approvers"], i+": unauthorized risk role")
            need(isinstance(w["reason"], str) and bool(w["reason"]), i+": missing rationale")
            need(isinstance(w["conditions"], str) and bool(w["conditions"]), i+": missing conditions")
            issued, expiry = map(utc, (w["issued"], w["expires"]))
            need(issued < expiry, i+": invalid departure interval")
            # Alternative must be agreed in frozen policy, not proposed by the waiver.
            spec = reqs[r]
            if (i not in revoked and spec["waivable"]
                and w["alternative"] == spec["alternative"]
                and w["basis"] == bases[spec["claim"]]
                and w["alternative_basis"] == bases[spec["alternative"]]
                and issued <= now < expiry
                and states[spec["alternative"]]["status"] == PASS):
                by_req[r].append(w)
        decisions = {}
        for r, spec in sorted(reqs.items()):
            status = states[spec["claim"]]["status"]
            valid = by_req[r]
            # Deliberately disallow a departure that masks contradictory evidence
            # or a blocked/stale indispensable premise. The example policy allows
            # only a known refutation or an unknown directly claimed property.
            if status == PASS:
                disposition = "FULFILLED"
            elif status in ("UNKNOWN", "REFUTED") and len(valid) == 1:
                disposition = "AUTHORIZED_DEPARTURE"
            else:
                disposition = "UNRESOLVED"
            decisions[r] = {"technical": status, "disposition": disposition,
                            "departure": valid[0]["id"] if disposition == "AUTHORIZED_DEPARTURE" else None,
                            "conditions": valid[0]["conditions"] if disposition == "AUTHORIZED_DEPARTURE" else None,
                            "expires": valid[0]["expires"] if disposition == "AUTHORIZED_DEPARTURE" else None}
        blockers = [r for r, d in decisions.items() if d["disposition"] == "UNRESOLVED"]
        departures = [r for r, d in decisions.items() if d["disposition"] == "AUTHORIZED_DEPARTURE"]
        eligibility = ("HOLD" if blockers else
                       "ELIGIBLE_WITH_DEPARTURES" if departures else "ELIGIBLE")
        result = {"eligibility": eligibility, "as_of": as_of,
                  "policy_pin": trust["policy_pin"], "baseline_pin": trust["baseline_pin"],
                  "trust_snapshot_digest": digest(trust),
                  "claims": states, "obligations": decisions,
                  "blockers": blockers, "departures": departures}
        result["decision_digest"] = digest(result)
        return result
    except (Invalid, KeyError, TypeError, RecursionError, UnicodeError, OverflowError) as exc:
        return {"eligibility": BAD, "reason": str(exc), "as_of": as_of}


def impact(policy, trust, before, after):
    """Impact candidates from an authenticated policy and two fact maps.
    Only declared dependencies are covered. Policy change -> full review.
    """
    claims, reqs, order, anc = checked_policy(policy, trust)
    need(set(before) == set(after) == set(policy["facts"]), "fact universe changed")
    changed = {f for f in before if before[f] != after[f]}
    claim_ids = sorted(c for c in claims if anc[c] & changed)
    obligations = sorted(r for r, spec in reqs.items()
                         if spec["claim"] in claim_ids or spec["alternative"] in claim_ids)
    return {"changed": sorted(changed), "claims": claim_ids, "obligations": obligations}


def fixture():
    """Fabricated reference records; never interpreted as plant evidence."""
    def vec(iac, uc, si, dc, rdf, tre, ra):
        return dict(zip(("IAC","UC","SI","DC","RDF","TRE","RA"),
                        (iac,uc,si,dc,rdf,tre,ra)))
    def claim(i, scopes, facts, deps, method="review", age=90):
        return dict(id=i, scopes=scopes, facts=facts, deps=deps,
                    method=method, max_days=age)
    claims = [
        claim("C-ID", ["Z-MKT","Z-CTL"], ["F-ID"], [], "role-review"),
        claim("C-BOUND", ["Z-MKT","Z-CTL"], ["F-NET"], [], "boundary-review"),
        claim("C-DATA", ["Z-MKT","Z-CTL"], ["F-ICD","F-TIME"], [], "interface-review"),
        claim("C-SECRET", ["Z-MKT"], ["F-ID","F-SECRET"], [], "custody-review"),
        claim("C-PRIORITY", ["Z-CTL"], ["F-PLC","F-GRID"], [], "hil-test"),
        claim("C-CMD", ["Z-CTL"], ["F-PLC","F-THREAT"],
              ["C-ID","C-BOUND","C-DATA","C-PRIORITY"], "argument-review"),
        claim("C-REC", ["Z-CTL"], ["F-BACKUP","F-PLC","F-ID"], [], "restore-test"),
        claim("C-OBS", ["Z-OBS"], ["F-LOG","F-TIME"], [], "event-test", 30),
        claim("C-OBS-ALT", ["Z-OBS"], ["F-LOCALLOG","F-TIME"], [], "local-review", 30),
        claim("C-SUPPORT", ["Z-CTL"], ["F-SUPPORT"], [], "support-review"),
        claim("C-OPERATE", ["Z-CTL"], ["F-PROTECT"], ["C-CMD","C-REC","C-SUPPORT"],
              "argument-review"),
    ]
    def req(i, scope, fr, c, alt=None):
        return dict(id=i, scope=scope, fr=fr,
                    source="Project-specific exemplar; not normative SR selection",
                    claim=c, waivable=(alt is not None), alternative=alt)
    reqs = [
        req("R-ID","Z-MKT","IAC","C-ID"),
        req("R-BOUND","Z-MKT","RDF","C-BOUND"),
        req("R-DATA","Z-MKT","SI","C-DATA"),
        req("R-SECRET","Z-MKT","DC","C-SECRET"),
        req("R-PRIORITY","Z-CTL","UC","C-PRIORITY"),
        req("R-CMD","Z-CTL","UC","C-CMD"),
        req("R-REC","Z-CTL","RA","C-REC"),
        req("R-OBS","Z-OBS","TRE","C-OBS","C-OBS-ALT"),
        req("R-SUPPORT","Z-CTL","RA","C-SUPPORT"),
        req("R-OPERATE","Z-CTL","RA","C-OPERATE"),
    ]
    facts = {f: f+"-rev1" for c in claims for f in c["facts"]}
    policy = {"id":"BESS-90-ILLUSTRATIVE","revision":1,
              "scopes":{"Z-MKT":vec(3,3,3,2,3,3,3),
                        "Z-CTL":vec(3,3,3,2,3,3,3),
                        "Z-OBS":vec(2,2,3,2,3,3,2)},
              "facts":sorted(facts),"claims":claims,"requirements":reqs,
              "reviewers":["independent-review-team"],"risk_approvers":["owner-risk-authority"]}
    dossier = {"baseline":{"id":"B1","facts":facts},"artifacts":{},
               "reviews":[],"waivers":[]}
    trust = {"policy_pin":digest(policy),"baseline_pin":digest(dossier["baseline"]),
             "expected_requirements":sorted(r["id"] for r in reqs),
             "review_pins":{},"waiver_pins":{},"revoked":[]}
    return policy, dossier, trust


def add_review(policy, dossier, trust, claim, outcome="support", tag="initial",
               observed=OBSERVED, issued=ISSUED, expires=EXPIRES):
    """Simulate independently approved records; not part of the verifier."""
    claims, _, _, anc = checked_policy(policy, trust)
    i = f"E-{claim}-{tag}"
    artifact = "ART-"+i
    dossier["artifacts"][artifact] = f"SYNTHETIC exercise: {claim}, {outcome}, {tag}."
    row = dict(id=i, claim=claim,
               basis=basis_for(trust["policy_pin"],claim,anc[claim],dossier["baseline"]["facts"]),
               artifact=artifact, artifact_sha256=text_digest(dossier["artifacts"][artifact]),
               method=claims[claim]["method"],producer="epc-test-team",
               reviewer="independent-review-team",outcome=outcome,
               observed=observed,issued=issued,expires=expires)
    dossier["reviews"].append(row)
    trust["review_pins"][i] = digest(row)


def add_departure(policy, dossier, trust, requirement="R-OBS"):
    """Simulate a separately approved, explicitly bounded departure."""
    claims, reqs, _, anc = checked_policy(policy, trust)
    spec = reqs[requirement]; c = spec["claim"]; alt = spec["alternative"] or "C-OBS-ALT"
    manifest = dossier["baseline"]["facts"]
    row = dict(id="W-"+requirement, requirement=requirement,
               basis=basis_for(trust["policy_pin"],c,anc[c],manifest),
               alternative=alt, alternative_basis=basis_for(trust["policy_pin"],alt,anc[alt],manifest),
               approver="owner-risk-authority",issued=ISSUED,expires="2027-01-02T00:00:00Z",
               reason="SYNTHETIC approved temporary gap in remote event forwarding",
               conditions="Only bounded mock mode; approved local monitoring; expiry review.")
    dossier["waivers"].append(row)
    trust["waiver_pins"][row["id"]] = digest(row)


def change_fact(dossier, trust, fact_id, new_value):
    # Model acquisition and independent authentication of a new baseline.
    dossier["baseline"]["id"] = "B2"
    dossier["baseline"]["facts"][fact_id] = new_value
    trust["baseline_pin"] = digest(dossier["baseline"])


def complete_fixture():
    p,d,t = fixture()
    for c in p["claims"]:
        add_review(p,d,t,c["id"])
    return p,d,t


def run_cases():
    """Run deterministic synthetic regression checks and return case results."""
    base = complete_fixture()
    cases=[]
    def record(name, state, expected, blockers=None, departures=None, now=AS_OF):
        r=verify(*state, now)
        assert r["eligibility"] == expected, (name,r)
        if blockers is not None:
            assert r["blockers"] == sorted(blockers), (name,r)
        if departures is not None:
            assert r["departures"] == sorted(departures), (name,r)
        cases.append((name,r))
        return r
    record("complete baseline",base,"ELIGIBLE",[],[])
    p,d,t=fixture()
    for c in p["claims"]:
        if c["id"]!="C-REC":
            add_review(p,d,t,c["id"])
    record("recovery evidence absent",(p,d,t),"HOLD",["R-OPERATE","R-REC"])
    p,d,t=copy.deepcopy(base)
    add_review(p,d,t,"C-PRIORITY","refute","counterexample")
    r=record("conflicting priority result",(p,d,t),"HOLD",
             ["R-CMD","R-OPERATE","R-PRIORITY"])
    assert r["claims"]["C-PRIORITY"]["status"]=="CONFLICT"
    assert r["claims"]["C-CMD"]["status"]=="BLOCKED"
    p,d,t=copy.deepcopy(base)
    before=copy.deepcopy(d["baseline"]["facts"])
    change_fact(d,t,"F-PLC","F-PLC-rev2")
    imp=impact(p,t,before,d["baseline"]["facts"])
    assert imp["claims"]==["C-CMD","C-OPERATE","C-PRIORITY","C-REC"]
    assert imp["obligations"]==["R-CMD","R-OPERATE","R-PRIORITY","R-REC"]
    record("PLC change",(p,d,t),"HOLD",imp["obligations"])
    # Renew exactly the impacted claims in the mock new baseline.
    for c in imp["claims"]:
        add_review(p,d,t,c,tag="renewed")
    record("PLC change revalidated",(p,d,t),"ELIGIBLE",[],[])
    p,d,t=copy.deepcopy(base)
    change_fact(d,t,"F-THREAT","F-THREAT-rev2")
    record("threat premise changed",(p,d,t),"HOLD",["R-CMD","R-OPERATE"])
    p,d,t=fixture()
    for c in p["claims"]:
        add_review(p,d,t,c["id"], "refute" if c["id"]=="C-OBS" else "support")
    add_departure(p,d,t)
    record("bounded monitoring departure",(p,d,t),"ELIGIBLE_WITH_DEPARTURES",[],["R-OBS"])
    record("departure expired",(p,d,t),"HOLD",["R-OBS"],[], "2027-01-03T00:00:00Z")
    change_fact(d,t,"F-LOCALLOG","F-LOCALLOG-rev2")
    record("alternative premise changed",(p,d,t),"HOLD",["R-OBS"],[])
    p,d,t=fixture()
    for c in p["claims"]:
        if c["id"]!="C-REC":
            add_review(p,d,t,c["id"])
    add_departure(p,d,t,"R-REC")
    record("attempted non-waivable departure",(p,d,t),"HOLD",["R-OPERATE","R-REC"],[])
    p,d,t=copy.deepcopy(base)
    d["artifacts"]["ART-E-C-REC-initial"]+=" altered"
    record("artifact tampering",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    d["reviews"].pop()
    record("review suppressed",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    p["requirements"].pop()
    record("unapproved policy edit",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    p["requirements"].pop()
    t["policy_pin"]=digest(p)  # even a freshly authenticated policy must reconcile its universe
    record("universe mismatch",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    p["claims"][0]["deps"]=["C-OPERATE"]
    t["policy_pin"]=digest(p)
    record("cyclic argument",(p,d,t),BAD)
    record("evidence expired",base,"HOLD",
           sorted(r["id"] for r in base[0]["requirements"]), [], "2027-02-01T00:00:00Z")
    p,d,t=copy.deepcopy(base)
    t["revoked"].append("E-C-REC-initial")
    record("review revoked",(p,d,t),"HOLD",["R-OPERATE","R-REC"])
    p,d,t=copy.deepcopy(base)
    d["baseline"]["facts"]["F-PLC"]="silent revision"
    record("unapproved baseline edit",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    row=d["reviews"][0]
    row["reviewer"]=row["producer"]
    t["review_pins"][row["id"]]=digest(row)
    record("ineligible reviewer",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    row=d["reviews"][0]; row["method"]="generic-report"
    t["review_pins"][row["id"]]=digest(row)
    record("wrong review method",(p,d,t),BAD)
    p,d,t=copy.deepcopy(base)
    add_review(p,d,t,"C-PRIORITY","refute","negative")
    r=record("negative not erased by age",(p,d,t),"HOLD",
             sorted(r["id"] for r in p["requirements"]),[], "2027-02-01T00:00:00Z")
    assert r["claims"]["C-PRIORITY"]["status"]=="REFUTED"
    p,d,t=copy.deepcopy(base)
    d["reviews"].reverse()
    result=record("reordered review ledger",(p,d,t),"ELIGIBLE",[],[])
    assert result["decision_digest"]==cases[0][1]["decision_digest"]
    return cases



def authority_exercise():
    """Exhaust an abstract command policy; no device protocols or real settings.

    The implementation candidate checks a finite acceptance predicate.
    The specification is assessed separately by explicit forbidden conditions
    and a positive test obligation. It is not a physical plant model.
    """
    sources=("dispatch","local","unknown")
    purposes=("operate","engineering")
    modes=("ready","restricted")
    values=(-2,-1,0,1,2)  # abstract, unitless commands
    states=list(itertools.product(sources,purposes,modes,(False,True),values))
    def candidate(state, flawed=False):
        source,purpose,mode,fresh,value=state
        return (source in ("dispatch","local") and
                (flawed or purpose=="operate") and mode=="ready" and
                fresh and abs(value)<=1)
    def forbidden(state):
        source,purpose,mode,fresh,value=state
        return (purpose=="engineering" or source=="unknown" or
                mode=="restricted" or not fresh or value in (-2,2))
    def check(flawed):
        violations=[s for s in states if candidate(s,flawed) and forbidden(s)]
        permitted=sum(candidate(s,flawed) for s in states)
        # Exact positive obligation: all six specified normal requests are allowed.
        nominal=[(s,"operate","ready",True,v) for s in ("dispatch","local")
                 for v in (-1,0,1)]
        assert all(candidate(s,flawed) for s in nominal)
        return len(states),permitted,len(violations)
    correct=check(False); flawed=check(True)
    assert correct==(120,6,0)
    assert flawed==(120,12,6)
    return {"reference":correct,"missing_purpose_check":flawed}

def demo():
    cases=run_cases()
    print("SYNTHETIC OFFLINE REGRESSION — NOT A PLANT ACCEPTANCE")
    print(f"{'case':37} {'eligibility':26} {'blocks':>6} {'depart':>6}")
    for name,r in cases:
        b=str(len(r["blockers"])) if "blockers" in r else "n/a"
        d=str(len(r["departures"])) if "departures" in r else "n/a"
        print(f"{name:37} {r['eligibility']:26} {b:>6} {d:>6}")
    print(f"\n{len(cases)} expected outcomes verified.")
    print("Finite abstract authority exercise (states, accepted, violations):",authority_exercise())


def no_duplicates(pairs):
    out={}
    for k,v in pairs:
        need(k not in out, "duplicate JSON key: "+k)
        out[k]=v
    return out


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=no_duplicates,
                      parse_constant=lambda x: (_ for _ in ()).throw(Invalid("invalid constant "+x)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export",type=Path,help="write three synthetic example JSON files to a NEW directory")
    parser.add_argument("--check",nargs=3,metavar=("POLICY","DOSSIER","TRUST"),
                        help="evaluate three separately supplied JSON files offline")
    parser.add_argument("--as-of",help="trusted UTC evaluation instant, required with --check")
    args=parser.parse_args()
    if args.check and args.export:
        parser.error("--check and --export are mutually exclusive")
    if args.check:
        if not args.as_of:
            parser.error("--as-of is required for --check")
        try:
            result=verify(*(load(p) for p in args.check),args.as_of)
        except (Invalid,ValueError,OSError) as exc:
            result={"eligibility":BAD,"reason":str(exc)}
        print(json.dumps(result,indent=2,ensure_ascii=False))
        return 0 if result["eligibility"] in ("ELIGIBLE","ELIGIBLE_WITH_DEPARTURES") else 2
    if args.export:
        args.export.mkdir(parents=True,exist_ok=False)
        for key,data in zip(("policy","dossier","trust"),complete_fixture()):
            (args.export/(key+".json")).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        print("Exported SYNTHETIC fixture files; trust.json is a mock trust anchor.")
    demo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
