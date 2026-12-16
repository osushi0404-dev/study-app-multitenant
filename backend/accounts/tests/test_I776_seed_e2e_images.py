"""I776: E2E の種がクイズの問題に画像を付ける（TC-01）

画像を押して拡大の画面を開く流れを E2E で確かめるため、E2E Quiz Subject の問題に問題の画像・解説の画像を
1 枚ずつ付ける。開発と E2E の DB は同じで、流すたびに種が流れるので、何度流しても増えないことを確かめる
"""
from io import StringIO

import pytest
from django.core.management import call_command

from accounts.models import Organization
from problems.models import MediaAsset, MediaAssetContent, Problem, ProblemMediaAsset

TEST_PASSWORD = "E2e-test-pass-776"  # pragma: allowlist secret（テスト用ダミー値）
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _seed():
    call_command("seed_e2e", "--scenario", "quiz_session", "--password", TEST_PASSWORD, stdout=StringIO())


def _counts(org):
    return (
        MediaAsset.objects.filter(organization=org).count(),
        MediaAssetContent.objects.filter(asset__organization=org).count(),
        ProblemMediaAsset.objects.filter(organization=org).count(),
    )


@pytest.mark.django_db
def test_i776_seed_attaches_problem_and_explanation_images(settings):
    settings.DEBUG = True
    _seed()
    org_a = Organization.objects.get(slug="e2e-org-a")
    first = _counts(org_a)
    _seed()
    assert _counts(org_a) == first

    problem = Problem.objects.get(
        subject__name="E2E Quiz Subject", subject__organization=org_a, question="E2E テスト用の問題文です。")
    links = ProblemMediaAsset.objects.filter(problem=problem, is_deleted=False).select_related("asset__content")
    assert sorted(link.usage_kind for link in links) == ["explanation", "problem"]
    for link in links:
        assert link.position == 1
        assert link.asset.organization == org_a
        assert link.asset.subject == problem.subject
        assert link.asset.mime_type == "image/png"
        assert bytes(link.asset.content.data).startswith(PNG_SIGNATURE)
