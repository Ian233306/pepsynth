"""Download PubChem protected amino acid monomers (SPPS/LPPS building blocks).

Target set is curated, aligned with all 17 pepsynth protected forms
(fmoc-tbu*/boc-bzl* variants in depiction.yaml) plus blocks.yaml
recommended/alternative side-chain protecting groups:
  - N-Fmoc / N-Boc / N-Cbz × 20 L-amino acids
  - N-Fmoc × 19 D-amino acids (stereo cross-checked against L via InChIKey)
  - Fmoc side-chain panel: form residues/groups (Arg Pbf/Pmc/Mts/Mtr,
    His Trt/Boc/Bom, Cys Trt/Acm/StBu/Mmt/Mob, Lys Boc/Alloc/Mtt/ivDde/Dde,
    Asp/Glu OtBu, Asn/Gln Trt, Ser/Thr/Tyr tBu, Trp Boc) + blocks.yaml
    alternatives (His Tos, Asp/Glu OBzl/OAll, Ser/Thr Bzl/Trt, Tyr Bzl/2-ClZ/2-BrZ)
  - Boc side-chain panel (boc-bzl forms): Ser/Thr(Bzl), Cys(Acm/Mob),
    Asp/Glu(OBzl), Lys(2-ClZ/Z), Arg(Tos/NO2), His(DNP), Tyr(2-BrZ), Trp(For)
  - Non-natural residues (blocks.yaml smiles_aliases panel, Nal as 1-/2-isomers):
    Fmoc Aib/Abu/Nva/Nle/Tle/Sar/beta-Ala/Orn/Dab/Dap/Cha/1-Nal/2-Nal/Bpa/Pip/
    Tic/Hyp/5-Ava/Ahx/S5/R8/3-I-Tyr, side-chain protected Orn/Dab/Dap
    (Boc/Alloc/Dde/Mtt) + Hyp(tBu), and D forms of chiral members
    (Abu/Nva/Nle/Tle/Cha/Pip/Tic/1-Nal/2-Nal + Orn/Dab/Dap(Boc))

Verification: expected molecular formula = free aa formula + protection-group
net element delta (atom-counted substituent replacing one H). Status legend:
  verified            formula cross-check passed, SMILES parses, stereo defined
  unverified_formula  record fetched, no expected formula defined for this PG
  formula_mismatch    parses but PubChem formula != expected (kept, for review)
  stereo_undefined    formula ok but no defined alpha stereocenter (chiral target)
  stereo_same_as_L    D-target resolved to the identical compound as L (InChIKey)
  not_found           no PubChem CID under any alias
  parse_failed        SMILES unparseable by RDKit

Env: PUBCHEM_LIMIT (first N), PUBCHEM_KEYS (comma-separated subset for smoke),
PUBCHEM_REDOWNLOAD=1 (ignore resume).
No fabrication: statuses are recorded per target, mismatches are kept and flagged.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests
from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

BASE = Path(__file__).resolve().parents[3] / "data/external/pubchem_monomers"
RAW = BASE / "raw" / "pubchem_monomers.jsonl"
CSV = BASE / "monomers.csv"
PROV = BASE / "provenance.json"
README = BASE / "README.md"
SHA = BASE / "SHA256SUMS.txt"
ZIP = BASE / "PubChem_ProtectedAminoAcids.zip"
SUMMARY = BASE / "download_summary.json"
LOG = BASE / "download.log"
SDF3D = BASE / "sdf_3d"
SDF2D = BASE / "sdf_2d"

API = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
UA = "pepsynth-external-data/0.1 (contact: https://github.com/Ian233306/pepsynth)"
RATE = 0.35          # PUG REST limit is 5 req/s; stay below
RETRIES = 5
BACKOFF = [5, 10, 20, 40, 80]
MAX_NET_FAIL = 30
LIMIT = int(os.environ.get("PUBCHEM_LIMIT", "0"))
KEYS = [k.strip() for k in os.environ.get("PUBCHEM_KEYS", "").split(",") if k.strip()]
REDOWNLOAD = os.environ.get("PUBCHEM_REDOWNLOAD", "") == "1"

_props_url_lock = {"last": 0.0}
_net_failures = 0

AA20 = {
    # three: (one-letter, english name, free-aa formula, chiral)
    "Gly": ("G", "glycine", "C2H5NO2", False),
    "Ala": ("A", "alanine", "C3H7NO2", True),
    "Val": ("V", "valine", "C5H11NO2", True),
    "Leu": ("L", "leucine", "C6H13NO2", True),
    "Ile": ("I", "isoleucine", "C6H13NO2", True),
    "Pro": ("P", "proline", "C5H9NO2", True),
    "Phe": ("F", "phenylalanine", "C9H11NO2", True),
    "Trp": ("W", "tryptophan", "C11H12N2O2", True),
    "Met": ("M", "methionine", "C5H11NO2S", True),
    "Ser": ("S", "serine", "C3H7NO3", True),
    "Thr": ("T", "threonine", "C4H9NO3", True),
    "Cys": ("C", "cysteine", "C3H7NO2S", True),
    "Asn": ("N", "asparagine", "C4H8N2O3", True),
    "Gln": ("Q", "glutamine", "C5H10N2O3", True),
    "Tyr": ("Y", "tyrosine", "C9H11NO3", True),
    "Asp": ("D", "aspartic acid", "C4H7NO4", True),
    "Glu": ("E", "glutamic acid", "C5H9NO4", True),
    "Lys": ("K", "lysine", "C6H14N2O2", True),
    "Arg": ("R", "arginine", "C6H14N4O2", True),
    "His": ("H", "histidine", "C6H9N3O2", True),
}

N_PROT = {"Fmoc": "C15H10O2", "Boc": "C5H8O2", "Cbz": "C8H6O2"}

SIDE = [
    # (n_prot, aa_three, side group, net element delta or None if not atom-counted)
    # deltas match pepsynth depiction.yaml protecting_groups net deltas
    # (independent atom-counting cross-checked; e.g. Pmc C14H18O3S, ivDde C13H18O2)
    ("Fmoc", "Asp", "OtBu", "C4H8"), ("Fmoc", "Glu", "OtBu", "C4H8"),
    ("Fmoc", "Arg", "Pbf", "C13H16O3S"), ("Fmoc", "Arg", "Pmc", "C14H18O3S"),
    ("Fmoc", "His", "Trt", "C19H14"), ("Fmoc", "His", "Boc", "C5H8O2"),
    ("Fmoc", "Trp", "Boc", "C5H8O2"),
    ("Fmoc", "Cys", "Trt", "C19H14"), ("Fmoc", "Cys", "Acm", "C3H5NO"),
    ("Fmoc", "Asn", "Trt", "C19H14"), ("Fmoc", "Gln", "Trt", "C19H14"),
    ("Fmoc", "Ser", "tBu", "C4H8"), ("Fmoc", "Thr", "tBu", "C4H8"),
    ("Fmoc", "Tyr", "tBu", "C4H8"),
    ("Fmoc", "Lys", "Boc", "C5H8O2"),
    ("Fmoc", "Lys", "Alloc", "C4H4O2"),
    ("Fmoc", "Lys", "ivDde", "C13H18O2"), ("Fmoc", "Lys", "Dde", "C10H12O2"),
    # protected-form variants (depiction.yaml overrides): mtt/stbu/mmt/mob/bom/mts/mtr
    # Mtt = (4-methylphenyl)diphenylmethyl (CAS 167393-62-6: C41H40N2O4 per
    # Novabiochem 8.52065), NOT tris(4-methylphenyl)methyl; delta C20H16 matches
    # depiction.yaml and PubChem CID 10963195
    ("Fmoc", "Lys", "Mtt", "C20H16"),
    ("Fmoc", "Cys", "StBu", "C4H8S"),
    ("Fmoc", "Cys", "Mmt", "C20H16O"),
    ("Fmoc", "Cys", "Mob", "C8H8O"),
    ("Fmoc", "His", "Bom", "C8H8O"),
    ("Fmoc", "Arg", "Mts", "C9H10O2S"),
    ("Fmoc", "Arg", "Mtr", "C10H12O3S"),
    # blocks.yaml alternatives
    ("Fmoc", "His", "Tos", "C7H6O2S"),
    ("Fmoc", "Asp", "OBzl", "C7H6"), ("Fmoc", "Glu", "OBzl", "C7H6"),
    # OAll/OBzl are O-esters of the side-chain COOH: acid H replaced by allyl/benzyl,
    # so their delta lacks the carbonyl (OAll C3H4 != N-Alloc C4H4O2)
    ("Fmoc", "Asp", "OAll", "C3H4"), ("Fmoc", "Glu", "OAll", "C3H4"),
    ("Fmoc", "Ser", "Bzl", "C7H6"), ("Fmoc", "Thr", "Bzl", "C7H6"),
    ("Fmoc", "Tyr", "Bzl", "C7H6"),
    ("Fmoc", "Ser", "Trt", "C19H14"), ("Fmoc", "Thr", "Trt", "C19H14"),
    ("Fmoc", "Tyr", "2-ClZ", "C8H5ClO2"), ("Fmoc", "Tyr", "2-BrZ", "C8H5BrO2"),
    # boc-bzl protected forms: Ser/Thr(Bzl), Cys(Acm/Mob), Asp/Glu(OBzl),
    # Lys(2-ClZ/Z), Arg(Tos/NO2), His(DNP), Tyr(2-BrZ), Trp(For)
    ("Boc", "Ser", "Bzl", "C7H6"), ("Boc", "Thr", "Bzl", "C7H6"),
    ("Boc", "Cys", "Acm", "C3H5NO"), ("Boc", "Cys", "Mob", "C8H8O"),
    ("Boc", "Asp", "OBzl", "C7H6"), ("Boc", "Glu", "OBzl", "C7H6"),
    ("Boc", "Lys", "2-ClZ", "C8H5ClO2"), ("Boc", "Lys", "Z", "C8H6O2"),
    ("Boc", "Arg", "Tos", "C7H6O2S"), ("Boc", "Arg", "NO2", "H-1NO2"),
    ("Boc", "His", "DNP", "C6H2N2O4"),
    ("Boc", "Tyr", "2-BrZ", "C8H5BrO2"),
    ("Boc", "Trp", "For", "CO"),
]

# Non-natural residues aligned with blocks.yaml smiles_aliases panel
# (Nal split into 1-/2-isomers; beta-Ala covers both alias spellings).
# key: (english name, free-residue formula, has defined stereocenter)
UNNAT = {
    "Aib": ("2-aminoisobutyric acid", "C4H9NO2", False),
    "Abu": ("2-aminobutyric acid", "C4H9NO2", True),
    "Nva": ("norvaline", "C5H11NO2", True),
    "Nle": ("norleucine", "C6H13NO2", True),
    "Tle": ("tert-leucine", "C6H13NO2", True),
    "Sar": ("sarcosine", "C3H7NO2", False),
    "beta-Ala": ("beta-alanine", "C3H7NO2", False),
    "Orn": ("ornithine", "C5H12N2O2", True),
    "Dab": ("2,4-diaminobutyric acid", "C4H10N2O2", True),
    "Dap": ("2,3-diaminopropionic acid", "C3H8N2O2", True),
    "Cha": ("3-cyclohexylalanine", "C9H17NO2", True),
    "1-Nal": ("1-naphthylalanine", "C13H13NO2", True),
    "2-Nal": ("2-naphthylalanine", "C13H13NO2", True),
    "Bpa": ("4-benzoylphenylalanine", "C16H15NO3", True),
    "Pip": ("pipecolic acid", "C6H11NO2", True),
    "Tic": ("1,2,3,4-tetrahydroisoquinoline-3-carboxylic acid", "C10H11NO2", True),
    "Hyp": ("4-hydroxyproline", "C5H9NO3", True),
    "5-Ava": ("5-aminopentanoic acid", "C5H11NO2", False),
    "Ahx": ("6-aminohexanoic acid", "C6H13NO2", False),
    "S5": ("2-(4-pentenyl)alanine", "C8H15NO2", True),
    "R8": ("2-(7-octenyl)alanine", "C11H21NO2", True),
    "3-I-Tyr": ("3-iodotyrosine", "C9H10INO3", True),
}

# side-chain protected non-natural monomers (Fmoc panel, like Lys/Hyp patterns)
UNNAT_SIDE = [
    ("Orn", "Boc", "C5H8O2"), ("Orn", "Alloc", "C4H4O2"),
    ("Orn", "Dde", "C10H12O2"), ("Orn", "Mtt", "C20H16"),
    ("Dab", "Boc", "C5H8O2"), ("Dab", "Alloc", "C4H4O2"),
    ("Dab", "Dde", "C10H12O2"),
    ("Dap", "Boc", "C5H8O2"), ("Dap", "Alloc", "C4H4O2"),
    ("Dap", "Dde", "C10H12O2"),
    ("Hyp", "tBu", "C4H8"),
]

UNNAT_D_BASE = ["Abu", "Nva", "Nle", "Tle", "Cha", "Pip", "Tic", "1-Nal", "2-Nal"]
UNNAT_D_SIDE = ["Orn(Boc)", "Dab(Boc)", "Dap(Boc)"]

# aliases that fuzzy-match a constitutional isomer (formula checks cannot tell
# them apart); excluded from the generated chain, exact names go in extras
AMBIGUOUS_ALIASES = {
    ("Ahx", "", "achiral"): {"Fmoc-Ahx-OH", "N-Fmoc-6-aminohexanoic acid"},
}

UNNAT_ALIAS_EXTRAS = {
    ("Aib", "", "achiral"): ["Fmoc-alpha-aminoisobutyric acid", "N-Fmoc-2-aminoisobutyric acid"],
    ("Abu", "", "L"): ["N-Fmoc-L-2-aminobutyric acid"],
    ("Abu", "", "D"): ["N-Fmoc-D-2-aminobutyric acid"],
    ("Nva", "", "L"): ["N-Fmoc-L-norvaline"],
    ("Nva", "", "D"): ["N-Fmoc-D-norvaline"],
    ("Nle", "", "L"): ["N-Fmoc-L-norleucine"],
    ("Nle", "", "D"): ["N-Fmoc-D-norleucine"],
    ("Tle", "", "L"): ["N-Fmoc-L-tert-leucine", "Fmoc-L-tert-leucine"],
    ("Tle", "", "D"): ["N-Fmoc-D-tert-leucine"],
    ("Sar", "", "achiral"): ["Fmoc-sarcosine", "N-Fmoc-sarcosine"],
    ("beta-Ala", "", "achiral"): ["Fmoc-beta-alanine", "Fmoc-beta-Ala-OH"],
    ("Orn", "Boc", "L"): ["N-alpha-Fmoc-N-delta-Boc-L-ornithine", "Fmoc-N-Boc-L-ornithine"],
    ("Orn", "Boc", "D"): ["N-alpha-Fmoc-N-delta-Boc-D-ornithine", "Fmoc-N-Boc-D-ornithine"],
    ("Orn", "Alloc", "L"): ["N-alpha-Fmoc-N-delta-Alloc-L-ornithine"],
    ("Orn", "Dde", "L"): ["N-alpha-Fmoc-N-delta-Dde-L-ornithine"],
    ("Orn", "Mtt", "L"): ["N-alpha-Fmoc-N-delta-Mtt-L-ornithine"],
    ("Dab", "Boc", "L"): ["N-alpha-Fmoc-N-gamma-Boc-L-2,4-diaminobutyric acid"],
    ("Dab", "Boc", "D"): ["N-alpha-Fmoc-N-gamma-Boc-D-2,4-diaminobutyric acid"],
    ("Dab", "Alloc", "L"): ["N-alpha-Fmoc-N-gamma-Alloc-L-2,4-diaminobutyric acid"],
    ("Dab", "Dde", "L"): ["N-alpha-Fmoc-N-gamma-Dde-L-2,4-diaminobutyric acid"],
    ("Dap", "Boc", "L"): ["N-alpha-Fmoc-N-beta-Boc-L-2,3-diaminopropionic acid"],
    ("Dap", "Boc", "D"): ["N-alpha-Fmoc-N-beta-Boc-D-2,3-diaminopropionic acid"],
    ("Dap", "Alloc", "L"): ["N-alpha-Fmoc-N-beta-Alloc-L-2,3-diaminopropionic acid"],
    ("Dap", "Dde", "L"): ["N-alpha-Fmoc-N-beta-Dde-L-2,3-diaminopropionic acid"],
    ("Cha", "", "L"): ["N-Fmoc-L-3-cyclohexylalanine", "Fmoc-L-Cha-OH"],
    ("Cha", "", "D"): ["N-Fmoc-D-3-cyclohexylalanine"],
    ("1-Nal", "", "L"): ["Fmoc-L-1-naphthylalanine"],
    ("1-Nal", "", "D"): ["Fmoc-D-1-naphthylalanine"],
    ("2-Nal", "", "L"): ["Fmoc-L-2-naphthylalanine"],
    ("2-Nal", "", "D"): ["Fmoc-D-2-naphthylalanine"],
    ("Bpa", "", "L"): ["Fmoc-p-benzoyl-L-phenylalanine", "Fmoc-4-benzoyl-L-phenylalanine"],
    ("Pip", "", "L"): ["Fmoc-L-pipecolic acid", "N-Fmoc-L-pipecolic acid"],
    ("Pip", "", "D"): ["Fmoc-D-pipecolic acid", "N-Fmoc-D-pipecolic acid"],
    ("Tic", "", "L"): ["N-Fmoc-1,2,3,4-tetrahydroisoquinoline-3-carboxylic acid",
                       "Fmoc-L-Tic-OH"],
    ("Tic", "", "D"): ["N-Fmoc-D-1,2,3,4-tetrahydroisoquinoline-3-carboxylic acid"],
    ("Hyp", "", "L"): ["Fmoc-trans-4-hydroxy-L-proline", "N-Fmoc-trans-4-hydroxy-L-proline"],
    ("Hyp", "tBu", "L"): ["Fmoc-O-tert-butyl-L-hydroxyproline",
                          "N-Fmoc-O-tert-butyl-L-hydroxyproline"],
    ("5-Ava", "", "achiral"): ["Fmoc-5-aminopentanoic acid", "Fmoc-Ava-OH"],
    # PubChem name lookup is fuzzy and ignores locant digits ("6-amino" hits
    # "2-amino" Fmoc-Nle CID 7009636); use exact-commerce names for Ahx and drop
    # the ambiguous alias entirely
    ("Ahx", "", "achiral"): ["6-(Fmoc-amino)hexanoic acid", "Fmoc-6-Ahx-OH",
                             "N-(9H-fluoren-9-ylmethoxycarbonyl)-6-aminohexanoic acid"],
    ("S5", "", "L"): ["Fmoc-(S)-2-(4-pentenyl)alanine", "Fmoc-2-amino-2-methylhex-5-enoic acid"],
    ("R8", "", "L"): ["Fmoc-(R)-2-(7-octenyl)alanine", "Fmoc-2-amino-2-methyldec-8-enoic acid"],
    ("3-I-Tyr", "", "L"): ["Fmoc-3-iodo-L-tyrosine", "N-Fmoc-3-iodo-L-tyrosine",
                           "Fmoc-Tyr(3-I)-OH"],
}

STATUS_ORDER = [
    "not_found", "parse_failed", "stereo_same_as_L", "formula_mismatch",
    "stereo_undefined", "unverified_formula", "verified",
]
_PROP_LEGACY = ("MolecularFormula,MolecularWeight,CanonicalSMILES,"
                "IsomericSMILES,InChI,InChIKey,IUPACName,Title")
_PROP_NEW = ("SMILES,ConnectivitySMILES,MolecularFormula,MolecularWeight,"
             "InChI,InChIKey,IUPACName,Title")


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def parse_formula(f: str) -> Counter:
    # supports negative counts like depiction.yaml's "H-1NO2" (net delta for NO2)
    c: Counter = Counter()
    for el, num in re.findall(r"([A-Z][a-z]?)(-?\d*)", f):
        c[el] += int(num) if num else 1
    return c


def hill(c: Counter) -> str:
    assert all(v >= 0 for v in c.values()), c
    out = []
    for el in ("C", "H"):
        if c.get(el):
            out.append(el + (str(c[el]) if c[el] > 1 else ""))
    for el in sorted(k for k in c if k not in ("C", "H")):
        out.append(el + (str(c[el]) if c[el] > 1 else ""))
    return "".join(out)


def add_formula(a: str, b: str) -> str:
    return hill(parse_formula(a) + parse_formula(b))


def build_targets() -> list[dict]:
    targets: list[dict] = []
    for n_prot, pg_delta in N_PROT.items():
        for aa3, (_, _, aa_f, chiral) in AA20.items():
            targets.append({
                "key": f"{n_prot}-{aa3}", "n_prot": n_prot, "side_prot": "",
                "aa_three": aa3, "stereo": "achiral" if aa3 == "Gly" else "L",
                "chiral_expected": chiral,
                "expected_formula": add_formula(aa_f, pg_delta),
                "expected_basis": f"free {aa_f} + {n_prot} delta {pg_delta}",
            })
    for aa3, (_, _, aa_f, chiral) in AA20.items():
        if not chiral:
            continue
        targets.append({
            "key": f"Fmoc-D-{aa3}", "n_prot": "Fmoc", "side_prot": "",
            "aa_three": aa3, "stereo": "D", "chiral_expected": True,
            "expected_formula": add_formula(aa_f, N_PROT["Fmoc"]),
            "expected_basis": f"free {aa_f} + Fmoc delta C15H10O2",
        })
    for n_prot, aa3, pg, delta in SIDE:
        _, _, aa_f, _ = AA20[aa3]
        ef = add_formula(aa_f, add_formula(N_PROT[n_prot], delta)) if delta else None
        basis = (f"free {aa_f} + {n_prot} delta {N_PROT[n_prot]} + {pg} delta {delta}"
                 if delta else "group delta not atom-counted here; formula recorded as-is")
        targets.append({
            "key": f"{n_prot}-{aa3}({pg})", "n_prot": n_prot, "side_prot": pg,
            "aa_three": aa3, "stereo": "achiral" if aa3 == "Gly" else "L",
            "chiral_expected": AA20[aa3][3],
            "expected_formula": ef, "expected_basis": basis,
        })
    fmoc = N_PROT["Fmoc"]
    for key3, (full, aa_f, chiral) in UNNAT.items():
        targets.append({
            "key": f"Fmoc-{key3}", "n_prot": "Fmoc", "side_prot": "",
            "aa_three": key3, "stereo": "L" if chiral else "achiral",
            "chiral_expected": chiral,
            "expected_formula": add_formula(aa_f, fmoc),
            "expected_basis": f"free {aa_f} + Fmoc delta {fmoc} (non-natural {full})",
        })
    for aa3, pg, delta in UNNAT_SIDE:
        aa_f = UNNAT[aa3][1]
        targets.append({
            "key": f"Fmoc-{aa3}({pg})", "n_prot": "Fmoc", "side_prot": pg,
            "aa_three": aa3, "stereo": "L", "chiral_expected": True,
            "expected_formula": add_formula(aa_f, add_formula(fmoc, delta)),
            "expected_basis": (f"free {aa_f} + Fmoc delta {fmoc} + {pg} delta {delta} "
                               f"(non-natural {UNNAT[aa3][0]})"),
        })
    for key3 in UNNAT_D_BASE:
        aa_f = UNNAT[key3][1]
        targets.append({
            "key": f"Fmoc-D-{key3}", "n_prot": "Fmoc", "side_prot": "",
            "aa_three": key3, "stereo": "D", "chiral_expected": True,
            "expected_formula": add_formula(aa_f, fmoc),
            "expected_basis": f"free {aa_f} + Fmoc delta {fmoc} (non-natural D form)",
        })
    for core in UNNAT_D_SIDE:
        aa3, pg = core.split("(")
        pg = pg.rstrip(")")
        aa_f = UNNAT[aa3][1]
        delta = next(d for a, p, d in UNNAT_SIDE if a == aa3 and p == pg)
        targets.append({
            "key": f"Fmoc-D-{core}", "n_prot": "Fmoc", "side_prot": pg,
            "aa_three": aa3, "stereo": "D", "chiral_expected": True,
            "expected_formula": add_formula(aa_f, add_formula(fmoc, delta)),
            "expected_basis": (f"free {aa_f} + Fmoc delta {fmoc} + {pg} delta {delta} "
                               f"(non-natural D form)"),
        })
    return targets


SIDE_ALIAS_EXTRAS = {
    # PubChem naming variants for hard-to-match protecting groups
    ("Tyr", "2-ClZ"): ["{n}-Tyr(2-Cl-Z)-OH", "{n}-Tyr(2Cl-Z)-OH"],
    ("Tyr", "2-BrZ"): ["{n}-Tyr(2-Br-Z)-OH", "{n}-Tyr(2BrZ)-OH"],
    ("Lys", "2-ClZ"): ["{n}-Lys(2-Cl-Z)-OH", "{n}-Lys(2Cl-Z)-OH"],
    ("Arg", "NO2"): ["{n}-Arg(Nω-NO2)-OH", "N-alpha-{n}-Nomega-nitro-L-arginine"],
    ("His", "DNP"): ["{n}-His(2,4-DNP)-OH", "{n}-His(Dnp)-OH"],
    ("Trp", "For"): ["{n}-Trp(CHO)-OH", "N-alpha-{n}-N-formyl-L-tryptophan"],
    ("Lys", "Z"): ["{n}-Lys(Cbz)-OH", "{n}-Lys(benzyloxycarbonyl)-OH"],
    ("Cys", "StBu"): ["{n}-Cys(S-tBu)-OH", "{n}-S-tert-butylsulfenyl-L-cysteine"],
}


def aliases_for(t: dict) -> list[str]:
    aa3, n, pg, st = t["aa_three"], t["n_prot"], t["side_prot"], t["stereo"]
    out: list[str] = []
    if aa3 in UNNAT:
        full = UNNAT[aa3][0]
        core = f"{aa3}({pg})" if pg else aa3
        if st == "D":
            out += [f"Fmoc-D-{core}-OH", f"N-Fmoc-D-{full}"]
        elif st == "achiral":
            out += [f"Fmoc-{core}-OH", f"N-Fmoc-{full}"]
        else:
            out += [f"Fmoc-{core}-OH", f"Fmoc-L-{core}-OH", f"N-Fmoc-L-{full}"]
        out += UNNAT_ALIAS_EXTRAS.get((aa3, pg, st), [])
        skip = AMBIGUOUS_ALIASES.get((aa3, pg, st), set())
        return [a for a in out if a not in skip]
    full = AA20[aa3][1]
    if pg:
        core = f"{aa3}({pg})"
        out += [f"{n}-{core}-OH", f"{n}-L-{core}-OH", f"{n}-{core}"]
        for tpl in SIDE_ALIAS_EXTRAS.get((aa3, pg), []):
            out.append(tpl.format(n=n))
        return out
    if st == "D":
        out += [f"{n}-D-{aa3}-OH", f"N-{n}-D-{full}"]
    elif st == "achiral":
        out += [f"{n}-{aa3}-OH", f"N-{n}-{full}"]
    else:
        out += [f"{n}-L-{aa3}-OH", f"{n}-{aa3}-OH", f"N-{n}-L-{full}"]
    if n == "Cbz":
        out += [f"Z-L-{aa3}-OH" if st == "L" else f"Z-{aa3}-OH",
                f"N-benzyloxycarbonyl-L-{full}" if st == "L" else f"N-benzyloxycarbonyl-D-{full}"]
    if n == "Boc" and st == "L":
        out.append(f"N-alpha-Boc-L-{full}")
    return out


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "application/json"})
    return s


def pug_get(s: requests.Session, url: str, params: dict | None = None) -> tuple[int, object]:
    """Rate-limited GET returning (http_status, parsed json or text)."""
    global _net_failures
    wait = RATE - (time.time() - _props_url_lock["last"])
    if wait > 0:
        time.sleep(wait)
    _props_url_lock["last"] = time.time()
    for attempt, delay in enumerate([0] + BACKOFF):
        if delay:
            log(f"  retry {attempt} in {delay}s: {url[:120]}")
            time.sleep(delay)
        try:
            r = s.get(url, params=params, timeout=60)
            _net_failures = 0
            if r.status_code == 200:
                return 200, r
            if r.status_code in (429, 500, 502, 503, 504):
                continue
            return r.status_code, r
        except requests.RequestException as e:
            _net_failures += 1
            log(f"  network error ({_net_failures}/{MAX_NET_FAIL}): {type(e).__name__}")
            if _net_failures >= MAX_NET_FAIL:
                raise RuntimeError("网络连续失败，中止") from e
            if attempt + 1 >= len(BACKOFF) + 1:
                return 0, e
    return 0, "exhausted retries"


def name_to_cids(s: requests.Session, alias: str) -> tuple[list[int], str]:
    url = f"{API}/compound/name/{quote(alias, safe='')}/cids/JSON"
    code, resp = pug_get(s, url)
    if code == 200:
        return resp.json().get("IdentifierList", {}).get("CID", []) or [], url
    return [], url


def fetch_props(s: requests.Session, cid: int) -> tuple[dict | None, str]:
    for plist, plabel in ((_PROP_LEGACY, "legacy"), (_PROP_NEW, "new")):
        url = f"{API}/compound/cid/{cid}/property/{plist}/JSON"
        code, resp = pug_get(s, url)
        if code == 200:
            p = resp.json()["PropertyTable"]["Properties"][0]
            return {
                "cid": cid,
                "title": p.get("Title", ""),
                "formula": p.get("MolecularFormula", ""),
                "mw": p.get("MolecularWeight", ""),
                "smiles_canonical": p.get("CanonicalSMILES") or p.get("ConnectivitySMILES") or "",
                "smiles_iso": p.get("IsomericSMILES") or p.get("SMILES") or "",
                "inchikey": p.get("InChIKey", ""),
                "inchi": p.get("InChI", ""),
                "iupac": p.get("IUPACName", ""),
            }, f"{url} [{plabel}]"
    return None, f"{API}/compound/cid/{cid}/property/JSON"


def fetch_synonyms(s: requests.Session, cid: int) -> list[str]:
    url = f"{API}/compound/cid/{cid}/synonyms/JSON"
    code, resp = pug_get(s, url)
    if code == 200:
        info = resp.json().get("InformationList", {}).get("Information", [])
        return (info[0].get("Synonym", []) or [])[:10] if info else []
    return []


def fetch_sdf(s: requests.Session, cid: int) -> tuple[str | None, str | None, bool | None]:
    for kind, url in (("3d", f"{API}/compound/cid/{cid}/SDF?record_type=3d"),
                      ("2d", f"{API}/compound/cid/{cid}/SDF")):
        code, resp = pug_get(s, url)
        if code == 200 and "M  END" in resp.text:
            out = (SDF3D if kind == "3d" else SDF2D)
            out.mkdir(parents=True, exist_ok=True)
            path = out / f"{cid}.sdf"
            path.write_text(resp.text, encoding="utf-8", newline="\n")
            ok = Chem.MolFromMolBlock(resp.text.split("$$$$")[0]) is not None
            return kind, str(path.relative_to(BASE)), ok
        if kind == "3d" and code == 404:
            continue
        break
    return None, None, None


def verify_record(t: dict, p: dict, l_inchikey: str | None) -> tuple[str, list[str]]:
    smiles = p["smiles_iso"] or p["smiles_canonical"]
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        return "parse_failed", ["rdkit could not parse SMILES"]
    flags: list[str] = []
    if t["expected_formula"] and p["formula"] and p["formula"] != t["expected_formula"]:
        flags.append(f"formula {p['formula']} != expected {t['expected_formula']}")
    centers = Chem.FindMolChiralCenters(mol, includeUnassigned=False, useLegacyImplementation=False)
    if t["chiral_expected"] and not centers:
        flags.append("no defined stereocenter")
    if t["stereo"] == "D" and l_inchikey and p["inchikey"] and p["inchikey"] == l_inchikey:
        flags.append("InChIKey identical to L target")
    if "formula" in " ".join(flags):
        return "formula_mismatch", flags
    if any("identical to L" in f for f in flags):
        return "stereo_same_as_L", flags
    if any("stereocenter" in f for f in flags):
        return "stereo_undefined", flags
    if not t["expected_formula"]:
        return "unverified_formula", flags
    return "verified", flags


def worst(a: str, b: str) -> str:
    return a if STATUS_ORDER.index(a) < STATUS_ORDER.index(b) else b


def aa_one_of(key: str) -> str:
    return AA20[key][0] if key in AA20 else "X"


def n_centers(smiles: str) -> int | str:
    if not smiles:
        return ""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return ""
    return len(Chem.FindMolChiralCenters(
        mol, includeUnassigned=False, useLegacyImplementation=False))


def main() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    RAW.parent.mkdir(parents=True, exist_ok=True)
    targets = build_targets()
    if KEYS:
        targets = [t for t in targets if t["key"] in KEYS]
    elif LIMIT:
        targets = targets[:LIMIT]
    log(f"targets={len(targets)} rate={RATE}s keys={KEYS or '-'} limit={LIMIT or 'all'} redownload={REDOWNLOAD}")

    done: dict[str, dict] = {}
    if RAW.exists() and not REDOWNLOAD:
        with open(RAW, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                    done[rec["target_key"]] = rec
                except Exception:
                    pass
        log(f"resume: {len(done)} targets already recorded")

    s = session()
    l_keys: dict[str, str | None] = {}   # L-form inchikey by (n_prot, aa3, side)
    prov: dict = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "api_base": API, "rate_seconds": RATE,
                  "user_agent": UA, "per_target": {}}
    if PROV.exists():   # resume: keep traces of targets already recorded
        try:
            old = json.loads(PROV.read_text(encoding="utf-8"))
            prov["per_target"].update(old.get("per_target", {}))
        except Exception as e:
            log(f"provenance merge failed ({type(e).__name__}); starting fresh")

    for t in targets:
        key = t["key"]
        if key in done:
            continue
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        trace = {"aliases": []}
        status = "not_found"
        chosen: dict | None = None
        chosen_flags: list[str] = []
        alias_used = ""
        try:
            l_key_id = f"{t['n_prot']}-{t['aa_three']}" + (
                f"({t['side_prot']})" if t["side_prot"] else "")
            l_inchikey = l_keys.get(l_key_id) if t["stereo"] == "D" else None

            for alias in aliases_for(t):
                cids, url = name_to_cids(s, alias)
                trace["aliases"].append({"alias": alias, "url": url, "cids": cids})
                if not cids:
                    continue
                for cid in cids[:3]:
                    p, purl = fetch_props(s, cid)
                    if p is None:
                        continue
                    st, flags = verify_record(t, p, l_inchikey)
                    log(f"  {key} cid={cid} {st} flags={flags}")
                    pick = (chosen is None
                            or STATUS_ORDER.index(st) > STATUS_ORDER.index(chosen["status"])
                            or (st == chosen["status"] and len(flags) < len(chosen_flags)))
                    if pick:
                        chosen = {**p, "status": st, "_purl": purl}
                        chosen_flags = flags
                        alias_used = alias
                    if st == "verified":
                        break
                if chosen and chosen["status"] == "verified":
                    break
            status = chosen["status"] if chosen else "not_found"

            record = {**t, "target_key": key, "retrieved_at": started,
                      "alias_used": alias_used, "status": status,
                      "flags": chosen_flags, "props": chosen, "sdf_type": None,
                      "sdf_path": None, "sdf_rdkit_ok": None, "synonyms": []}
            if chosen:
                record["synonyms"] = fetch_synonyms(s, chosen["cid"])
                sdf_type, sdf_path, sdf_ok = fetch_sdf(s, chosen["cid"])
                record.update({"sdf_type": sdf_type, "sdf_path": sdf_path,
                               "sdf_rdkit_ok": sdf_ok})
                src = f"{API}/compound/cid/{chosen['cid']}"
                record["source_url"] = f"{src} (props/synonyms/SDF via PUG REST)"
                if t["stereo"] != "D":
                    l_keys[l_key_id] = chosen.get("inchikey") or ""
                else:
                    record["l_reference_key"] = l_key_id
                    record["l_reference_inchikey"] = l_inchikey
            else:
                record["source_url"] = ""
            trace["chosen_cid"] = (chosen or {}).get("cid")
            trace["props_url"] = (chosen or {}).get("_purl", "")
            prov["per_target"][key] = trace
            done[key] = record
            with open(RAW, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            cid_out = (record["props"] or {}).get("cid") if record["props"] else None
            log(f"{key}: {status} cid={cid_out}")
        except RuntimeError:
            raise
        except Exception as e:
            log(f"{key}: UNEXPECTED {type(e).__name__}: {e}")
            record = {**t, "target_key": key, "retrieved_at": started,
                      "alias_used": alias_used, "status": "not_found",
                      "flags": [f"unexpected {type(e).__name__}: {e}"],
                      "props": None, "sdf_type": None, "sdf_path": None,
                      "sdf_rdkit_ok": None, "synonyms": [], "source_url": ""}
            done[key] = record
            with open(RAW, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    write_outputs(done, prov, len(targets))
    log("done")


def write_outputs(done: dict[str, dict], prov: dict, n_targets: int) -> None:
    counts: Counter = Counter(r["status"] for r in done.values())
    log(f"status counts: {dict(counts)}")

    rows = []
    for key in sorted(done):
        r = done[key]
        p = r.get("props") or {}
        rows.append({
            "target_key": key, "n_prot": r["n_prot"], "side_prot": r["side_prot"],
            "aa_three": r["aa_three"], "aa_one": aa_one_of(r["aa_three"]),
            "stereo": r["stereo"],
            "expected_formula": r["expected_formula"] or "",
            "expected_basis": r["expected_basis"],
            "formula_reported": p.get("formula", ""), "formula_match":
                "" if not (r["expected_formula"] and p.get("formula")) else
                str(p["formula"] == r["expected_formula"]),
            "cid": p.get("cid", ""), "title": p.get("title", ""),
            "mw": p.get("mw", ""),
            "canonical_smiles": p.get("smiles_canonical", ""),
            "isomeric_smiles": p.get("smiles_iso", ""),
            "inchikey": p.get("inchikey", ""), "inchi": p.get("inchi", ""),
            "iupac_name": p.get("iupac", ""),
            "synonyms": " | ".join(r.get("synonyms", [])[:5]),
            "defined_chiral_centers": n_centers(
                p.get("smiles_iso") or p.get("smiles_canonical") or ""),
            "sdf_type": r.get("sdf_type") or "", "sdf_rdkit_ok": r.get("sdf_rdkit_ok"),
            "alias_used": r.get("alias_used", ""), "status": r["status"],
            "flags": " | ".join(r.get("flags", [])),
            "source_url": r.get("source_url", ""),
        })
    with open(CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    prov["retrieved_targets"] = len(done)
    PROV.write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")

    now = datetime.now(timezone.utc).date().isoformat()
    n_sdf3 = len(list(SDF3D.glob("*.sdf"))) if SDF3D.exists() else 0
    n_sdf2 = len(list(SDF2D.glob("*.sdf"))) if SDF2D.exists() else 0
    README.write_text(f"""# PubChem 保护氨基酸单体包（{now}）

来源：PubChem PUG REST（{API}），逐条 CID 检索与记录下载；检索日 {now}。
PubChem 数据为公共领域声明（无使用限制），每条记录含 CID 与 source_url，可回溯官方条目。

## 范围（对齐 pepsynth 保护形式）

- N-Fmoc / N-Boc / N-Cbz × 20 个 L-氨基酸（含 Gly）——对应 fmoc-tbu / boc-bzl / z 三种基础保护形式
- N-Fmoc × 19 个 D-氨基酸——与对应 L 目标做 InChIKey 立体交叉校验
- Fmoc 侧链面板：fmoc-tbu 全系变体（pmc/acm/mtt/alloc/ivdde/dde/mob/stbu/mmt/bom/mts/mtr）
  的全部残基/保护基对 + blocks.yaml 替代项（Arg Pbf/Pmc/Mts/Mtr、His Trt/Boc/Bom/Tos、
  Cys Trt/Acm/StBu/Mmt/Mob、Lys Boc/Alloc/Mtt/ivDde/Dde、Asp/Glu OtBu/OBzl/OAll、
  Ser/Thr tBu/Bzl/Trt、Tyr tBu/Bzl/2-ClZ/2-BrZ、Trp Boc、Asn/Gln Trt）
- Boc 侧链面板（boc-bzl 系形式）：Ser/Thr(Bzl)、Cys(Acm/Mob)、Asp/Glu(OBzl)、
  Lys(2-ClZ/Z)、Arg(Tos/NO2)、His(DNP)、Tyr(2-BrZ)、Trp(For)
- 非天然残基（blocks.yaml smiles_aliases 面板，Nal 按 1-/2-异构体拆分）：
  Fmoc Aib/Abu/Nva/Nle/Tle/Sar/beta-Ala/Orn/Dab/Dap/Cha/1-Nal/2-Nal/Bpa/Pip/
  Tic/Hyp/5-Ava/Ahx/S5/R8/3-I-Tyr 基础单体；侧链保护 Orn/Dab/Dap(Boc/Alloc/Dde/Mtt)、
  Hyp(tBu)；手性成员的 D 形式（Abu/Nva/Nle/Tle/Cha/Pip/Tic/1-Nal/2-Nal 基础 +
  Orn/Dab/Dap(Boc)）与对应 L 目标做 InChIKey 立体交叉校验；aa_one 列非天然残基记 X

共 {len(done)} 个目标。覆盖口径：17 个保护形式的 L 型残基/保护基对 + 未保护
Fmoc-D + 已列的 45 个非天然形式（blocks.yaml 推荐/替代保护基与 smiles_aliases
全面板）；D-侧链保护等缺口不在目标表（Fmoc-D-Ser(tBu)、Fmoc-D-Cys(Trt) 等未收录），
可按需扩表重跑。

## 文件

- `monomers.csv`：主表（一行一目标；CID/SMILES/InChI/InChIKey/MW/预期分子式/核对状态/来源 URL）
- `raw/pubchem_monomers.jsonl`：完整记录（含别名解析轨迹、标志、同义词前 10 条）
- `sdf_3d/`、`sdf_2d/`：按 CID 的 3D/2D SDF（3D 缺失时回退 2D，sdf_type 列注明）
- `provenance.json`：每个目标的检索轨迹（别名→CID 列表→选中 CID）
- `SHA256SUMS.txt`：包内全部文件（除其自身）的 SHA-256
- `PubChem_ProtectedAminoAcids.zip`：以上全部内容的打包

## 核对方法与状态

预期分子式 = 游离氨基酸分子式 + 保护基净元素增量（以基团原子计数、替换一个 H 推得，
增量值与 pepsynth depiction.yaml protecting_groups 表一致（双源对照），如 Fmoc +C15H10O2、
Boc +C5H8O2、Cbz/Z +C8H6O2、tBu/OtBu +C4H8、Trt +C19H14、Pbf +C13H16O3S、Pmc +C14H18O3S、
Acm +C3H5NO、Alloc +C4H4O2、OAll +C3H4（O-酯，非 N-氨基甲酸酯）、ivDde +C13H18O2、Dde +C10H12O2；NO2 以负计数
H-1NO2 表示）。

状态：verified（分子式核对通过+SMILES 可解析+手性中心有定义）／
unverified_formula（无预期分子式，按原样记录）／formula_mismatch（分子式与预期不符，
保留待人工复核）／stereo_undefined（手性目标无定义立体中心）／
stereo_same_as_L（D 目标解析到与 L 相同化合物）／not_found／parse_failed。

## 缺口（不伪造）

- {counts.get('not_found', 0)} 个目标 not_found（别名全部未命中，见 provenance.json 轨迹）
- formula_mismatch {counts.get('formula_mismatch', 0)} 条、stereo_undefined {counts.get('stereo_undefined', 0)} 条、
  stereo_same_as_L {counts.get('stereo_same_as_L', 0)} 条、unverified_formula {counts.get('unverified_formula', 0)} 条
- SDF：3D {n_sdf3} 个、2D {n_sdf2} 个（RDKit 可解析性见 sdf_rdkit_ok 列）
- 名称匹配依赖 PubChem 同义词；商业目录（Novabiochem/Bachem）牌号未收录

重新生成：`python scripts/download_pubchem_monomers.py`（PUBCHEM_LIMIT=4 冒烟；
PUBCHEM_REDOWNLOAD=1 忽略断点全量重下）。
""", encoding="utf-8", newline="\n")

    files = [CSV, PROV, README, RAW] + sorted(SDF3D.glob("*.sdf")) + sorted(SDF2D.glob("*.sdf"))
    with open(SHA, "w", encoding="utf-8", newline="\n") as f:
        for p in files:
            if p.exists():
                f.write(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(BASE).as_posix()}\n")

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for p in [SHA] + files:   # zip is self-contained; SHA256SUMS lists all but itself
            if p.exists():
                z.write(p, p.relative_to(BASE).as_posix())

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "targets": len(done), "retrieved": len(done),
        "status_counts": dict(counts),
        "sdf_3d": n_sdf3, "sdf_2d": n_sdf2,
        "zip_sha256": hashlib.sha256(ZIP.read_bytes()).hexdigest(),
        "zip_bytes": ZIP.stat().st_size,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    log(f"summary: {json.dumps(summary, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
