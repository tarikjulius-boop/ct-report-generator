# MRI Protocoller (Siemens-style)

A small, dependency-free Python CLI that turns **brief clinical details** into a **draft MRI protocol** using Siemens sequence terminology (TSE, FLAIR, DWI, SWI, HASTE, VIBE, SPACE, CISS, STIR, MPRAGE, TOF, Dixon).

> ⚠️ **Disclaimer:** output is a *draft for review by the responsible radiologist*. It is not a substitute for local departmental protocols, MR safety screening, or clinical judgement.

## Usage

```bash
python3 mri_protocoller.py "68M sudden right arm weakness and dysarthria, ?acute infarct"
python3 mri_protocoller.py --region liver "3cm hepatic lesion on ultrasound, ?HCC"
python3 mri_protocoller.py --demo      # run built-in demo cases
python3 mri_protocoller.py --list      # list supported regions & indications
python3 mri_protocoller.py             # interactive prompt
```

## Example output

```
$ python3 mri_protocoller.py "59M 3cm hepatic lesion on ultrasound, ?HCC"
Region:           Liver / upper abdomen
Clinical details: 59M 3cm hepatic lesion on ultrasound, ?HCC
Indications:      Tumour / metastases
----------------------------------------------------------------------
 1. Ax      HASTE (T2)
        lesion detection, fluid
 2. Ax      T1 VIBE Dixon (pre-Gd)
        baseline, fat/iron
 3. Ax      DWI (b=50,600)
        lesion conspicuity
 4. Cor     HASTE
        coverage
 5. Ax      VIBE + Gd (arterial)            *post-Gd*
 6. Ax      VIBE + Gd (portal venous)       *post-Gd*
 7. Ax      VIBE + Gd (delayed 3–5 min)     *post-Gd*
```

## What it does

- **Region detection** from free text (26 regions: brain, sella, orbits, IAC/CPA, neck, cervical/thoracic/lumbar/whole spine, SI joints, shoulder, elbow, wrist, hand, hip, knee, ankle, foot, liver, MRCP, kidneys/adrenal, pancreas, pelvis, prostate, breast, brachial plexus) or force with `--region`.
- **Indication flags** modify the base protocol: stroke/TIA (add TOF MRA), seizure (hippocampal views), MS/demyelination (sag FLAIR + post-Gd), tumour/infection (add post-Gd ± DWI), trauma (STIR), inflammatory arthritis, shoulder instability (MRA note), explicit contrast.
- **Safety flags** from the clinical text: pacemakers/ICDs, ferromagnetic implants, pregnancy, renal impairment/eGFR, gadolinium allergy, claustrophobia — surfaced as pre-booking warnings.
- Post-gadolinium sequences are grouped last and tagged `*post-Gd*`.

## Extending

Everything is data-driven at the top of `mri_protocoller.py`:

- `REGIONS` — add a `Region(key, label, keywords, base=[Seq(...)], contrast=[...], note=...)`
- `FLAGS` — add an `Flag(key, label, keywords, regions={...}, add={region_key_or_"*": [Seq(...)]}, note=...)`
- `SAFETY_PATTERNS` — regex → warning message

## Requirements

Python 3.10+ (standard library only).
