from pathlib import Path

import pytest

from app.fs.plans import annotate_plan, apply_plan
from app.plans.models import Plan, PlanEntry


def test_annotate_and_apply_are_idempotent(tmp_path: Path) -> None:
    plan = Plan(
        entries=[
            PlanEntry(rel_path="Movie (2021)", type="dir"),
            PlanEntry(rel_path="Movie (2021)/Movie (2021).disc", type="file"),
        ]
    )
    first = apply_plan(tmp_path, annotate_plan(tmp_path, plan))
    second = apply_plan(tmp_path, annotate_plan(tmp_path, plan))

    assert first.created == ["Movie (2021)", "Movie (2021)/Movie (2021).disc"]
    assert second.created == []
    assert (tmp_path / "Movie (2021)" / "Movie (2021).disc").exists()


def test_covered_and_conflict_detection(tmp_path: Path) -> None:
    covered_dir = tmp_path / "Covered"
    covered_dir.mkdir()
    (covered_dir / "Covered S01E01.mkv").write_bytes(b"media")

    conflict_dir = tmp_path / "Conflict"
    conflict_dir.mkdir()
    (conflict_dir / "A").write_text("not a directory")

    plan = Plan(
        entries=[
            PlanEntry(rel_path="Covered/Covered S01E01.disc", type="file"),
            PlanEntry(rel_path="Conflict/A", type="dir"),
        ]
    )
    annotated = annotate_plan(tmp_path, plan)
    assert [entry.status for entry in annotated] == ["new", "conflict"]

    real_placeholder = covered_dir / "Covered S01E01.mkv"
    covered = annotate_plan(
        tmp_path,
        Plan(
            entries=[
                PlanEntry(
                    rel_path="Covered/Covered S01E01.mkv",
                    type="file",
                )
            ]
        ),
    )
    assert covered[0].status == "covered"
    assert real_placeholder.exists()


def test_exclusive_create_does_not_overwrite(tmp_path: Path) -> None:
    plan = Plan(entries=[PlanEntry(rel_path="existing.disc", type="file")])
    (tmp_path / "existing.disc").write_text("keep")

    result = apply_plan(tmp_path, annotate_plan(tmp_path, plan))
    assert result.created == []
    assert (tmp_path / "existing.disc").read_text() == "keep"


def test_file_directory_conflict_refuses_apply(tmp_path: Path) -> None:
    (tmp_path / "A").write_text("file")
    plan = Plan(entries=[PlanEntry(rel_path="A", type="dir")])

    with pytest.raises(FileExistsError, match="A"):
        apply_plan(tmp_path, annotate_plan(tmp_path, plan))
