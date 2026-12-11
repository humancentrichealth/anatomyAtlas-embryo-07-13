# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Wave 67 Carnegie stage CS07–CS13 series, adapted from the Wave 59 DIG-ENTERIC author."""
from datetime import datetime,timezone
from hashlib import sha256
from math import cos,pi,sin,sqrt,exp
from pathlib import Path
from shutil import copyfile
from struct import unpack_from
from time import sleep
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict, deque, Counter
from itertools import product
from functools import lru_cache
from stages import cardiac_route, neural_route, flat_disc, PLANES, STAGES, STAGE_LABELS, SOURCES, EXACT_SAG, EXACT_AXIAL, ROSTER, SOMITES, NEUROPORES, POSTFERTILIZATION, stage_controls
from math import degrees, asin
import io,json,os,subprocess,re,sys

HERE = Path(__file__).resolve().parent
SYNTH = Path(r"C:\github\synth\target-prod\debug\synth.exe")
SYNTH_SHA = "8f482ddbda9bf10644d927b88e6f6a25159f6f4ace2f8bcd087a06382a177e04"
JOB = "EMBRYO-07-13"
PRODUCER = "w67-p1-embryo-cs07-cs13"
NS = "https://schema.qualiadb.org/medical-atlas#"
ASSET_IRI = "urn:qualia:anatomy:medical-atlas:development:embryo:human-embryo-cs07-to-cs13-primitive-streak-neurulation-somites-and-looping-heart-tube-skl2:r2"
SLUG = ASSET_IRI.split(":")[-2]
RUN = os.environ.get("EMBRYO_CANDIDATE", "canonical")
HEART_PROFILE = float(os.environ.get("EMBRYO_LOFT_HEART_LUMEN_FRACTION", "0.56"))
WALL = ASSET_IRI + "#cs13-folded-embryonic-body-wall"
RIGHTS = "Copyright (c) 2026 Timothy Charles Holborn"
LICENSE = "CC BY-NC-ND 4.0"
LICENSE_IRI = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
HEADER = f"# {RIGHTS}\n# {LICENSE} {LICENSE_IRI}\n"
VAULT_FMA = Path(r"C:\github\ontology\biomedical\FMA\fma.q42")
VAULT_UBERON = Path(r"C:\github\ontology\biomedical\uberon\uberon.q42")
NAMED_CAVITY_FRAGMENTS = ("#Closing-neural-tube-neurocoel-lumen", "#primitive-looping-heart-tube-lumen", "#intraembryonic-coelomic-pericardial-cavity")
CAVITIES = [ASSET_IRI+part for part in NAMED_CAVITY_FRAGMENTS]
OVERLAY_INPUTS = (
    ("source.vibe","vibe","authoring/source.vibe"), ("element.n3","n3","semantics/element.n3"),
    ("element.q42","q42","semantics/element.q42"), (f"{SLUG}.q42","q42",f"semantics/{SLUG}.q42"),
    ("element.shacl.ttl","ttl","semantics/element.shacl.ttl"), ("element.shex","shex","semantics/element.shex"),
    ("partonomy-rules.n3","n3","semantics/partonomy-rules.n3"), ("rights/authorship.n3","n3","rights/authorship.n3"),
    ("manifest.q42.yaml","yaml","manifest.q42.yaml"), ("species.md","md","species.md"),
)
def heartbeat():
    folder = HERE / RUN
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"heartbeat.txt").write_text(HEADER+datetime.now(timezone.utc).isoformat()+"\n",encoding="utf-8")

def package_dir():
    return HERE/RUN

def assemble_vibe(name, keys):
    parts = ",".join(f'{{key: "{key}", mesh: {key}}}' for key in keys)
    return f'let {name} = capability.invoke("hypermedia.manifold.sweep_assembly_profile", {{title: "{name}", parts: [{parts}]}});'

def compile_mesh(variable, mesh, entity):
    return f'let {variable} = capability.invoke("hypermedia.manifold.compile_10d", {{mesh: {mesh}, entity_iri: "{ASSET_IRI}#{entity}"}});'

def file_bank(rows, entries):
    return "\n".join(rows) + "\nlet mut asset = {files: [\n" + ",\n".join(
        f'{{key: "{key}", resource: {handle}}}' for key,handle in entries.items()
    ) + "\n]};\n"

def preflight(vibe):
    forbidden = r'seal_leaf_assembly_10d|compile_vertebrate_anatomy_10d|import_mesh|fovea_cutter|op\s*:\s*"union"|scale\s*:\s*\[\s*-1'
    if re.search(forbidden,vibe) or re.search(r'anatomy-wave67-[^/"]*\.q42',vibe):
        raise ValueError("Generated Vibe failed native operation and locality preflight")

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
STAGE_MESHES=("disc07","disc08","disc09","body10","body11","body12","cs13_wall")
FIELD_MESHES=("cs13_wall","registered_heart","cs13_wall")
FIELD_STAGES=(6,6,6)
RIG_REGISTRY=[ASSET_IRI+"#folding-looping-root",*(ASSET_IRI+"#"+key for key in STAGES),*CAVITIES,
              *(ASSET_IRI+"#"+key for key in ("paired-somites","rostral-neuropore","caudal-neuropore",
               "cardiac-jelly","compact-myocardium","cranial-fold","caudal-fold","lateral-folds"))]
RIG_PARENTS=[65535,*([0]*7),7,7,7,7,8,8,9,9,7,7,7]

def stage_meshes(cavity=None):
    controls=stage_controls(HEART_PROFILE)
    rows=[HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    if cavity is None:
        keys=list(controls)
    elif cavity==1:
        keys=("heart_solid","heart_cutter","jelly_envelope")
    else:
        keys=("body13","neural_cutter","coelom_cutter","heart_solid","heart_cutter","jelly_envelope")
    rows.extend(loft_invoke(key,vibe_sections(controls[key])) for key in keys)
    rows.extend((difference_invoke("heart_wall","heart_solid","heart_cutter"),
                 difference_invoke("myocardium","heart_solid","jelly_envelope"),
                 difference_invoke("cardiac_jelly","jelly_envelope","heart_cutter"),
                 'let registered_heart = capability.invoke("hypermedia.manifold.realize_instances", {instances: {prototype: heart_wall, points: [[0,0,0]]}});'))
    if cavity!=1:
        rows.extend(loft_invoke(name+"_inward",vibe_sections(list(reversed(controls[name]))))
                    for name in ("neural_cutter","coelom_cutter"))
        rows.extend([assemble_vibe("body_assembled",("body13","neural_cutter_inward","coelom_cutter_inward")),
                     'let body_wall = body_assembled.mesh;',
                     assemble_vibe("cs13_assembled",("body13","neural_cutter_inward","coelom_cutter_inward","heart_wall")),
                     'let cs13_wall = capability.invoke("hypermedia.manifold.realize_instances", {instances: {prototype: cs13_assembled.mesh, points: [[0,0,0]]}});'])
    return rows

def source_name(i):
    return NAMED_CAVITY_FRAGMENTS[i][1:]

def registry():
    return RIG_REGISTRY

def plane_adjudication(key):
    if key==PLANES[2][0]:
        return ROSTER[2],0,"The exact midsagittal plane intersects dorsal neurocoel and ventral pericardial space. The measured parallel left offset clears the neurocoel and the rightward cardiac tube."
    if key==ROSTER[1]:
        return key,0,"The cardiac lumen is enclosed by cardiac wall within the pericardial space. Use its same-frame wall-only field on the exact axial plane under Rule 9b."
    return key,0,"Exact coronal orientation through the registered dorsal neural and somite landmark."

def overlay_vibe(index=None, refine=False):
    rows=stage_meshes(index)
    entries={}
    if index is None:
        for i,mesh in enumerate(STAGE_MESHES):
            rows.append(compile_mesh(f"stage_{i}",mesh,STAGES[i]))
            entries[f"stages/{STAGES[i]}.10d"]=f"stage_{i}"
        for i,name in enumerate(("neural_cutter","coelom_cutter","heart_cutter","myocardium","cardiac_jelly","registered_heart","body_wall")):
            rows.append(compile_mesh(f"witness_{i}",name,name.replace("_","-")))
            entries[f"anatomy-witness/{name.replace('_','-')}.10d"]=f"witness_{i}"
    else:
        resolution=56 if index==0 else 48
        wall=ASSET_IRI+"#cardiac-wall" if index==1 else WALL
        refinement=", refinement_bounds: [[-0.002,-0.006,0.005],[0.017,0.013,0.019]]" if refine else ""
        rows.append(f'''let sealed = capability.invoke("hypermedia.manifold.seal_sdf_brick_10d", {{
             mesh: {FIELD_MESHES[index]}, entity_iri: "{ASSET_IRI}", wall_iri: "{wall}",
             lumen_iri: "{CAVITIES[index]}", resolution: {resolution},
             padding: 0.003, narrow_band_voxels: 4.0{refinement} }});''')
        key=source_name(index)
        entries.update({f"{key}.10d":"sealed.asset",f"{key}.sdfb":"sealed.field"})
        name,plane,_,_=PLANES[index]
        rows.append(f'''let cut = capability.invoke("hypermedia.manifold.configure_interactive_cutaway", {{
             source: sealed.asset, plane_abcd: [{",".join(map(fmt,plane))}] }});''')
        entries[f"sections/{name}.json"]="cut.descriptor"
        if index==0:
            for i,(name,plane) in enumerate(((ROSTER[2],EXACT_SAG),("axial-full-wall-cardiac-context",EXACT_AXIAL))):
                rows.append(f'''let control_{i} = capability.invoke("hypermedia.manifold.configure_interactive_cutaway", {{
                     source: sealed.asset, plane_abcd: [{",".join(map(fmt,plane))}] }});''')
                entries[f"diagnostics/{name}.json"]=f"control_{i}.descriptor"
            joints=[]
            for iri,parent in zip(RIG_REGISTRY,RIG_PARENTS):
                parent_arg=f"parent: {parent}," if parent!=65535 else ""
                joints.append(f"""{{iri: "{iri}", {parent_arg}swing_twist_rad: [0,0,0,0],
                    solver_regime: 0, cortical_bmd_mg_cm3: 0, trabecular_bv_tv: 0,
                    bone_length_m: 0.010, segment_mass_kg: 0.001, epistemic_tier: 6,
                    observation_method: 0, confidence_q8: 170, flags: 0, provenance_assertion_idx: 0}}""")
            rows.append('let rigged = capability.invoke("hypermedia.kinetics.compile_skl2_rig", '
                        '{source: sealed.asset, joints: ['+",".join(joints)+']});')
            entries.update({f"{SLUG}.10d":"rigged.container_10d",f"{SLUG}.sdfb":"sealed.field"})
    vibe=file_bank(rows,entries)
    preflight(vibe)
    return vibe,entries

UNASSIGNED=ASSET_IRI+"#unassigned-mixed-compartment-control"

def diagnostic_source():
    rows=stage_meshes(0)
    rows.append(f'''let diagnostic = capability.invoke("hypermedia.manifold.seal_sdf_brick_10d", {{
         mesh: cs13_wall, entity_iri: "{ASSET_IRI}#mixed-control-source", wall_iri: "{WALL}",
         lumen_iri: "{UNASSIGNED}", resolution: 56, padding: 0.003, narrow_band_voxels: 4.0 }});''')
    entries={"diagnostics/unassigned-mixed-compartment-source.10d":"diagnostic.asset",
             "diagnostics/unassigned-mixed-compartment-source.sdfb":"diagnostic.field"}
    for i,(key,plane) in enumerate(((ROSTER[2],EXACT_SAG),("axial-full-wall-cardiac-context",EXACT_AXIAL))):
        rows.append(f'''let section_{i} = capability.invoke("hypermedia.manifold.configure_interactive_cutaway", {{
             source: diagnostic.asset, plane_abcd: [{",".join(map(fmt,plane))}] }});''')
        entries[f"diagnostics/{key}.json"]=f"section_{i}.descriptor"
    return file_bank(rows,entries),entries

def diagnostic_pass():
    folder=package_dir()/"diagnostic-source"
    vibe,entries=diagnostic_source()
    export=run_native_source(folder,vibe)
    rows=[(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries]
    return rows+[("diagnostic.vibe","vibe","authoring/diagnostic.vibe",folder/"source.vibe")]

def probe():
    folder=package_dir()/"geometry-probe"
    vibe,_=overlay_vibe()
    return run_native_source(folder,vibe)


def run_native_source(folder,vibe):
    write_text(folder/"source.vibe",vibe)
    preflight((folder/"source.vibe").read_text(encoding="utf-8"))
    hmc = folder/"source-leaf.hmc"
    if not hmc.exists():
        native(folder,["produce","--profile","files","--quality-profile","production16",
            "--source",folder/"source.vibe","--out",hmc,"--export-dir",folder/"export"],
            folder/"produce.log")
    return folder/"export"

def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def pin(path, expected=None):
    actual = sha(path)
    if expected and actual != expected:
        raise SystemExit(f"digest mismatch {path}\n expected {expected}\n actual   {actual}")
    return {"path": Path(path).as_posix(), "sha256": actual, "bytes": Path(path).stat().st_size}

def write_text(path, text, overwrite=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        prior = path.read_text(encoding="utf-8")
        if prior != text and not overwrite:
            raise SystemExit(f"refusing to overwrite differing {path}")
        if prior == text:
            return pin(path)
    path.write_text(text, encoding="utf-8", newline="\n")
    return pin(path)

def write_json(path, doc, overwrite=False):
    return write_text(path, json.dumps(doc, indent=2, ensure_ascii=False) + "\n", overwrite=overwrite)

def fmt(value):
    text = f"{value:.9f}".rstrip("0").rstrip(".")
    if text == "-0":
        return "0"
    return text

def vibe_sections(rings):
    rows = []
    for ring_pts in rings:
        body = ",".join("[" + ",".join(fmt(axis) for axis in point) + "]" for point in ring_pts)
        rows.append("[" + body + "]")
    return ",\n".join(rows)

def loft_invoke(name, sections, interpolation="cubic"):
    samples=1 if name.startswith("body") else 2
    return f"""let {name} = capability.invoke("hypermedia.manifold.loft", {{
    sections: [
{sections}
    ],
    interpolation: "{interpolation}",
    samples: {samples},
    caps: true
}});"""

def difference_invoke(name, a, b):
    return f"""let {name} = capability.invoke("hypermedia.manifold.boolean_3d", {{
    a: {a}, b: {b}, op: "difference"
}});"""

def identity_from_10d(path):
    data = Path(path).read_bytes()
    if data[:6] != b"10d\0\2\0":
        raise SystemExit(f"not a v2 10d: {path}")
    table, count = unpack_from("<II", data, 56)
    sections = {}
    for j in range(count):
        row = table + 24 * j
        kind = data[row]
        offset, size = unpack_from("<II", data, row + 4)
        sections[kind] = data[offset : offset + size]
    mid = sections.get(15, b"")
    fields = {}
    for j in range(112, len(mid), 48):
        kind = unpack_from("<H", mid, j + 8)[0]
        section = unpack_from("<I", mid, j + 20)[0]
        offset, size = unpack_from("<QQ", mid, j + 28)
        fields.setdefault(kind, []).append(sections.get(section, b"")[offset : offset + size])
    holo = fields.get(0x306, [b""])[0]
    sdfb = fields.get(0x307, [b""])[0]
    cbld = fields.get(0x305, [b""])[0]
    mesh = sections.get(1, b"")
    mesh_vertices = unpack_from("<I", mesh, 4)[0] if len(mesh) >= 12 else 0
    mesh_triangles = unpack_from("<I", mesh, 8)[0] if len(mesh) >= 12 else 0
    blob = data
    return {
        "sha256": sha256(data).hexdigest(),
        "archetype_entity_id": mid[16:32].hex() if len(mid) >= 32 else None,
        "bytes": len(data),
        "typed": {f"0x{kind:03x}": len(payloads) for kind, payloads in sorted(fields.items())},
        "section_types": {f"0x{kind:02x}": len(payload) for kind, payload in sorted(sections.items())},
        "has_sdfb": 0x307 in fields or 24 in sections,
        "has_holo": 0x306 in fields and holo[:4] == b"HOLO",
        "has_cbld": 0x305 in fields,
        "has_aref": 0x301 in fields,
        "has_iovr": 0x302 in fields,
        "has_inst": 0x303 in fields,
        "has_skl2": 0x10 in sections,
        "holo_magic": holo[:4].decode("ascii", errors="replace") if holo else None,
        "sdfb_magic": sdfb[:4].decode("ascii", errors="replace") if sdfb else (
            sections.get(24, b"")[:4].decode("ascii", errors="replace") if 24 in sections else None
        ),
        "cbld_magic": cbld[:4].decode("ascii", errors="replace") if cbld else None,
        "inline_mesh": 1 in sections,
        "mesh_vertex_count": mesh_vertices,
        "mesh_triangle_count": mesh_triangles,
    }

def gpu_busy(text):
    lowered = (text or "").lower()
    return any(
        token in lowered
        for token in (
            "gpu busy",
            "gpu is busy",
            "device busy",
            "resource busy",
            "slot busy",
            "in use by another",
            "vk_error_device_lost",
            "vk_not_ready",
            "failed to create device",
            "queue is busy",
        )
    )

def native(cwd, args, log=None, timeout=3600, check=True, gpu=False):
    heartbeat()
    if sha(SYNTH) != SYNTH_SHA:
        raise SystemExit("synth.exe digest is not 0.0.41.21")
    env = os.environ.copy()
    env["SYNTH_INPUT_ROOT"] = r"C:\github"
    env["SYNTH_OUTPUT_ROOT"] = str(HERE)
    command = [str(SYNTH), *map(str, args)]
    delays = (0, 120, 180) if gpu else (0,)
    last = None
    for attempt, delay in enumerate(delays):
        heartbeat()
        if delay:
            sleep(delay)
        if log is None:
            result = subprocess.run(
                command, cwd=cwd, env=env, timeout=timeout, capture_output=True, encoding="utf-8"
            )
            text = (result.stdout or "") + "\n" + (result.stderr or "")
        else:
            log.parent.mkdir(parents=True, exist_ok=True)
            mode = "wb" if attempt == 0 else "ab"
            with log.open(mode) as handle:
                if attempt:
                    handle.write(f"\n--- GPU retry after {delay}s ---\n".encode("utf-8"))
                result = subprocess.run(
                    command, cwd=cwd, env=env, timeout=timeout, stdout=handle, stderr=subprocess.STDOUT
                )
            text = log.read_text(encoding="utf-8", errors="replace") if result.returncode else ""
        last = result
        if result.returncode == 0:
            return result
        if not gpu or not gpu_busy(text) or attempt == len(delays) - 1:
            if check:
                raise subprocess.CalledProcessError(result.returncode, command, output=text)
            return result
    return last

def vault_po(vault, iri):
    query = f"SELECT ?p ?o WHERE {{ <{iri}> ?p ?o }}"
    raw = native(HERE, ["sparql", "--vault", vault, "--query", query, "--format", "json", "--limit", "24"])
    facts = json.loads(raw.stdout)
    bindings = facts.get("bindings", [])
    labels = []
    for row in bindings:
        pred = str(row.get("?p", ""))
        obj = str(row.get("?o", "")).removesuffix("@en")
        if (
            pred.endswith("#label")
            or pred.endswith("/label")
            or pred.endswith("preferred_name")
            or pred.endswith("synonym")
            or pred.endswith("hasExactSynonym")
        ):
            labels.append(obj)
    return {
        "vault": pin(vault),
        "iri": iri,
        "predicateObjectKeys": ["?p", "?o"],
        "returned": facts.get("returned", len(bindings)),
        "labels": labels,
        "sample": bindings[:6],
    }

def read_label(vault, iri, label):
    query = ("SELECT ?p ?label WHERE { "
             f"<{iri}> ?p ?label }}")
    result = native(HERE,["sparql","--vault",vault,"--query",query,"--format","json","--limit",180])
    bindings = json.loads(result.stdout).get("bindings",[])
    labels = [str(row["?label"]).removesuffix("@en") for row in bindings
              if str(row.get("?p","")).endswith(("#label","preferred_name","hasExactSynonym"))]
    if label.casefold() not in {x.casefold() for x in labels}:
        raise ValueError(f"Missing {label} at {iri}: {labels}")
    return {"vault":pin(vault),"iri":iri,"requiredLabel":label,"returnedLabels":labels}

def rdf_header():
    return HEADER + f"""@prefix a: <{NS}> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix fma: <http://purl.org/sig/ont/fma/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
"""

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
FMA_STAGES=("295911","295912","295913","295914","295915","295916","295917")
UBERON_PARTS=(("primitive-streak","0004341","primitive streak"),("neural-tube","0001049","neural tube"),
              ("paired-somites","0002329","somite"),("compact-myocardium","0002349","myocardium"),
              ("cardiac-jelly","0003906","cardiac jelly"),
              ("intraembryonic-coelomic-pericardial-cavity","0001074","pericardial cavity"))
MODEL_LIMIT=("The seven independent enlarged teaching stages are morphology references, with approximate "
             "postfertilization timing. They do not reconstruct longitudinal observations in one embryo. "
             "Early stage wall leaves depict external open folds and neuropore relief; the sealed late-stage "
             "neurocoel is independent. The cardiac tube is an analytical S-shaped crop with capped vessel ends "
             "and layered myocardial and jelly envelopes. The pericardial crop omits the fine dorsal mesocardium "
             "and cellular trabeculae. The layer montage exaggerates separation to make the three tissues visible.")
PRIOR_CONTEXT=(
    Path(r"C:\github\synth\production\anatomy-wave38\development-occurrences\graphs\embryo-07-13.n3"),
    Path(r"C:\github\synth\production\anatomy-wave31\embryonic\cs12-cardiac-wall\r2\manifest.q42.yaml"),
)

def confirm_identity():
    rows=[]
    for i,local in enumerate(FMA_STAGES,7):
        iri=f"http://purl.org/sig/ont/fma/fma{local}"
        row=vault_po(VAULT_FMA,iri)
        assert any(f"stage {i}" in label.lower() for label in row["labels"]), (iri,row["labels"])
        rows.append(row)
    for _,code,label in UBERON_PARTS:
        rows.append(read_label(VAULT_UBERON,f"http://purl.obolibrary.org/obo/UBERON_{code}",label))
    return rows

def overlay_n3():
    lines=[
        rdf_header(),
        f'<{ASSET_IRI}> a a:CarnegieNeurulationSeries ; a:atlasJob "{JOB}" ; a:wallSurface <{WALL}> ; '
        f'a:lumenCavity {", ".join(f"<{c}>" for c in CAVITIES)} ; '
        f'a:frame "x transverse, +y cranial, +z ventral teaching frame; metres" ; '
        f'a:modelScope {json.dumps(MODEL_LIMIT)} ; dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .',
        f'<{WALL}> a a:FoldedEmbryonicBodyWall ; a:partOf <{ASSET_IRI}#{STAGES[6]}> .',
        f'<{ASSET_IRI}#folding-looping-root> a a:RegistrationFrame ; a:partOf <{ASSET_IRI}> .',
        f'<{CAVITIES[1]}> a:modeledRadiusFraction "{HEART_PROFILE:.2f}" ; a:radiusFractionBasis "independent teaching enlargement and signed-grid wall clearance" .',
    ]
    for i,(part,label,fma,count,pores,days) in enumerate(zip(
        STAGES,STAGE_LABELS,FMA_STAGES,SOMITES,NEUROPORES,POSTFERTILIZATION),7):
        lines.append(f'<{ASSET_IRI}#{part}> a a:IllustratedCarnegieStage ; a:partOf <{ASSET_IRI}> ; '
                     f'a:stageOrdinal {i} ; a:displayLabel "{label}" ; a:modeledSomitePairs {count} ; '
                     f'a:neuroporeState "{pores}" ; a:approximatePostfertilizationDays "{days}" ; '
                     f'a:ageBasis "Carnegie anatomical morphology with approximate postfertilization comparison" ; '
                     f'a:fmaClass <http://purl.org/sig/ont/fma/fma{fma}> ; a:memberKey "outputs/stages/{part}.10d" .')
    parts = (
      ("primitive-streak","PrimitiveStreakRelief",STAGES[0]),
      ("ectoderm","TrilaminarTeachingLayer",STAGES[0]),
      ("mesoderm","TrilaminarTeachingLayer",STAGES[0]),
      ("endoderm","TrilaminarTeachingLayer",STAGES[0]),
      ("cranial-fold","CranialHeadFold",STAGES[6]),("caudal-fold","CaudalFold",STAGES[6]),
      ("lateral-folds","LateralBodyFolds",STAGES[6]),("paired-somites","PairedSomiteRelief",STAGES[6]),
      ("neural-tube","ClosedNeuralTube",STAGES[6]),
      ("cardiac-wall","PrimitiveLoopingHeartWall",STAGES[6]),
      ("compact-myocardium","CompactMyocardialEnvelope","cardiac-wall"),
      ("cardiac-jelly","CardiacJellyLayer","cardiac-wall"),
    )
    for part,kind,stage in parts:
        lines.append(f'<{ASSET_IRI}#{part}> a a:{kind} ; a:partOf <{ASSET_IRI}#{stage}> .')
    lines.extend((
        f'<{ASSET_IRI}#rostral-neuropore> a a:Neuropore ; a:closesDuring <{ASSET_IRI}#{STAGES[4]}> .',
        f'<{ASSET_IRI}#caudal-neuropore> a a:Neuropore ; a:closesDuring <{ASSET_IRI}#{STAGES[5]}> .',
        f'<{ASSET_IRI}#compact-myocardium> a:outside <{ASSET_IRI}#cardiac-jelly> ; a:memberKey "outputs/anatomy-witness/myocardium.10d" .',
        f'<{ASSET_IRI}#cardiac-jelly> a:outside <{CAVITIES[1]}> ; a:memberKey "outputs/anatomy-witness/cardiac-jelly.10d" .',
        f'<{ASSET_IRI}#cardiac-wall> fma:contained_in <{CAVITIES[2]}> .',
    ))
    for part,code,_ in UBERON_PARTS:
        lines.append(f'<{ASSET_IRI}#{part}> a:uberonClass <http://purl.obolibrary.org/obo/UBERON_{code}> .')
    for i,(iri,parent) in enumerate(zip(CAVITIES,("neural-tube","cardiac-wall",STAGES[6]))):
        lines.append(f'<{iri}> a a:CarnegieStageCavity ; a:partOf <{ASSET_IRI}#{STAGES[6]}> ; '
                     f'fma:contained_in <{ASSET_IRI}#{parent}> ; a:memberKey "outputs/{source_name(i)}.10d" .')
    for key,plane,index,label in PLANES:
        roster,angle,reason=plane_adjudication(key)
        lines.append(f'<{ASSET_IRI}#section-{key}> a a:NamedSection ; a:partOf <{ASSET_IRI}#{STAGES[6]}> ; '
                     f'a:sectionKey "{key}" ; a:rosterSection "{roster}" ; a:displayLabel "{label}" ; '
                     f'a:plane "{",".join(map(fmt,plane))}" ; a:normalOffsetM "{fmt(plane[3])}" ; a:planeAngleDegrees "{angle:.8f}" ; '
                     f'a:planeReason {json.dumps(reason)} ; a:sectionLumen <{CAVITIES[index]}> ; '
                     f'a:cutSource "outputs/{source_name(index)}.10d" .')
    for name,plane,index in ((ROSTER[2],EXACT_SAG,2),("axial-full-wall-cardiac-context",EXACT_AXIAL,1)):
        lines.append(f'<{ASSET_IRI}#control-{name}> a a:ComparativeSection ; a:acceptedForRoster false ; '
                     f'a:descriptorKey "outputs/diagnostics/{name}.json" ; a:diagnosticRegion <{UNASSIGNED}> ; '
                     f'a:plane "{",".join(map(fmt,plane))}" ; a:companion <{ASSET_IRI}#section-{PLANES[index][0]}> .')
    lines.append(f'<{UNASSIGNED}> a a:UnassignedMixedDiagnosticRegion ; a:acceptedForRoster false ; '
                 f'a:displayLabel "Unassigned mixed anatomical section control" .')
    for url,year,description in SOURCES:
        lines.append(f'<{ASSET_IRI}> dct:source <{url}> . <{url}> dct:date "{year}" ; dct:description {json.dumps(description)} .')
    return "\n".join(lines)+"\n"

def overlay_shacl():
    return rdf_header()+f"""@prefix sh: <http://www.w3.org/ns/shacl#> .
a:SeriesShape a sh:NodeShape ; sh:targetNode <{ASSET_IRI}> ; sh:property a:ThreeLumenProperty .
a:ThreeLumenProperty a sh:PropertyShape ; sh:path a:lumenCavity ; sh:minCount 3 ; sh:maxCount 3 ; sh:nodeKind sh:IRI .
a:StageShape a sh:NodeShape ; sh:targetClass a:IllustratedCarnegieStage ; sh:property a:StageOrdinalProperty .
a:StageOrdinalProperty a sh:PropertyShape ; sh:path a:stageOrdinal ; sh:minCount 1 ; sh:maxCount 1 ; sh:minInclusive 7 ; sh:maxInclusive 13 .
a:CavityShape a sh:NodeShape ; sh:targetClass a:CarnegieStageCavity ; sh:property a:StageContainmentProperty .
a:StageContainmentProperty a sh:PropertyShape ; sh:path fma:contained_in ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
a:SectionShape a sh:NodeShape ; sh:targetClass a:NamedSection ; sh:property a:SectionLumenProperty .
a:SectionLumenProperty a sh:PropertyShape ; sh:path a:sectionLumen ; sh:minCount 1 ; sh:maxCount 1 ; sh:nodeKind sh:IRI .
"""

def overlay_shex():
    return HEADER+f"""PREFIX a: <{NS}>
PREFIX fma: <http://purl.org/sig/ont/fma/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
<Stage> {{ a:stageOrdinal xsd:integer ; a:memberKey xsd:string ; a:fmaClass IRI }}
<Cavity> {{ fma:contained_in IRI ; a:memberKey xsd:string }}
<Section> {{ a:sectionKey xsd:string ; a:plane xsd:string ; a:sectionLumen @<Cavity> }}
"""

def overlay_rules():
    return rdf_header()+"""@prefix log: <http://www.w3.org/2000/10/swap/log#> .
{ ?a a:partOf ?b . ?b a:partOf ?c . } => { ?a a:partOf ?c . } .
{ ?a fma:contained_in ?b . ?b a:partOf ?c . } => { ?a fma:contained_in ?c . } .
"""

def overlay_manifest():
    section_rows=[]
    for key,plane,index,label in PLANES:
        roster,angle,reason=plane_adjudication(key)
        section_rows.extend((f"  - key: {key}",f"    rosterSection: {roster}",f'    label: "{label}"',
                             f"    plane: [{','.join(map(fmt,plane))}]",f'    cavity: "{CAVITIES[index]}"',
                             f"    normalOffsetM: {fmt(plane[3])}",f"    angleDegrees: {angle:.8f}",
                             f"    reason: {reason}",f"    source: outputs/{source_name(index)}.10d"))
    stage_rows=[f"  - key: {key}\n    member: outputs/stages/{key}.10d\n    modeledSomitePairs: {count}\n    neuroporeState: {pores}"
                for key,count,pores in zip(STAGES,SOMITES,NEUROPORES)]
    return HEADER+f"""schema: yaml-ld-q42/v2
assetId: "{ASSET_IRI}"
asset_id: "{ASSET_IRI}"
jobId: {JOB}
type: HumanAnatomy
status: engineering-candidate
qualityProfile: production16
frame:
  unit: metre
  axes: [transverse, cranial, ventral]
  scale: enlarged independent teaching stages
asset:
  geometry: {SLUG}.10d
  field: {SLUG}.sdfb
  primaryStage: {STAGES[6]}
  modeledLuminalRadiusFraction: {HEART_PROFILE:.2f}
  semantics: semantics/element.q42
hmc:
  geometry: outputs/{SLUG}.10d
  field: outputs/{SLUG}.sdfb
  semanticVault: outputs/semantics/{SLUG}.q42
stages:
{chr(10).join(stage_rows)}
sections:
{chr(10).join(section_rows)}
sectionControls:
  midsagittal-neurulation-heart-loop:
    plane: [1,0,0,0]
    descriptor: outputs/diagnostics/midsagittal-neurulation-heart-loop.json
    acceptedForRoster: false
    diagnosticRegion: "{UNASSIGNED}"
    companion: {PLANES[2][0]}
  axial-full-wall-cardiac-context:
    plane: [{','.join(map(fmt,EXACT_AXIAL))}]
    descriptor: outputs/diagnostics/axial-full-wall-cardiac-context.json
    acceptedForRoster: false
    diagnosticRegion: "{UNASSIGNED}"
    companion: {PLANES[1][0]}
strata:
  L0: Native signed distance fields in independent stage frames
  L1: SKL2 stage, closure, folding and looping registration
  L2: Static neural, coelomic and cardiac teaching envelopes
  L3: Outside geometric scope
  L4: Primitive streak, somitogenesis, neuropore closure and myocardial/jelly stratification
  L5: Outside local teaching scope
  L6: L6QuantumPhysics
  L6QuantumPhysics: Outside geometric scope
rights:
  copyright: {RIGHTS}
  license: {LICENSE}
  licenseIri: {LICENSE_IRI}
"""

def overlay_species():
    sources="\n".join(f"- {year}. {description} <{url}>" for url,year,description in SOURCES)
    timing="\n".join(f"- {label}, model {count} somite pairs, approximately {days} days after fertilization."
                     for label,count,days in zip(STAGE_LABELS,SOMITES,POSTFERTILIZATION))
    return HEADER+f"""
# Carnegie stages CS07–13, neurulation and looping heart

{MODEL_LIMIT}

The CS07 primitive streak is placed caudally on the dorsal disc. CS08 has a
presomitic open neural plate, CS09 a head fold and early paired somites.
CS10 retains both external dorsal recesses. The rostral recess closes in
the chosen CS11 view and the caudal recess closes in the late CS12 view.
The CS13 neural lumen is continuous below the closed dorsal surface.
The native myocardial and cardiac-jelly objects are nested layers around
the same curved primitive lumen. The pericardial crop surrounds the heart.
Biological timing refers to postfertilization days, with independent
teaching enlargements and no donor measurements.

## Stage specimens represented

{timing}

## Evidence

{sources}
"""


def overlay_authorship():
    return rdf_header()+f'<{ASSET_IRI}> dct:creator "Timothy Charles Holborn" ; dct:rights "{RIGHTS}" ; dct:license <{LICENSE_IRI}> .\n'

def sparql_read(folder,vault,query):
    native_result = native(folder,["sparql","--vault",vault,"--query",query,"--format","json","--limit",1000])
    result = json.loads(native_result.stdout)
    return result.get("bindings",[])

def prepare_overlay(ontology):
    folder = package_dir()
    docs = {
        "source.vibe":overlay_vibe()[0],
        "element.n3":overlay_n3(),"element.shacl.ttl":overlay_shacl(),"element.shex":overlay_shex(),
        "partonomy-rules.n3":overlay_rules(),"authorship.n3":overlay_authorship(),
        "rights/authorship.n3":overlay_authorship(),"manifest.q42.yaml":overlay_manifest(),
        "species.md":overlay_species(),
    }
    for name,doc in docs.items():
        write_text(folder/name,doc)
    write_json(folder/"source-register.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "synth":pin(SYNTH),"ontologyReadback":ontology,
        "evidence":[{"url":url,"year":year} for url,year,_ in SOURCES],
        "priorDevelopmentReferences":[pin(path) for path in PRIOR_CONTEXT],
    })
    p,f,l = f"<{NS}sectionKey>",f"<{NS}sectionLumen>",f"<{NS}plane>"
    query = f"SELECT ?section ?name ?lumen ?plane WHERE {{ ?section {p} ?name . ?section {f} ?lumen . ?section {l} ?plane . }}"
    vaults = []
    triple_query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o }"
    for base in ("element",SLUG):
        vault = folder/f"{base}.q42"
        if not vault.exists():
            native(folder,["compile","--source",folder/"element.n3","--out",vault,"--format","n3"],
                   folder/f"{base}-compile.log")
        sections = sparql_read(folder,vault,query)
        assert sorted((row["?name"],row["?lumen"].strip("<>")) for row in sections) == sorted(
            (name,CAVITIES[cavity]) for name,_,cavity,_ in PLANES), sections
        vaults.append({"vault":pin(vault),"sections":sections,
                       "tripleReadback":sparql_read(folder,vault,triple_query)})
    graphs = [sorted(json.dumps(row,sort_keys=True) for row in v["tripleReadback"]) for v in vaults]
    assert graphs[0] == graphs[1], (len(graphs[0]),len(graphs[1]))
    write_json(folder/"semantic-parity.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "parity":True,"tripleCount":len(graphs[0]),"byteEqual":sha(folder/"element.q42")==sha(folder/f"{SLUG}.q42"),
        "namedSectionQuery":query,"graphs":vaults,
    })

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
def split_pass(index):
    folder=package_dir()/"section-sources"/source_name(index)
    source=folder/"source.vibe"
    refine=source.is_file() and "refinement_bounds" in source.read_text(encoding="utf8")
    vibe,entries=overlay_vibe(index,refine=refine)
    export=run_native_source(folder,vibe)
    output=[(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries if not key.startswith("diagnostics/")]
    output.append((f"source-{index}.vibe","vibe",f"authoring/field-source-{index}.vibe",folder/"source.vibe"))
    return output

def dissection_previews():
    folder=package_dir()
    for key in ("trilaminar-disc-exploded","native-neurocoel-and-cardiac-loop","looping-heart-myocardium-jelly-and-lumen"):
        out=folder/"dissection-preview"/key
        out.parent.mkdir(parents=True,exist_ok=True)
        if not out.exists():
            native(folder,["preview","--asset",folder/"export"/"dissection"/f"{key}.10d","--out",out],
                   folder/f"{key}-preview.log",gpu=True)

def decoded_mesh(path):
    rows, faces, lo, hi=mesh_sections(path)
    points=[tuple(a+q*(b-a)/65535 for a,b,q in zip(lo,hi,row)) for row in rows]
    return points,faces,lo,hi

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
def dissection_source():
    rows=stage_meshes(1)
    controls=stage_controls(HEART_PROFILE)
    rows.extend(loft_invoke(name,vibe_sections(controls[name])) for name in ("neural_cutter","coelom_cutter"))
    layers=[
        ("layer_ectoderm",flat_disc(7,-1.8,.25)),
        ("layer_mesoderm",flat_disc(7,0,.25)),
        ("layer_endoderm",flat_disc(7,1.8,.25)),
    ]
    rows.extend(loft_invoke(name,vibe_sections(rings)) for name,rings in layers)
    def crop(name,mesh,point,normal):
        rows.append(f'let {name} = capability.invoke("hypermedia.manifold.bisect_plane", '
                    f'{{mesh: {mesh}, plane_origin: {point}, plane_normal: {normal}, clear_outer: true, fill_cap: false}});')
    crop("myocardium_cut","myocardium","[0,0,0.011508]","[0,0,1]")
    crop("jelly_cut","cardiac_jelly","[0,0,0.011508]","[0,0,1]")
    crop("peri_hemicast","coelom_cutter","[-0.007989,0,0]","[1,0,0]")
    scenes=(
        ("trilaminar-disc-exploded",[
            ("layer_ectoderm","exaggerated-ectoderm","[0.40,0.59,0.81,1]"),
            ("layer_mesoderm","exaggerated-mesoderm","[0.80,0.39,0.55,1]"),
            ("layer_endoderm","exaggerated-endoderm","[0.83,0.66,0.30,1]")]),
        ("native-neurocoel-and-cardiac-loop",[
            ("neural_cutter","closed-dorsal-neurocoel-cast","[0.32,0.61,0.87,1]"),
            ("heart_wall","ventral-looping-heart-wall","[0.81,0.36,0.38,1]"),
            ("peri_hemicast","left-pericardial-cavity-crop","[0.77,0.70,0.49,1]")]),
        ("looping-heart-myocardium-jelly-and-lumen",[
            ("myocardium_cut","compact-myocardium","[0.83,0.36,0.40,1]"),
            ("jelly_cut","cardiac-jelly","[0.88,0.68,0.37,1]"),
            ("heart_cutter","primitive-heart-lumen","[0.34,0.60,0.74,1]")]),
    )
    entries={}
    for i,(key,parts) in enumerate(scenes):
        definition=",".join(f'{{key: "{part}", mesh: {mesh}, color: {color}, shading: "flat"}}'
                            for mesh,part,color in parts)
        rows.append(f'let scene_{i} = capability.invoke("hypermedia.manifold.sweep_assembly_profile", '
                    f'{{title: "{key}", parts: [{definition}]}});')
        entries[f"dissection/{key}.10d"]=f"scene_{i}.container_10d"
        entries[f"dissection/{key}.png"]=f"scene_{i}.turntable_png"
    return file_bank(rows,entries),entries


def geometry_pass():
    folder=package_dir()/"geometry-probe"
    vibe,entries=overlay_vibe()
    export=run_native_source(folder,vibe)
    return [(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries]

def stage_previews():
    folder=package_dir()
    for key in STAGES:
        out=folder/"stage-preview"/key
        out.parent.mkdir(parents=True,exist_ok=True)
        if not out.exists():
            native(folder,["preview","--asset",folder/"export"/"stages"/f"{key}.10d","--out",out],
                   folder/f"{key}-preview.log",gpu=True)


def dissection_pass():
    folder=package_dir()/"dissection-source"
    vibe,entries=dissection_source()
    if (folder/"source-leaf.hmc").exists():
        export=folder/"export"
    else:
        export=run_native_source(folder,vibe)
    output=[(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries]
    output.append(("dissection.vibe","vibe","authoring/dissection.vibe",folder/"source.vibe"))
    return output

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
def neuropore_geometry(stage):
    """Registered topology teaching subset, including native open anatomical rims."""
    from stages import tube_samples, neural_route
    outer=tube_samples(neural_route,lambda u:(4.8+u,4.15+.5*u),29,48)
    start=.075 if stage>=12 else 0
    end=.925 if stage>=11 else 1
    def inner_route(u):
        return neural_route(start+(end-start)*u)
    inner=tube_samples(inner_route,lambda u:(3.05+.65*u,2.55+.50*u),29,48)
    def collapse(ring):
        center=[sum(row[i] for row in ring)/len(ring) for i in range(3)]
        return [center for _ in ring]
    parts=[]
    for at,closed in ((0,stage>=12),(-1,stage>=11)):
        if closed:
            if at==0:
                outer.insert(0,collapse(outer[0]))
                inner.insert(0,collapse(inner[0]))
            else:
                outer.append(collapse(outer[-1]))
                inner.append(collapse(inner[-1]))
        elif at==0:
            parts.append([inner[0],outer[0]])
        else:
            parts.append([outer[-1],inner[-1]])
    return [outer,list(reversed(inner)),*parts]

def neuropore_source():
    rows=[HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];']
    output={}
    for stage in (10,11,12):
        keys=[]
        for i,rings in enumerate(neuropore_geometry(stage)):
            raw=f"np_{stage}_{i}"
            out=f"{raw}_welded"
            rows.append(f'let {raw}=capability.invoke("hypermedia.manifold.loft",{{sections: [{vibe_sections(rings)}], '
                        f'interpolation: "cubic", samples: 1, caps: false}});')
            rows.append(f'let {out}=capability.invoke("hypermedia.manifold.realize_instances", '
                        f'{{instances: {{prototype: {raw}, points: [[0,0,0]]}}}});')
            keys.append(out)
        raw=f"closure_{stage}"
        rows.append(assemble_vibe(raw,keys))
        rows.append(f'let {raw}_welded=capability.invoke("hypermedia.manifold.realize_instances", '
                    f'{{instances: {{prototype: {raw}.mesh, points: [[0,0,0]]}}}});')
        rows.append(compile_mesh(f"closure_{stage}_leaf",f"{raw}_welded",f"cs{stage}-neuropore-topology"))
        output[f"anatomy-witness/cs{stage}-neuropore-topology.10d"]=f"closure_{stage}_leaf"
    return file_bank(rows,output),output

def neuropore_pass():
    folder=package_dir()/"neuropore-source"
    source,entries=neuropore_source()
    export=run_native_source(folder,source)
    outputs=[(f"retained/{key}",Path(key).suffix[1:],key,export/key) for key in entries]
    outputs.append(("neuropore.vibe","vibe","authoring/neuropore.vibe",folder/"source.vibe"))
    return outputs


def produce_overlay():
    folder = package_dir()
    hmc = folder/f"{SLUG}.hmc"
    export = folder/"export"
    leaf,field = export/f"{SLUG}.10d",export/f"{SLUG}.sdfb"
    if hmc.is_file():
        return identity_from_10d(leaf),leaf,field,hmc
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(split_pass,i) for i in range(3)]
        jobs.append(pool.submit(geometry_pass))
        jobs.append(pool.submit(neuropore_pass))
        jobs.append(pool.submit(diagnostic_pass))
        jobs.append(pool.submit(dissection_pass))
        retained=[row for job in jobs for row in job.result()]
    bindings=[(filename,kind,key,folder/filename) for filename,kind,key in OVERLAY_INPUTS]
    bindings+=retained
    rows = [f'{{key: "{key}", kind: "{kind}", input: "{input_key}"}}' for input_key,kind,key,_ in bindings]
    pack = folder/"repack.vibe"
    write_text(pack,HEADER.replace("# ","// ")+"let mut asset = {files: [\n"+",\n".join(rows)+"\n]};\n")
    preflight(pack.read_text(encoding="utf-8"))
    args = ["produce","--profile","files","--quality-profile","production16",
            "--source",pack,"--out",hmc,"--export-dir",export,"--present",folder/f"{SLUG}.html"]
    for key, kind, source in dict.fromkeys((key,kind,source) for key,kind,_,source in bindings):
        args += ["--input",key,kind,source]
    native(folder,args,folder/"repack.log")
    return identity_from_10d(leaf),leaf,field,hmc



def read_cbor(stream):
    # QBDL v1 writes a definite-length CBOR footer.
    def take(count):
        data = stream.read(count)
        if len(data) != count:
            raise ValueError("Truncated CBOR footer")
        return data

    header = take(1)[0]
    kind, extra = divmod(header, 32)
    if extra >= 28:
        raise ValueError("Unsupported CBOR header")
    value = extra if extra < 24 else int.from_bytes(take(1 << (extra - 24)), "big")
    if kind == 0:
        return value
    if kind == 1:
        return -1 - value
    if kind == 2:
        return take(value)
    if kind == 3:
        return take(value).decode("utf-8")
    if kind == 4:
        return [read_cbor(stream) for _ in range(value)]
    if kind == 5:
        return {read_cbor(stream): read_cbor(stream) for _ in range(value)}
    if kind == 7 and extra in (20, 21, 22):
        return {20: False, 21: True, 22: None}[extra]
    raise ValueError("Unsupported CBOR type in package index")


def verify_hmc_members(bundle, export, names):
    """Verify native bundle contents against their indexed and exported bytes."""
    verified = {}
    with bundle.open("rb") as stream:
        header = stream.read(64)
        version, flags, count, start, size, total = unpack_from("<HHIQQQ", header, 4)
        if header[:4] != b"QBDL" or version != 1 or total != bundle.stat().st_size or start+size != total:
            raise RuntimeError(f"Invalid QBDL bundle structure: {bundle}")
        stream.seek(start)
        index = io.BytesIO(stream.read(size))
        rows = read_cbor(index)
        entries = {row["key"]:row for row in rows}
        if count != len(entries) or index.tell() != size:
            raise RuntimeError(f"Invalid QBDL member index: {bundle}")
        for name in names:
            key = "outputs/" + name
            row = entries[key]
            offset,length = row["offset"],row["length"]
            if offset < 64 or offset%(4096 if flags & 1 else 64) or offset+length > start:
                raise RuntimeError(f"Invalid QBDL member extent: {key}")
            stream.seek(offset)
            data = stream.read(length)
            digest = sha256(data).hexdigest()
            if digest != bytes(row["sha256"]).hex() or digest != sha(export/name):
                raise RuntimeError(f"QBDL member digest mismatch: {key}")
            verified[key] = digest
    return verified


def mesh_sections(path):
    """Read canonical quantized vertices and the native index buffer."""
    data = path.read_bytes()
    table, count = unpack_from("<II",data,56)
    start, length = next(
        unpack_from("<II", data, table+24*i+4) for i in range(count)
        if data[table+24*i] == 1
    )
    mesh = data[start:start+length]
    flags, verts, tris = unpack_from("<H2xII",mesh,0)
    positions = [unpack_from("<3H",mesh,40+6*i) for i in range(verts)]
    face_format = "<3H" if flags & 1 else "<3I"
    width = 6 if flags & 1 else 12
    faces = [unpack_from(face_format,mesh,40+6*verts+width*j) for j in range(tris)]
    mins = unpack_from("<3f",mesh,12)
    maxs = unpack_from("<3f",mesh,24)
    return positions, faces, mins, maxs

def reopen_overlay():
    heartbeat()
    folder = package_dir()
    hmc = folder / f"{SLUG}.hmc"
    strict = folder / "strict" / f"{SLUG}.hmc"
    export = folder / "strict" / "export"
    present = folder / "strict" / f"{SLUG}.html"
    strict.parent.mkdir(exist_ok=True)
    if not strict.exists():
        if export.exists() or present.exists():
            raise SystemExit(f"create-only refuse {strict} or {export} or {present}")
        native(
            folder,
            ["produce", "--reopen", hmc, "--out", strict, "--export-dir", export, "--present", present],
            folder / f"{RUN}-reopen.log",
            timeout=1800,
            gpu=True,
        )
    return sha(hmc) == sha(strict), strict

def diagnostic_gate(export, leaf, field):
    diagnostic_dir=export/"diagnostics"
    name="unassigned-mixed-compartment-source"
    source=diagnostic_dir/f"{name}.10d"
    signed=diagnostic_dir/f"{name}.sdfb"

    def scalar_bytes(payload):
        buf=bytearray(payload)
        assert buf[:4]==b"SDFB"
        count=unpack_from("<I",buf,8)[0]
        stride=(len(buf)-64)//count
        buf[52:56]=bytes(4)
        for offset in range(64,len(buf),stride):
            buf[offset+24:offset+32]=bytes(8)
        return bytes(buf)

    mesh_ok=section_bytes(source,1)==section_bytes(leaf,1)
    scalar_ok=scalar_bytes(signed.read_bytes())==scalar_bytes(field.read_bytes())
    assert section_bytes(source,0x18)==signed.read_bytes()
    statuses=[]
    for key,plane in ((ROSTER[2],EXACT_SAG),("axial-full-wall-cardiac-context",EXACT_AXIAL)):
        p=diagnostic_dir/f"{key}.json"
        doc=json.loads(p.read_text(encoding="utf8"))
        iris={group["iri"] for group in doc["pick_groups"] if group["surface_region"]==2}
        statuses.append({"descriptor":pin(p),"plane":plane,"diagnosticPicks":sorted(iris),
                         "acceptedForRoster":False,"pass":iris=={UNASSIGNED}
                         and doc["source_sha256"]==sha(source) and tuple(doc["plane_abcd"])==tuple(plane)})
    gates=[]
    for key in ("element",SLUG):
        vault=package_dir()/f"{key}.q42"
        query=f"SELECT ?control ?role ?eligible WHERE {{ ?control <{NS}diagnosticRegion> ?role . ?control <{NS}acceptedForRoster> ?eligible }}"
        result=sparql_read(package_dir(),vault,query)
        conform=len(result)==2 and all(row["?role"].strip("<>")==UNASSIGNED and
             str(row["?eligible"]).lower().split("^^")[0].strip('"')=="false" for row in result)
        gates.append({"vault":pin(vault),"query":query,"result":result,"pass":conform})
    return {"source":pin(source),"field":pin(signed),"byteEqualInlineMesh":mesh_ok,
            "byteEqualScalarGridAfterMaskingLumenIriAndCrc":scalar_ok,"controls":statuses,"vaults":gates,
            "pass":mesh_ok and scalar_ok and all(r["pass"] for r in statuses+gates)}

def preview_overlay():
    heartbeat()
    folder = package_dir()
    out = folder / "preview"
    leaf = folder / "export" / f"{SLUG}.10d"
    if out.exists():
        return out
    native(
        folder,
        [
            "preview",
            "--asset",
            leaf,
            "--out",
            out,
            "--hmc",
            folder / f"{SLUG}.hmc",
            "--asset-key",
            f"outputs/{SLUG}.10d",
        ],
        folder / f"{RUN}-preview.log",
        timeout=900,
        gpu=True,
    )
    return out

def verify_overlay():
    folder = package_dir()
    log = folder / f"{RUN}-verify.log"
    native(folder, ["verify-outputs", folder / "export"], log, timeout=180, check=False)
    return log

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
def validate_overlay(leaf):
    folder=package_dir()
    _,_,lower,upper=mesh_sections(leaf)
    extent=upper[1]-lower[1]
    data,shapes=folder/"element.n3",folder/"element.shacl.ttl"
    manifest=folder/"manifest.q42.yaml"
    strata=dict(re.findall(r"^  (L[0-6]): (.+)$",manifest.read_text(encoding="utf-8"),re.M))
    leaf_ref={"source_id":ASSET_IRI,"kind":"q42_assertion"}
    rig=section_bytes(leaf,0x10)
    joints=unpack_from("<H",rig,8)[0]
    def unknown(name,reason,unit):
        return {"name":name,"value":{"status":"unknown","reason":reason},
                "qudt_unit":f"http://qudt.org/vocab/unit/{unit}","claim_basis":"Unknown"}
    fields=[
        {"name":"height_or_length_m","value":extent,"qudt_unit":"http://qudt.org/vocab/unit/M",
         "claim_basis":"Derived","references":[leaf_ref]},
        unknown("body_mass_kg","No donor mass is attributed to this teaching patch.","KiloGM"),
        unknown("cortical_bmd_g_cm3","No cortical bone or donor measurement is represented.","GM-PER-CentiM3"),
        {"name":"kinematic_solver_regime","value":{"encoded":0,"joints":joints},
         "claim_basis":"Derived","references":[leaf_ref]},
        {"name":"joint_swing_twist_limits","value":{"embryonicFoldingLoopingRigLimitsRad":list(unpack_from("<4f",rig,32+3*64+16)),
         "scope":"Static modeled registration and teaching limits"},"qudt_unit":"http://qudt.org/vocab/unit/RAD",
         "claim_basis":"ModelAssumption","references":[leaf_ref]},
        {"name":"musculotendon_actuation_pathways","value":{"status":"inapplicable","reason":"Static teaching-stage registration.",
         "encodedPathways":unpack_from("<H",rig,14)[0]},"claim_basis":"Described","references":[leaf_ref]},
        {"name":"multiscale_strata_l0_l6","value":strata,"claim_basis":"Derived","references":[leaf_ref]},
    ]
    ledger=folder/"model-parameter-ledger.json"
    write_json(ledger,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
                       "subjectClass":"HumanAnatomy","heightScope":"Measured CS13 teaching-model extent",
                       "bindings":[pin(p) for p in (leaf,data,shapes,manifest)],"fields":fields})
    arguments={"subject_class":"HumanAnatomy","asset_10d_path":str(leaf),"fields":fields,
               "data_ttl":data.read_text(encoding="utf-8"),"shapes_ttl":shapes.read_text(encoding="utf-8")}
    messages=[
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"carnegie-author","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"synth_validate_model","arguments":arguments}},
    ]
    pin(SYNTH,SYNTH_SHA)
    env=dict(os.environ,SYNTH_INPUT_ROOT=r"C:\github",SYNTH_OUTPUT_ROOT=str(HERE))
    result=subprocess.run([str(SYNTH),"mcp"],cwd=HERE,env=env,input="\n".join(map(json.dumps,messages))+"\n",
                          capture_output=True,encoding="utf-8",timeout=180,check=True)
    row=next(item for line in result.stdout.splitlines() if line.startswith("{")
             if (item:=json.loads(line)).get("id")==2)
    response=row["result"]
    content=response.get("structuredContent") or json.loads(response["content"][0]["text"])
    receipt=folder/"native-model-validation.json"
    write_json(receipt,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
                        "parameterLedger":pin(ledger),"nativeValidation":content})
    assert content["status"]=="pass" and content["populated_required"]==7 and content["shacl_extension_validation"]["conforms"],content["qudt_and_citation_violations"]
    return receipt

def cut_contours(surface, plane):
    """Measure closed cavity contours in the native triangle surface."""
    pivot = max(range(3), key=lambda axis: abs(plane[axis]))
    axes = [axis for axis in range(3) if axis != pivot]
    graph = defaultdict(set)
    for triangle in surface:
        values = [sum(p[i]*plane[i] for i in range(3)) + plane[3] for p in triangle]
        hits = set()
        for i in range(3):
            j = (i + 1) % 3
            if (values[i] < 0) == (values[j] < 0):
                continue
            t = values[i] / (values[i] - values[j])
            hits.add(tuple(round((triangle[i][axis] + t*(triangle[j][axis] - triangle[i][axis])) * 1e8)
                           for axis in axes))
        if len(hits) == 2:
            first, second = hits
            graph[first].add(second)
            graph[second].add(first)
    remaining = set(graph)
    loops = []
    open_vertices = sum(len(neighbors) != 2 for neighbors in graph.values())
    while remaining:
        first = min(remaining)
        stack, component = [first], {first}
        while stack:
            point = stack.pop()
            unseen = graph[point] - component
            component.update(unseen)
            stack.extend(unseen)
        remaining.difference_update(component)
        if len(component) < 3 or any(len(graph[point]) != 2 for point in component):
            continue
        points, visited = [first], {first}
        previous, point = first, min(graph[first])
        while point not in visited:
            points.append(point)
            visited.add(point)
            following, = graph[point] - {previous}
            previous, point = point, following
        if point != first or visited != component:
            raise ValueError("Closed mesh section failed to trace a simple polygon")
        pairs = list(zip(points, points[1:] + points[:1]))
        moments = [(a[0]*b[1]-a[1]*b[0], a, b) for a, b in pairs]
        twice_area = sum(c for c, _, _ in moments)
        if abs(twice_area) < 1:
            continue
        xyz = [0.0, 0.0, 0.0]
        for k, axis in enumerate(axes):
            xyz[axis] = sum(c*(a[k]+b[k]) for c, a, b in moments) * 1e-8 / (3*twice_area)
        xyz[pivot] = -(plane[3] + sum(plane[axis]*xyz[axis] for axis in axes)) / plane[pivot]
        area = abs(twice_area) * 0.5 * 1e-10 / abs(plane[pivot])
        loops.append((points, {"centroidM": xyz, "areaMm2": area}))

    def contains(polygon, point):
        x, y = point
        inside = False
        for p, q in zip(polygon, polygon[1:] + polygon[:1]):
            if (p[1] > y) != (q[1] > y):
                inside ^= x < p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])
        return inside

    cavities = [meta for polygon, meta in loops
                if sum(contains(outer, polygon[0]) for outer, other in loops
                       if other["areaMm2"] > meta["areaMm2"]) % 2]
    return {"openVertices": open_vertices, "wallAndCavityContourCount": len(loops), "cavities": cavities}
def cavity_iri_gate(leaf, run):
    folder = package_dir()
    string_bytes = section_bytes(leaf,8)
    assert string_bytes.startswith(b"CBLD"), "Missing canonical semantic string table"
    iri_hits = {iri:iri.encode("utf-8") in string_bytes for iri in CAVITIES}
    sections = []
    for name,plane,index,label in PLANES:
        path = folder/"export"/"sections"/f"{name}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        source = folder/"export"/f"{NAMED_CAVITY_FRAGMENTS[index][1:]}.10d"
        wall_count = doc.get("cut_wall_triangles",0)
        lumen_count = doc.get("lumen_triangles",0)
        picks = [group for group in doc["pick_groups"] if group["surface_region"] == 2]
        sections.append({
            "key":name,"path":path.as_posix(),"displayLabel":label,"plane_abcd":doc["plane_abcd"],
            "offsetM":plane[3],"rosterSection":plane_adjudication(name)[0],
            "angleDegrees":plane_adjudication(name)[1],"reason":plane_adjudication(name)[2],
            "expectedLumenIri":CAVITIES[index],"source":pin(source),"sourceShaBound":doc["source_sha256"] == sha(source),
            "wall_triangles":wall_count,"lumen_triangles":lumen_count,"lumenPicks":picks,
            "pass":wall_count>=200 and lumen_count>=350 and len(picks)==1
                   and picks[0]["iri"]==CAVITIES[index] and doc["source_sha256"]==sha(source)
                   and all(abs(x-y)<1e-8 for x,y in zip(plane,doc["plane_abcd"])),
        })
    return {"primary10dFullIris":iri_hits,"sections":sections,
            "pass":all(iri_hits.values()) and all(s["pass"] for s in sections)}

def mesh_surface(path):
    quantized,faces,lo,hi = mesh_sections(path)
    points = [tuple(a+(b-a)*q/65535 for q,a,b in zip(p,lo,hi)) for p in quantized]
    return [tuple(points[i] for i in tri) for tri in faces]

def topology_probe(path, expected_negative=0, expected_positive=1):
    vertices,faces,lo,hi = mesh_sections(path)
    counts = Counter()
    signs = Counter()
    adjacent = defaultdict(set)
    degenerate = 0
    for f in faces:
        triangle = [vertices[i] for i in f]
        if len(set(triangle))<3:
            degenerate += 1
            continue
        for a,b in zip(triangle,triangle[1:]+triangle[:1]):
            edge = tuple(sorted((a,b)))
            counts[edge] += 1
            signs[edge] += 1 if a<b else -1
            adjacent[a].add(b)
            adjacent[b].add(a)
    unseen = set(adjacent)
    components = []
    lookup = {}
    while unseen:
        root = unseen.pop()
        stack = [root]
        component = [root]
        index = len(components)
        lookup[root] = index
        while stack:
            point=stack.pop()
            fresh = adjacent[point]&unseen
            stack.extend(fresh)
            component.extend(fresh)
            lookup.update((p,index) for p in fresh)
            unseen.difference_update(fresh)
        bounds = [[lo[a]+(hi[a]-lo[a])*func(q[a] for q in component)/65535 for a in range(3)]
                  for func in (min,max)]
        components.append({"vertices":len(component),"boundsM":bounds,"signedVolumeMm3":0.0,
                           "openEdges":0,"nonmanifoldEdges":0,"windingDefects":0})
    for (a,b),count in counts.items():
        comp = components[lookup[a]]
        comp["openEdges"] += count==1
        comp["nonmanifoldEdges"] += count>2
        comp["windingDefects"] += signs[(a,b)]!=0
    for a,b,c in mesh_surface(path):
        q = tuple(round((v-u)*65535/(w-u)) for v,u,w in zip(a,lo,hi))
        cross = (b[1]*c[2]-b[2]*c[1], b[2]*c[0]-b[0]*c[2], b[0]*c[1]-b[1]*c[0])
        components[lookup[q]]["signedVolumeMm3"] += 1e9*sum(x*y for x,y in zip(a,cross))/6
    negative = sum(c["signedVolumeMm3"]<0 for c in components)
    strict = len(components)==expected_positive+expected_negative and negative==expected_negative and degenerate==0 and all(
        not(c["openEdges"] or c["nonmanifoldEdges"] or c["windingDefects"]) for c in components)
    return {"triangles":len(faces),"degenerateTriangles":degenerate,"components":components,
            "negativeComponents":negative,"pass":strict}

def field_probe(field, index):
    raw = field.read_bytes()
    version, encoding, count = unpack_from("<HBxI",raw,4)
    assert raw[:4]==b"SDFB" and version in (2,3) and encoding==1
    origin = unpack_from("<3f",raw,12)
    spacing = unpack_from("<3f",raw,24)
    scale = unpack_from("<f",raw,36)[0]
    size = tuple(8*n for n in unpack_from("<3I",raw,40))
    stride = (len(raw)-64)//count
    levels = defaultdict(dict)
    for i in range(count):
        start = 64+i*stride
        x,y,z,level = unpack_from("<IIIB",raw,start)
        for j,val in enumerate(unpack_from("<512h",raw,start+64)):
            levels[level][(x*8+j%8,y*8+j//8%8,z*8+j//64)] = val*scale
    top = max(levels)
    factor = 2**top
    spacing = tuple(value/factor for value in spacing)
    size = tuple((count-1)*factor+1 for count in size)
    @lru_cache(maxsize=1048576)
    def distance(cell,level=top):
        if level==0:
            return levels[0].get(cell,32767*scale)
        exact = levels[level].get(cell)
        if exact is not None:
            return exact
        weights = [[(v//2,1)] if v%2==0 else [(v//2,.5),(v//2+1,.5)] for v in cell]
        return sum(wx*wy*wz*distance((x,y,z),level-1) for (x,wx),(y,wy),(z,wz) in product(*weights))
    def positive(cell):
        return distance(cell)>0
    regions={"primitive-heart-tube":[cardiac_route(u) for u in (.15,.30,.5,.68,.85)]}
    if index!=1:
        regions["closing-neural-tube"]=[neural_route(u) for u in (.12,.24,.45,.62,.79,.9)]
        regions["pericardial"]=[(-8.3,-8,9.5),(-8.3,0,9.5),(-8.3,8,9.5),(-4,0,16)]
    separating=[]
    offsets = tuple(d for mask in product((0,1),repeat=3) if any(mask)
                    for d in (mask,tuple(-x for x in mask)))
    groups = {}
    voxel_sets = []
    for name,anchors in regions.items():
        cells = [tuple(round((p*.001-o)/d) for p,o,d in zip(anchor,origin,spacing)) for anchor in anchors]
        seed = cells[0]
        queue = deque([seed]) if positive(seed) else deque()
        visited = set(queue)
        exterior = False
        while queue:
            cell=queue.popleft()
            if any(v<=0 or v>=n-1 for v,n in zip(cell,size)):
                exterior=True
                break
            for offset in offsets:
                trial=tuple(v+delta for v,delta in zip(cell,offset))
                if trial not in visited and positive(trial):
                    visited.add(trial)
                    queue.append(trial)
        checks = [{"pointMm":p,"cell":c,"signedDistanceM":distance(c),"connected":c in visited}
                  for p,c in zip(anchors,cells)]
        groups[name] = {"seed":seed,"samples":checks,"voxels":len(visited),"exteriorConnection":exterior,
                        "pass":not exterior and all(row["connected"] for row in checks)}
        voxel_sets.append(visited)
    separate = all(not a.intersection(b) for i,a in enumerate(voxel_sets) for b in voxel_sets[:i])
    return {"field":pin(field),"originM":origin,"dimensions":size,"neighborCount":len(offsets),"spacingM":spacing,"refinementLevel":top,"separateRegions":separate,"regions":groups,"separatingTissueStations":separating,"pass":separate and all(row["pass"] for row in groups.values()) and all(row["signedDistanceM"]<0 for row in separating)}

# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
def local_registration(whole, local):
    from itertools import product
    points,faces,lo,hi=decoded_mesh(whole)
    local_points,local_faces,llo,lhi=decoded_mesh(local)
    tolerance=sqrt(sum(((b-a+d-c)/65535)**2 for a,b,c,d in zip(lo,hi,llo,lhi)))+2e-8
    index=defaultdict(list)
    def bucket(p):
        return tuple(int(v/1e-5) for v in p)
    for i,v in enumerate(points):
        index[bucket(v)].append(i)
    def ordered_cycle(face):
        return min(tuple(face[i:]+face[:i]) for i in range(3))
    accepted={ordered_cycle(list(f)) for f in faces}
    candidates=[]
    max_delta=0
    for p in local_points:
        b=bucket(p)
        matches=[]
        for shift in product((-1,0,1),repeat=3):
            for j in index.get(tuple(a+t for a,t in zip(b,shift)),()):
                d=sqrt(sum((a-c)**2 for a,c in zip(p,points[j])))
                if d<=tolerance:
                    matches.append((d,j))
        if not matches:
            raise ValueError(f"Unregistered myocardial source vertex {p}")
        max_delta=max(max_delta,min(matches)[0])
        candidates.append([j for _,j in matches])
    valid=sum(any(ordered_cycle(list(choice)) in accepted for choice in product(*(candidates[j] for j in face)))
              for face in local_faces)
    return {"wholeSource":pin(whole),"localSource":pin(local),"matchedOrientedTriangles":valid,
            "totalLocalTriangles":len(local_faces),"maximumVertexResidualM":max_delta,
            "combinedQuantizationBoundM":tolerance,"pass":valid==len(local_faces)}

def cut_geometry_evidence(sources):
    rows=[]
    for key,plane,index,label in PLANES:
        contour=cut_contours(mesh_surface(sources[index]),plane)
        actual=contour["cavities"]
        row={"section":key,"source":pin(sources[index]),"plane":plane,"contours":contour,
             "expectedCavity":CAVITIES[index]}
        point=actual[0]["centroidM"] if len(actual)==1 else (0,0,0)
        targeted=(point[2]<-.004 if index==0 else point[0]>0 and point[2]>0 if index==1 else point[2]>0)
        row["pass"]=contour["openVertices"]==0 and len(actual)==1 and (12 if index==1 else 25)<actual[0]["areaMm2"] and targeted
        rows.append(row)
    controls=[]
    for name,plane in ((ROSTER[2],EXACT_SAG),("axial-full-wall-cardiac-context",EXACT_AXIAL)):
        contour=cut_contours(mesh_surface(sources[0]),plane)
        contours=contour["cavities"]
        control={"section":name,"plane":plane,"source":pin(sources[0]),"acceptedForRoster":False,
                 "contours":contour,"pass":contour["openVertices"]==0 and len(contours)>=2}
        controls.append(control)
    return rows,controls

def neuropore_evidence(export):
    rows=[]
    for stage,expected in ((10,0),(11,2),(12,4)):
        path=export/"anatomy-witness"/f"cs{stage}-neuropore-topology.10d"
        positions,faces,_,_=decoded_mesh(path)
        edges={tuple(sorted((a,b))) for i,j,k in faces for a,b in ((i,j),(j,k),(k,i))}
        chi=len(positions)-len(edges)+len(faces)
        topo=topology_probe(path,expected_negative=1 if stage==12 else 0,expected_positive=1)
        rows.append({"stage":stage,"source":pin(path),"chi":chi,"topology":topo,
                     "state":NEUROPORES[stage-7],"pass":chi==expected and topo["pass"]})
    return rows

def cardiac_layer_evidence(export):
    names=("heart-cutter","cardiac-jelly","myocardium")
    paths=[export/"anatomy-witness"/f"{key}.10d" for key in names]
    layers=[]
    for key,path in zip(names,paths):
        data=cut_contours(mesh_surface(path),EXACT_AXIAL)
        layers.append({"layer":key,"source":pin(path),"section":data,
                       "expectedClosedLoops":1 if key=="heart-cutter" else 2,
                       "pass":data["openVertices"]==0 and data["wallAndCavityContourCount"]==(1 if key=="heart-cutter" else 2)})
    route=[cardiac_route(i/40) for i in range(41)]
    bends=[]
    for i in range(1,len(route)-1):
        d=route[i-1][0]-2*route[i][0]+route[i+1][0]
        if abs(d)>1e-4:
            bends.append(d)
    return {"layers":layers,"centerlineControlMm":route,"positiveBendSamples":sum(d>0 for d in bends),
            "negativeBendSamples":sum(d<0 for d in bends),
            "pass":all(row["pass"] for row in layers) and any(d>0 for d in bends) and any(d<0 for d in bends)}

def write_handoff(meta, leaf, field, hmc, match, strict, preview, verify_log, cuts, receipt, cavity_gate):
    folder=package_dir()
    paths=[Path(__file__),HERE/"stages.py",leaf,field,hmc,strict,receipt,verify_log,
           folder/"semantic-parity.json",folder/"source-register.json",
           folder/"model-parameter-ledger.json",folder/"native-model-validation.json",
           folder/"hmc-member-sha256.json",folder/"skl2-cavity-children.json",folder/"repack.vibe"]
    paths.extend(folder/name for name,_,_ in OVERLAY_INPUTS)
    paths.extend(preview.glob("*-view-assumed.png"))
    for directory in ("section-sources","dissection-source","dissection-preview","geometry-probe","stage-preview","neuropore-source","diagnostic-source"):
        paths.extend(p for p in (folder/directory).rglob("*") if p.is_file() and p.suffix!=".lock")
    for out in ("sections","diagnostics","dissection","stages","anatomy-witness"):
        paths.extend(p for p in (folder/"export"/out).rglob("*") if p.is_file())
    for key in map(source_name,range(3)):
        paths.extend(folder/"export"/f"{key}.{ext}" for ext in ("10d","sdfb"))
    write_json(HERE/"producer-handoff.json",{
        "copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "job":JOB,"assetId":ASSET_IRI,"producer":PRODUCER,"candidateRun":RUN,
        "memberKey":f"outputs/{SLUG}.10d","reopenMatch":match,"identity":meta,
        "sections":cuts,"cavityIriGate":cavity_gate,
        "observations":[MODEL_LIMIT,
                        "All three physical cavity IRIs resolve in primary CBLD and parented SKL2.",
                        "Separate native CS10/11/12 neural wall topology witnesses record both open, rostral closed only, then both closed through Euler characteristic and oriented component checks.",
                        "The primary native inline leaf is CS13. All seven human developmental stage surfaces "
                        "are separately authored and named in the native HMC.",
                        "The exact midsagittal section remains a mixed control. A parasagittal left section "
                        "isolates the pericardial cavity. The isolated axial heart wall shares the primary native faces. The two mixed controls use a dedicated unassigned diagnostic pick identity.",
                        "Cardiac jelly and compact myocardium are distinct same-frame tissue shells outside the heart lumen. "
                        "The longitudinal dissection exposes typed tissues; the planar control uses an exact axial plane.",
                        "No clinical admission is claimed."],
        "artifacts":[pin(p.resolve()) for p in dict.fromkeys(paths)],
    })

def main():
    folder=package_dir()
    prepare_overlay(confirm_identity())
    meta,leaf,field,hmc=produce_overlay()
    guard=cavity_iri_gate(leaf,RUN)
    verify_skl2_children(leaf)
    match,strict=reopen_overlay()
    preview=preview_overlay()
    stage_previews()
    dissection_previews()
    bundle_binding(hmc,strict)
    verify_log=verify_overlay()
    validate_log=validate_overlay(leaf)
    export=folder/"export"
    sources=[export/f"{source_name(i)}.10d" for i in range(3)]
    mesh_hashes={p.name:sha256(section_bytes(p,1)).hexdigest() for p in (leaf,*sources)}
    geometry=topology_probe(leaf,expected_negative=3,expected_positive=2)
    stage_geometry={}
    for i,key in enumerate(STAGES):
        source=export/"stages"/f"{key}.10d"
        stage_geometry[key]={"source":pin(source),"meshSha256":sha256(section_bytes(source,1)).hexdigest(),
                             "modeledSomitePairs":SOMITES[i],"neuroporeState":NEUROPORES[i],
                             **topology_probe(source,expected_negative=3 if i==6 else 0,expected_positive=2 if i==6 else 1)}
    sections,controls=cut_geometry_evidence(sources)
    fields=[field_probe(export/f"{source_name(i)}.sdfb",i) for i in range(3)]
    registration=local_registration(leaf,sources[1])
    diagnostics=diagnostic_gate(export,leaf,field)
    layers=cardiac_layer_evidence(export)
    neuropores=neuropore_evidence(export)
    receipt=folder/"verification.json"
    write_json(receipt,{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
        "identity":meta,"cavityIriGate":guard,"primaryAndStageMeshSha256":mesh_hashes,
        "nativeStageTopology":stage_geometry,"primaryTopology":geometry,"contours":sections,
        "mixedPlaneControls":controls,"unassignedDiagnosticGate":diagnostics,"nativeSignedFields":fields,"cardiacLocalRegistration":registration,
        "cardiacLayerEvidence":layers,"neuroporeTopologicalWitnesses":neuropores,
        "fieldRecipes":[{"stage":STAGES[6],"source":key,"resolution":56 if i==0 else 48,
                         "paddingM":.003,"bandVoxels":4,"effectiveRefinementLevel":fields[i]["refinementLevel"]} for i,key in enumerate(map(source_name,range(3)))],
        "strictReopen":match,"nativeOutputVerify":pin(verify_log),"nativeModelValidate":pin(validate_log),
    })
    assert match and guard["pass"] and diagnostics["pass"],(match,guard,diagnostics)
    assert mesh_hashes[leaf.name]==mesh_hashes[sources[0].name]==mesh_hashes[sources[2].name],mesh_hashes
    assert meta["mesh_triangle_count"]>=4500 and all(meta[k] for k in ("has_holo","has_sdfb","has_cbld","has_skl2")) and not meta["has_aref"]
    assert geometry["pass"] and all(row["pass"] for row in stage_geometry.values()),(geometry,stage_geometry)
    assert len({row["meshSha256"] for row in stage_geometry.values()})==7
    assert all(s["pass"] for s in sections) and all(c["pass"] for c in controls) and layers["pass"] and all(x["pass"] for x in neuropores)
    assert all(s["pass"] for s in fields) and registration["pass"],(fields,registration)
    if RUN=="canonical":
        write_handoff(meta,leaf,field,hmc,match,strict,preview,verify_log,guard["sections"],receipt,guard)


def verify_skl2_children(leaf):
    payload=section_bytes(leaf,0x10)
    assert payload[:4]==b"SKL2" and unpack_from("<HxxH",payload,4)==(2,len(registry()))
    irises=registry()
    records=[]
    for i,(iri,expected_parent) in enumerate(zip(irises,RIG_PARENTS)):
        offset=32+64*i
        found_id,parent=unpack_from("<QH",payload,offset)
        expected_id=0xcbf29ce484222325
        for octet in iri.encode("utf-8"):
            expected_id=((expected_id^octet)*0x100000001b3) & ((1<<64)-1)
        expected_id &= (1<<60)-1
        assert (found_id,parent)==(expected_id,expected_parent)
        records.append({"iri":iri,"parentIndex":parent,"semanticHash":f"{found_id:016x}",
                        "swingTwistRad":unpack_from("<4f",payload,offset+16)})
    write_json(package_dir()/"skl2-cavity-children.json",
               {"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
                "source":pin(leaf),"children":records,"pass":True})

def bundle_binding(hmc,strict):
    folder=package_dir()
    exported=folder/"export"
    names=[f"{SLUG}.10d",f"{SLUG}.sdfb","semantics/element.q42",f"semantics/{SLUG}.q42"]
    for group in ("sections","diagnostics"):
        names.extend(p.relative_to(exported).as_posix() for p in (exported/group).glob("*"))
    for key in map(source_name,range(3)):
        names.extend(f"{key}.{ext}" for ext in ("10d","sdfb"))
    for group in ("dissection","stages","anatomy-witness"):
        names.extend(p.relative_to(exported).as_posix() for p in (exported/group).glob("*"))
    main=verify_hmc_members(hmc,exported,names)
    replay=verify_hmc_members(strict,folder/"strict"/"export",names)
    assert main==replay
    fields={}
    for key in (SLUG,*map(source_name,range(3))):
        embedded=section_bytes(exported/f"{key}.10d",0x18)
        external=(exported/f"{key}.sdfb").read_bytes()
        assert embedded==external
        fields[key]=sha256(embedded).hexdigest()
    write_json(folder/"hmc-member-sha256.json",{"copyright":RIGHTS,"license":LICENSE,"licenseIri":LICENSE_IRI,
                "hmc":pin(hmc),"strict":pin(strict),"bundleAndExportedMembers":main,"replayedMembers":replay,
                "embeddedSdfbSha256":fields,"pass":True})

def section_bytes(path, want):
    data = path.read_bytes()
    table,count = unpack_from("<II",data,56)
    for i in range(count):
        row = table+24*i
        if data[row]==want:
            pos,size=unpack_from("<II",data,row+4)
            return data[pos:pos+size]
    raise ValueError(f"Missing 10D section {want}")


if __name__ == "__main__":
    probe() if "--probe" in sys.argv else main()
