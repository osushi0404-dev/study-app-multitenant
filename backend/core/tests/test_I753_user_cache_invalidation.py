"""
I753: 利用者ごとのキャッシュ（復習のカード・統計・分析）の消去が、本物の Redis でその人のキーだけを消す

docs/tests/open/I753_auto_test.md の TC-B01・TC-B02・TC-B09 に対応する。
直す前は消去のパターンに KEY_PREFIX が二重に付き、どのキーにも当たらなかった（再発防止）。
"""
import uuid

import pytest
from django.conf import settings
from django.core.cache import caches

from core.cache_service import cache_service, invalidate_user_dependent_caches

# 番号の頭が同じ 2 人（1 番のパターンが 12 番のキーに当たらないことを確かめる）
USER = 1
OTHER = 12


@pytest.fixture(autouse=True)
def _clear_caches():
    for alias in settings.CACHES:
        caches[alias].clear()
    yield
    for alias in settings.CACHES:
        caches[alias].clear()


def _fill(user_id):
    cache_service.set_spaced_repetition_cache(user_id, 'due_cards_20_org1', ['card'])
    cache_service.set_statistics_cache(user_id, 'spaced_repetition', {'total_cards': 3})
    cache_service.set_analytics_cache(user_id, 'progress', {'value': 1})


def _read(user_id):
    return (
        cache_service.get_spaced_repetition_cache(user_id, 'due_cards_20_org1'),
        cache_service.get_statistics_cache(user_id, 'spaced_repetition'),
        cache_service.get_analytics_cache(user_id, 'progress'),
    )


def test_b01_invalidates_only_that_users_keys():
    _fill(USER)
    _fill(OTHER)

    invalidate_user_dependent_caches(USER)

    assert _read(USER) == (None, None, None)
    assert _read(OTHER) == (['card'], {'total_cards': 3}, {'value': 1})


def test_b02_analytics_by_type_keeps_other_types():
    cache_service.set_analytics_cache(USER, 'progress', {'value': 1})
    cache_service.set_analytics_cache(USER, 'summary', {'value': 2})

    cache_service.invalidate_analytics_cache(USER, 'progress')

    assert cache_service.get_analytics_cache(USER, 'progress') is None
    assert cache_service.get_analytics_cache(USER, 'summary') == {'value': 2}


def test_b09_key_includes_uuid_and_rejects_unknown_types():
    """利用者の ID（UUID）がキーに入る。入らない型は黙って捨てず止める（ほかの人と同じキーにしない）"""
    user_id = uuid.UUID('0112c040-6a1c-45fb-bed6-280d7a779bc8')

    key = cache_service._generate_key('statistics', user_id, 'spaced_repetition')

    assert key == f'statistics_{user_id}_spaced_repetition'
    with pytest.raises(TypeError):
        cache_service._generate_key('statistics', object(), 'spaced_repetition')
    with pytest.raises(TypeError):
        cache_service._generate_key('statistics', None, 'spaced_repetition')
