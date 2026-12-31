"""Verify the Actions trust boundary without invoking Actions or any build."""

import re
from pathlib import Path
from unittest import TestCase, main

import yaml
from pydantic import BaseModel, Field


class Job(BaseModel):
    guard: str = Field(alias="if", default="")
    permissions: dict[str, str] = {}
    needs: list[str] = []
    environment: str = ""


class Pipeline(BaseModel):
    events: dict[str, dict[str, list[str]] | None] = Field(alias="on")
    permissions: dict[str, str]
    jobs: dict[str, Job]


class WorkflowPolicy(TestCase):
    def test_all_images_use_the_plugin_namespace(self) -> None:
        script = Path("build/release/images.sh").read_text()
        names = re.findall(r"^    \[\w+\]=(galadril-[\w-]+)$", script, re.M)
        self.assertEqual(len(names), 6)
        self.assertEqual(len(set(names)), len(names))
        definitions = (
            Path("BUILD.bazel").read_text()
            + Path("plugins/utils/tracker/BUILD.bazel").read_text()
        )
        for name in names:
            self.assertTrue(name.startswith("galadril-plugin-"), name)
            self.assertIn(name + '"', definitions)

    def test_economics_worker_stays_in_qualification(self) -> None:
        checks = Path("build/quality/qualify.sh").read_text()
        oci = checks.split("    oci)", 1)[1].split(";;", 1)[0]
        self.assertRegex(
            oci, r"remote_bazel test [^\n]*//:economics_proposal_image_test\b"
        )
        self.assertNotIn(
            "economics", Path("build/release/images.sh").read_text()
        )
        self.assertNotIn("push_economics", checks)

    def test_only_main_can_qualify_or_publish(self) -> None:
        directory = Path(".github/workflows")
        paths = sorted(directory.glob("*.y*ml"))
        self.assertEqual(paths, [directory / "validate.yml"])
        source = paths[0].read_text()
        pipeline = Pipeline.model_validate(
            yaml.load(source, Loader=yaml.BaseLoader)
        )
        self.assertEqual(
            pipeline.events,
            {
                "push": {"branches": ["main"]},
                "repository_dispatch": {"types": ["promote-plugin"]},
            },
        )
        self.assertEqual(pipeline.permissions, {"contents": "read"})
        checks = {
            "lint",
            "types",
            "tests",
            "sdk",
            "coverage",
            "mutations",
            "security",
            "oci",
        }
        self.assertEqual(set(pipeline.jobs), checks | {"publish", "release"})
        for name, job in pipeline.jobs.items():
            self.assertIn("github.ref == 'refs/heads/main'", job.guard)
            self.assertIn("github.repository_id == '1509385407'", job.guard)
            self.assertNotIn("||", job.guard)
            if name in checks:
                self.assertFalse(job.permissions)
                self.assertEqual(job.environment, "plugin-ci")
                continue
            self.assertEqual(set(job.needs), checks)
            self.assertEqual(job.permissions["packages"], "write")
            self.assertEqual(job.permissions["id-token"], "write")
            if name == "publish":
                self.assertIn("github.event_name == 'push'", job.guard)
                self.assertEqual(job.environment, "plugin-images")
                self.assertEqual(job.permissions["contents"], "read")
            else:
                self.assertIn(
                    "github.event_name == 'repository_dispatch'", job.guard
                )
                self.assertEqual(job.environment, "plugin-releases")
        self.assertNotIn("secrets: inherit", source)
        self.assertNotIn("continue-on-error", source)
        self.assertNotIn("always() &&", source)


if __name__ == "__main__":
    main()
