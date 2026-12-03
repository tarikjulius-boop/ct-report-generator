#!/usr/bin/env python3
"""MRI Protocoller — draft Siemens MRI protocols from brief clinical details.

Usage:
    python3 mri_protocoller.py "65M sudden left arm weakness, ?acute stroke"
    python3 mri_protocoller.py --region liver "3cm hepatic lesion on US, ?HCC"
    python3 mri_protocoller.py --demo
    python3 mri_protocoller.py --list

Draft output for radiologist review. Not a substitute for local protocols,
MR safety screening, or clinical judgement.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class Seq:
    plane: str
    name: str
    purpose: str = ""
    phase: str = "routine"      # routine | supplemental | post-contrast


@dataclass
class Region:
    key: str
    label: str
    keywords: List[str]
    base: List[Seq]
    contrast: Optional[List[Seq]] = None
    note: str = ""


@dataclass
class Flag:
    key: str
    label: str
    keywords: List[str]
    regions: Optional[Set[str]] = None          # None = applies to any region
    add: Dict[str, List[Seq]] = field(default_factory=dict)   # region key or "*"
    remove: Tuple[str, ...] = ()                # drop base seqs whose name contains these
    note: str = ""
    region_hint: Optional[str] = None           # pulls region selection this way


def post_t1(plane: str, name: str = "T1 TSE", purpose: str = "post-gadolinium") -> Seq:
    return Seq(plane, f"{name} + Gd (fat-sat)", purpose, phase="post-contrast")


REGIONS: List[Region] = [
    Region(
        "brain", "Brain",
        ["brain", "head", "cerebral", "stroke", "cva", "tia", "infarct", "haemorrhage",
         "hemorrhage", "seizure", "epilepsy", "dementia", "headache", "ms", "demyelinat",
         "tumour", "tumor", "glioma", "metast", "abscess", "encephal", "vertigo (central)",
         "collapse", "neurolog"],
        [
            Seq("Sag", "T2 TSE", "localiser / orientation"),
            Seq("Ax", "T2 TSE", "gross anatomy, masses"),
            Seq("Ax", "T2-FLAIR", "white matter, CSF-space lesions"),
            Seq("Ax", "DWI (b=0,1000) + ADC", "acute infarct / cellularity"),
            Seq("Ax", "SWI (or T2* GRE)", "blood products, calcium"),
            Seq("Ax", "T1 SE/TSE", "anatomy, T1-shortening lesions"),
            Seq("Sag", "T1 SE/TSE (or 3D MPRAGE)", "anatomy, midline"),
        ],
        contrast=[
            Seq("Ax", "T1 SE/TSE + Gd", "enhancing lesion", phase="post-contrast"),
            Seq("Cor", "T1 SE/TSE + Gd", "enhancing lesion", phase="post-contrast"),
        ],
    ),
    Region(
        "pituitary", "Pituitary (sella)",
        ["pituitary", "sella", "prolactin", "cushing", "acromegaly", "microadenoma",
         "macroadenoma", "hypopituitar", "amenorrhoea with galactorrhoea"],
        [
            Seq("Sag", "T1 thin-slice (2–3 mm)", "sella anatomy"),
            Seq("Cor", "T2 thin-slice", "sella / cavernous sinus"),
            Seq("Cor", "T1 thin-slice", "sella anatomy"),
        ],
        contrast=[
            Seq("Cor", "T1 thin-slice + Gd", "microadenoma (dynamic if available)", phase="post-contrast"),
            Seq("Sag", "T1 thin-slice + Gd", "stalk / adenoma", phase="post-contrast"),
        ],
        note="Dynamic post-Gd T1 (coronal every 20–30 s) helps microadenoma detection.",
    ),
    Region(
        "orbit", "Orbits",
        ["orbit", "proptosis", "optic neuritis", "optic nerve", "retrobulbar",
         "thyroid eye disease", "uveitis"],
        [
            Seq("Ax", "T2 TSE fat-sat (thin, 3 mm)", "optic nerve, muscle cones"),
            Seq("Cor", "T2 TSE fat-sat", "extraocular muscles"),
            Seq("Ax", "T1 SE/TSE", "anatomy"),
            Seq("Cor", "T1 SE/TSE", "anatomy"),
        ],
        contrast=[
            Seq("Ax", "T1 + Gd fat-sat", "optic nerve enhancement", phase="post-contrast"),
            Seq("Cor", "T1 + Gd fat-sat", "optic nerve enhancement", phase="post-contrast"),
        ],
    ),
    Region(
        "iac", "IAC / CPA",
        ["iac", "internal auditory", "hearing loss", "tinnitus", "vestibular schwannoma",
         "acoustic neuroma", "cpa", "cerebellopontine", "facial palsy (suspected lesion)"],
        [
            Seq("Sag", "T2 TSE (brain localiser)", "orientation"),
            Seq("Ax", "3D CISS / 3D T2-SPACE", "CN VII/VIII, IAC detail"),
            Seq("Ax", "T2 TSE", "CPA masses"),
            Seq("Ax", "T1 SE/TSE", "anatomy"),
        ],
        contrast=[
            Seq("Ax", "T1 + Gd fat-sat", "schwannoma / leptomeningeal disease", phase="post-contrast"),
            Seq("Cor", "T1 + Gd fat-sat", "CPA / skull base", phase="post-contrast"),
        ],
    ),
    Region(
        "neck", "Neck soft tissue",
        ["neck lump", "neck mass", "thyroid nodule", "thyroid", "pharynx", "larynx",
         "cervical lymphaden", "parotid", "submandibular"],
        [
            Seq("Ax", "T1 TSE", "anatomy, nodal level"),
            Seq("Ax", "T2 TSE fat-sat", "masses, nodes"),
            Seq("Sag", "T2 TSE fat-sat", "extent"),
            Seq("Cor", "T2 TSE fat-sat", "extent"),
        ],
        contrast=[
            Seq("Ax", "T1 + Gd fat-sat", "enhancement pattern", phase="post-contrast"),
            Seq("Cor", "T1 + Gd fat-sat", "nodal disease", phase="post-contrast"),
        ],
    ),
    Region(
        "cspine", "Cervical spine",
        ["c-spine", "cervical spine", "cervical", "myelopathy", "neck pain with arm",
         "cord compression cervical", "whiplash"],
        [
            Seq("Sag", "T1 TSE", "anatomy, marrow"),
            Seq("Sag", "T2 TSE", "discs, cord"),
            Seq("Ax", "T2 TSE (disc levels)", "foraminal / cord compression"),
        ],
        contrast=[
            Seq("Sag", "T1 + Gd fat-sat", "infection / tumour / cord lesion", phase="post-contrast"),
            Seq("Ax", "T1 + Gd fat-sat", "as above", phase="post-contrast"),
        ],
    ),
    Region(
        "tspine", "Thoracic spine",
        ["t-spine", "thoracic spine", "thoracic"],
        [
            Seq("Sag", "T1 TSE", "marrow, cord"),
            Seq("Sag", "T2 TSE", "cord, discs"),
            Seq("Ax", "T2 TSE (level of interest)", "cord compression"),
        ],
        contrast=[
            Seq("Sag", "T1 + Gd fat-sat", "cord / marrow lesion", phase="post-contrast"),
            Seq("Ax", "T1 + Gd fat-sat", "as above", phase="post-contrast"),
        ],
    ),
    Region(
        "lspine", "Lumbar spine",
        ["l-spine", "lumbar spine", "lumbar", "lumbago", "back pain", "sciatica",
         "radiculopathy", "disc herniation", "disc prolapse", "cauda equina",
         "spondylolisthesis", "spinal stenosis"],
        [
            Seq("Sag", "T1 TSE", "marrow, listhesis"),
            Seq("Sag", "T2 TSE", "discs, canal"),
            Seq("Ax", "T2 TSE (at disc levels)", "disc / foraminal disease"),
        ],
        contrast=[
            Seq("Sag", "T1 + Gd fat-sat", "discitis / tumour / post-op scar", phase="post-contrast"),
            Seq("Ax", "T1 + Gd fat-sat", "as above", phase="post-contrast"),
        ],
    ),
    Region(
        "wspine", "Whole spine",
        ["whole spine", "spine metast", "cord compression", "cord", "paraparesis",
         "drop metastasis", "cord lesion", "leptomeningeal"],
        [
            Seq("Sag", "T1 TSE (whole spine)", "marrow survey"),
            Seq("Sag", "T2 TSE (whole spine)", "cord, discs"),
            Seq("Sag", "STIR (whole spine)", "marrow oedema, metastases"),
        ],
        contrast=[
            Seq("Sag", "T1 + Gd fat-sat (whole spine)", "metastases / cord lesion", phase="post-contrast"),
        ],
    ),
    Region(
        "sacrum", "Sacrum / SI joints",
        ["sacrum", "sacroili", "si joint", "sacral", "ankylosing spondylitis",
         "sacroiliitis"],
        [
            Seq("Cor", "T1 TSE (semi-coronal)", "SI joints"),
            Seq("Cor", "STIR", "bone marrow oedema"),
            Seq("Sag", "T1 TSE", "sacrum"),
            Seq("Ax", "T2 TSE fat-sat", "soft tissue"),
        ],
    ),
    Region(
        "shoulder", "Shoulder",
        ["shoulder", "rotator cuff", "supraspinatus", "bankart", "slap",
         "subacromial", "acromioclavicular", "frozen shoulder"],
        [
            Seq("Cor", "T1 TSE (oblique)", "anatomy, cuff"),
            Seq("Cor", "PD/T2 TSE fat-sat (oblique)", "cuff tears, oedema"),
            Seq("Sag", "T2 TSE fat-sat (oblique)", "cuff, labrum, AC joint"),
            Seq("Ax", "T2 TSE fat-sat", "labrum, subscapularis"),
        ],
        note="If labral pathology/instability suspected: consider MR arthrogram (intra-articular Gd) per local practice, ± ABER position.",
    ),
    Region(
        "elbow", "Elbow",
        ["elbow", "tennis elbow", "golfer's elbow", "ulnar collateral ligament elbow",
         "distal biceps"],
        [
            Seq("Cor", "T1 TSE", "anatomy"),
            Seq("Cor", "PD/T2 TSE fat-sat", "ligaments, tendons"),
            Seq("Sag", "T2 TSE fat-sat", "tendons, marrow"),
            Seq("Ax", "T2 TSE fat-sat", "nerves, tendons"),
        ],
    ),
    Region(
        "wrist", "Wrist",
        ["wrist", "carpal", "scaphoid", "tfcc", "de quervain", "carpal tunnel"],
        [
            Seq("Cor", "T1 TSE", "marrow, carpal bones"),
            Seq("Cor", "PD/T2 TSE fat-sat", "TFCC, ligaments"),
            Seq("Ax", "T2 TSE fat-sat", "tendons, median nerve"),
            Seq("Sag", "T2 TSE fat-sat", "carpal alignment"),
        ],
    ),
    Region(
        "hand", "Hand / fingers",
        ["hand", "finger", "thumb", "trigger finger", "flexor pulley"],
        [
            Seq("Cor", "T1 TSE", "anatomy"),
            Seq("Cor", "PD/T2 TSE fat-sat", "ligaments, marrow"),
            Seq("Sag", "T2 TSE fat-sat", "tendons"),
            Seq("Ax", "T2 TSE fat-sat", "tendons, pulleys"),
        ],
    ),
    Region(
        "hip", "Hip",
        ["hip", "femoral acetabular", "labrum hip", "avascular necrosis", "avn",
         "transient osteoporosis hip", "groin pain"],
        [
            Seq("Cor", "T1 TSE", "marrow, AVN"),
            Seq("Cor", "STIR (or PD/T2 fat-sat)", "marrow oedema, effusion"),
            Seq("Ax", "T2 TSE fat-sat", "soft tissue, labrum"),
            Seq("Sag", "T2 TSE fat-sat", "labrum, cartilage"),
        ],
    ),
    Region(
        "knee", "Knee",
        ["knee", "menisc", "acl", "pcl", "mcl", "lcl", "cruciate", "patellar tendon",
         "chondromalacia", "popliteal", "locking knee"],
        [
            Seq("Sag", "PD TSE (or T2 FSE)", "menisci, ACL"),
            Seq("Cor", "PD TSE fat-sat", "collaterals, cartilage"),
            Seq("Sag", "T2 TSE fat-sat", "marrow oedema, effusion"),
            Seq("Ax", "PD/T2 TSE fat-sat", "patellofemoral cartilage"),
        ],
    ),
    Region(
        "ankle", "Ankle",
        ["ankle", "achilles", "atfl", "cfl", "ankle sprain", "talar", "sinus tarsi"],
        [
            Seq("Sag", "T1 TSE", "marrow, tendons"),
            Seq("Sag", "PD/T2 TSE fat-sat", "marrow oedema"),
            Seq("Cor", "PD/T2 TSE fat-sat", "ligaments, tendons"),
            Seq("Ax", "PD/T2 TSE fat-sat", "ligaments (ATFL/CFL)"),
        ],
    ),
    Region(
        "foot", "Foot",
        ["foot", "plantar fasciitis", "mortons neuroma", "midfoot", "lisfranc",
         "metatarsal", "toe"],
        [
            Seq("Sag", "T1 TSE", "marrow, alignment"),
            Seq("Sag", "STIR", "marrow oedema"),
            Seq("Ax", "T2 TSE fat-sat", "soft tissue, Morton's"),
            Seq("Cor", "T2 TSE fat-sat", "plantar plate, fascia"),
        ],
    ),
    Region(
        "liver", "Liver / upper abdomen",
        ["liver", "hepatic", "hcc", "hepatocellular", "haemangioma", "hemangioma",
         "liver lesion", "focal nodular", "adenoma liver", "ruq", "liver metast"],
        [
            Seq("Ax", "HASTE (T2)", "lesion detection, fluid"),
            Seq("Ax", "T1 VIBE Dixon (pre-Gd)", "baseline, fat/iron"),
            Seq("Ax", "DWI (b=50,600)", "lesion conspicuity"),
            Seq("Cor", "HASTE", "coverage"),
        ],
        contrast=[
            Seq("Ax", "VIBE + Gd (arterial)", "hypervascular lesions", phase="post-contrast"),
            Seq("Ax", "VIBE + Gd (portal venous)", "hypovascular lesions", phase="post-contrast"),
            Seq("Ax", "VIBE + Gd (delayed 3–5 min)", "washout / fibrosis", phase="post-contrast"),
        ],
        note="If characterising focal liver lesions: consider hepatocyte-specific agent (e.g. Gd-EOB-DTPA/Primovist) with hepatobiliary-phase imaging, per local practice.",
    ),
    Region(
        "mrcp", "MRCP / biliary",
        ["mrcp", "biliary", "bile duct", "choledocholithiasis", "cbd stone",
         "cholangitis", "pbc", "psc", "obstructive jaundice", "gallstone pancreatitis",
         "choledochal"],
        [
            Seq("Cor", "Thick-slab 2D HASTE MRCP (multiple angles)", "duct overview"),
            Seq("Ax/Cor", "3D MRCP (respiratory-triggered SPACE)", "duct detail"),
            Seq("Ax", "HASTE", "pancreas, ducts, fluid"),
            Seq("Ax", "DWI (b=50,800)", "choledocholithiasis / cholangitis"),
            Seq("Cor", "T2 HASTE", "ducts, cysts"),
        ],
        contrast=[
            Seq("Ax", "VIBE + Gd (portal venous)", "cholangiocarcinoma / pancreas", phase="post-contrast"),
        ],
    ),
    Region(
        "renal", "Kidneys / adrenal",
        ["kidney", "renal", "adrenal", "renal lesion", "renal mass", "pheochromocytoma",
         "conn", "addison", "nephrogenic"],
        [
            Seq("Ax", "HASTE", "cysts, hydronephrosis"),
            Seq("Ax", "T1 VIBE Dixon (in/op-phase)", "fat, lipid-rich adenoma"),
            Seq("Cor", "HASTE", "coverage"),
            Seq("Ax", "DWI (b=50,800)", "lesion cellularity"),
        ],
        contrast=[
            Seq("Ax", "VIBE + Gd (corticomedullary → nephrographic → delayed)", "enhancement", phase="post-contrast"),
        ],
        note="Check eGFR before gadolinium; follow local policy for NSF risk groups.",
    ),
    Region(
        "pancreas", "Pancreas",
        ["pancreas", "pancreatic", "ipmn", "insulinoma", "pancreatitis mass"],
        [
            Seq("Ax", "HASTE", "ducts, cysts"),
            Seq("Ax", "T1 VIBE Dixon (pre-Gd, fat-sat)", "pancreatic parenchyma"),
            Seq("Ax", "DWI (b=50,800)", "tumour / inflammation"),
            Seq("Cor", "HASTE", "coverage"),
        ],
        contrast=[
            Seq("Ax", "VIBE + Gd (pancreatic parenchymal → portal venous → delayed)", "hypovascular tumour", phase="post-contrast"),
        ],
        note="Add dedicated 3D MRCP if IPMN/duct involvement suspected.",
    ),
    Region(
        "pelvis", "Pelvis",
        ["pelvis", "uterine", "fibroid", "endometri", "ovarian", "adnexal",
         "rectal", "rectum", "anal cancer", "cervical cancer", "pelvic mass"],
        [
            Seq("Sag", "T2 TSE", "uterus / rectum"),
            Seq("Ax", "T1 TSE", "nodes, anatomy"),
            Seq("Ax", "T2 TSE fat-sat", "lesions, oedema"),
            Seq("Cor", "T2 TSE", "extent"),
        ],
        contrast=[
            Seq("Ax", "T1 + Gd fat-sat", "enhancement", phase="post-contrast"),
            Seq("Sag", "T1 + Gd fat-sat", "enhancement", phase="post-contrast"),
        ],
    ),
    Region(
        "prostate", "Prostate (mpMRI)",
        ["prostate", "psa", "prostatitis", "pi-rads", "pirads"],
        [
            Seq("Ax", "T2 TSE (prostate, thin)", "zonal anatomy"),
            Seq("Cor", "T2 TSE", "zonal anatomy"),
            Seq("Ax", "DWI (b=50, 800, 1400+) + ADC", "PI-RADS"),
            Seq("Ax", "T1 TSE", "post-biopsy haemorrhage"),
        ],
        contrast=[
            Seq("Ax", "3D GRE + Gd dynamic (DCE)", "perfusion (PI-RADS)", phase="post-contrast"),
        ],
        note="PI-RADS v2.1: use 1.5T or 3T with pelvic phased-array coil; anti-peristaltic agent per local practice.",
    ),
    Region(
        "breast", "Breast",
        ["breast", "mammogram lesion", "breast cancer", "breast screening"],
        [
            Seq("Ax", "T1 Dixon", "anatomy, fat/contrast"),
            Seq("Ax", "T2 TSE fat-sat", "cysts, oedema"),
            Seq("Ax", "DWI", "lesion characterisation"),
        ],
        contrast=[
            Seq("Ax", "T1 VIBE + Gd fat-sat (dynamic, bilateral)", "kinetics, morphology", phase="post-contrast"),
        ],
        note="Schedule day 7–14 of cycle if premenopausal; do not delay if urgent.",
    ),
    Region(
        "brachial", "Brachial plexus",
        ["brachial plexus", "brachial", "plexopathy", "erbs", "thoracic outlet"],
        [
            Seq("Cor", "T1 TSE", "anatomy, mass"),
            Seq("Cor", "STIR (or T2 fat-sat)", "plexus signal"),
            Seq("Ax", "T2 TSE fat-sat", "roots, mass"),
        ],
        contrast=[
            Seq("Cor", "T1 + Gd fat-sat", "enhancement", phase="post-contrast"),
        ],
    ),
]

FLAGS: List[Flag] = [
    Flag(
        "stroke", "Acute stroke / infarct",
        ["stroke", "cva", "infarct", "acute neurolog", "sudden weakness", "sudden numbness",
         "facial droop", "dysarthria", "hemiparesis", "hemianopia"],
        regions={"brain"},
        add={"brain": [Seq("Ax", "3D TOF MRA (Circle of Willis)", "large-vessel occlusion")]},
        note="DWI + FLAIR mismatch / perfusion imaging if within thrombolysis/thrombectomy workup; also consider CT first per local stroke pathway.",
    ),
    Flag(
        "tia", "TIA",
        ["tia", "transient ischaemic", "transient ischemic", "amaurosis fugax"],
        regions={"brain"},
        add={"brain": [Seq("Ax", "3D TOF MRA (Circle of Willis)", "vascular assessment")]},
        note="Consider carotid imaging (MRA neck ± contrast) per local pathway.",
    ),
    Flag(
        "aneurysm", "Vascular / aneurysm",
        ["aneurysm", "vascular malformation", "avm", "subarachnoid"],
        regions={"brain"},
        add={"brain": [Seq("Ax", "3D TOF MRA (Circle of Willis)", "aneurysm / AVM")]},
        note="SWI already included for haemorrhage; consider contrast MRA if 3T TOF suboptimal.",
    ),
    Flag(
        "seizure", "Seizure / epilepsy",
        ["seizure", "epilepsy", "fit (neuro)", "status epilepticus"],
        regions={"brain"},
        add={"brain": [
            Seq("Cor", "T2 TSE fat-sat (thin, temporal lobes)", "hippocampus / mesial temporal"),
            Seq("Cor", "T1 + Gd (if new onset)", "underlying lesion", phase="post-contrast"),
        ]},
        note="3D MPRAGE (pre and post-Gd) useful for hippocampal volumetry and lesion localisation.",
    ),
    Flag(
        "ms", "Demyelination / MS",
        ["ms", "multiple sclerosis", "demyelinat", "optic neuritis", "transverse myelitis",
         "cis", "nis"],
        regions={"brain", "wspine", "cspine", "tspine"},
        add={
            "brain": [
                Seq("Sag", "T2-FLAIR (perpendicular to ventricles)", "juxtacortical/periventricular lesions"),
            ],
            "*": [Seq("Sag", "T1 + Gd fat-sat", "cord lesions (McDonald criteria)", phase="post-contrast")],
        },
        note="McDonald criteria: brain + full spinal cord, post-Gd for activity.",
    ),
    Flag(
        "tumour", "Tumour / metastases",
        ["tumour", "tumor", "neoplasm", "cancer", "malignan", "metast", "mets", "mass lesion",
         "oncolog", "carcinoma", "lymphoma", "lesion ?malig", "hcc", "liver lesion",
         "hepatic lesion", "haemangioma", "hemangioma", "renal lesion", "pancreatic lesion",
         "bone lesion"],
        add={"*": []},  # contrast block is added generically below
        note="Post-Gd imaging recommended; consider DWI and advanced imaging (perfusion/spectroscopy in brain, hepatobiliary agent in liver) where available.",
    ),
    Flag(
        "infection", "Infection / inflammation",
        ["infection", "abscess", "osteomyelitis", "discitis", "empyema", "cellulitis",
         "septic arthritis", "myelitis", "encephalitis", "disc space infection"],
        add={"*": []},
        note="Add DWI where possible (abscess restriction) and post-Gd imaging; include STIR/fat-sat for marrow oedema.",
    ),
    Flag(
        "trauma", "Trauma",
        ["trauma", "fracture", "?# ", "fall", "rt mva", "injury", "sprain"],
        add={
            "cspine": [Seq("Sag", "STIR", "occult fracture / ligament injury")],
            "tspine": [Seq("Sag", "STIR", "occult fracture")],
            "lspine": [Seq("Sag", "STIR", "occult fracture / oedema")],
            "knee": [Seq("Cor", "T1 TSE", "occult fracture, marrow")],
            "hip": [],
            "*": [],
        },
        note="Include fluid-sensitive fat-suppressed sequences (STIR/fat-sat) for occult fracture and soft-tissue oedema.",
    ),
    Flag(
        "inflammatory", "Inflammatory arthritis / enthesitis",
        ["arthritis", "enthesitis", "sacroiliitis", "inflammatory back pain",
         "psoriatic", "rheumatoid", "synovitis"],
        add={"*": [Seq("Sag", "STIR (or T2 fat-sat)", "marrow/soft-tissue oedema")]},
        note="Consider post-Gd fat-sat T1 for synovitis if needed.",
    ),
    Flag(
        "labrum", "Shoulder instability / labrum",
        ["bankart", "slap", "shoulder dislocation", "labral tear", "instability"],
        regions={"shoulder"},
        note="MR arthrogram (intra-articular Gd, ± ABER) significantly improves labral assessment — arrange as MRA study.",
    ),
    Flag(
        "contrast", "Explicit contrast request",
        ["with contrast", "with gadolinium", "post-gadolinium", "+ gad", "w/ contrast",
         "with gd"],
        add={"*": []},
        note="Contrast explicitly requested.",
    ),
]

SAFETY_PATTERNS: List[Tuple[str, str]] = [
    (r"pacemaker|icd|implantable (cardioverter|defib)|loop recorder",
     "Implanted cardiac device documented: verify MR-conditional status, device programming, and monitoring per local MR safety policy BEFORE booking."),
    (r"aneurysm clip|neurostimulator|cochlear implant|metal fragment|shrapnel|bullet",
     "Ferromagnetic implant/fragment documented: MR safety clearance required before scanning."),
    (r"pregnan", "Pregnancy documented: weigh risk–benefit, avoid gadolinium unless essential; discuss with radiologist."),
    (r"egfr|renal (impair|failure)|dialysis|ckd", "Renal impairment documented: check eGFR and follow local gadolinium (NSF) policy."),
    (r"allerg.*gad|gadolinium allerg|contrast allerg", "Prior contrast reaction documented: premedication/alternative plan per local policy."),
    (r"claustrophob", "Claustrophobia documented: consider PRN sedation plan or open-bore scanner."),
    (r"weight|bmi", "Documented weight/BMI: confirm scanner table and bore limits."),
]

DISCLAIMER = (
    "Draft protocol for review by the responsible radiologist. Verify against local "
    "departmental protocols, MR safety screening, and the clinical question. "
    "Sequence parameters and slice coverage should be tailored at the console."
)


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def matches(keyword: str, text: str) -> bool:
    if re.fullmatch(r"[a-z0-9]+", keyword):
        return re.search(rf"\b{re.escape(keyword)}", text) is not None
    return keyword in text


def select_region(text: str, flags: List[Flag]) -> Tuple[Region, List[str]]:
    reasons: List[str] = []
    scores: Dict[str, int] = {}
    for region in REGIONS:
        s = 0
        for kw in region.keywords:
            if matches(kw, text):
                s += 2
        if s:
            scores[region.key] = s
    for flag in flags:
        if flag.region_hint:
            for region in REGIONS:
                if region.key == flag.region_hint:
                    scores[region.key] = scores.get(region.key, 0) + 3
                    reasons.append(f"indication '{flag.label}' suggests {region.label}")
    best = max(scores.items(), key=lambda kv: kv[1], default=None)
    if best is None:
        return REGIONS[0], ["no region detected — defaulting to Brain; use --region"]
    for region in REGIONS:
        if region.key == best[0]:
            hits = [kw for kw in region.keywords if matches(kw, text)]
            reasons.append(f"matched '{region.label}' on: {', '.join(hits[:4])}")
            return region, reasons
    return REGIONS[0], reasons


def build_protocol(text: str, region_key: Optional[str]) -> Tuple[Region, List[Flag], List[str]]:
    active_flags: List[Flag] = []
    for flag in FLAGS:
        if any(matches(kw, text) for kw in flag.keywords):
            if flag.regions and region_key and flag.regions and region_key not in flag.regions:
                continue
            active_flags.append(flag)

    notes: List[str] = []
    region, reasons = (None, [])
    if region_key:
        region = next(r for r in REGIONS if r.key == region_key)
        notes.append(f"Region forced via --region {region_key}.")
    else:
        region, reasons = select_region(text, active_flags)
        notes.extend(reasons)
    active_flags = [
        f for f in active_flags
        if not f.regions or region.key in f.regions
    ]

    wanted_contrast = any(
        f.key in {"tumour", "infection", "contrast", "ms"}
        or (f.key in {"seizure"} and "new onset" in text)
        for f in active_flags
    )

    sequences: List[Seq] = []
    for s in region.base:
        drop = False
        for f in active_flags:
            if f.regions and region.key not in f.regions:
                continue
            if any(pat in s.name for pat in f.remove):
                drop = True
        if not drop:
            sequences.append(s)

    for f in active_flags:
        if f.regions and region.key not in f.regions:
            continue
        extra = list(f.add.get(region.key, [])) + list(f.add.get("*", []))
        for s in extra:
            if s.phase == "post-contrast" and not wanted_contrast:
                continue
            if not any(x.name == s.name and x.plane == s.plane for x in sequences):
                sequences.append(s)

    if wanted_contrast and region.contrast:
        for s in region.contrast:
            if not any(x.name == s.name and x.plane == s.plane for x in sequences):
                sequences.append(s)

    order = {"routine": 0, "supplemental": 1, "post-contrast": 2}
    sequences.sort(key=lambda s: order[s.phase])

    for f in active_flags:
        if f.regions and region.key not in f.regions:
            continue
        if f.note:
            notes.append(f"[{f.label}] {f.note}")
    if region.note:
        notes.append(region.note)

    return region, active_flags, sequences, notes


def safety_notes(text: str) -> List[str]:
    out = []
    lowered = text.lower()
    for pattern, msg in SAFETY_PATTERNS:
        if re.search(pattern, lowered):
            out.append("SAFETY: " + msg)
    return out


def render(text: str, region: Region, flags: List[Flag], sequences: List[Seq], notes: List[str]) -> str:
    lines: List[str] = []
    lines.append("=" * 74)
    lines.append("MRI PROTOCOL DRAFT (Siemens sequences)")
    lines.append("=" * 74)
    lines.append(f"Region:           {region.label}")
    lines.append(f"Clinical details: {text.strip()}")
    if flags:
        lines.append(f"Indications:      {', '.join(f.label for f in flags)}")
    lines.append("-" * 74)
    for i, s in enumerate(sequences, 1):
        tag = "  *post-Gd*" if s.phase == "post-contrast" else ""
        lines.append(f"{i:>2}. {s.plane:<7} {s.name:<42}{tag}")
        if s.purpose:
            lines.append(f"        {s.purpose}")
    lines.append("-" * 74)
    if notes:
        lines.append("Notes:")
        for n in notes:
            lines.append(f"  - {n}")
    for s in safety_notes(text):
        lines.append(f"  - {s}")
    lines.append(f"  - {DISCLAIMER}")
    lines.append("=" * 74)
    return "\n".join(lines)


DEMO_CASES = [
    "68M sudden onset right arm weakness and dysarthria, ?acute infarct",
    "L4/L5 radiculopathy, sciatica, ?disc herniation",
    "55F RUQ pain and obstructive jaundice, ?choledocholithiasis",
    "32M knee injury, twisting, ?meniscal tear / ACL",
    "48F hearing loss and tinnitus, ?vestibular schwannoma",
    "24F MS surveillance brain and cord",
    "67M elevated PSA 8.2, ?prostate cancer",
    "59M 3cm hepatic lesion on ultrasound, ?HCC vs haemangioma, pacemaker in situ",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft Siemens MRI protocols from brief clinical details.")
    parser.add_argument("clinical", nargs="*", help="Brief clinical details (free text). Omit for interactive mode.")
    parser.add_argument("--region", choices=[r.key for r in REGIONS], help="Force body region.")
    parser.add_argument("--demo", action="store_true", help="Run demo cases.")
    parser.add_argument("--list", action="store_true", help="List regions and indications.")
    args = parser.parse_args()

    if args.list:
        print("Regions:")
        for r in REGIONS:
            print(f"  {r.key:<10} {r.label}")
        print("\nIndication flags:")
        for f in FLAGS:
            print(f"  {f.key:<12} {f.label}")
        return 0

    if args.demo:
        for case in DEMO_CASES:
            region, flags, seqs, notes = build_protocol(normalise_keep(case), None)
            print(render(case, region, flags, seqs, notes))
            print()
        return 0

    text = " ".join(args.clinical).strip()
    if not text:
        if not sys.stdin.isatty():
            parser.print_help()
            return 1
        try:
            text = input("Clinical details: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if not text:
            return 0

    region, flags, seqs, notes = build_protocol(normalise_keep(text), args.region)
    print(render(text, region, flags, seqs, notes))
    return 0


def normalise_keep(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


if __name__ == "__main__":
    sys.exit(main())
