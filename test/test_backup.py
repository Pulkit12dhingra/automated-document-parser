"""Tests for local SQLite backup and disaster-recovery workflows."""

from __future__ import annotations

import json

import pytest

from automated_document_parser import backup as backup_module
from automated_document_parser.backup import create_backup, restore_backup
from automated_document_parser.jobs import SQLiteJobStore
from automated_document_parser.retrieval import SQLiteVectorStore
from automated_document_parser.transformation.models import DocumentChunk


def _create_state(tmp_path):
    index = tmp_path / "index.sqlite3"
    jobs = tmp_path / "jobs.sqlite3"
    with SQLiteJobStore(jobs) as store:
        job = store.enqueue("/documents/invoice.txt")
    with SQLiteVectorStore(index) as store:
        store.add(
            [
                DocumentChunk(
                    content="invoice total 120",
                    chunk_index=0,
                    source="invoice.txt",
                    start_offset=0,
                    end_offset=18,
                    metadata={"kind": "invoice"},
                )
            ],
            [[1.0, 0.0, 0.0]],
        )
    return index, jobs, job


def test_backup_and_restore_preserves_jobs_and_vectors(tmp_path):
    index, jobs, job = _create_state(tmp_path)
    result = create_backup(
        index_database=index,
        jobs_database=jobs,
        destination=tmp_path / "backups",
    )
    backup = tmp_path / "backups" / result["backup"].split("/")[-1]
    manifest = json.loads((backup / "manifest.json").read_text())
    assert set(manifest["databases"]) == {"index", "jobs"}
    assert (backup / "index.sqlite3").stat().st_mode & 0o777 == 0o600

    restored = restore_backup(backup=backup, target=tmp_path / "restored")
    assert set(restored["databases"]) == {"index", "jobs"}
    with SQLiteJobStore(tmp_path / "restored" / "jobs.sqlite3") as store:
        assert store.get(job.id).source == "/documents/invoice.txt"
    with SQLiteVectorStore(tmp_path / "restored" / "index.sqlite3") as store:
        assert len(store) == 1
        assert store.search([1.0, 0.0, 0.0], 1)[0][0].content == "invoice total 120"


def test_backup_uses_online_api_while_stores_are_open(tmp_path):
    index = tmp_path / "index.sqlite3"
    jobs = tmp_path / "jobs.sqlite3"
    with SQLiteJobStore(jobs) as job_store, SQLiteVectorStore(index) as vector_store:
        job = job_store.enqueue("/docs/live.txt")
        vector_store.add(
            [DocumentChunk("live content", 0, "live.txt", 0, 12)],
            [[0.25, 0.75]],
        )
        result = create_backup(
            index_database=index,
            jobs_database=jobs,
            destination=tmp_path / "backups",
        )
        backup = tmp_path / "backups" / result["backup"].split("/")[-1]
        restore_backup(backup=backup, target=tmp_path / "restored")
    with SQLiteJobStore(tmp_path / "restored" / "jobs.sqlite3") as store:
        assert store.get(job.id) is not None
    with SQLiteVectorStore(tmp_path / "restored" / "index.sqlite3") as store:
        assert len(store) == 1


def test_backup_omits_database_that_has_not_been_created(tmp_path):
    index = tmp_path / "index.sqlite3"
    with SQLiteVectorStore(index):
        pass
    result = create_backup(
        index_database=index,
        jobs_database=tmp_path / "not-created.sqlite3",
        destination=tmp_path / "backups",
    )
    assert result["databases"] == ["index"]


def test_backup_requires_at_least_one_existing_database(tmp_path):
    with pytest.raises(FileNotFoundError, match="No ADP SQLite databases"):
        create_backup(
            index_database=tmp_path / "missing-index.sqlite3",
            jobs_database=tmp_path / "missing-jobs.sqlite3",
            destination=tmp_path / "backups",
        )


def test_restore_rejects_existing_target_without_modifying_it(tmp_path):
    index, jobs, _ = _create_state(tmp_path)
    result = create_backup(
        index_database=index,
        jobs_database=jobs,
        destination=tmp_path / "backups",
    )
    backup = tmp_path / "backups" / result["backup"].split("/")[-1]
    target = tmp_path / "existing"
    target.mkdir()
    marker = target / "keep.txt"
    marker.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        restore_backup(backup=backup, target=target)
    assert marker.read_text(encoding="utf-8") == "keep"


def test_restore_rejects_checksum_mismatch(tmp_path):
    index, jobs, _ = _create_state(tmp_path)
    result = create_backup(
        index_database=index,
        jobs_database=jobs,
        destination=tmp_path / "backups",
    )
    backup = tmp_path / "backups" / result["backup"].split("/")[-1]
    database = backup / "index.sqlite3"
    with database.open("r+b") as stream:
        original = stream.read(1)
        stream.seek(0)
        stream.write(b"X" if original != b"X" else b"Y")
    with pytest.raises(ValueError, match="checksum verification failed"):
        restore_backup(backup=backup, target=tmp_path / "restored")
    assert not (tmp_path / "restored").exists()


def test_retention_keeps_only_the_requested_number_of_completed_backups(tmp_path):
    index, jobs, _ = _create_state(tmp_path)
    destination = tmp_path / "backups"
    created = []
    for _ in range(3):
        result = create_backup(
            index_database=index,
            jobs_database=jobs,
            destination=destination,
            retention_count=2,
        )
        created.append(result["backup"])
    remaining = [path for path in destination.iterdir() if path.is_dir()]
    assert len(remaining) == 2
    assert not (destination / created[0].split("/")[-1]).exists()


def test_backup_rejects_symlinked_source_and_destination(tmp_path):
    index, jobs, _ = _create_state(tmp_path)
    source_link = tmp_path / "linked.sqlite3"
    source_link.symlink_to(index)
    with pytest.raises(ValueError, match="regular file"):
        create_backup(
            index_database=source_link,
            jobs_database=tmp_path / "missing.sqlite3",
            destination=tmp_path / "backups",
        )
    destination_link = tmp_path / "backup-link"
    destination_link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="must not be a symlink"):
        create_backup(
            index_database=index,
            jobs_database=jobs,
            destination=destination_link,
        )


def test_interrupted_backup_cleans_staging_directory(tmp_path, monkeypatch):
    index, jobs, _ = _create_state(tmp_path)

    def interrupt(_source, _destination):
        raise RuntimeError("simulated backup interruption")

    monkeypatch.setattr(backup_module, "_copy_sqlite_online", interrupt)
    destination = tmp_path / "backups"
    with pytest.raises(RuntimeError, match="simulated backup interruption"):
        create_backup(
            index_database=index,
            jobs_database=jobs,
            destination=destination,
        )
    assert list(destination.iterdir()) == []


def test_restore_rejects_manifest_with_empty_database_entry(tmp_path):
    index, jobs, _ = _create_state(tmp_path)
    result = create_backup(
        index_database=index,
        jobs_database=jobs,
        destination=tmp_path / "backups",
    )
    backup = tmp_path / "backups" / result["backup"].split("/")[-1]
    manifest_path = backup / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["databases"]["index"] = None
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid database inventory"):
        restore_backup(backup=backup, target=tmp_path / "restored")
    assert not (tmp_path / "restored").exists()
