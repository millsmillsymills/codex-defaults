import tempfile
import unittest
from pathlib import Path

from test_examples import check_distribution, git


class DistributionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="starter checkout ")
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name).resolve()
        self.config = self.repo / ".codex"
        git(self.repo, "init", "--quiet", "--template=")
        self.commit()

    def commit(self):
        git(
            self.repo,
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "Fixture",
        )

    def test_only_tracked_configuration_matters(self):
        self.config.mkdir()
        check_distribution(self.repo)
        hook = self.config / "hooks.json"
        hook.write_bytes(b"synthetic local settings")
        check_distribution(self.repo)

        git(self.repo, "add", ".codex/hooks.json")
        hook.unlink()
        with self.assertRaisesRegex(AssertionError, "index"):
            check_distribution(self.repo)
        self.commit()
        git(self.repo, "add", "-u")
        with self.assertRaisesRegex(AssertionError, "HEAD"):
            check_distribution(self.repo)

    def test_link_in_place_of_configuration_directory(self):
        self.config.symlink_to("absent")
        git(self.repo, "add", ".codex")
        self.config.unlink()
        with self.assertRaisesRegex(AssertionError, "index"):
            check_distribution(self.repo)
        self.commit()
        git(self.repo, "add", "-u")
        with self.assertRaisesRegex(AssertionError, "HEAD"):
            check_distribution(self.repo)

    def test_missing_index_is_not_an_empty_index(self):
        (self.repo / ".git/index").unlink()
        with self.assertRaisesRegex(RuntimeError, "Git index"):
            check_distribution(self.repo)

    def test_missing_head_does_not_certify_the_index(self):
        git(self.repo, "symbolic-ref", "HEAD", "refs/heads/unborn")
        with self.assertRaisesRegex(RuntimeError, "show-ref"):
            check_distribution(self.repo)

    def test_tag_cannot_substitute_for_unborn_head(self):
        git(self.repo, "update-ref", "refs/tags/HEAD", "HEAD")
        git(self.repo, "symbolic-ref", "HEAD", "refs/heads/unborn")
        with self.assertRaisesRegex(RuntimeError, "show-ref"):
            check_distribution(self.repo)

    def test_detached_head_must_identify_a_commit(self):
        git(self.repo, "switch", "--quiet", "--detach", "HEAD")
        check_distribution(self.repo)
        tree = git(self.repo, "rev-parse", "HEAD^{tree}")
        (self.repo / ".git/HEAD").write_bytes(tree)
        with self.assertRaisesRegex(RuntimeError, "ls-tree"):
            check_distribution(self.repo)

    def test_export_cannot_borrow_enclosing_checkout(self):
        export = self.repo / "export"
        export.mkdir()
        with self.assertRaisesRegex(RuntimeError, "rev-parse"):
            check_distribution(export)
