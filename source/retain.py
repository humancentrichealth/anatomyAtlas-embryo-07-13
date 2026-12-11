# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Retain already verified CS07–13 native leaves in the canonical production folder."""

from shutil import copytree

import author


def retain():
    here=author.HERE
    folder=author.package_dir()
    assert folder.parent==here and folder.name=="canonical"
    alternate=author.HEART_PROFILE!=.56
    geometry=here/("proof-thicker" if alternate else "proof-direct")/"geometry-probe"
    cores=[]
    assert geometry.joinpath("source.vibe").read_text(encoding="utf8")==author.overlay_vibe()[0]
    for i in range(3):
        if alternate:
            candidates=[here/"proof-thicker"/f"native-field-{i}"]
        elif i==1:
            candidates=[here/"proof-a"/f"native-field-{i}"]
        else:
            candidates=[here/attempt/f"native-field-{i}" for attempt in ("proof-direct","proof-refined")]
        for source in candidates:
            key=author.source_name(i)
            field=source/"export"/f"{key}.sdfb"
            if field.exists() and author.field_probe(field,i)["pass"]:
                refine="refinement_bounds" in source.joinpath("source.vibe").read_text(encoding="utf8")
                assert source.joinpath("source.vibe").read_text(encoding="utf8")==author.overlay_vibe(i,refine)[0]
                cores.append(source)
                break
        else:
            raise RuntimeError(f"No passing field available at index {i}")
    prepared=folder/"source.vibe"
    if prepared.is_file() and prepared.read_text(encoding="utf8")!=author.overlay_vibe()[0]:
        retired=here/"retained-provisional-unrefined"
        assert not retired.exists()
        folder.rename(retired)
    for i,source in enumerate(cores):
        key=author.source_name(i)
        target=folder/"section-sources"/key
        if not target.exists():
            copytree(source,target)
    for key,source in (
        ("geometry-probe",geometry),
        ("dissection-source",here/("proof-thicker" if alternate else "proof-c")/"dissection"),
        ("neuropore-source",here/"proof-neuropore-a"),
    ):
        assert (source/"source-leaf.hmc").is_file()
        if not (folder/key).exists():
            copytree(source,folder/key)
    for stage in author.STAGES:
        source=geometry/"stage-preview"/stage
        target=folder/"stage-preview"/stage
        if not target.exists() and len(list(source.glob("*-view-assumed.png")))==3:
            copytree(source,target)


if __name__=="__main__":
    retain()
